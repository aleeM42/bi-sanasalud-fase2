"""Ensayo automatizado de defensa en vivo con aserciones estrictas (§10.7).

Ejecuta el ciclo completo:
  99_reset -> ETL -> línea base ->
  10 (INSERT pac+pol) -> ETL -> assert ->
  20 (UPDATE pac+pol) -> ETL -> assert ->
  30 (DELETE pac+pol) -> ETL -> assert eliminado + auditado ->
  11 (INSERT med) -> ETL -> assert ->
  20 (UPDATE med) -> ETL -> assert ->
  30 (DELETE med) -> ETL -> assert eliminado + auditado ->
  40 (INSERT hecho prescripción + factura) -> ETL -> assert hechos + cambio v_ind3 >= 5% ->
  50 (UPDATE pago factura) -> ETL -> assert sk_fecha_pago != -1 ->
  60 (DELETE hecho) -> ETL -> assert DW idéntico a la línea base.

Escribe `04_validacion/resultados/ensayo_defensa.md` y `.json`.
"""

from __future__ import annotations

import json
from decimal import Decimal

from etl import config, db, main as etl_main

DEMO_DIR = config.OLTP_DIR / "demo_defensa"
RES_DIR = config.VALIDACION_DIR / "resultados"

TABLAS_BASE = [
    "dim_paciente",
    "dim_poliza",
    "dim_medico",
    "dim_cliente",
    "hecho_diagnostico",
    "hecho_tratamiento",
    "hecho_intervencion",
    "hecho_facturacion_linea",
    "hecho_factura_ciclo",
    "hecho_epidemiologico",
]


def _snapshot_linea_base() -> dict[str, object]:
    """Captura conteos de tablas y los 8 indicadores desde las mismas vistas del dashboard."""
    with db.db_cursor(dict_rows=True) as cur:
        conteos = {}
        for t in TABLAS_BASE:
            cur.execute(f"SELECT COUNT(*) AS c FROM dw.{t}")
            conteos[t] = int(cur.fetchone()["c"])

        # Valores agregados de las 8 vistas de indicadores
        cur.execute("SELECT ROUND(SUM(costo_diagnostico) / NULLIF(SUM(cantidad), 0), 4) AS v FROM dw.v_ind1")
        ind1 = float(cur.fetchone()["v"] or 0)

        cur.execute("SELECT ROUND(COUNT(DISTINCT CASE WHEN tiene_comorbilidad THEN ci_pac END) * 100.0 / NULLIF(COUNT(DISTINCT ci_pac), 0), 4) AS v FROM dw.v_ind2")
        ind2 = float(cur.fetchone()["v"] or 0)

        cur.execute("SELECT ROUND(COALESCE(SUM(costo_asignado), 0), 2) AS v, COUNT(DISTINCT sk_hecho_tratamiento) AS n FROM dw.v_ind3")
        r3 = cur.fetchone()
        ind3_total = float(r3["v"] or 0)
        ind3_presc = int(r3["n"] or 0)

        cur.execute("SELECT ROUND(COALESCE(SUM(costo_asignado), 0), 2) AS v FROM dw.v_ind3 WHERE id_medicina = 12")
        ind3_med12 = float(cur.fetchone()["v"] or 0)

        cur.execute("SELECT ROUND(SUM(costo) / NULLIF(SUM(cantidad), 0), 4) AS v FROM dw.v_ind4")
        ind4 = float(cur.fetchone()["v"] or 0)

        cur.execute("SELECT ROUND(SUM(monto_linea) / NULLIF(SUM(monto_egreso), 0), 4) AS v FROM dw.v_ind5")
        ind5 = float(cur.fetchone()["v"] or 0)

        cur.execute(
            """
            WITH corte AS (SELECT MAX(fecha_emision) AS fc FROM dw.v_ind6)
            SELECT ROUND(
                COUNT(*) FILTER (WHERE es_pendiente AND (corte.fc - fecha_emision) > 60) * 100.0
                / NULLIF(COUNT(*) FILTER (WHERE es_pendiente), 0), 4
            ) AS v
            FROM dw.v_ind6, corte
            """
        )
        ind6 = float(cur.fetchone()["v"] or 0)

        cur.execute("SELECT ROUND(SUM(tiene_cobertura_efectiva) * 100.0 / NULLIF(SUM(linea_base), 0), 4) AS v FROM dw.v_ind7")
        ind7 = float(cur.fetchone()["v"] or 0)

        cur.execute(
            """
            WITH corte AS (SELECT MAX(fecha_corte) AS fc FROM dw.v_ind8)
            SELECT COALESCE(SUM(cant_casos), 0) AS v FROM dw.v_ind8, corte WHERE fecha_corte = corte.fc
            """
        )
        ind8 = int(cur.fetchone()["v"] or 0)

    return {
        "conteos": conteos,
        "indicadores": {
            "ind1_costo_prom_diag": ind1,
            "ind2_pct_comorbilidad": ind2,
            "ind3_costo_trat_total": ind3_total,
            "ind3_prescripciones": ind3_presc,
            "ind3_med12_levetiracetam": ind3_med12,
            "ind4_costo_prom_interv": ind4,
            "ind5_relacion_ing_egr": ind5,
            "ind6_pct_pend_mas_60d": ind6,
            "ind7_tasa_cobertura_cirugia": ind7,
            "ind8_casos_ultimo_corte": ind8,
        },
    }


