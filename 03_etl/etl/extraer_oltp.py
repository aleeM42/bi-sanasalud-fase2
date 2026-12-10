"""Extracción y limpieza desde el esquema OLTP hacia staging limpio (stg.*)."""

from __future__ import annotations

import datetime as dt
import json
import time
from decimal import Decimal, ROUND_HALF_UP

from etl import config, limpiar

FECHA_CORTE_EDAD = dt.date(2026, 11, 30)

ESTADO_FACTURA_MAP = {
    "EMITIDA": "Emitida",
    "ENVIADA": "Enviada a aseguradora",
    "APROBADA": "Aprobada por aseguradora",
    "PAGADA": "Pagada",
}


def _d2(val: object) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _registrar_paso(
    cur, run_id: int, paso: str, tabla: str, leidos: int, cargados: int,
    corregidos: int, rechazados: int, duracion: float,
) -> None:
    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, %s, %s, %s, %s, 0, 0, 0, %s, %s, 0, %s)
        """,
        (run_id, paso, tabla, leidos, cargados, rechazados, corregidos, round(duracion, 3)),
    )


def _buscar_area_vigente_map(cur) -> dict[int, list[tuple[dt.date, int]]]:
    """Devuelve {ci_medico: [(fecha, id_area), ...]} ordenado ascendentemente por fecha."""
    cur.execute("SELECT id_medico, f, id_area FROM oltp.trabaja ORDER BY id_medico, f ASC")
    res: dict[int, list[tuple[dt.date, int]]] = {}
    for ci_med, f_ini, id_area in cur.fetchall():
        res.setdefault(int(ci_med), []).append((f_ini, int(id_area)))
    return res


def _resolver_area(trabaja_map: dict[int, list[tuple[dt.date, int]]], ci_med: int, fecha_srv: dt.date) -> int | None:
    hist = trabaja_map.get(ci_med)
    if not hist:
        return None
    area_elegida: int | None = None
    for f_ini, id_area in hist:
        if f_ini <= fecha_srv:
            area_elegida = id_area
        else:
            break
    return area_elegida


def extraer_dimensiones_oltp(
    cur,
    run_id: int,
    modo: str,
    novedades_archivos: dict[str, bool],
) -> None:
    """Extrae y limpia todas las dimensiones y puentes de catálogo hacia stg.limpio_*."""
    log_calidad = (modo == "INICIAL")

    # Truncar staging limpio de dimensiones
    cur.execute(
        """
        TRUNCATE TABLE
            stg.limpio_estado,
            stg.limpio_paciente,
            stg.limpio_medico,
            stg.limpio_area,
            stg.limpio_personal_sanitario,
            stg.limpio_diagnostico,
            stg.limpio_tratamiento,
            stg.limpio_medicina,
            stg.limpio_efecto_secundario,
            stg.limpio_intervencion,
            stg.limpio_cliente,
            stg.limpio_poliza,
            stg.limpio_bridge_tratamiento_medicina,
            stg.limpio_bridge_medico_especialidad
        """
    )

    # Catálogo estático de enriquecimiento de estados (región, capital, lat/lon)
    meta_estados = {limpiar.sin_tildes(str(e["nombre"])).lower(): e for e in config.ESTADOS_VENEZUELA}

    # -------------------------------------------------------------------------
    # 1. stg.limpio_estado (OLTP + población desde epidemiología)
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    pob_por_estado: dict[int, tuple[int, bool, str]] = {}
    if modo == "INCREMENTAL":
        cur.execute(
            "SELECT id_estado, poblacion, poblacion_sospechosa, fuente_poblacion FROM dw.dim_estado WHERE sk_estado > 0 AND poblacion IS NOT NULL"
        )
        for id_e, pob, sosp, fte in cur.fetchall():
            pob_por_estado[int(id_e)] = (int(pob), bool(sosp), str(fte or "EPIDEMIOLOGIA"))

    if modo == "INICIAL" or novedades_archivos.get("epidemiologia"):
        cur.execute(
            """
            SELECT DISTINCT ON (id_estado) id_estado, poblacion, poblacion_sospechosa, archivo_origen
            FROM stg.limpio_epidemiologia
            ORDER BY id_estado, fecha_corte DESC
            """
        )
        for id_e, pob, sosp, arch in cur.fetchall():
            pob_por_estado[int(id_e)] = (int(pob), bool(sosp), str(arch))

    cur.execute("SELECT id_estado, nombre FROM oltp.estado ORDER BY id_estado")
    estados_rows = cur.fetchall()
    for id_e, nom in estados_rows:
        nom_norm = nom.strip()
        meta = meta_estados.get(limpiar.sin_tildes(nom_norm).lower(), {})
        pob, sosp, fte = pob_por_estado.get(int(id_e), (None, False, None))
        cur.execute(
            """
            INSERT INTO stg.limpio_estado (
                id_estado, nombre_estado, region, pais, capital, latitud, longitud,
                poblacion, poblacion_sospechosa, fuente_poblacion
            ) VALUES (%s,%s,%s,'Venezuela',%s,%s,%s,%s,%s,%s)
            """,
            (
                id_e, nom_norm, meta.get("region", "Otra"), meta.get("capital", nom_norm),
                meta.get("lat", 10.4806), meta.get("lon", -66.9036), pob, sosp, fte,
            ),
        )
    if log_calidad:
        _registrar_paso(cur, run_id, "extraer_oltp:estado", "stg.limpio_estado", len(estados_rows), len(estados_rows), 0, 0, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 2. stg.limpio_poliza (unión ARCHIVO + OLTP; en conflicto gana OLTP)
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    polizas_map: dict[tuple[int, str, str], dict] = {}

    if modo == "INICIAL" or novedades_archivos.get("polizas"):
        cur.execute(
            """
            SELECT ci_pac, empresa_codigo, empresa_nombre, tipo_poliza,
                   es_titular, hospitalizacion, cirugia, maternidad,
                   radiografias, examenes, ambulancia, monto_cobertura, aprobada
            FROM stg.limpio_polizas_seguros
            """
        )
        for r in cur.fetchall():
            k = (int(r[0]), str(r[1]), str(r[3]))
            polizas_map[k] = {
                "cedula": int(r[0]), "empresa_codigo": r[1], "empresa_nombre": r[2],
                "tipo_poliza": r[3], "es_titular": r[4], "hospitalizacion": r[5],
                "cirugia": r[6], "maternidad": r[7], "radiografias": r[8],
                "examenes": r[9], "ambulancia": r[10], "monto_cobertura": _d2(r[11]),
                "aprobada": r[12], "origen": "ARCHIVO",
            }
    else:
        cur.execute(
            """
            SELECT cedula, empresa_codigo, empresa_nombre, tipo_poliza,
                   es_titular, hospitalizacion, cirugia, maternidad,
                   radiografias, examenes, ambulancia, monto_cobertura, aprobada
            FROM dw.dim_poliza
            WHERE sk_poliza > 0 AND origen = 'ARCHIVO' AND NOT eliminado_en_origen
            """
        )
        for r in cur.fetchall():
            k = (int(r[0]), str(r[1]), str(r[3]))
            polizas_map[k] = {
                "cedula": int(r[0]), "empresa_codigo": r[1], "empresa_nombre": r[2],
                "tipo_poliza": r[3], "es_titular": r[4], "hospitalizacion": r[5],
                "cirugia": r[6], "maternidad": r[7], "radiografias": r[8],
                "examenes": r[9], "ambulancia": r[10], "monto_cobertura": _d2(r[11]),
                "aprobada": r[12], "origen": "ARCHIVO",
            }

    cur.execute(
        """
        SELECT p.ci_pac, a.codigo, a.nombre, p.tipo_poliza, p.es_titular,
               p.hospitalizacion, p.cirugia, p.maternidad, p.radiografias,
               p.examenes, p.ambulancia, p.monto_cobertura, p.aprobada
        FROM oltp.poliza p
        JOIN oltp.aseguradora a ON a.id_aseguradora = p.id_aseguradora
        """
    )
    pol_oltp_rows = cur.fetchall()
    corr_pol = 0
    for r in pol_oltp_rows:
        k = (int(r[0]), str(r[1]).strip().upper(), str(r[3]).strip().upper())
        if k in polizas_map and log_calidad:
            corr_pol += 1
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, "oltp.poliza", "clave_natural", "CONFLICTO_ARCHIVO_OLTP_GANA_OLTP", str(k), "Prevalece registro OLTP"),
            )
        polizas_map[k] = {
            "cedula": int(r[0]), "empresa_codigo": k[1], "empresa_nombre": r[2],
            "tipo_poliza": k[2], "es_titular": r[4].strip().upper(),
            "hospitalizacion": r[5].strip().upper(), "cirugia": r[6].strip().upper(),
            "maternidad": r[7].strip().upper(), "radiografias": r[8].strip().upper(),
            "examenes": r[9].strip().upper(), "ambulancia": r[10].strip().upper(),
            "monto_cobertura": _d2(r[11]), "aprobada": r[12].strip().upper(), "origen": "OLTP",
        }

    # Validar máximo 2 pólizas por paciente (S7)
    conteo_pol_pac: dict[int, int] = {}
    for pol in polizas_map.values():
        conteo_pol_pac[pol["cedula"]] = conteo_pol_pac.get(pol["cedula"], 0) + 1
    for ci_p, cnt in conteo_pol_pac.items():
        if cnt > 2 and log_calidad:
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, "stg.limpio_poliza", "ci_pac", "SUPUESTO_S7_MAX_2_POLIZAS", f"{ci_p} ({cnt} pólizas)", "Advertencia registrada"),
            )

    for pol in polizas_map.values():
        cur.execute(
            """
            INSERT INTO stg.limpio_poliza (
                cedula, empresa_codigo, empresa_nombre, tipo_poliza,
                es_titular, hospitalizacion, cirugia, maternidad,
                radiografias, examenes, ambulancia, monto_cobertura, aprobada, origen
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                pol["cedula"], pol["empresa_codigo"], pol["empresa_nombre"], pol["tipo_poliza"],
                pol["es_titular"], pol["hospitalizacion"], pol["cirugia"], pol["maternidad"],
                pol["radiografias"], pol["examenes"], pol["ambulancia"], pol["monto_cobertura"],
                pol["aprobada"], pol["origen"],
            ),
        )
    if log_calidad:
        _registrar_paso(cur, run_id, "extraer_oltp:poliza", "stg.limpio_poliza", len(pol_oltp_rows), len(polizas_map), corr_pol, 0, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 3. stg.limpio_paciente (con comorbilidades fijas desde historias)
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    comorb_por_pac: dict[int, dict[str, str]] = {}
    pacs_con_historia: set[int] = set()

    if modo == "INCREMENTAL":
        cur.execute(
            "SELECT ci_pac, hipertenso, artritis, osteoporosis, diabetes, tiene_historia FROM dw.dim_paciente WHERE sk_paciente > 0"
        )
        for ci_p, hip, art, ost, diab, th in cur.fetchall():
            comorb_por_pac[int(ci_p)] = {"hipertenso": hip, "artritis": art, "osteoporosis": ost, "diabetes": diab}
            if th:
                pacs_con_historia.add(int(ci_p))

    if modo == "INICIAL" or novedades_archivos.get("historias"):
        cur.execute(
            """
            SELECT DISTINCT ON (ci_pac) ci_pac, hipertenso, artritis, osteoporosis, diabetes
            FROM stg.limpio_historias_medicas
            ORDER BY ci_pac, nro_historia DESC
            """
        )
        for ci_p, hip, art, ost, diab in cur.fetchall():
            comorb_por_pac[int(ci_p)] = {"hipertenso": hip, "artritis": art, "osteoporosis": ost, "diabetes": diab}
            pacs_con_historia.add(int(ci_p))

    pacs_con_poliza = set(conteo_pol_pac.keys())

    cur.execute(
        """
        SELECT p.ci_pac, p.nombre, p.apellido, sx.descripcion, ec.descripcion,
               p.nacionalidad, p.f_nacimiento, p.tipo_sangre,
               c.nombre AS ciudad, e.nombre AS estado
        FROM oltp.pac p
        JOIN oltp.sx sx ON sx.id_sx = p.id_sx
        JOIN oltp.estado_civil ec ON ec.id_estado_civil = p.id_estado_civil
        JOIN oltp.ciudad c ON c.id_ciudad = p.id_ciudad
        JOIN oltp.estado e ON e.id_estado = c.id_estado
        ORDER BY p.ci_pac
        """
    )
    pac_rows = cur.fetchall()
    corr_pac = 0
    for r in pac_rows:
        ci_p = int(r[0])
        nom_l, c_nom = limpiar.normalizar_nombre(r[1])
        ape_l, c_ape = limpiar.normalizar_nombre(r[2])
        if c_nom and log_calidad:
            corr_pac += 1
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, "oltp.pac", "nombre", "NORMALIZAR_NOMBRE_TITLE_CASE", r[1], nom_l),
            )
        if c_ape and log_calidad:
            corr_pac += 1
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, "oltp.pac", "apellido", "NORMALIZAR_NOMBRE_TITLE_CASE", r[2], ape_l),
            )

        estado_nom = r[9].strip()
        region_nom = str(meta_estados.get(limpiar.sin_tildes(estado_nom).lower(), {}).get("region", "Otra"))
        comorb = comorb_por_pac.get(
            ci_p,
            {"hipertenso": "Desconocido", "artritis": "Desconocido", "osteoporosis": "Desconocido", "diabetes": "Desconocido"},
        )
        ced_fmt = limpiar.formatear_cedula(ci_p, r[5])
        banda = limpiar.calcular_banda_etaria(r[6], FECHA_CORTE_EDAD)

        cur.execute(
            """
            INSERT INTO stg.limpio_paciente (
                ci_pac, cedula_formateada, nombre, apellido, nombre_completo,
                sexo, estado_civil, nacionalidad, f_nacimiento, banda_etaria,
                tipo_sangre, ciudad, estado, region, hipertenso, artritis,
                osteoporosis, diabetes, tiene_historia, tiene_poliza
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                ci_p, ced_fmt, nom_l, ape_l, f"{nom_l} {ape_l}",
                r[3].strip(), r[4].strip(), r[5].strip(), r[6], banda,
                r[7].strip().upper(), r[8].strip(), estado_nom, region_nom,
                comorb["hipertenso"], comorb["artritis"], comorb["osteoporosis"], comorb["diabetes"],
                ci_p in pacs_con_historia, ci_p in pacs_con_poliza,
            ),
        )
    if log_calidad:
        _registrar_paso(cur, run_id, "extraer_oltp:pac", "stg.limpio_paciente", len(pac_rows), len(pac_rows), corr_pac, 0, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 4. stg.limpio_medico
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    cur.execute(
        """
        SELECT m.ci_medico, m.cod_colegio_medico, m.nombre, m.apellido,
               sx.descripcion, ec.descripcion, m.f_nacimiento, m.f_contratacion,
               esp.descripcion, c.nombre, e.nombre
        FROM oltp.medico m
        JOIN oltp.sx sx ON sx.id_sx = m.id_sx
        JOIN oltp.estado_civil ec ON ec.id_estado_civil = m.id_estado_civil
        JOIN oltp.especialidad esp ON esp.id_especialidad = m.id_especialidad
        JOIN oltp.ciudad c ON c.id_ciudad = m.id_ciudad
        JOIN oltp.estado e ON e.id_estado = c.id_estado
        ORDER BY m.ci_medico
        """
    )
    med_rows = cur.fetchall()
    corr_med = 0
    med_nombre_map: dict[int, str] = {}
    for r in med_rows:
        ci_m = int(r[0])
        nom_l, c_nom = limpiar.normalizar_nombre(r[2])
        ape_l, c_ape = limpiar.normalizar_nombre(r[3])
        if c_nom and log_calidad:
            corr_med += 1
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, "oltp.medico", "nombre", "NORMALIZAR_NOMBRE_TITLE_CASE", r[2], nom_l),
            )
        if c_ape and log_calidad:
            corr_med += 1
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, "oltp.medico", "apellido", "NORMALIZAR_NOMBRE_TITLE_CASE", r[3], ape_l),
            )
        nom_comp = f"{nom_l} {ape_l}"
        med_nombre_map[ci_m] = nom_comp
        estado_nom = r[10].strip()
        region_nom = str(meta_estados.get(limpiar.sin_tildes(estado_nom).lower(), {}).get("region", "Otra"))
        cur.execute(
            """
            INSERT INTO stg.limpio_medico (
                ci_medico, cod_colegio_medico, nombre, apellido, nombre_completo,
                sexo, estado_civil, f_nacimiento, f_contratacion,
                especialidad_principal, ciudad, estado, region
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                ci_m, r[1], nom_l, ape_l, nom_comp, r[4].strip(), r[5].strip(),
                r[6], r[7], r[8].strip(), r[9].strip(), estado_nom, region_nom,
            ),
        )
    if log_calidad:
        _registrar_paso(cur, run_id, "extraer_oltp:medico", "stg.limpio_medico", len(med_rows), len(med_rows), corr_med, 0, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 5. stg.limpio_area (sin costos — D14)
    # -------------------------------------------------------------------------
    cur.execute(
        """
        SELECT a.id_area, esp.descripcion, a.piso, a.pasillo, a.ci_medico_encargado
        FROM oltp.area a
        JOIN oltp.especialidad esp ON esp.id_especialidad = a.id_especialidad
        ORDER BY a.id_area
        """
    )
    for id_a, esp_d, piso, pasillo, ci_enc in cur.fetchall():
        esp_clean = esp_d.strip()
        cur.execute(
            """
            INSERT INTO stg.limpio_area (
                id_area, nombre_area, especialidad_area, piso, pasillo, ci_medico_encargado, medico_encargado
            ) VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            (id_a, f"Área de {esp_clean}", esp_clean, piso, pasillo, ci_enc, med_nombre_map.get(int(ci_enc), "Desconocido")),
        )

    # -------------------------------------------------------------------------
    # 6. stg.limpio_personal_sanitario
    # -------------------------------------------------------------------------
    cur.execute(
        """
        SELECT ps.ci_personal, ps.nombre, ps.apellido, ps.funcion,
               esp.descripcion, a.piso, a.pasillo
        FROM oltp.personal_sanitario ps
        JOIN oltp.area a ON a.id_area = ps.id_area
        JOIN oltp.especialidad esp ON esp.id_especialidad = a.id_especialidad
        ORDER BY ps.ci_personal
        """
    )
    for ci_ps, nom, ape, func, esp_d, piso, pasillo in cur.fetchall():
        n_l, _ = limpiar.normalizar_nombre(nom)
        a_l, _ = limpiar.normalizar_nombre(ape)
        cur.execute(
            """
            INSERT INTO stg.limpio_personal_sanitario (
                ci_personal, nombre_completo, funcion, especialidad_area, piso, pasillo
            ) VALUES (%s,%s,%s,%s,%s,%s)
            """,
            (ci_ps, f"{n_l} {a_l}", func.strip(), esp_d.strip(), piso, pasillo),
        )

    # -------------------------------------------------------------------------
    # 7. Diagnósticos, Tratamientos, Medicinas, Efectos, Intervenciones, Clientes
    # -------------------------------------------------------------------------
    cur.execute(
        """
        INSERT INTO stg.limpio_diagnostico (id_diagn, tipo, nombre, descripcion)
        SELECT id_diagn, TRIM(tipo), TRIM(nombre), TRIM(descripcion) FROM oltp.diagn
        """
    )

    cur.execute(
        """
        INSERT INTO stg.limpio_tratamiento (id_tratamiento, descripcion, n_medicinas)
        SELECT t.id_tratamiento, TRIM(t.descripcion), COUNT(a.id_medicina)::INTEGER
        FROM oltp.tratamiento t
        LEFT JOIN oltp.aplica a ON a.id_tratamiento = t.id_tratamiento
        GROUP BY t.id_tratamiento, t.descripcion
        """
    )

    cur.execute(
        """
        INSERT INTO stg.limpio_medicina (
            id_medicina, nombre, presentacion, posologia, efectos_secundarios_catalogo,
            proveedor_nombre, proveedor_rif, tipo_proveedor, proveedor_ciudad, proveedor_estado
        )
        SELECT m.id_medicina, TRIM(m.nombre), TRIM(m.presentacion), TRIM(m.posologia),
               TRIM(COALESCE(m.efectos_secundarios, '')), TRIM(pr.nombre), TRIM(pr.rif),
               TRIM(tp.descripcion), TRIM(c.nombre), TRIM(e.nombre)
        FROM oltp.medicina m
        JOIN oltp.provee pr ON pr.id_provee = m.id_provee
        JOIN oltp.tipo_provee tp ON tp.id_tipo = pr.id_tipo
        JOIN oltp.ciudad c ON c.id_ciudad = pr.id_ciudad
        JOIN oltp.estado e ON e.id_estado = c.id_estado
        """
    )

    cur.execute(
        """
        INSERT INTO stg.limpio_efecto_secundario (id_efecto, descripcion, gravedad)
        SELECT id_efecto, TRIM(descripcion), UPPER(TRIM(gravedad)) FROM oltp.efecto_secundario
        """
    )

    cur.execute(
        """
        INSERT INTO stg.limpio_intervencion (id_intervencion, tipo, descripcion)
        SELECT id_intervencion, TRIM(tipo), TRIM(descripcion) FROM oltp.intervencion
        """
    )

    # Clientes: Personas (desde stg.limpio_paciente) + Aseguradoras (desde oltp.aseguradora)
    cur.execute(
        """
        INSERT INTO stg.limpio_cliente (codigo, tipo_cliente, nombre_cliente)
        SELECT 'P-' || ci_pac::TEXT, 'Persona', nombre_completo FROM stg.limpio_paciente
        UNION ALL
        SELECT 'A-' || UPPER(TRIM(codigo)), 'Aseguradora', TRIM(nombre) FROM oltp.aseguradora
        """
    )

    # -------------------------------------------------------------------------
    # 8. Puentes de catálogo: bridge_tratamiento_medicina (C6) y bridge_medico_especialidad
    # -------------------------------------------------------------------------
    cur.execute(
        """
        SELECT a.id_tratamiento, a.id_medicina, a.dosis_diaria, a.cant_dias, m.precio_unitario
        FROM oltp.aplica a
        JOIN oltp.medicina m ON m.id_medicina = a.id_medicina
        ORDER BY a.id_tratamiento, a.id_medicina
        """
    )
    por_trat: dict[int, list[tuple]] = {}
    for tid, mid, dosis, dias_p, precio in cur.fetchall():
        costo_med = (Decimal(str(precio)) * Decimal(str(dosis)) * Decimal(str(dias_p))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        por_trat.setdefault(int(tid), []).append((int(mid), Decimal(str(dosis)), int(dias_p), costo_med))

    for tid, meds in por_trat.items():
        total_costo = sum((m[3] for m in meds), Decimal("0.00"))
        factores: list[Decimal] = []
        if total_costo > 0:
            for m in meds:
                f = (m[3] / total_costo).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
                factores.append(f)
        else:
            f_eq = (Decimal("1") / Decimal(len(meds))).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
            factores = [f_eq] * len(meds)
        # Ajuste de redondeo en el componente de mayor peso para garantizar suma exacta = 1.000000 (C6)
        diff = Decimal("1.000000") - sum(factores, Decimal("0.000000"))
        if diff != 0:
            idx_max = max(range(len(meds)), key=lambda i: meds[i][3])
            factores[idx_max] = (factores[idx_max] + diff).quantize(Decimal("0.000001"))

        assert abs(sum(factores, Decimal("0")) - Decimal("1")) <= Decimal("0.000001"), f"Factores de tratamiento {tid} no suman 1"
        for (mid, dosis, dias_p, costo_med), fac in zip(meds, factores):
            cur.execute(
                """
                INSERT INTO stg.limpio_bridge_tratamiento_medicina (
                    id_tratamiento, id_medicina, dosis_diaria, cant_dias_protocolo,
                    costo_protocolo_medicina, factor_ponderacion
                ) VALUES (%s,%s,%s,%s,%s,%s)
                """,
                (tid, mid, dosis, dias_p, costo_med, fac),
            )

    cur.execute(
        """
        INSERT INTO stg.limpio_bridge_medico_especialidad (ci_medico, especialidad, anios_experiencia)
        SELECT t.ci_medico, TRIM(e.descripcion), t.anos_experiencia
        FROM oltp.tiene t
        JOIN oltp.especialidad e ON e.id_especialidad = t.id_especialidad
        """
    )


def extraer_hechos_oltp(
    cur,
    run_id: int,
    modo: str,
    cambios_iu: dict[str, set[tuple]] | None = None,
) -> None:
    """Extrae y limpia los hechos OLTP hacia stg.limpio_hecho_*.

    En modo INICIAL procesa todas las tablas transaccionales completas.
    En modo INCREMENTAL procesa únicamente las claves modificadas (I/U) según CDC.
    """
    cur.execute(
        """
        TRUNCATE TABLE
            stg.limpio_hecho_diagnostico,
            stg.limpio_hecho_tratamiento,
            stg.limpio_hecho_intervencion,
            stg.limpio_hecho_facturacion_linea,
            stg.limpio_hecho_factura_ciclo
        """
    )

    trabaja_map = _buscar_area_vigente_map(cur)
    es_inicial = (modo == "INICIAL")
    cambios = cambios_iu or {}

    # -------------------------------------------------------------------------
    # 1. REALIZA -> stg.limpio_hecho_diagnostico
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    if es_inicial or cambios.get("realiza"):
        cur.execute(
            """
            SELECT r.ci_medico, r.ci_pac, r.id_diagn, r.number_ingreso, r.f_elaboracion,
                   d.costo, c.id_estado
            FROM oltp.realiza r
            JOIN oltp.diagn d ON d.id_diagn = r.id_diagn
            JOIN oltp.pac p ON p.ci_pac = r.ci_pac
            JOIN oltp.ciudad c ON c.id_ciudad = p.id_ciudad
            """
        )
        leidos = cargados = 0
        filtro = cambios.get("realiza") if not es_inicial else None
        for r in cur.fetchall():
            pk = (str(r[0]), str(r[1]), str(r[2]), r[4].isoformat())
            if filtro is not None and pk not in filtro:
                continue
            leidos += 1
            nk = f"REALIZA|{r[0]}|{r[1]}|{r[2]}|{r[4].isoformat()}"
            id_area = _resolver_area(trabaja_map, int(r[0]), r[4])
            cur.execute(
                """
                INSERT INTO stg.limpio_hecho_diagnostico (
                    nk_origen, ci_pac, ci_medico, id_area, id_estado_pac,
                    id_diagn, f_elaboracion, nro_ingreso, costo_diagnostico, cantidad
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,1)
                """,
                (nk, r[1], r[0], id_area, r[6], r[2], r[4], r[3], _d2(r[5])),
            )
            cargados += 1
        _registrar_paso(cur, run_id, "extraer_hecho:realiza", "stg.limpio_hecho_diagnostico", leidos, cargados, 0, 0, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 2. PRESCRIBE + EFECTO_TRATAMIENTO_PACIENTE -> stg.limpio_hecho_tratamiento
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    presc_keys_inc: set[tuple] | None = None
    if not es_inicial:
        presc_keys_inc = set(cambios.get("prescribe", set()))
        for ef_pk in cambios.get("efecto_tratamiento_paciente", set()):
            # ef_pk = (ci_medico, ci_pac, id_tratamiento, f_elaboracion, id_efecto)
            presc_keys_inc.add(ef_pk[:4])

    if es_inicial or (presc_keys_inc and len(presc_keys_inc) > 0):
        cur.execute(
            """
            SELECT ci_medico, ci_pac, id_tratamiento, f_elaboracion, id_efecto
            FROM oltp.efecto_tratamiento_paciente
            ORDER BY id_efecto
            """
        )
        efectos_por_presc: dict[tuple, list[int]] = {}
        for cm, cp, tid, fe, ef_id in cur.fetchall():
            k = (str(cm), str(cp), str(tid), fe.isoformat())
            efectos_por_presc.setdefault(k, []).append(int(ef_id))

        cur.execute(
            """
            SELECT p.ci_medico, p.ci_pac, p.id_tratamiento, p.number_ingreso,
                   p.f_elaboracion, p.f_inicio, p.f_fin, p.cant_dias, t.costo
            FROM oltp.prescribe p
            JOIN oltp.tratamiento t ON t.id_tratamiento = p.id_tratamiento
            """
        )
        leidos = cargados = rechazados = 0
        for r in cur.fetchall():
            pk = (str(r[0]), str(r[1]), str(r[2]), r[4].isoformat())
            if presc_keys_inc is not None and pk not in presc_keys_inc:
                continue
            leidos += 1
            nk = f"PRESCRIBE|{r[0]}|{r[1]}|{r[2]}|{r[4].isoformat()}"
            f_ini, f_fin = r[5], r[6]
            if f_fin < f_ini:
                rechazados += 1
                reg_json = {
                    "ci_medico": int(r[0]), "ci_pac": int(r[1]), "id_tratamiento": int(r[2]),
                    "f_elaboracion": r[4].isoformat(), "f_inicio": f_ini.isoformat(),
                    "f_fin": f_fin.isoformat(), "cant_dias": int(r[7]), "costo": float(r[8]),
                }
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, "oltp.prescribe", nk, json.dumps(reg_json, ensure_ascii=False), "PRESCRIBE_FECHAS_COHERENTES", f"f_fin ({f_fin}) < f_inicio ({f_ini})"),
                )
                continue

            efs = sorted(set(efectos_por_presc.get(pk, [])))
            efectos_clave = ",".join(str(x) for x in efs) if efs else "SIN_EFECTOS"
            id_area = _resolver_area(trabaja_map, int(r[0]), r[4])
            cur.execute(
                """
                INSERT INTO stg.limpio_hecho_tratamiento (
                    nk_origen, ci_pac, ci_medico, id_area, id_tratamiento,
                    f_elaboracion, f_inicio, f_fin, nro_ingreso,
                    costo_tratamiento, cant_dias, cantidad, efectos_clave
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s)
                """,
                (nk, r[1], r[0], id_area, r[2], r[4], f_ini, f_fin, r[3], _d2(r[8]), int(r[7]), efectos_clave),
            )
            cargados += 1
        _registrar_paso(cur, run_id, "extraer_hecho:prescribe", "stg.limpio_hecho_tratamiento", leidos, cargados, 0, rechazados, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 3. PRACTICA -> episodios únicos en stg.limpio_hecho_intervencion
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    ep_filtro = cambios.get("practica_episodios") if not es_inicial else None
    if es_inicial or (ep_filtro and len(ep_filtro) > 0):
        cur.execute(
            """
            SELECT pr.ci_medico, pr.ci_pac, pr.id_intervencion, pr.ci_personal_sanitario,
                   pr.f, pr.number_ingreso, pr.riesgo, pr.duracion, pr.gasto_equipos,
                   pr.costo, pr.honorario_equipo, pr.es_responsable, ps.funcion
            FROM oltp.practica pr
            JOIN oltp.personal_sanitario ps ON ps.ci_personal = pr.ci_personal_sanitario
            ORDER BY pr.ci_pac, pr.id_intervencion, pr.f, pr.number_ingreso, pr.es_responsable DESC, pr.ci_medico
            """
        )
        episodios: dict[tuple, list[tuple]] = {}
        for r in cur.fetchall():
            ep_key = (str(r[1]), str(r[2]), r[4].isoformat(), str(r[5]))
            if ep_filtro is not None and ep_key not in ep_filtro:
                continue
            episodios.setdefault(ep_key, []).append(r)

        leidos = len(episodios)
        cargados = corregidos = 0
        for ep_key, filas in episodios.items():
            # Tomar la fila responsable (es_responsable=TRUE); si no hubiera, la primera
            resp = next((f for f in filas if f[11]), filas[0])
            nk = f"PRACTICA|{ep_key[0]}|{ep_key[1]}|{ep_key[2]}|{ep_key[3]}"

            # Verificar consistencia de medidas entre filas del episodio (§7.3, §8.4)
            medidas_resp = (_d2(resp[9]), _d2(resp[8]), _d2(resp[10]), _d2(resp[7]))
            for f_otra in filas:
                medidas_otra = (_d2(f_otra[9]), _d2(f_otra[8]), _d2(f_otra[10]), _d2(f_otra[7]))
                if medidas_otra != medidas_resp:
                    corregidos += 1
                    cur.execute(
                        "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                        (
                            run_id, "oltp.practica", "medidas_episodio", "DEDUP_EPISODIO_FILA_RESPONSABLE",
                            f"{nk} med={f_otra[0]} costo={medidas_otra[0]} dur={medidas_otra[3]}",
                            f"Usada fila responsable med={resp[0]} costo={medidas_resp[0]} dur={medidas_resp[3]}",
                        ),
                    )

            riesgo_norm, corr_r = limpiar.normalizar_riesgo(resp[6])
            if corr_r:
                corregidos += 1
                cur.execute(
                    "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, "oltp.practica", "riesgo", "RIESGO_NULL_A_DESCONOCIDO", str(resp[6]), riesgo_norm),
                )

            # Equipo médico y personal sanitario distintos
            meds_roles: dict[int, str] = {}
            pers_roles: dict[int, str] = {}
            for f_row in filas:
                cm = int(f_row[0])
                rol_m = "Responsable" if cm == int(resp[0]) else "Asistente"
                meds_roles[cm] = rol_m
                pers_roles[int(f_row[3])] = str(f_row[12]).strip()

            equipo_med_list = [{"ci_medico": k, "rol": v} for k, v in sorted(meds_roles.items())]
            equipo_pers_list = [{"ci_personal": k, "rol": v} for k, v in sorted(pers_roles.items())]

            id_area = _resolver_area(trabaja_map, int(resp[0]), resp[4])
            cur.execute(
                """
                INSERT INTO stg.limpio_hecho_intervencion (
                    nk_origen, ci_pac, ci_medico_resp, id_area, id_intervencion,
                    f_intervencion, nro_ingreso, nivel_riesgo, costo, gasto_equipos,
                    honorario_equipo, duracion_horas, cantidad,
                    equipo_medicos_json, equipo_pers_json
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s,%s)
                """,
                (
                    nk, resp[1], resp[0], id_area, resp[2], resp[4], resp[5],
                    riesgo_norm, medidas_resp[0], medidas_resp[1], medidas_resp[2], medidas_resp[3],
                    json.dumps(equipo_med_list, ensure_ascii=False),
                    json.dumps(equipo_pers_list, ensure_ascii=False),
                ),
            )
            cargados += 1
        _registrar_paso(cur, run_id, "extraer_hecho:practica", "stg.limpio_hecho_intervencion", leidos, cargados, corregidos, 0, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 4. DETALLE_FACTURA -> stg.limpio_hecho_facturacion_linea (§7.4 egresos reales)
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    det_filtro = cambios.get("detalle_factura") if not es_inicial else None
    if es_inicial or (det_filtro and len(det_filtro) > 0):
        # Precargar costos diarios de protocolo por tratamiento (para egreso de Tratamiento)
        cur.execute(
            """
            SELECT a.id_tratamiento, SUM(m.precio_unitario * a.dosis_diaria)
            FROM oltp.aplica a
            JOIN oltp.medicina m ON m.id_medicina = a.id_medicina
            GROUP BY a.id_tratamiento
            """
        )
        costo_diario_trat = {int(tid): Decimal(str(val)) for tid, val in cur.fetchall()}

        # Precargar días prescritos por prescripción (ci_medico, ci_pac, id_tratamiento, f_elaboracion)
        cur.execute("SELECT ci_medico, ci_pac, id_tratamiento, f_elaboracion, cant_dias FROM oltp.prescribe")
        dias_presc_map = {(int(r[0]), int(r[1]), int(r[2]), r[3]): int(r[4]) for r in cur.fetchall()}

        # Precargar egresos por episodio quirúrgico (fila responsable)
        cur.execute(
            """
            SELECT DISTINCT ON (ci_pac, id_intervencion, f, number_ingreso)
                   ci_pac, id_intervencion, f, number_ingreso, gasto_equipos + honorario_equipo
            FROM oltp.practica
            ORDER BY ci_pac, id_intervencion, f, number_ingreso, es_responsable DESC
            """
        )
        egreso_ep_map = {(int(r[0]), int(r[1]), r[2], int(r[3])): _d2(r[4]) for r in cur.fetchall()}

        cur.execute(
            """
            SELECT df.nro_factura, df.nro_linea, df.id_tipo_servicio, ts.descripcion AS tipo_srv,
                   df.ci_pac, df.ci_medico, df.number_ingreso, df.f_servicio,
                   df.id_diagn, df.id_tratamiento, df.id_intervencion, df.id_number_cama,
                   df.cantidad, df.precio_unitario, df.monto,
                   f.f_emision, f.tipo_cliente, a.codigo AS aseg_codigo,
                   d.costo_operativo AS diagn_costo_op,
                   cama.id_area_hospital, ar.costo_operativo_diario_cama
            FROM oltp.detalle_factura df
            JOIN oltp.factura f ON f.nro_factura = df.nro_factura
            JOIN oltp.tipo_servicio ts ON ts.id_tipo_servicio = df.id_tipo_servicio
            LEFT JOIN oltp.aseguradora a ON a.id_aseguradora = f.id_aseguradora
            LEFT JOIN oltp.diagn d ON d.id_diagn = df.id_diagn
            LEFT JOIN oltp.cama cama ON cama.id_number_cama = df.id_number_cama
            LEFT JOIN oltp.area ar ON ar.id_area = cama.id_area_hospital
            ORDER BY df.nro_factura, df.nro_linea
            """
        )
        leidos = cargados = rechazados = 0
        for r in cur.fetchall():
            pk = (str(r[0]), str(r[1]))
            if det_filtro is not None and pk not in det_filtro:
                continue
            leidos += 1
            nk = f"DETALLE_FACTURA|{r[0]}|{r[1]}"
            monto = _d2(r[14])
            precio_u = _d2(r[13])
            if monto < 0 or precio_u < 0:
                rechazados += 1
                reg_json = {
                    "nro_factura": int(r[0]), "nro_linea": int(r[1]), "id_tipo_servicio": int(r[2]),
                    "ci_pac": int(r[4]), "ci_medico": int(r[5]), "monto": float(monto), "precio_unitario": float(precio_u),
                }
                cur.execute(
                    "INSERT INTO etl.rechazos (run_id, fuente, clave_registro, registro_json, regla, motivo) VALUES (%s,%s,%s,%s,%s,%s)",
                    (run_id, "oltp.detalle_factura", nk, json.dumps(reg_json, ensure_ascii=False), "MONTO_NO_NEGATIVO", f"Línea con monto negativo ({monto})"),
                )
                continue

            id_ts = int(r[2])
            cant = _d2(r[12])
            if id_ts == 1:  # Diagnóstico
                egreso = _d2((r[18] or Decimal("0")) * cant)
                id_area = _resolver_area(trabaja_map, int(r[5]), r[7])
            elif id_ts == 2:  # Tratamiento
                dias_p = dias_presc_map.get((int(r[5]), int(r[4]), int(r[9]), r[7]), 1)
                egreso = _d2(costo_diario_trat.get(int(r[9]), Decimal("0")) * Decimal(max(dias_p, 0)))
                id_area = _resolver_area(trabaja_map, int(r[5]), r[7])
            elif id_ts == 3:  # Intervención
                egreso = egreso_ep_map.get((int(r[4]), int(r[10]), r[7], int(r[6])), _d2(0))
                id_area = _resolver_area(trabaja_map, int(r[5]), r[7])
            else:  # Hospitalización (4): el área es la de la cama (§7.3)
                egreso = _d2(cant * Decimal(str(r[20] or 0)))
                id_area = int(r[19]) if r[19] is not None else None

            margen = _d2(monto - egreso)
            cod_cli = f"P-{r[4]}" if r[16] == "PERSONA" else f"A-{str(r[17]).strip().upper()}"

            cur.execute(
                """
                INSERT INTO stg.limpio_hecho_facturacion_linea (
                    nk_origen, nro_factura, nro_linea, nro_ingreso, nro_cama,
                    ci_pac, ci_medico, id_area, codigo_cliente, tipo_servicio,
                    f_emision, f_servicio, cantidad, monto_linea, monto_egreso, margen
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    nk, r[0], r[1], r[6], r[11], r[4], r[5], id_area, cod_cli, r[3].strip(),
                    r[15], r[7], cant, monto, egreso, margen,
                ),
            )
            cargados += 1
        _registrar_paso(cur, run_id, "extraer_hecho:detalle_factura", "stg.limpio_hecho_facturacion_linea", leidos, cargados, 0, rechazados, time.perf_counter() - t0)

    # -------------------------------------------------------------------------
    # 5. FACTURA -> stg.limpio_hecho_factura_ciclo (instantánea acumulativa, C1)
    # -------------------------------------------------------------------------
    t0 = time.perf_counter()
    fac_filtro: set[tuple] | None = None
    if not es_inicial:
        fac_filtro = set(cambios.get("factura", set()))
        for det_pk in cambios.get("detalle_factura", set()):
            fac_filtro.add((det_pk[0],))

    if es_inicial or (fac_filtro and len(fac_filtro) > 0):
        cur.execute(
            """
            SELECT f.nro_factura, f.number_ingreso, f.ci_pac, f.tipo_cliente,
                   a.codigo AS aseg_codigo, f.f_emision, f.f_vencimiento,
                   f.f_envio_aseguradora, f.f_aprobacion, f.f_pago, f.estado, f.monto_total,
                   COALESCE(dl.cnt_lineas, 0) AS cant_lineas
            FROM oltp.factura f
            LEFT JOIN oltp.aseguradora a ON a.id_aseguradora = f.id_aseguradora
            LEFT JOIN (
                SELECT nro_factura, COUNT(*) FILTER (WHERE monto >= 0 AND precio_unitario >= 0) AS cnt_lineas
                FROM oltp.detalle_factura
                GROUP BY nro_factura
            ) dl ON dl.nro_factura = f.nro_factura
            ORDER BY f.nro_factura
            """
        )
        leidos = cargados = 0
        for r in cur.fetchall():
            pk = (str(r[0]),)
            if fac_filtro is not None and pk not in fac_filtro:
                continue
            leidos += 1
            nk = f"FACTURA|{r[0]}"
            cod_cli = f"P-{r[2]}" if r[3] == "PERSONA" else f"A-{str(r[4]).strip().upper()}"
            estado_txt = ESTADO_FACTURA_MAP[r[10]]
            monto_tot = _d2(r[11])
            pagada = 1 if r[10] == "PAGADA" else 0
            monto_pag = monto_tot if pagada == 1 else _d2(0)
            saldo = _d2(0) if pagada == 1 else monto_tot

            f_emi, f_venc, f_env, f_apr, f_pag = r[5], r[6], r[7], r[8], r[9]
            d_emi_env = (f_env - f_emi).days if f_env is not None else None
            d_env_apr = (f_apr - f_env).days if (f_apr is not None and f_env is not None) else None
            d_apr_pag = (f_pag - f_apr).days if (f_pag is not None and f_apr is not None) else None
            d_emi_pag = (f_pag - f_emi).days if f_pag is not None else None

            cur.execute(
                """
                INSERT INTO stg.limpio_hecho_factura_ciclo (
                    nk_origen, nro_factura, nro_ingreso, ci_pac, codigo_cliente, tipo_cliente,
                    estado_factura, f_emision, f_vencimiento, f_envio, f_aprobacion, f_pago,
                    monto_total, monto_pagado, saldo_pendiente, cant_lineas,
                    dias_emision_envio, dias_envio_aprobacion, dias_aprobacion_pago,
                    dias_emision_pago, indicador_pagada
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    nk, r[0], r[1], r[2], cod_cli, r[3], estado_txt,
                    f_emi, f_venc, f_env, f_apr, f_pag,
                    monto_tot, monto_pag, saldo, int(r[12]),
                    d_emi_env, d_env_apr, d_apr_pag, d_emi_pag, pagada,
                ),
            )
            cargados += 1
        _registrar_paso(cur, run_id, "extraer_hecho:factura", "stg.limpio_hecho_factura_ciclo", leidos, cargados, 0, 0, time.perf_counter() - t0)
