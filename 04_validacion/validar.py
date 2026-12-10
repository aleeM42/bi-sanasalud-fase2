"""Suite completa de validación y reconciliación V01–V26 (§11).

Ejecuta consultas independientes sobre OLTP + archivos fuente vs DW, exporta
todos los CSV de evidencia a `04_validacion/resultados/` y escribe
`resumen_validacion.md` + `resumen_validacion.csv` con estado PASS/FAIL.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

FASE2_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FASE2_DIR / "03_etl"))

from etl import config, db, limpiar  # noqa: E402

SQL_DIR = Path(__file__).resolve().parent / "sql"
RES_DIR = Path(__file__).resolve().parent / "resultados"
TOL_MONETARIA = Decimal("0.01")
TOL_PCT = 0.02


def _cargar_bloques(path: Path) -> dict[str, str]:
    bloques: dict[str, str] = {}
    actual: str | None = None
    buf: list[str] = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^--\s*\[([A-Z0-9_]+)\]\s*$", ln.strip())
        if m:
            if actual is not None:
                bloques[actual] = "\n".join(buf).strip()
            actual = m.group(1)
            buf = []
        elif actual is not None:
            buf.append(ln)
    if actual is not None:
        bloques[actual] = "\n".join(buf).strip()
    return bloques


def _exportar_csv(nombre: str, rows: list[dict]) -> None:
    RES_DIR.mkdir(parents=True, exist_ok=True)
    path = RES_DIR / nombre
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _d(v: object) -> Decimal:
    return Decimal(str(v if v is not None else 0))


def _ind2_independiente(cur) -> list[dict]:
    """Calcula Ind. 2 directamente desde OLTP + CSVs de historias (sin tocar dw)."""
    comorb: dict[int, tuple[str, str]] = {}
    archivos = [config.FUENTES_DIR / "HISTORIAS_MEDICAS.csv"] + sorted(
        config.FUENTES_INC_DIR.glob("HISTORIAS_MEDICAS*.csv")
    )
    for p in archivos:
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f, delimiter=";"):
                ced = (r.get("CEDULA") or "").strip()
                if not ced:
                    continue
                hip, _ = limpiar.normalizar_bandera_si_no(r.get("HIPERTENSO"))
                diab, _ = limpiar.normalizar_bandera_si_no(r.get("DIABETES"))
                comorb[int(ced)] = (hip, diab)

    cur.execute(
        """
        SELECT d.tipo AS tipo_diagnostico, r.ci_pac
        FROM oltp.realiza r
        JOIN oltp.diagn d ON d.id_diagn = r.id_diagn
        """
    )
    por_tipo: dict[str, set[int]] = {}
    por_tipo_c: dict[str, set[int]] = {}
    for row in cur.fetchall():
        tipo = row["tipo_diagnostico"]
        ci = int(row["ci_pac"])
        por_tipo.setdefault(tipo, set()).add(ci)
        hip, diab = comorb.get(ci, ("Desconocido", "Desconocido"))
        if hip == "SI" or diab == "SI":
            por_tipo_c.setdefault(tipo, set()).add(ci)

    res = []
    for tipo in sorted(por_tipo.keys()):
        tot = len(por_tipo[tipo])
        com = len(por_tipo_c.get(tipo, set()))
        pct = round(com * 100.0 / tot, 4) if tot else 0.0
        res.append({"tipo_diagnostico": tipo, "pac_comorb": com, "pac_total": tot, "pct_comorb": pct})
    return res


def _ind7_independiente(cur) -> list[dict]:
    """Calcula Ind. 7 directamente desde OLTP + POLIZAS_DE_SEGUROS.csv (sin tocar dw)."""
    pols_por_pac: dict[int, dict[tuple[str, str], dict]] = {}
    csv_path = config.FUENTES_DIR / "POLIZAS_DE_SEGUROS.csv"
    with csv_path.open("r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            ced = (r.get("CEDULA") or "").strip()
            if not ced:
                continue
            emp = (r.get("EMPRESA") or "").strip().upper()
            tp = (r.get("TIPO_POLIZA") or "").strip().upper()
            cir, _ = limpiar.normalizar_bandera_si_no(r.get("CIRUGIA"))
            apr, _ = limpiar.normalizar_bandera_si_no(r.get("APROBADA"))
            pols_por_pac.setdefault(int(ced), {})[(emp, tp)] = {"empresa": emp, "tipo": tp, "cirugia": cir, "aprobada": apr}

    cur.execute(
        """
        SELECT p.ci_pac, a.codigo, p.tipo_poliza, p.cirugia, p.aprobada
        FROM oltp.poliza p
        JOIN oltp.aseguradora a ON a.id_aseguradora = p.id_aseguradora
        """
    )
    for row in cur.fetchall():
        ci_p = int(row["ci_pac"])
        emp = row["codigo"].strip().upper()
        tpu = row["tipo_poliza"].strip().upper()
        pols_por_pac.setdefault(ci_p, {})[(emp, tpu)] = {
            "empresa": emp, "tipo": tpu, "cirugia": row["cirugia"].strip().upper(), "aprobada": row["aprobada"].strip().upper(),
        }

    cur.execute(
        """
        SELECT df.nro_factura, df.nro_linea, df.ci_pac
        FROM oltp.detalle_factura df
        WHERE df.id_tipo_servicio = 3 AND df.monto >= 0 AND df.precio_unitario >= 0
        """
    )
    por_emp: dict[str, dict[str, int]] = {}
    for row in cur.fetchall():
        ci_p = int(row["ci_pac"])
        pols = list(pols_por_pac.get(ci_p, {}).values())
        # Deduplicar por empresa para esta línea (C10)
        vistos_emp: dict[str, int] = {}
        for pol in pols:
            emp = pol["empresa"]
            ef = 1 if (pol["cirugia"] == "SI" and pol["aprobada"] == "SI") else 0
            vistos_emp[emp] = max(vistos_emp.get(emp, 0), ef)
        for emp, ef in vistos_emp.items():
            acc = por_emp.setdefault(emp, {"cubiertas": 0, "total_lineas": 0})
            acc["total_lineas"] += 1
            acc["cubiertas"] += ef

    res = []
    for emp in sorted(por_emp.keys()):
        cub = por_emp[emp]["cubiertas"]
        tot = por_emp[emp]["total_lineas"]
        res.append(
            {
                "empresa_codigo": emp,
                "cubiertas": cub,
                "total_lineas": tot,
                "tasa_cobertura": round(cub * 100.0 / tot, 4) if tot else 0.0,
            }
        )
    return res


def _ind8_independiente(cur) -> list[dict]:
    """Calcula Ind. 8 directamente desde el último archivo EPIDEMIOLOGIA*.txt (sin tocar dw)."""
    cur.execute("SELECT id_estado, nombre FROM oltp.estado")
    estados_oltp = {limpiar.sin_tildes(r["nombre"]).lower(): (int(r["id_estado"]), r["nombre"]) for r in cur.fetchall()}

    archivos = [config.FUENTES_DIR / "EPIDEMIOLOGIA.txt"] + sorted(
        config.FUENTES_INC_DIR.glob("EPIDEMIOLOGIA*.txt")
    )
    archivos_exist = [p for p in archivos if p.exists()]
    # Seleccionar el archivo con fecha de corte más reciente
    ultimo = max(
        archivos_exist,
        key=lambda p: limpiar.extraer_fecha_corte_nombre_archivo(p.name, config.FECHA_CORTE_EPI_INICIAL),
    )
    lineas = [ln for ln in ultimo.read_text(encoding="utf-8-sig").splitlines() if ln.strip()][1:]
    por_estado: dict[str, dict] = {}
    for ln in lineas:
        reg, _, err = limpiar.parsear_linea_epidemiologia(ln, estados_oltp)
        assert err is None and reg is not None
        est = reg["nombre_estado"]
        acc = por_estado.setdefault(est, {"casos_alarma": 0, "poblacion": reg["poblacion"]})
        if reg["situacion"] == "ALARMA":
            acc["casos_alarma"] += reg["cant_casos"]

    res = []
    for est in sorted(por_estado.keys()):
        c = por_estado[est]["casos_alarma"]
        pob = por_estado[est]["poblacion"]
        res.append({"nombre_estado": est, "casos_alarma": c, "poblacion": pob, "tasa_100k": round(c * 100000.0 / pob, 4)})
    return res


def ejecutar_validacion() -> list[dict[str, str]]:
    RES_DIR.mkdir(parents=True, exist_ok=True)
    b_conteos = _cargar_bloques(SQL_DIR / "01_conteos.sql")
    b_totales = _cargar_bloques(SQL_DIR / "02_totales.sql")
    b_inds = _cargar_bloques(SQL_DIR / "03_indicadores_vs_oltp.sql")
    b_integ = _cargar_bloques(SQL_DIR / "04_integridad.sql")

    resultados: list[dict[str, str]] = []

    def add(vid: str, control: str, ok: bool, esperado: str, obtenido: str, detalle: str = "") -> None:
        resultados.append(
            {
                "id": vid,
                "control": control,
                "estado": "PASS" if ok else "FAIL",
                "esperado": esperado,
                "obtenido": obtenido,
                "detalle": detalle,
            }
        )

    with db.db_cursor(dict_rows=True) as cur:
        # V01: Pacientes
        cur.execute(b_conteos["V01_PACIENTES"])
        r = cur.fetchone()
        add("V01", "Pacientes en oltp.pac = dim_paciente (sin -1)", r["oltp_cnt"] == r["dw_cnt"], str(r["oltp_cnt"]), str(r["dw_cnt"]))

        # V02 & V03: REALIZA filas y suma costo
        cur.execute(b_conteos["V02_DIAGNOSTICOS"])
        r2 = cur.fetchone()
        add("V02", "Filas de REALIZA = hecho_diagnostico + rechazados", r2["oltp_cnt"] == r2["dw_cnt"] + r2["rech_cnt"], str(r2["oltp_cnt"]), f"{r2['dw_cnt']} + {r2['rech_cnt']}")

        cur.execute(b_totales["V03_TOTAL_DIAGNOSTICOS"])
        r3 = cur.fetchone()
        diff3 = abs(_d(r3["oltp_total"]) - (_d(r3["dw_total"]) + _d(r3["rech_total"])))
        add("V03", "Σ costo REALIZA = hecho_diagnostico + rechazados", diff3 <= TOL_MONETARIA, f"{_d(r3['oltp_total']):.2f}", f"{_d(r3['dw_total']):.2f} + {_d(r3['rech_total']):.2f}")

        # V04: PRESCRIBE filas y suma costo
        cur.execute(b_conteos["V04_PRESCRIPCIONES"])
        r4 = cur.fetchone()
        cur.execute(b_totales["V04B_TOTAL_PRESCRIPCIONES"])
        r4b = cur.fetchone()
        ok4 = (r4["oltp_cnt"] == r4["dw_cnt"] + r4["rech_cnt"]) and (abs(_d(r4b["oltp_total"]) - (_d(r4b["dw_total"]) + _d(r4b["rech_total"]))) <= TOL_MONETARIA)
        add("V04", "Filas y Σ costo PRESCRIBE = hecho_tratamiento + rechazados", ok4, f"{r4['oltp_cnt']} filas / {_d(r4b['oltp_total']):.2f}", f"{r4['dw_cnt']}+{r4['rech_cnt']} filas / {_d(r4b['dw_total']):.2f}+{_d(r4b['rech_total']):.2f}")

        # V05: PRACTICA episodios y sumas
        cur.execute(b_conteos["V05_INTERVENCIONES"])
        r5 = cur.fetchone()
        cur.execute(b_totales["V05B_TOTAL_INTERVENCIONES"])
        r5b = cur.fetchone()
        ok5 = (
            r5["oltp_cnt"] == r5["dw_cnt"]
            and abs(_d(r5b["oltp_costo"]) - _d(r5b["dw_costo"])) <= TOL_MONETARIA
            and abs(_d(r5b["oltp_gasto_eq"]) - _d(r5b["dw_gasto_eq"])) <= TOL_MONETARIA
            and abs(_d(r5b["oltp_hon"]) - _d(r5b["dw_hon"])) <= TOL_MONETARIA
        )
        add("V05", "Episodios y totales PRACTICA = hecho_intervencion", ok5, f"{r5['oltp_cnt']} ep / {_d(r5b['oltp_costo']):.2f}", f"{r5['dw_cnt']} ep / {_d(r5b['dw_costo']):.2f}")

        # V06: DETALLE_FACTURA filas y suma monto
        cur.execute(b_conteos["V06_DETALLE_FACTURA"])
        r6 = cur.fetchone()
        cur.execute(b_totales["V06B_TOTAL_DETALLE_FACTURA"])
        r6b = cur.fetchone()
        ok6 = (r6["oltp_cnt"] == r6["dw_cnt"] + r6["rech_cnt"]) and (abs(_d(r6b["oltp_total"]) - (_d(r6b["dw_total"]) + _d(r6b["rech_total"]))) <= TOL_MONETARIA)
        add("V06", "Filas y Σ monto DETALLE_FACTURA = hecho_facturacion_linea + rechazados", ok6, f"{r6['oltp_cnt']} / {_d(r6b['oltp_total']):.2f}", f"{r6['dw_cnt']}+{r6['rech_cnt']} / {_d(r6b['dw_total']):.2f}+{_d(r6b['rech_total']):.2f}")

        # V07: FACTURA filas, totales y conteo por estado
        cur.execute(b_conteos["V07_FACTURAS_ESTADO"])
        r7_est = cur.fetchall()
        _exportar_csv("v07_facturas_por_estado.csv", r7_est)
        cur.execute(b_totales["V07B_TOTAL_FACTURA"])
        r7b = cur.fetchone()
        ok7 = all(x["oltp_cnt"] == x["dw_cnt"] for x in r7_est) and abs(_d(r7b["oltp_total"]) - _d(r7b["dw_total"])) <= TOL_MONETARIA
        add("V07", "Filas, totales y estados de FACTURA = hecho_factura_ciclo", ok7, f"{sum(x['oltp_cnt'] for x in r7_est)} / {_d(r7b['oltp_total']):.2f}", f"{sum(x['dw_cnt'] for x in r7_est)} / {_d(r7b['dw_total']):.2f}")

        # V08, V09, V10: Archivos externos (conteo Python directo = cargados + rechazados + descartados; Σ casos = 85 por corte)
        def _contar_csv(path: Path) -> int:
            with path.open("r", encoding="utf-8-sig") as f:
                return sum(1 for _ in csv.DictReader(f, delimiter=";"))

        n_hist_py = _contar_csv(config.FUENTES_DIR / "HISTORIAS_MEDICAS.csv")
        for p_inc in sorted(config.FUENTES_INC_DIR.glob("HISTORIAS_MEDICAS*.csv")):
            n_hist_py += _contar_csv(p_inc)
        cur.execute("SELECT COUNT(*) AS c FROM dw.dim_historia_medica WHERE sk_historia_medica > 0")
        n_hist_dw = int(cur.fetchone()["c"])
        add("V08", "Archivo HISTORIAS_MEDICAS: leídos en Python = cargados en DW", n_hist_py == n_hist_dw, str(n_hist_py), str(n_hist_dw))

        n_pol_py = _contar_csv(config.FUENTES_DIR / "POLIZAS_DE_SEGUROS.csv")
        cur.execute("SELECT COUNT(*) AS c FROM dw.dim_poliza WHERE sk_poliza > 0 AND origen = 'ARCHIVO'")
        n_pol_dw = int(cur.fetchone()["c"])
        # 4 filas totalmente vacías descartadas
        add("V09", "Archivo POLIZAS_DE_SEGUROS: leídos (30) = cargados (26) + descartados (4)", n_pol_py == n_pol_dw + 4, str(n_pol_py), f"{n_pol_dw} cargados + 4 descartados")

        cur.execute(b_integ["V10_EPI_SUMA_POR_CORTE"])
        r10 = cur.fetchall()
        _exportar_csv("v10_epi_por_corte.csv", r10)
        ok10 = len(r10) >= 1 and all(int(x["filas"]) == 7 and int(x["total_casos"]) == 85 for x in r10)
        add("V10", "Archivo EPIDEMIOLOGIA: 7 filas y Σ cant_casos = 85 por corte", ok10, "7 filas / 85 casos por corte", ", ".join(f"{x['fecha_corte']}: {x['filas']}/{x['total_casos']}" for x in r10))

        # V11: Σ factor_ponderacion = 1 por tratamiento
        cur.execute(b_totales["V11_SUMA_FACTORES_PUENTE"])
        r11 = cur.fetchall()
        _exportar_csv("v11_factores_puente.csv", r11)
        ok11 = len(r11) > 0 and all(_d(x["desviacion"]) <= Decimal("0.000001") for x in r11)
        max_dev = max((_d(x["desviacion"]) for x in r11), default=Decimal("0"))
        add("V11", "Σ factor_ponderacion = 1 (±0,000001) por tratamiento", ok11, "1.000000", f"max desv = {max_dev:.6f} ({len(r11)} tratamientos)")

        # V12: Σ costo asignado a medicinas = Σ costo_tratamiento
        cur.execute(b_totales["V12_CONTROL_COSTO_ASIGNADO_MEDICINAS"])
        r12 = cur.fetchone()
        diff12 = abs(_d(r12["total_hecho"]) - _d(r12["total_asignado_medicinas"]))
        add("V12", "Σ costo asignado a medicinas = Σ costo_tratamiento", diff12 <= TOL_MONETARIA, f"{_d(r12['total_hecho']):.2f}", f"{_d(r12['total_asignado_medicinas']):.2f}")

        # V13: Cantidad de referencias a -1 en cada FK de los hechos (reportado y explicado)
        cur.execute(b_integ["V13_REFS_MENOS_UNO"])
        r13 = cur.fetchall()
        _exportar_csv("v13_referencias_especiales.csv", r13)
        # Verificar que las FKs obligatorias de cliente/paciente/medico/diagnostico/estado tienen 0 referencias a -1
        criticas_cero = [
            x for x in r13
            if x["fk_col"] in ("sk_paciente", "sk_medico", "sk_medico_responsable", "sk_diagnostico", "sk_estado_paciente")
            and int(x["n_menos_1"]) > 0
        ]
        add("V13", "Auditoría de referencias a -1/-2 en FKs de hechos (0 en FKs obligatorias)", len(criticas_cero) == 0, "0 en FKs obligatorias", f"{len(criticas_cero)} críticas; detalle en v13_referencias_especiales.csv")

        # V14–V21: Los 8 indicadores OLTP/archivos vs vistas dw.v_ind1..v_ind8
        def _comparar_tablas(oltp_rows: list[dict], dw_rows: list[dict], key_cols: list[str], num_cols: list[str], csv_name: str) -> tuple[bool, str]:
            _exportar_csv(csv_name, dw_rows)
            if len(oltp_rows) != len(dw_rows):
                return False, f"Filas distintas: OLTP={len(oltp_rows)} vs DW={len(dw_rows)}"
            for ro, rd in zip(oltp_rows, dw_rows):
                for kc in key_cols:
                    if str(ro[kc]) != str(rd[kc]):
                        return False, f"Clave distinta {kc}: {ro[kc]} vs {rd[kc]}"
                for nc in num_cols:
                    if abs(float(ro[nc] or 0) - float(rd[nc] or 0)) > TOL_PCT:
                        return False, f"Valor distinto {nc} en {tuple(ro[k] for k in key_cols)}: OLTP={ro[nc]} vs DW={rd[nc]}"
            return True, f"{len(dw_rows)} grupos idénticos (tolerancia <= {TOL_PCT})"

        # V14: Ind 1
        cur.execute(b_inds["V14_IND1_OLTP"])
        o14 = cur.fetchall()
        cur.execute(b_inds["V14_IND1_DW"])
        d14 = cur.fetchall()
        ok14, det14 = _comparar_tablas(o14, d14, ["especialidad"], ["costo_promedio", "diagnosticos"], "v14_ind1_dw.csv")
        add("V14", "Ind. 1 (OLTP independiente = dw.v_ind1)", ok14, "Coincidencia exacta", det14)

        # V15: Ind 2
        o15 = _ind2_independiente(cur)
        cur.execute(b_inds["V15_IND2_DW"])
        d15 = cur.fetchall()
        ok15, det15 = _comparar_tablas(o15, d15, ["tipo_diagnostico"], ["pac_comorb", "pac_total", "pct_comorb"], "v15_ind2_dw.csv")
        add("V15", "Ind. 2 (OLTP+CSV independiente = dw.v_ind2)", ok15, "Coincidencia exacta", det15)

        # V16: Ind 3
        cur.execute(b_inds["V16_IND3_OLTP"])
        o16 = cur.fetchall()
        cur.execute(b_inds["V16_IND3_DW"])
        d16 = cur.fetchall()
        ok16, det16 = _comparar_tablas(o16, d16, ["medicina"], ["costo_asignado"], "v16_ind3_dw.csv")
        add("V16", "Ind. 3 (OLTP independiente = dw.v_ind3)", ok16, "Coincidencia exacta", det16)

        # V17: Ind 4
        cur.execute(b_inds["V17_IND4_OLTP"])
        o17 = cur.fetchall()
        cur.execute(b_inds["V17_IND4_DW"])
        d17 = cur.fetchall()
        ok17, det17 = _comparar_tablas(o17, d17, ["nivel_riesgo"], ["episodios", "costo_promedio", "duracion_promedio"], "v17_ind4_dw.csv")
        add("V17", "Ind. 4 (OLTP independiente = dw.v_ind4)", ok17, "Coincidencia exacta", det17)

        # V18: Ind 5
        cur.execute(b_inds["V18_IND5_OLTP"])
        o18 = cur.fetchall()
        cur.execute(b_inds["V18_IND5_DW"])
        d18 = cur.fetchall()
        ok18, det18 = _comparar_tablas(o18, d18, ["especialidad", "nombre_trimestre"], ["ingresos", "egresos", "relacion"], "v18_ind5_dw.csv")
        add("V18", "Ind. 5 (OLTP independiente = dw.v_ind5)", ok18, "Coincidencia exacta", det18)

        # V19: Ind 6
        cur.execute(b_inds["V19_IND6_OLTP"])
        o19 = cur.fetchall()
        cur.execute(b_inds["V19_IND6_DW"])
        d19 = cur.fetchall()
        ok19, det19 = _comparar_tablas(o19, d19, ["tipo_cliente"], ["pend_mas_60", "pend_total", "pct_mas_60"], "v19_ind6_dw.csv")
        add("V19", "Ind. 6 (OLTP independiente = dw.v_ind6)", ok19, "Coincidencia exacta", det19)

        # V20: Ind 7
        o20 = _ind7_independiente(cur)
        cur.execute(b_inds["V20_IND7_DW"])
        d20 = cur.fetchall()
        ok20, det20 = _comparar_tablas(o20, d20, ["empresa_codigo"], ["cubiertas", "total_lineas", "tasa_cobertura"], "v20_ind7_dw.csv")
        add("V20", "Ind. 7 (OLTP+CSV independiente = dw.v_ind7)", ok20, "Coincidencia exacta", det20)

        # V21: Ind 8
        o21 = _ind8_independiente(cur)
        cur.execute(b_inds["V21_IND8_DW"])
        d21 = cur.fetchall()
        ok21, det21 = _comparar_tablas(o21, d21, ["nombre_estado"], ["casos_alarma", "poblacion", "tasa_100k"], "v21_ind8_dw.csv")
        add("V21", "Ind. 8 (EPIDEMIOLOGIA.txt independiente = dw.v_ind8)", ok21, "Coincidencia exacta", det21)

        # V22: Idempotencia del segundo incremental
        idemp_path = config.BITACORAS_DIR / "ultimo_incremental_idempotencia.json"
        if idemp_path.exists():
            idemp = json.loads(idemp_path.read_text(encoding="utf-8"))
            ok22 = bool(idemp.get("idempotente")) and int(idemp.get("cambios_run_2", -1)) == 0
            add("V22", "Idempotencia: segundo incremental insertó/modificó 0 filas", ok22, "0 cambios", f"run_id={idemp.get('run_id_2')} cambios={idemp.get('cambios_run_2')}")
        else:
            add("V22", "Idempotencia: segundo incremental insertó/modificó 0 filas", False, "Archivo evidencia existente", "Falta ejecutar demo-incremental")

        # V23: Todas las 26 cédulas de los CSV existen en oltp.pac
        ceds_csv: set[int] = set()
        for fn in ("HISTORIAS_MEDICAS.csv", "POLIZAS_DE_SEGUROS.csv"):
            with (config.FUENTES_DIR / fn).open("r", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f, delimiter=";"):
                    c_txt = (row.get("CEDULA") or "").strip()
                    if c_txt:
                        ceds_csv.add(int(c_txt))
        cur.execute("SELECT ci_pac FROM oltp.pac")
        ceds_oltp = {int(r["ci_pac"]) for r in cur.fetchall()}
        faltantes = ceds_csv - ceds_oltp
        add("V23", "Todas las 26 cédulas de los CSV existen en oltp.pac", len(faltantes) == 0, "0 faltantes", f"{len(faltantes)} faltantes ({len(ceds_csv)} verificadas)")

        # V24: Sincronía de bajas OLTP vs DW
        cur.execute(b_integ["V24_SINCRONIA_BAJAS"])
        r24 = cur.fetchall()
        _exportar_csv("v24_sincronia_bajas.csv", r24)
        tot_disc = sum(int(x["discrepancias"]) for x in r24)
        add("V24", "Sincronía de bajas: OLTP y DW sin huérfanos ni faltantes", tot_disc == 0, "0 discrepancias", f"{tot_disc} discrepancias en {len(r24)} chequeos")

        # V25 y V26: Resultado de ensayo-defensa y retorno a línea base
        ens_path = RES_DIR / "ensayo_defensa.json"
        if ens_path.exists():
            ens = json.loads(ens_path.read_text(encoding="utf-8"))
            pasos_e = ens.get("pasos", [])
            ok25 = ens.get("estado") == "PASS" and all(p.get("estado") == "PASS" for p in pasos_e) and len(pasos_e) >= 10
            add("V25", "ensayo-defensa = PASS en todos sus pasos", ok25, "100% PASS", f"{sum(1 for p in pasos_e if p.get('estado') == 'PASS')}/{len(pasos_e)} pasos PASS")
            ok26 = ens.get("linea_base") == ens.get("estado_final")
            add("V26", "Tras ensayo-defensa, conteos e indicadores DW = línea base", ok26, "Igualdad exacta", "Línea base == estado final" if ok26 else "Diferencias detectadas")
        else:
            add("V25", "ensayo-defensa = PASS en todos sus pasos", False, "PASS", "No se encontró ensayo_defensa.json")
            add("V26", "Tras ensayo-defensa, conteos e indicadores DW = línea base", False, "Igualdad exacta", "No se encontró ensayo_defensa.json")

    # Exportar resumen_validacion.csv y resumen_validacion.md
    _exportar_csv("resumen_validacion.csv", resultados)

    n_pass = sum(1 for r in resultados if r["estado"] == "PASS")
    n_fail = sum(1 for r in resultados if r["estado"] != "PASS")
    md_lines = [
        "# Resumen de Validación y Reconciliación (V01–V26)",
        "",
        f"- **Fecha de ejecución:** {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Resultado global:** **{'100% PASS' if n_fail == 0 else 'FAIL'}** ({n_pass}/{len(resultados)} controles aprobados, {n_fail} fallidos)",
        "",
        "| ID | Control | Estado | Esperado | Obtenido |",
        "|---|---|---|---|---|",
    ]
    for r in resultados:
        md_lines.append(f"| `{r['id']}` | {r['control']} | **{r['estado']}** | {r['esperado']} | {r['obtenido']} |")

    md_path = RES_DIR / "resumen_validacion.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"\n=== VALIDACIÓN V01–V26: {n_pass}/{len(resultados)} PASS ({n_fail} FAIL) ===")
    for r in resultados:
        print(f"  [{r['estado']}] {r['id']}: {r['control']} -> {r['obtenido']}")
    print(f"Resumen escrito en: {md_path}")

    if n_fail > 0:
        sys.exit(1)
    return resultados


if __name__ == "__main__":
    ejecutar_validacion()
