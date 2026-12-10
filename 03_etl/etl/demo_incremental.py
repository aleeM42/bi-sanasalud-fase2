"""Demostración automatizada de carga incremental e idempotencia (§10.6).

Pasos:
1. Captura conteos y totales del DW "antes".
2. Genera y aplica 03_datos_incrementales.sql + archivos incrementales sintéticos.
3. Ejecuta el ETL incremental (run 1) y captura el "después" + ejemplos de facturas
   que avanzaron de hito en la instantánea acumulativa.
4. Ejecuta el ETL incremental una SEGUNDA vez (run 2) y verifica que inserta,
   actualiza y elimina exactamente 0 filas (idempotencia).
5. Genera 03_etl/bitacoras/evidencia_incremental.md y ultimo_incremental_idempotencia.json.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from etl import config, db, main as etl_main

TABLAS_MONITOR = [
    "dim_paciente",
    "dim_historia_medica",
    "dim_medico",
    "dim_area",
    "dim_poliza",
    "hecho_diagnostico",
    "hecho_tratamiento",
    "hecho_intervencion",
    "hecho_facturacion_linea",
    "hecho_factura_ciclo",
    "hecho_epidemiologico",
]


def _foto_dw() -> dict[str, object]:
    conteos: dict[str, int] = {}
    with db.db_cursor(dict_rows=True) as cur:
        for t in TABLAS_MONITOR:
            cur.execute(f"SELECT COUNT(*) AS c FROM dw.{t}")
            conteos[t] = int(cur.fetchone()["c"])
        cur.execute("SELECT COUNT(*) FILTER (WHERE indicador_pagada = 1) AS pagadas, COALESCE(SUM(monto_pagado), 0) AS total_pagado FROM dw.hecho_factura_ciclo")
        row_f = cur.fetchone()
        cur.execute("SELECT COUNT(DISTINCT sk_fecha_carga) AS cortes FROM dw.hecho_epidemiologico")
        cortes = int(cur.fetchone()["cortes"])
    return {
        "conteos": conteos,
        "facturas_pagadas": int(row_f["pagadas"]),
        "monto_pagado_total": float(row_f["total_pagado"]),
        "cortes_epidemiologicos": cortes,
    }


def ejecutar_demo_incremental() -> None:
    # 1. Foto ANTES
    antes = _foto_dw()

    with db.db_cursor(dict_rows=True) as cur:
        cur.execute(
            """
            SELECT nro_factura, ef.estado, h.sk_fecha_pago, h.monto_pagado
            FROM dw.hecho_factura_ciclo h
            JOIN dw.dim_estado_factura ef ON ef.sk_estado_factura = h.sk_estado_factura
            WHERE h.indicador_pagada = 0 AND h.nro_factura < 600000
            ORDER BY h.nro_factura ASC
            LIMIT 16
            """
        )
        facs_antes = {int(r["nro_factura"]): dict(r) for r in cur.fetchall()}

    # 2. Generar y ejecutar 03_datos_incrementales.sql + archivos incrementales
    gen_script = config.OLTP_DIR / "generador" / "generar_incremento.py"
    res = subprocess.run([sys.executable, str(gen_script)], check=False)
    if res.returncode != 0:
        raise RuntimeError("Error generando datos incrementales")

    db.execute_sql_file(config.OLTP_DIR / "03_datos_incrementales.sql")

    # 3. Primer ETL incremental
    run_id_1, resumen_1 = etl_main.ejecutar_etl("incremental")
    despues = _foto_dw()

    # Consultar facturas ejemplo después
    ejemplos_facs = []
    if facs_antes:
        with db.db_cursor(dict_rows=True) as cur:
            cur.execute(
                """
                SELECT h.nro_factura, ef.estado, h.sk_fecha_pago, h.monto_pagado, h.dias_emision_pago
                FROM dw.hecho_factura_ciclo h
                JOIN dw.dim_estado_factura ef ON ef.sk_estado_factura = h.sk_estado_factura
                WHERE h.nro_factura = ANY(%s)
                ORDER BY h.nro_factura ASC
                """,
                (list(facs_antes.keys()),),
            )
            for r in cur.fetchall():
                nf = int(r["nro_factura"])
                ant = facs_antes[nf]
                if ant["estado"] != r["estado"]:
                    ejemplos_facs.append(
                        {
                            "nro_factura": nf,
                            "estado_antes": ant["estado"],
                            "estado_despues": r["estado"],
                            "sk_fecha_pago_antes": ant["sk_fecha_pago"],
                            "sk_fecha_pago_despues": r["sk_fecha_pago"],
                            "dias_emision_pago": r["dias_emision_pago"],
                        }
                    )

    # 4. Segundo ETL incremental (prueba de idempotencia -> debe ser 0 cambios)
    run_id_2, resumen_2 = etl_main.ejecutar_etl("incremental")
    tot_run2 = sum(
        c["insertados"] + c["actualizados"] + c["eliminados"] + c["marcados_eliminados"]
        for c in resumen_2.values()
    )
    assert tot_run2 == 0, f"Idempotencia falló: el segundo incremental modificó {tot_run2} registros"

    # Verificar que el primer incremental sí tuvo deltas > 0
    tot_run1 = sum(
        c["insertados"] + c["actualizados"] + c["eliminados"] + c["marcados_eliminados"]
        for c in resumen_1.values()
    )
    assert tot_run1 > 0, "El primer incremental no produjo cambios (> 0 requeridos)"

    # 5. Guardar evidencia_incremental.md y JSON para validación V22
    config.BITACORAS_DIR.mkdir(parents=True, exist_ok=True)
    md_path = config.BITACORAS_DIR / "evidencia_incremental.md"
    lines = [
        "# Evidencia de Carga Incremental e Idempotencia",
        "",
        "Nota: los datos del lote incremental (`03_datos_incrementales.sql`, `HISTORIAS_MEDICAS_20261208.csv` y `EPIDEMIOLOGIA_20261208.txt`) son **datos sintéticos generados para la demostración** del período 2026-12-01 al 2026-12-08.",
        "",
        f"- **Primera ejecución incremental:** `run_id = {run_id_1}` (total de cambios aplicados: **{tot_run1}**)",
        f"- **Segunda ejecución incremental (idempotencia):** `run_id = {run_id_2}` (total de cambios aplicados: **{tot_run2}** → **PASS**)",
        f"- **Facturas pagadas:** {antes['facturas_pagadas']} → {despues['facturas_pagadas']} (Δ = +{despues['facturas_pagadas'] - antes['facturas_pagadas']})",
        f"- **Monto pagado acumulado (Bs.):** {antes['monto_pagado_total']:,.2f} → {despues['monto_pagado_total']:,.2f}",
        f"- **Cortes epidemiológicos cargados:** {antes['cortes_epidemiologicos']} → {despues['cortes_epidemiologicos']}",
        "",
        "## 1. Conteos por tabla del DW (Antes / Después / Delta)",
        "",
        "| Tabla (`dw`) | Antes | Después | Delta |",
        "|---|---:|---:|---:|",
    ]
    for t in TABLAS_MONITOR:
        a = antes["conteos"][t]
        d = despues["conteos"][t]
        delta = d - a
        signo = "+" if delta > 0 else ""
        lines.append(f"| `dw.{t}` | {a} | {d} | {signo}{delta} |")

    lines += [
        "",
        "## 2. Ejemplos de facturas actualizadas en la instantánea acumulativa (`dw.hecho_factura_ciclo`)",
        "",
        "| Nro. Factura | Estado antes | Estado después | `sk_fecha_pago` antes | `sk_fecha_pago` después | Días emisión→pago |",
        "|---:|---|---|---:|---:|---:|",
    ]
    for e in ejemplos_facs[:12]:
        lines.append(
            f"| {e['nro_factura']} | {e['estado_antes']} | {e['estado_despues']} | "
            f"{e['sk_fecha_pago_antes']} | {e['sk_fecha_pago_despues']} | {e['dias_emision_pago'] if e['dias_emision_pago'] is not None else 'Pendiente'} |"
        )

    lines += [
        "",
        "## 3. Verificación de idempotencia (segunda ejecución sin cambios en fuentes)",
        "",
        f"Al re-ejecutar `python -m etl.main --modo incremental` (`run_id={run_id_2}`) sin modificaciones nuevas en `oltp.log_cambios` ni en los archivos fuente (mismo hash SHA-256 en `etl.archivo_cargado`), el ETL registró **0 insertados, 0 actualizados, 0 eliminados y 0 marcados**.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="utf-8")

    json_path = config.BITACORAS_DIR / "ultimo_incremental_idempotencia.json"
    json_path.write_text(
        json.dumps(
            {
                "run_id_1": run_id_1,
                "cambios_run_1": tot_run1,
                "run_id_2": run_id_2,
                "cambios_run_2": tot_run2,
                "idempotente": tot_run2 == 0,
                "antes": antes,
                "despues": despues,
                "facturas_cambiadas": len(ejemplos_facs),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"[F4] Evidencia incremental escrita en: {md_path}")


if __name__ == "__main__":
    ejecutar_demo_incremental()
