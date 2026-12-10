"""Extracción y limpieza de las tres fuentes externas hacia staging (stg.*)."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import time
from decimal import Decimal
from pathlib import Path

from etl import config, limpiar


def _sha256_archivo(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _leer_texto_con_codificacion(path: Path) -> tuple[str, str]:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return path.read_text(encoding=enc), enc
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("utf-8", b"", 0, 1, f"No se pudo decodificar {path}")


def _archivo_ya_cargado(cur, nombre: str, file_hash: str) -> bool:
    cur.execute(
        "SELECT hash_sha256 FROM etl.archivo_cargado WHERE nombre = %s",
        (nombre,),
    )
    row = cur.fetchone()
    return row is not None and row[0] == file_hash


def _registrar_archivo_cargado(cur, nombre: str, file_hash: str, fecha_corte: dt.date | None, run_id: int) -> None:
    cur.execute(
        """
        INSERT INTO etl.archivo_cargado (nombre, hash_sha256, fecha_corte, run_id, fecha_carga)
        VALUES (%s, %s, %s, %s, clock_timestamp())
        ON CONFLICT (nombre) DO UPDATE SET
            hash_sha256 = EXCLUDED.hash_sha256,
            fecha_corte = EXCLUDED.fecha_corte,
            run_id = EXCLUDED.run_id,
            fecha_carga = clock_timestamp()
        """,
        (nombre, file_hash, fecha_corte, run_id),
    )


def _registrar_paso(
    cur, run_id: int, paso: str, tabla: str, leidos: int, insertados: int,
    corregidos: int, rechazados: int, descartados: int, duracion: float,
) -> None:
    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, %s, %s, %s, %s, 0, 0, 0, %s, %s, %s, %s)
        """,
        (run_id, paso, tabla, leidos, insertados, rechazados, corregidos, descartados, round(duracion, 3)),
    )


