"""Generador determinista (SEED=2026) del lote incremental (2026-12-01 a 2026-12-08).

Produce:
- 01_oltp/03_datos_incrementales.sql:
    * 12 diagnósticos, 6 prescripciones (+3 efectos), 4 episodios de intervención
    * Facturas y líneas nuevas para esos servicios (nro_factura >= 600001)
    * UPDATE de 16 facturas pendientes que avanzan de hito o pasan a PAGADA
    * 1 cambio de área de un médico en TRABAJA
- 03_etl/fuentes/incremental/HISTORIAS_MEDICAS_20261208.csv (3 nuevos registros)
- 03_etl/fuentes/incremental/EPIDEMIOLOGIA_20261208.txt (2do corte simulado, Σ=85)
"""

from __future__ import annotations

import datetime as dt
import random
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

FASE2_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FASE2_DIR / "03_etl"))

from etl import config, db  # noqa: E402

SALIDA_SQL = FASE2_DIR / "01_oltp" / "03_datos_incrementales.sql"
HIST_INC_CSV = config.FUENTES_INC_DIR / "HISTORIAS_MEDICAS_20261208.csv"
EPI_INC_TXT = config.FUENTES_INC_DIR / "EPIDEMIOLOGIA_20261208.txt"


def d2(v: object) -> Decimal:
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sql_val(v: object) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, dt.date):
        return f"'{v.isoformat()}'"
    return "'" + str(v).replace("'", "''") + "'"