def ejecutar_ensayo() -> list[dict[str, str]]:
    pasos_resultado: list[dict[str, str]] = []

    def registrar(codigo: str, descripcion: str, detalle: str) -> None:
        pasos_resultado.append({"paso": codigo, "descripcion": descripcion, "estado": "PASS", "detalle": detalle})
        print(f"[ENSAYO PASS] {codigo}: {descripcion} -> {detalle}")

    # Paso 0: Reset y línea base
    db.execute_sql_file(DEMO_DIR / "99_reset_demo.sql")
    etl_main.ejecutar_etl("incremental")
    base = _snapshot_linea_base()
    registrar("00_BASELINE", "Reset previo y captura de línea base", f"prescripciones={base['indicadores']['ind3_prescripciones']}, ind3_med12={base['indicadores']['ind3_med12_levetiracetam']:.2f}")

    # Paso 10: INSERT paciente + póliza
    db.execute_sql_file(DEMO_DIR / "10_insert_dimension_paciente_poliza.sql")
    etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT ci_pac, nombre_completo, ciudad, estado, tiene_poliza FROM dw.dim_paciente WHERE ci_pac = 99000001")
        rp = cur.fetchone()
        cur.execute("SELECT cedula, empresa_codigo, aprobada, origen FROM dw.dim_poliza WHERE cedula = 99000001")
        rpol = cur.fetchone()
    assert rp is not None and rp["ciudad"] == "Maracaibo" and rp["tiene_poliza"] is True, f"Fallo paso 10 paciente: {rp}"
    assert rpol is not None and rpol["aprobada"] == "SI" and rpol["origen"] == "OLTP", f"Fallo paso 10 poliza: {rpol}"
    registrar("10_INSERT_PAC_POL", "INSERT Paciente 99000001 + Póliza 990001", f"dim_paciente={rp['nombre_completo']} ({rp['ciudad']}); dim_poliza={rpol['empresa_codigo']} aprobada={rpol['aprobada']}")

    # Paso 20 (sobre paciente + póliza): UPDATE ciudad y aprobada
    db.execute_sql_file(DEMO_DIR / "20_update_dimension.sql")
    etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT ciudad, estado FROM dw.dim_paciente WHERE ci_pac = 99000001")
        rp2 = cur.fetchone()
        cur.execute("SELECT aprobada FROM dw.dim_poliza WHERE cedula = 99000001")
        rpol2 = cur.fetchone()
    assert rp2 is not None and rp2["ciudad"] == "Caracas", f"Fallo paso 20 ciudad: {rp2}"
    assert rpol2 is not None and rpol2["aprobada"] == "NO", f"Fallo paso 20 aprobada: {rpol2}"
    registrar("20_UPDATE_PAC_POL", "UPDATE ciudad del paciente y aprobación de póliza", f"ciudad={rp2['ciudad']} ({rp2['estado']}); poliza.aprobada={rpol2['aprobada']}")

    # Paso 30 (sobre paciente + póliza): DELETE y auditoría
    db.execute_sql_file(DEMO_DIR / "30_delete_dimension.sql")
    run_del_pac, _ = etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM dw.dim_paciente WHERE ci_pac = 99000001")
        cp = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM dw.dim_poliza WHERE cedula = 99000001")
        cpol = cur.fetchone()["c"]
        cur.execute(
            "SELECT COUNT(*) AS c FROM etl.registros_eliminados WHERE run_id = %s AND tabla_dw IN ('dw.dim_paciente', 'dw.dim_poliza')",
            (run_del_pac,),
        )
        caud = cur.fetchone()["c"]
    assert cp == 0 and cpol == 0, f"Fallo paso 30 pac/pol siguen en DW: cp={cp}, cpol={cpol}"
    assert caud >= 2, f"Fallo paso 30 auditoría faltante: {caud}"
    registrar("30_DELETE_PAC_POL", "DELETE Paciente + Póliza propagado y auditado", f"dim_paciente={cp}, dim_poliza={cpol}, auditados_run={caud}")

    # Paso 11 + 20 + 30 (ciclo completo del médico demo)
    db.execute_sql_file(DEMO_DIR / "11_insert_dimension_medico.sql")
    etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT nombre_completo, especialidad_principal FROM dw.dim_medico WHERE ci_medico = 99000101")
        rm1 = cur.fetchone()
    assert rm1 is not None and rm1["especialidad_principal"] == "Cardiología", f"Fallo paso 11 médico: {rm1}"
    registrar("11_INSERT_MEDICO", "INSERT Médico 99000101 + TIENE + TRABAJA", f"dim_medico={rm1['nombre_completo']} ({rm1['especialidad_principal']})")

    db.execute_sql_file(DEMO_DIR / "20_update_dimension.sql")
    etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT especialidad_principal FROM dw.dim_medico WHERE ci_medico = 99000101")
        rm2 = cur.fetchone()
    assert rm2 is not None and rm2["especialidad_principal"] == "Cirugía General", f"Fallo paso 20 médico: {rm2}"
    registrar("20_UPDATE_MEDICO", "UPDATE especialidad principal del médico demo", f"especialidad={rm2['especialidad_principal']}")

    db.execute_sql_file(DEMO_DIR / "30_delete_dimension.sql")
    run_del_med, _ = etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM dw.dim_medico WHERE ci_medico = 99000101")
        cm = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM etl.registros_eliminados WHERE run_id = %s AND tabla_dw = 'dw.dim_medico'", (run_del_med,))
        caud_m = cur.fetchone()["c"]
    assert cm == 0 and caud_m >= 1, f"Fallo paso 30 médico: cm={cm}, caud={caud_m}"
    registrar("30_DELETE_MEDICO", "DELETE Médico propagado y auditado", f"dim_medico={cm}, auditados_run={caud_m}")

    # Paso 40: INSERT hecho prescripción + efecto + factura 990001
    db.execute_sql_file(DEMO_DIR / "40_insert_hecho_prescripcion.sql")
    etl_main.ejecutar_etl("incremental")
    desp40 = _snapshot_linea_base()
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM dw.hecho_tratamiento WHERE nk_origen = 'PRESCRIBE|12500001|20364201|7|2026-12-10'")
        ch_t = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM dw.hecho_facturacion_linea WHERE nro_factura = 990001")
        ch_fl = cur.fetchone()["c"]
        cur.execute("SELECT sk_fecha_pago, indicador_pagada FROM dw.hecho_factura_ciclo WHERE nro_factura = 990001")
        rh_fc = cur.fetchone()
    assert ch_t == 1 and ch_fl == 1 and rh_fc is not None and rh_fc["sk_fecha_pago"] == -1
    delta_presc = desp40["indicadores"]["ind3_prescripciones"] - base["indicadores"]["ind3_prescripciones"]
    pct_med12 = (
        (desp40["indicadores"]["ind3_med12_levetiracetam"] - base["indicadores"]["ind3_med12_levetiracetam"])
        * 100.0
        / base["indicadores"]["ind3_med12_levetiracetam"]
    )
    assert delta_presc == 1, f"KPI prescripciones debía subir en 1, delta={delta_presc}"
    assert pct_med12 >= 5.0, f"Ind. 3 Levetiracetam debía subir >= 5%, subió {pct_med12:.2f}%"
    registrar(
        "40_INSERT_HECHO",
        "INSERT Prescripción + Efecto + Factura 990001 y verificación en vistas del dashboard",
        f"prescripciones +{delta_presc}; v_ind3 Levetiracetam +{pct_med12:.2f}% ({base['indicadores']['ind3_med12_levetiracetam']:.2f} -> {desp40['indicadores']['ind3_med12_levetiracetam']:.2f}); sk_fecha_pago=-1",
    )

    # Paso 50: UPDATE pago de factura 990001
    db.execute_sql_file(DEMO_DIR / "50_update_hecho_pago_factura.sql")
    etl_main.ejecutar_etl("incremental")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT sk_fecha_pago, indicador_pagada, saldo_pendiente, dias_emision_pago FROM dw.hecho_factura_ciclo WHERE nro_factura = 990001")
        rh_fc2 = cur.fetchone()
    assert rh_fc2 is not None and rh_fc2["sk_fecha_pago"] == 20261212 and rh_fc2["indicador_pagada"] == 1 and Decimal(str(rh_fc2["saldo_pendiente"])) == 0
    registrar(
        "50_UPDATE_PAGO",
        "UPDATE Factura 990001 a PAGADA (instantánea acumulativa)",
        f"sk_fecha_pago={rh_fc2['sk_fecha_pago']}, indicador_pagada={rh_fc2['indicador_pagada']}, dias_emision_pago={rh_fc2['dias_emision_pago']}",
    )

    # Paso 60: DELETE hecho y retorno exacto a la línea base
    db.execute_sql_file(DEMO_DIR / "60_delete_hecho.sql")
    etl_main.ejecutar_etl("incremental")
    final = _snapshot_linea_base()
    assert final["conteos"] == base["conteos"], f"Conteos no volvieron a la línea base:\nBASE={base['conteos']}\nFINAL={final['conteos']}"
    assert final["indicadores"] == base["indicadores"], f"Indicadores no volvieron a la línea base:\nBASE={base['indicadores']}\nFINAL={final['indicadores']}"
    registrar(
        "60_DELETE_HECHO",
        "DELETE del hecho demo y retorno exacto a la línea base (conteos e indicadores)",
        "Conteos de las 10 tablas DW y los 8 indicadores idénticos a la línea base",
    )

    # Escribir evidencia en 04_validacion/resultados/ensayo_defensa.md y .json
    RES_DIR.mkdir(parents=True, exist_ok=True)
    md_path = RES_DIR / "ensayo_defensa.md"
    lines = [
        "# Resultado del Ensayo Automatizado de Defensa (`ensayo-defensa`)",
        "",
        f"- **Estado global:** **PASS** ({len(pasos_resultado)}/{len(pasos_resultado)} pasos aprobados)",
        "",
        "| Paso | Descripción | Estado | Evidencia observada |",
        "|---|---|---|---|",
    ]
    for p in pasos_resultado:
        lines.append(f"| `{p['paso']}` | {p['descripcion']} | **{p['estado']}** | {p['detalle']} |")

    lines += [
        "",
        "## Comparación de línea base vs estado final tras el ensayo",
        "",
        "| Métrica / Tabla | Línea base | Estado final | Coincide |",
        "|---|---:|---:|---|",
    ]
    for t in TABLAS_BASE:
        b, f_v = base["conteos"][t], final["conteos"][t]
        lines.append(f"| `dw.{t}` | {b} | {f_v} | {'PASS' if b == f_v else 'FAIL'} |")
    for k in base["indicadores"]:
        b, f_v = base["indicadores"][k], final["indicadores"][k]
        lines.append(f"| `{k}` | {b} | {f_v} | {'PASS' if b == f_v else 'FAIL'} |")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (RES_DIR / "ensayo_defensa.json").write_text(
        json.dumps({"estado": "PASS", "pasos": pasos_resultado, "linea_base": base, "estado_final": final}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"[F4] Ensayo de defensa COMPLETADO EN PASS -> {md_path}")
    return pasos_resultado


if __name__ == "__main__":
    ejecutar_ensayo()
