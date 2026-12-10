"""Demostración interactiva paso a paso para la defensa en vivo (§10.7).

Uso:
  python orquestador.py demo-defensa
  python orquestador.py demo-defensa --paso 10
"""

from __future__ import annotations

import argparse

from etl import config, db, main as etl_main

DEMO_DIR = config.OLTP_DIR / "demo_defensa"

PASOS = {
    "99": ("99_reset_demo.sql", "Reset idempotente de registros demo en el OLTP"),
    "10": ("10_insert_dimension_paciente_poliza.sql", "INSERT completo de dimensión: Paciente 99000001 + Póliza 990001"),
    "11": ("11_insert_dimension_medico.sql", "INSERT completo de dimensión: Médico 99000101 + TIENE + TRABAJA"),
    "20": ("20_update_dimension.sql", "UPDATE de ciudad del paciente, aprobación de póliza y especialidad del médico"),
    "30": ("30_delete_dimension.sql", "DELETE en orden FK de póliza, paciente, trabaja, tiene y médico demo"),
    "40": ("40_insert_hecho_prescripcion.sql", "INSERT completo de hecho: PRESCRIBE + EFECTO + FACTURA 990001"),
    "50": ("50_update_hecho_pago_factura.sql", "UPDATE de factura 990001 a PAGADA (avance de hito en hecho_factura_ciclo)"),
    "60": ("60_delete_hecho.sql", "DELETE en orden FK de factura 990001 y prescripción demo"),
}


def _imprimir_estado_demo(etiqueta: str) -> None:
    print(f"\n--- Estado {etiqueta} ---")
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT ci_pac, nombre_completo, ciudad, estado FROM dw.dim_paciente WHERE ci_pac = 99000001")
        print("DW dim_paciente (99000001):", cur.fetchall())
        cur.execute("SELECT cedula, empresa_codigo, tipo_poliza, aprobada FROM dw.dim_poliza WHERE cedula = 99000001")
        print("DW dim_poliza   (99000001):", cur.fetchall())
        cur.execute("SELECT ci_medico, nombre_completo, especialidad_principal FROM dw.dim_medico WHERE ci_medico = 99000101")
        print("DW dim_medico   (99000101):", cur.fetchall())
        cur.execute("SELECT nk_origen, costo_tratamiento, cant_dias FROM dw.hecho_tratamiento WHERE nk_origen = 'PRESCRIBE|12500001|20364201|7|2026-12-10'")
        print("DW hecho_tratamiento demo :", cur.fetchall())
        cur.execute(
            """
            SELECT h.nro_factura, ef.estado, h.sk_fecha_pago, h.monto_pagado
            FROM dw.hecho_factura_ciclo h
            JOIN dw.dim_estado_factura ef ON ef.sk_estado_factura = h.sk_estado_factura
            WHERE h.nro_factura = 990001
            """
        )
        print("DW hecho_factura_ciclo    :", cur.fetchall())
        cur.execute("SELECT COUNT(*) AS n, COALESCE(SUM(costo_asignado), 0) AS total FROM dw.v_ind3 WHERE id_medicina = 12")
        r3 = cur.fetchone()
        print(f"DW v_ind3 Levetiracetam   : prescripciones={r3['n']}, costo_asignado={float(r3['total']):,.2f} Bs.")


def ejecutar_paso(codigo: str) -> None:
    archivo, desc = PASOS[codigo]
    print(f"\n==================================================================")
    print(f"Paso {codigo}: {desc}")
    print(f"Script: {DEMO_DIR / archivo}")
    print(f"==================================================================")
    _imprimir_estado_demo("ANTES")
    db.execute_sql_file(DEMO_DIR / archivo)
    etl_main.ejecutar_etl("incremental")
    _imprimir_estado_demo("DESPUÉS")


def main() -> None:
    parser = argparse.ArgumentParser(description="Demo interactiva de defensa en vivo")
    parser.add_argument("--paso", choices=list(PASOS.keys()) + ["90", "91"], default=None)
    args = parser.parse_args()

    if args.paso in ("90", "91"):
        _imprimir_estado_demo(f"VERIFICACIÓN {args.paso}")
        return
    if args.paso:
        ejecutar_paso(args.paso)
        return

    for cod in ["99", "10", "11", "20", "30", "40", "50", "60"]:
        input(f"\nPresione Enter para ejecutar el paso {cod} ({PASOS[cod][1]})...")
        ejecutar_paso(cod)


if __name__ == "__main__":
    main()