def generar_incremento() -> dict[str, int]:
    rng = random.Random(config.SEED + 100)
    config.FUENTES_INC_DIR.mkdir(parents=True, exist_ok=True)

    # Consultar facturas pendientes actuales en el OLTP (excluyendo >= 600000) para actualizar >= 15
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute(
            """
            SELECT nro_factura, tipo_cliente, estado, f_emision, f_envio_aseguradora, f_aprobacion
            FROM oltp.factura
            WHERE estado <> 'PAGADA' AND nro_factura < 600000
            ORDER BY nro_factura ASC
            LIMIT 16
            """
        )
        pendientes = cur.fetchall()

        cur.execute("SELECT id_diagn, costo FROM oltp.diagn ORDER BY id_diagn")
        diagns = {int(r["id_diagn"]): d2(r["costo"]) for r in cur.fetchall()}

        cur.execute("SELECT id_tratamiento, costo FROM oltp.tratamiento ORDER BY id_tratamiento")
        trats = {int(r["id_tratamiento"]): d2(r["costo"]) for r in cur.fetchall()}

        cur.execute("SELECT ci_pac FROM oltp.pac WHERE ci_pac < 90000000 ORDER BY ci_pac")
        pacs = [int(r["ci_pac"]) for r in cur.fetchall()]

        cur.execute("SELECT ci_medico, id_especialidad FROM oltp.medico WHERE ci_medico < 90000000 ORDER BY ci_medico")
        meds = [(int(r["ci_medico"]), int(r["id_especialidad"])) for r in cur.fetchall()]

        cur.execute("SELECT ci_personal FROM oltp.personal_sanitario ORDER BY ci_personal")
        pers = [int(r["ci_personal"]) for r in cur.fetchall()]

    assert len(pendientes) >= 15, f"Se esperaban >= 15 facturas pendientes en OLTP, encontradas {len(pendientes)}"

    lines: list[str] = [
        "-- =============================================================================",
        "-- Hospital SanaSalud — Fase 2 BI",
        "-- 03_datos_incrementales.sql: Lote incremental simulado (2026-12-01 a 2026-12-08)",
        "-- =============================================================================",
        "",
        "SET client_encoding = 'UTF8';",
        "SET search_path TO oltp, public;",
        "",
        "BEGIN;",
        "",
        "-- 1. Cambio de área de un médico en TRABAJA (12500001 pasa temporalmente al área 3)",
        "INSERT INTO oltp.trabaja (id_medico, id_area, f) VALUES (12500001, 3, DATE '2026-12-01') ON CONFLICT DO NOTHING;",
        "",
    ]

    ingreso = 20001
    nro_fac = 600001

    # 2. 12 Diagnósticos nuevos (2026-12-01..2026-12-08)
    lines.append("-- 2. Nuevos diagnósticos (12 registros)")
    for i in range(12):
        f_elab = dt.date(2026, 12, 1 + (i % 8))
        ci_med = meds[i % len(meds)][0]
        ci_pac = pacs[i % len(pacs)]
        id_d = (i % 16) + 1
        costo = diagns[id_d]
        lines.append(
            f"INSERT INTO oltp.realiza (ci_medico, ci_pac, id_diagn, number_ingreso, f_elaboracion) "
            f"VALUES ({ci_med}, {ci_pac}, {id_d}, {ingreso}, '{f_elab.isoformat()}') ON CONFLICT DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO oltp.factura (nro_factura, number_ingreso, ci_pac, tipo_cliente, id_aseguradora, f_emision, f_vencimiento, f_envio_aseguradora, f_aprobacion, f_pago, estado, monto_total) "
            f"VALUES ({nro_fac}, {ingreso}, {ci_pac}, 'PERSONA', NULL, '{f_elab.isoformat()}', '{(f_elab + dt.timedelta(days=30)).isoformat()}', NULL, NULL, NULL, 'EMITIDA', {costo}) ON CONFLICT DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO oltp.detalle_factura (nro_factura, nro_linea, id_tipo_servicio, ci_pac, ci_medico, number_ingreso, f_servicio, id_diagn, id_tratamiento, id_intervencion, id_number_cama, cantidad, precio_unitario, monto) "
            f"VALUES ({nro_fac}, 1, 1, {ci_pac}, {ci_med}, {ingreso}, '{f_elab.isoformat()}', {id_d}, NULL, NULL, NULL, 1.00, {costo}, {costo}) ON CONFLICT DO NOTHING;"
        )
        ingreso += 1
        nro_fac += 1
    lines.append("")

    # 3. 6 Prescripciones nuevas + 3 efectos secundarios
    lines.append("-- 3. Nuevas prescripciones (6 registros) y efectos secundarios (3 registros)")
    for i in range(6):
        f_elab = dt.date(2026, 12, 2 + i)
        ci_med = meds[(i + 2) % len(meds)][0]
        ci_pac = pacs[(i + 5) % len(pacs)]
        tid = (i % 10) + 1
        costo = trats[tid]
        cant_dias = 10
        f_ini = f_elab
        f_fin = f_ini + dt.timedelta(days=cant_dias)
        lines.append(
            f"INSERT INTO oltp.prescribe (ci_medico, ci_pac, id_tratamiento, number_ingreso, f_elaboracion, f_inicio, f_fin, cant_dias) "
            f"VALUES ({ci_med}, {ci_pac}, {tid}, {ingreso}, '{f_elab.isoformat()}', '{f_ini.isoformat()}', '{f_fin.isoformat()}', {cant_dias}) ON CONFLICT DO NOTHING;"
        )
        if i < 3:
            lines.append(
                f"INSERT INTO oltp.efecto_tratamiento_paciente (ci_medico, ci_pac, id_tratamiento, f_elaboracion, id_efecto, f_registro) "
                f"VALUES ({ci_med}, {ci_pac}, {tid}, '{f_elab.isoformat()}', {i + 1}, '{(f_ini + dt.timedelta(days=1)).isoformat()}') ON CONFLICT DO NOTHING;"
            )
        lines.append(
            f"INSERT INTO oltp.factura (nro_factura, number_ingreso, ci_pac, tipo_cliente, id_aseguradora, f_emision, f_vencimiento, f_envio_aseguradora, f_aprobacion, f_pago, estado, monto_total) "
            f"VALUES ({nro_fac}, {ingreso}, {ci_pac}, 'PERSONA', NULL, '{f_elab.isoformat()}', '{(f_elab + dt.timedelta(days=30)).isoformat()}', NULL, NULL, '{(f_elab + dt.timedelta(days=1)).isoformat()}', 'PAGADA', {costo}) ON CONFLICT DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO oltp.detalle_factura (nro_factura, nro_linea, id_tipo_servicio, ci_pac, ci_medico, number_ingreso, f_servicio, id_diagn, id_tratamiento, id_intervencion, id_number_cama, cantidad, precio_unitario, monto) "
            f"VALUES ({nro_fac}, 1, 2, {ci_pac}, {ci_med}, {ingreso}, '{f_elab.isoformat()}', NULL, {tid}, NULL, NULL, 1.00, {costo}, {costo}) ON CONFLICT DO NOTHING;"
        )
        ingreso += 1
        nro_fac += 1
    lines.append("")

    # 4. 4 Episodios de intervención nuevos
    lines.append("-- 4. Nuevas intervenciones quirúrgicas (4 episodios)")
    riesgos_inc = [("BAJO", d2(2200), d2(700), d2(520), d2(1.6)), ("MEDIO", d2(4100), d2(1500), d2(1150), d2(3.2)), ("ALTO", d2(7400), d2(3200), d2(2400), d2(5.8)), ("MEDIO", d2(3900), d2(1400), d2(1100), d2(3.0))]
    for i, (riesgo, costo, gasto_eq, hon_eq, dur) in enumerate(riesgos_inc):
        f_int = dt.date(2026, 12, 3 + i)
        ci_med1 = meds[i % len(meds)][0]
        ci_med2 = meds[(i + 1) % len(meds)][0]
        ci_pac = pacs[(i + 10) % len(pacs)]
        id_int = (i % 10) + 1
        p1, p2 = pers[i % len(pers)], pers[(i + 1) % len(pers)]
        lines.append(
            f"INSERT INTO oltp.practica (ci_medico, ci_pac, id_intervencion, ci_personal_sanitario, f, number_ingreso, riesgo, duracion, gasto_equipos, costo, honorario_equipo, es_responsable) "
            f"VALUES ({ci_med1}, {ci_pac}, {id_int}, {p1}, '{f_int.isoformat()}', {ingreso}, '{riesgo}', {dur}, {gasto_eq}, {costo}, {hon_eq}, TRUE) ON CONFLICT DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO oltp.practica (ci_medico, ci_pac, id_intervencion, ci_personal_sanitario, f, number_ingreso, riesgo, duracion, gasto_equipos, costo, honorario_equipo, es_responsable) "
            f"VALUES ({ci_med2}, {ci_pac}, {id_int}, {p2}, '{f_int.isoformat()}', {ingreso}, '{riesgo}', {dur}, {gasto_eq}, {costo}, {hon_eq}, FALSE) ON CONFLICT DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO oltp.factura (nro_factura, number_ingreso, ci_pac, tipo_cliente, id_aseguradora, f_emision, f_vencimiento, f_envio_aseguradora, f_aprobacion, f_pago, estado, monto_total) "
            f"VALUES ({nro_fac}, {ingreso}, {ci_pac}, 'PERSONA', NULL, '{f_int.isoformat()}', '{(f_int + dt.timedelta(days=30)).isoformat()}', NULL, NULL, NULL, 'EMITIDA', {costo}) ON CONFLICT DO NOTHING;"
        )
        lines.append(
            f"INSERT INTO oltp.detalle_factura (nro_factura, nro_linea, id_tipo_servicio, ci_pac, ci_medico, number_ingreso, f_servicio, id_diagn, id_tratamiento, id_intervencion, id_number_cama, cantidad, precio_unitario, monto) "
            f"VALUES ({nro_fac}, 1, 3, {ci_pac}, {ci_med1}, {ingreso}, '{f_int.isoformat()}', NULL, NULL, {id_int}, NULL, 1.00, {costo}, {costo}) ON CONFLICT DO NOTHING;"
        )
        ingreso += 1
        nro_fac += 1
    lines.append("")

    # 5. UPDATE de 16 facturas pendientes que avanzan de hito o pasan a PAGADA
    lines.append("-- 5. Actualización de hitos en 16 facturas pendientes (demostración instantánea acumulativa)")
    n_upd_fac = 0
    for idx_f, fac in enumerate(pendientes):
        nf = int(fac["nro_factura"])
        f_emi = fac["f_emision"]
        tipo_c = fac["tipo_cliente"]
        estado_act = fac["estado"]
        f_env = fac["f_envio_aseguradora"]
        f_apr = fac["f_aprobacion"]

        if tipo_c == "PERSONA" or idx_f < 10:
            # Avanzar a PAGADA en diciembre 2026
            f_pago = dt.date(2026, 12, 2 + (idx_f % 6))
            if tipo_c == "ASEGURADORA":
                f_env_new = f_env or (f_emi + dt.timedelta(days=3))
                f_apr_new = f_apr or (f_env_new + dt.timedelta(days=7))
                lines.append(
                    f"UPDATE oltp.factura SET estado = 'PAGADA', "
                    f"f_envio_aseguradora = DATE '{f_env_new.isoformat()}', "
                    f"f_aprobacion = DATE '{f_apr_new.isoformat()}', "
                    f"f_pago = DATE '{f_pago.isoformat()}' "
                    f"WHERE nro_factura = {nf};"
                )
            else:
                lines.append(
                    f"UPDATE oltp.factura SET estado = 'PAGADA', f_pago = DATE '{f_pago.isoformat()}' "
                    f"WHERE nro_factura = {nf};"
                )
        else:
            # Aseguradora avanza un hito intermedio
            if estado_act == "EMITIDA":
                f_env_new = dt.date(2026, 12, 4)
                lines.append(
                    f"UPDATE oltp.factura SET estado = 'ENVIADA', f_envio_aseguradora = DATE '{f_env_new.isoformat()}' "
                    f"WHERE nro_factura = {nf};"
                )
            elif estado_act == "ENVIADA":
                f_apr_new = dt.date(2026, 12, 6)
                lines.append(
                    f"UPDATE oltp.factura SET estado = 'APROBADA', f_aprobacion = DATE '{f_apr_new.isoformat()}' "
                    f"WHERE nro_factura = {nf};"
                )
            else:
                f_pago = dt.date(2026, 12, 7)
                lines.append(
                    f"UPDATE oltp.factura SET estado = 'PAGADA', f_pago = DATE '{f_pago.isoformat()}' "
                    f"WHERE nro_factura = {nf};"
                )
        n_upd_fac += 1

    lines += ["", "COMMIT;", ""]
    SALIDA_SQL.write_text("\n".join(lines), encoding="utf-8")

    # 6. Archivo incremental HISTORIAS_MEDICAS_20261208.csv (3 registros sintéticos)
    hist_lines = [
        "CEDULA;EDAD;PESO ACTUAL;PESO IDEAL;TENSION;TIPO_SANGRE;FUMADOR;HIPERTENSO;ARTRITIS;OSTEOPOROSIS;DIABETES;PROB. RESPIRATORIOS;FECHA",
        "20364201;30;112;80;118/76;O+;NO;SI;NO;SI;SI;NO;08/12/2026",
        "20364202;31;115;81;122/78;O-;NO;NO;SI;SI;NO;NO;08/12/2026",
        "20364203;32;118;82;134/84;AB+;NO;SI;NO;SI;NO;SI;08/12/2026",
    ]
    HIST_INC_CSV.write_text("\n".join(hist_lines) + "\n", encoding="utf-8")

    # 7. Archivo incremental EPIDEMIOLOGIA_20261208.txt (2do corte simulado, Σ cant_casos = 85)
    epi_lines = [
        "ESTADO CANT_HAB\tENFERMEDAD CANT_CASOS SIT_ACTUAL",
        "Amazonas 2.565 EBOLA 14 ALARMA",
        "Anzoategui 1.211 FIEMBRE_AMARILLA 18 EXITO",
        "Apure 324.400 EBOLA 5 ALARMA",
        "sucre 222.230 Chingunkunya 12 EXITO",
        "Vargas 212.213 Chingunkunya 24 ALARMA",
        "Yaracuy 1.241 EBOLA 2 ALARMA",
        "Zulia 521.872 Asma 10 CONTROLADO",
    ]
    # Verificar suma = 85
    assert sum(int(ln.split()[3]) for ln in epi_lines[1:]) == 85
    EPI_INC_TXT.write_text("\n".join(epi_lines), encoding="utf-8")

    return {
        "diagnosticos_nuevos": 12,
        "prescripciones_nuevas": 6,
        "intervenciones_nuevas": 4,
        "facturas_nuevas": 22,
        "facturas_actualizadas": n_upd_fac,
        "historias_incrementales": 3,
        "epi_corte2_filas": 7,
    }


if __name__ == "__main__":
    res = generar_incremento()
    print(f"Generado: {SALIDA_SQL}")
    for k, v in res.items():
        print(f"  {k}: {v}")