def extraer_y_limpiar_archivos(cur, run_id: int, modo: str) -> dict[str, bool]:
    """Procesa los archivos base (modo INICIAL) o incrementales nuevos (modo INCREMENTAL).

    Retorna diccionario indicando qué tipo de archivo tuvo novedades:
    {'historias': bool, 'polizas': bool, 'epidemiologia': bool}.
    """
    novedades = {"historias": False, "polizas": False, "epidemiologia": False}

    if modo == "INICIAL":
        archivos_hist = [config.FUENTES_DIR / "HISTORIAS_MEDICAS.csv"]
        archivos_pol = [config.FUENTES_DIR / "POLIZAS_DE_SEGUROS.csv"]
        archivos_epi = [config.FUENTES_DIR / "EPIDEMIOLOGIA.txt"]
    else:
        archivos_hist = sorted(config.FUENTES_INC_DIR.glob("HISTORIAS_MEDICAS*.csv"))
        archivos_pol = sorted(config.FUENTES_INC_DIR.glob("POLIZAS_DE_SEGUROS*.csv"))
        archivos_epi = sorted(config.FUENTES_INC_DIR.glob("EPIDEMIOLOGIA*.txt"))

    # Catálogos de referencia en OLTP para validaciones
    cur.execute("SELECT ci_pac, tipo_sangre, f_nacimiento FROM oltp.pac")
    pacs_oltp = {int(r[0]): {"tipo_sangre": r[1], "f_nacimiento": r[2]} for r in cur.fetchall()}

    cur.execute("SELECT id_estado, nombre FROM oltp.estado")
    estados_oltp = {limpiar.sin_tildes(r[1]).lower(): (int(r[0]), r[1]) for r in cur.fetchall()}

    # -------------------------------------------------------------------------
    # 1. HISTORIAS_MEDICAS.csv
    # -------------------------------------------------------------------------
    for path in archivos_hist:
        if not path.exists():
            continue
        fhash = _sha256_archivo(path)
        if modo == "INCREMENTAL" and _archivo_ya_cargado(cur, path.name, fhash):
            continue

        t0 = time.perf_counter()
        texto, _enc = _leer_texto_con_codificacion(path)
        reader = csv.DictReader(io.StringIO(texto), delimiter=";")

        cur.execute("TRUNCATE TABLE stg.raw_historias_medicas, stg.limpio_historias_medicas RESTART IDENTITY")

        # Obtener último nro_historia ya existente en DW por paciente (para incremental)
        cur.execute("SELECT ci_pac, COALESCE(MAX(nro_historia), 0) FROM dw.dim_historia_medica WHERE ci_pac > 0 GROUP BY ci_pac")
        max_hist_por_pac = {int(r[0]): int(r[1]) for r in cur.fetchall()}

        leidos = cargados = corregidos = rechazados = descartados = 0
        for row in reader:
            leidos += 1
            norm_row = {(k or "").strip().upper(): (v if v is not None else "") for k, v in row.items()}
            ced_raw = norm_row.get("CEDULA", "").strip()
            if not ced_raw:
                descartados += 1
                continue

            cur.execute(
                """
                INSERT INTO stg.raw_historias_medicas (
                    archivo_origen, cedula, edad, peso_actual, peso_ideal, tension,
                    tipo_sangre, fumador, hipertenso, artritis, osteoporosis,
                    diabetes, prob_respiratorios, fecha
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    path.name, ced_raw, norm_row.get("EDAD"), norm_row.get("PESO ACTUAL"),
                    norm_row.get("PESO IDEAL"), norm_row.get("TENSION"), norm_row.get("TIPO_SANGRE"),
                    norm_row.get("FUMADOR"), norm_row.get("HIPERTENSO"), norm_row.get("ARTRITIS"),
                    norm_row.get("OSTEOPOROSIS"), norm_row.get("DIABETES"),
                    norm_row.get("PROB. RESPIRATORIOS"), norm_row.get("FECHA"),
                ),
            )

            try:
                ci_pac = int(ced_raw)
            except ValueError:
                rechazados += 1
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, ced_raw, json.dumps(norm_row, ensure_ascii=False), "CEDULA_NUMERICA", "La cédula no es un entero válido"),
                )
                continue

            if ci_pac not in pacs_oltp:
                rechazados += 1
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, str(ci_pac), json.dumps(norm_row, ensure_ascii=False), "FK_PAC_OLTP", "La cédula no existe en oltp.pac"),
                )
                continue

            # Parseo de fecha con dayfirst explícito (%d/%m/%Y)
            f_reg, f_ok = limpiar.parsear_fecha_ddmmyyyy(norm_row.get("FECHA"))
            if not f_ok:
                corregidos += 1
                cur.execute(
                    "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, "fecha", "FECHA_INVALIDA_IMPUTADA", norm_row.get("FECHA"), "NULL (vigencia 2014-01-01)"),
                )
                f_reg = None
            fecha_imputada = f_reg is None
            if fecha_imputada and (norm_row.get("FECHA") or "").strip() == "":
                corregidos += 1
                cur.execute(
                    "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, "fecha", "FECHA_VACIA_VIGENCIA_INICIAL", "", "NULL (vigencia desde 2014-01-01)"),
                )
            f_ini_vig = f_reg if f_reg is not None else dt.date(2014, 1, 1)

            # Tensión arterial (D7)
            tens_raw = (norm_row.get("TENSION") or "").strip()
            sis, dia, cat_tens, tens_ok = limpiar.parsear_tension(tens_raw)
            if not tens_ok:
                corregidos += 1
                cur.execute(
                    "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, "tension", "TENSION_FORMATO_INVALIDO", tens_raw, "NULL / Desconocido"),
                )

            # Peso y edad
            edad_reg = limpiar.parsear_entero_miles(norm_row.get("EDAD"))
            peso_act = Decimal(norm_row["PESO ACTUAL"].strip().replace(",", ".")) if norm_row.get("PESO ACTUAL", "").strip() else None
            peso_id = Decimal(norm_row["PESO IDEAL"].strip().replace(",", ".")) if norm_row.get("PESO IDEAL", "").strip() else None
            dif_peso = (peso_act - peso_id) if (peso_act is not None and peso_id is not None) else None

            # Banderas SI/NO -> 'SI' | 'NO' | 'Desconocido'
            banderas = {}
            for col_csv, col_dst in [
                ("FUMADOR", "fumador"),
                ("HIPERTENSO", "hipertenso"),
                ("ARTRITIS", "artritis"),
                ("OSTEOPOROSIS", "osteoporosis"),
                ("DIABETES", "diabetes"),
                ("PROB. RESPIRATORIOS", "prob_respiratorios"),
            ]:
                val_norm, regla = limpiar.normalizar_bandera_si_no(norm_row.get(col_csv))
                banderas[col_dst] = val_norm
                if regla is not None:
                    corregidos += 1
                    cur.execute(
                        "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                        (run_id, path.name, col_dst, regla, norm_row.get(col_csv, ""), val_norm),
                    )

            # Discrepancias con PAC (D6: tipo_sangre; D13: edad)
            ts_csv = (norm_row.get("TIPO_SANGRE") or "").strip().upper()
            pac_info = pacs_oltp[ci_pac]
            if ts_csv and pac_info["tipo_sangre"] and ts_csv != pac_info["tipo_sangre"].strip().upper():
                corregidos += 1
                cur.execute(
                    "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, "tipo_sangre", "DISCREPANCIA_D6_PREVALECE_PAC", ts_csv, pac_info["tipo_sangre"]),
                )
            if edad_reg is not None and f_reg is not None and pac_info["f_nacimiento"] is not None:
                fn = pac_info["f_nacimiento"]
                edad_pac = f_reg.year - fn.year - ((f_reg.month, f_reg.day) < (fn.month, fn.day))
                if abs(edad_pac - edad_reg) > 1:
                    corregidos += 1
                    cur.execute(
                        "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                        (run_id, path.name, "edad", "DISCREPANCIA_D13_EDAD_VS_NACIMIENTO", str(edad_reg), str(edad_pac)),
                    )

            nro_hist = max_hist_por_pac.get(ci_pac, 0) + 1
            max_hist_por_pac[ci_pac] = nro_hist

            cur.execute(
                """
                INSERT INTO stg.limpio_historias_medicas (
                    ci_pac, nro_historia, fecha_registro, fecha_imputada, edad_registrada,
                    peso_actual, peso_ideal, diferencia_peso, tension_texto, tension_sistolica,
                    tension_diastolica, categoria_tension, tipo_sangre_csv, fumador,
                    hipertenso, artritis, osteoporosis, diabetes, prob_respiratorios,
                    fecha_ini_vigencia, fecha_fin_vigencia, vigente, archivo_origen
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    ci_pac, nro_hist, f_reg, fecha_imputada, edad_reg,
                    peso_act, peso_id, dif_peso, tens_raw or None, sis,
                    dia, cat_tens, ts_csv or None, banderas["fumador"],
                    banderas["hipertenso"], banderas["artritis"], banderas["osteoporosis"],
                    banderas["diabetes"], banderas["prob_respiratorios"],
                    f_ini_vig, dt.date(9999, 12, 31), True, path.name,
                ),
            )
            cargados += 1

        _registrar_archivo_cargado(cur, path.name, fhash, None, run_id)
        _registrar_paso(cur, run_id, f"extraer_archivo:{path.name}", "stg.limpio_historias_medicas", leidos, cargados, corregidos, rechazados, descartados, time.perf_counter() - t0)
        novedades["historias"] = True

    # -------------------------------------------------------------------------
    # 2. POLIZAS_DE_SEGUROS.csv
    # -------------------------------------------------------------------------
    for path in archivos_pol:
        if not path.exists():
            continue
        fhash = _sha256_archivo(path)
        if modo == "INCREMENTAL" and _archivo_ya_cargado(cur, path.name, fhash):
            continue

        t0 = time.perf_counter()
        texto, _enc = _leer_texto_con_codificacion(path)
        reader = csv.DictReader(io.StringIO(texto), delimiter=";")

        cur.execute("TRUNCATE TABLE stg.raw_polizas_seguros, stg.limpio_polizas_seguros RESTART IDENTITY")

        leidos = cargados = corregidos = rechazados = descartados = 0
        for row in reader:
            leidos += 1
            norm_row = {(k or "").strip().upper(): (v if v is not None else "") for k, v in row.items()}
            # Descartar filas totalmente vacías (las 4 del archivo original)
            if all((v or "").strip() == "" for v in norm_row.values()):
                descartados += 1
                continue

            cur.execute(
                """
                INSERT INTO stg.raw_polizas_seguros (
                    archivo_origen, cedula, empresa, titular, tipo_poliza,
                    hospitalizacion, cirugia, maternidad, radiografias,
                    examenes, ambulancia, cobertura, aprobada
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    path.name, norm_row.get("CEDULA"), norm_row.get("EMPRESA"), norm_row.get("TITULAR"),
                    norm_row.get("TIPO_POLIZA"), norm_row.get("HOSPITALIZACION"), norm_row.get("CIRUGIA"),
                    norm_row.get("MATERNIDAD"), norm_row.get("RADIOGRAFIAS"), norm_row.get("EXAMENES"),
                    norm_row.get("AMBULANCIA"), norm_row.get("COBERTURA"), norm_row.get("APROBADA"),
                ),
            )

            ced_raw = norm_row.get("CEDULA", "").strip()
            try:
                ci_pac = int(ced_raw)
            except ValueError:
                rechazados += 1
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, ced_raw, json.dumps(norm_row, ensure_ascii=False), "CEDULA_NUMERICA", "Cédula inválida en pólizas"),
                )
                continue

            emp_raw = norm_row.get("EMPRESA", "")
            emp_cod = emp_raw.strip().upper()
            if emp_cod not in config.ASEGURADORAS_CATALOGO:
                rechazados += 1
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, f"{ci_pac}|{emp_cod}", json.dumps(norm_row, ensure_ascii=False), "ASEGURADORA_VALIDA", f"Aseguradora no reconocida: {emp_cod}"),
                )
                continue
            emp_nombre = str(config.ASEGURADORAS_CATALOGO[emp_cod]["nombre"])

            tipo_pol = norm_row.get("TIPO_POLIZA", "").strip().upper()
            if tipo_pol not in ("PRINCIPAL", "SECUNDARIA"):
                rechazados += 1
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, f"{ci_pac}|{emp_cod}|{tipo_pol}", json.dumps(norm_row, ensure_ascii=False), "TIPO_POLIZA_VALIDO", f"Tipo de póliza inválido: {tipo_pol}"),
                )
                continue

            cob_raw = norm_row.get("COBERTURA", "")
            cobertura = limpiar.parsear_monto_miles(cob_raw)
            if cobertura is None or cobertura < 0:
                rechazados += 1
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, f"{ci_pac}|{emp_cod}|{tipo_pol}", json.dumps(norm_row, ensure_ascii=False), "COBERTURA_NUMERICA", f"Monto cobertura inválido: {cob_raw}"),
                )
                continue
            if "." in cob_raw:
                corregidos += 1
                cur.execute(
                    "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, path.name, "cobertura", "QUITAR_PUNTO_MILES", cob_raw.strip(), str(cobertura)),
                )

            banderas = {}
            for col_csv, col_dst in [
                ("TITULAR", "es_titular"),
                ("HOSPITALIZACION", "hospitalizacion"),
                ("CIRUGIA", "cirugia"),
                ("MATERNIDAD", "maternidad"),
                ("RADIOGRAFIAS", "radiografias"),
                ("EXAMENES", "examenes"),
                ("AMBULANCIA", "ambulancia"),
                ("APROBADA", "aprobada"),
            ]:
                val_norm, regla = limpiar.normalizar_bandera_si_no(norm_row.get(col_csv))
                banderas[col_dst] = val_norm
                if regla is not None:
                    corregidos += 1
                    cur.execute(
                        "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                        (run_id, path.name, col_dst, regla, repr(norm_row.get(col_csv, "")), val_norm),
                    )

            cur.execute(
                """
                INSERT INTO stg.limpio_polizas_seguros (
                    ci_pac, empresa_codigo, empresa_nombre, tipo_poliza,
                    es_titular, hospitalizacion, cirugia, maternidad,
                    radiografias, examenes, ambulancia, monto_cobertura,
                    aprobada, origen, archivo_origen
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'ARCHIVO',%s)
                """,
                (
                    ci_pac, emp_cod, emp_nombre, tipo_pol,
                    banderas["es_titular"], banderas["hospitalizacion"], banderas["cirugia"],
                    banderas["maternidad"], banderas["radiografias"], banderas["examenes"],
                    banderas["ambulancia"], cobertura, banderas["aprobada"], path.name,
                ),
            )
            cargados += 1

        _registrar_archivo_cargado(cur, path.name, fhash, None, run_id)
        _registrar_paso(cur, run_id, f"extraer_archivo:{path.name}", "stg.limpio_polizas_seguros", leidos, cargados, corregidos, rechazados, descartados, time.perf_counter() - t0)
        novedades["polizas"] = True

    # -------------------------------------------------------------------------
    # 3. EPIDEMIOLOGIA.txt (y cortes incrementales EPIDEMIOLOGIA_AAAAMMDD.txt)
    # -------------------------------------------------------------------------
    epi_pendientes = []
    for path in archivos_epi:
        if not path.exists():
            continue
        fhash = _sha256_archivo(path)
        if modo == "INCREMENTAL" and _archivo_ya_cargado(cur, path.name, fhash):
            continue
        epi_pendientes.append((path, fhash))

    if epi_pendientes:
        cur.execute("TRUNCATE TABLE stg.raw_epidemiologia, stg.limpio_epidemiologia RESTART IDENTITY")
        for path, fhash in epi_pendientes:
            t0 = time.perf_counter()
            fecha_corte = limpiar.extraer_fecha_corte_nombre_archivo(path.name, config.FECHA_CORTE_EPI_INICIAL)
            texto, _enc = _leer_texto_con_codificacion(path)
            lineas = [ln for ln in texto.splitlines() if ln.strip()]
            # Saltar encabezado (primera línea)
            datos = lineas[1:] if lineas else []

            leidos = cargados = corregidos = rechazados = descartados = 0
            for idx_ln, linea in enumerate(datos, start=2):
                leidos += 1
                cur.execute(
                    "INSERT INTO stg.raw_epidemiologia (archivo_origen, fecha_corte, linea_cruda) VALUES (%s,%s,%s)",
                    (path.name, fecha_corte, linea),
                )
                reg, lista_corr, err = limpiar.parsear_linea_epidemiologia(linea, estados_oltp)
                if err is not None or reg is None:
                    rechazados += 1
                    cur.execute(
                        "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                        (run_id, path.name, f"linea_{idx_ln}", json.dumps({"linea": linea}, ensure_ascii=False), "PARSE_EPIDEMIOLOGIA", err or "Error desconocido"),
                    )
                    continue

                for campo, regla, orig, corr_v in lista_corr:
                    corregidos += 1
                    cur.execute(
                        "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                        (run_id, path.name, campo, regla, orig, corr_v),
                    )

                cur.execute(
                    """
                    INSERT INTO stg.limpio_epidemiologia (
                        id_estado, nombre_estado, poblacion, poblacion_sospechosa,
                        nombre_enfermedad, cant_casos, situacion, nivel_severidad,
                        fecha_corte, archivo_origen
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        reg["id_estado"], reg["nombre_estado"], reg["poblacion"], reg["poblacion_sospechosa"],
                        reg["nombre_enfermedad"], reg["cant_casos"], reg["situacion"], reg["nivel_severidad"],
                        fecha_corte, path.name,
                    ),
                )
                cargados += 1

            _registrar_archivo_cargado(cur, path.name, fhash, fecha_corte, run_id)
            _registrar_paso(cur, run_id, f"extraer_archivo:{path.name}", "stg.limpio_epidemiologia", leidos, cargados, corregidos, rechazados, descartados, time.perf_counter() - t0)
            novedades["epidemiologia"] = True

    return novedades
