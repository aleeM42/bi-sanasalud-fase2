"""Eliminación CDC y carga SQL set-based de tablas de hechos (stg -> dw)."""

from __future__ import annotations

import json
import re
import time

from etl import config


def _cargar_bloques_sql() -> dict[str, str]:
    texto = (config.ETL_SQL_DIR / "01_cargar_hechos.sql").read_text(encoding="utf-8")
    bloques: dict[str, str] = {}
    actual: str | None = None
    buf: list[str] = []
    for linea in texto.splitlines():
        m = re.match(r"^--\s*\[([A-Z0-9_]+)\]\s*$", linea.strip())
        if m:
            if actual is not None:
                bloques[actual] = "\n".join(buf).strip()
            actual = m.group(1)
            buf = []
        elif actual is not None:
            buf.append(linea)
    if actual is not None:
        bloques[actual] = "\n".join(buf).strip()
    return bloques


def _registrar_paso(cur, run_id: int, paso: str, tabla: str, ins: int, upd: int, elim: int, dur: float) -> None:
    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 0, 0, 0, 0, %s)
        """,
        (run_id, paso, tabla, ins + upd + elim, ins, upd, elim, round(dur, 3)),
    )


def eliminar_hechos_cdc(
    cur,
    run_id: int,
    deletes_por_tabla: dict[str, list[dict]],
) -> tuple[dict[str, dict[str, int]], dict[str, set[tuple]]]:
    """Propaga DELETEs de tablas transaccionales del OLTP hacia el DW antes de sincronizar dimensiones.

    Retorna:
    - resumen de eliminados por tabla DW
    - claves adicionales a recalcular (ej. facturas cuyas líneas se borraron, episodios con miembros restantes)
    """
    resumen: dict[str, dict[str, int]] = {}
    recalcular: dict[str, set[tuple]] = {
        "practica_episodios": set(),
        "factura": set(),
        "prescribe": set(),
    }

    def _borrar_por_nk(tabla_dw: str, nks: list[str]) -> int:
        if not nks:
            return 0
        eliminados = 0
        for nk in sorted(set(nks)):
            cur.execute(f"DELETE FROM {tabla_dw} WHERE nk_origen = %s RETURNING to_jsonb({tabla_dw.split('.')[1]})", (nk,))
            rows = cur.fetchall()
            for (fila_j,) in rows:
                eliminados += 1
                cur.execute(
                    "INSERT INTO etl.registros_eliminados (run_id, tabla_dw, clave_natural, fila_json) VALUES (%s,%s,%s,%s)",
                    (run_id, tabla_dw, nk, json.dumps(fila_j, ensure_ascii=False, default=str)),
                )
        return eliminados

    # 1. REALIZA -> dw.hecho_diagnostico
    t0 = time.perf_counter()
    nks_diag = [
        f"REALIZA|{r['ci_medico']}|{r['ci_pac']}|{r['id_diagn']}|{str(r['f_elaboracion'])[:10]}"
        for r in deletes_por_tabla.get("realiza", [])
    ]
    el = _borrar_por_nk("dw.hecho_diagnostico", nks_diag)
    if el:
        _registrar_paso(cur, run_id, "delete_hecho:hecho_diagnostico", "dw.hecho_diagnostico", 0, 0, el, time.perf_counter() - t0)
        resumen["dw.hecho_diagnostico"] = {"insertados": 0, "actualizados": 0, "eliminados": el, "marcados_eliminados": 0}

    # 2. PRESCRIBE -> dw.hecho_tratamiento
    t0 = time.perf_counter()
    nks_trat = [
        f"PRESCRIBE|{r['ci_medico']}|{r['ci_pac']}|{r['id_tratamiento']}|{str(r['f_elaboracion'])[:10]}"
        for r in deletes_por_tabla.get("prescribe", [])
    ]
    el = _borrar_por_nk("dw.hecho_tratamiento", nks_trat)
    if el:
        _registrar_paso(cur, run_id, "delete_hecho:hecho_tratamiento", "dw.hecho_tratamiento", 0, 0, el, time.perf_counter() - t0)
        resumen["dw.hecho_tratamiento"] = {"insertados": 0, "actualizados": 0, "eliminados": el, "marcados_eliminados": 0}

    # Si se borró un efecto de una prescripción que sigue viva, re-procesar esa prescripción
    for r in deletes_por_tabla.get("efecto_tratamiento_paciente", []):
        pk_p = (str(r["ci_medico"]), str(r["ci_pac"]), str(r["id_tratamiento"]), str(r["f_elaboracion"])[:10])
        recalcular["prescribe"].add(pk_p)

    # 3. PRACTICA -> verificar si el episodio quedó vacío; si no, recalcularlo
    t0 = time.perf_counter()
    nks_int_borrar: list[str] = []
    episodios_revisados: set[tuple] = set()
    for r in deletes_por_tabla.get("practica", []):
        ep_key = (str(r["ci_pac"]), str(r["id_intervencion"]), str(r["f"])[:10], str(r["number_ingreso"]))
        if ep_key in episodios_revisados:
            continue
        episodios_revisados.add(ep_key)
        cur.execute(
            """
            SELECT COUNT(*) FROM oltp.practica
            WHERE ci_pac = %s AND id_intervencion = %s AND f = %s AND number_ingreso = %s
            """,
            (int(ep_key[0]), int(ep_key[1]), ep_key[2], int(ep_key[3])),
        )
        if cur.fetchone()[0] == 0:
            nks_int_borrar.append(f"PRACTICA|{ep_key[0]}|{ep_key[1]}|{ep_key[2]}|{ep_key[3]}")
        else:
            recalcular["practica_episodios"].add(ep_key)
    el = _borrar_por_nk("dw.hecho_intervencion", nks_int_borrar)
    if el:
        _registrar_paso(cur, run_id, "delete_hecho:hecho_intervencion", "dw.hecho_intervencion", 0, 0, el, time.perf_counter() - t0)
        resumen["dw.hecho_intervencion"] = {"insertados": 0, "actualizados": 0, "eliminados": el, "marcados_eliminados": 0}

    # 4. DETALLE_FACTURA -> dw.hecho_facturacion_linea
    t0 = time.perf_counter()
    nks_det = []
    for r in deletes_por_tabla.get("detalle_factura", []):
        nks_det.append(f"DETALLE_FACTURA|{r['nro_factura']}|{r['nro_linea']}")
        recalcular["factura"].add((str(r["nro_factura"]),))
    el = _borrar_por_nk("dw.hecho_facturacion_linea", nks_det)
    if el:
        _registrar_paso(cur, run_id, "delete_hecho:hecho_facturacion_linea", "dw.hecho_facturacion_linea", 0, 0, el, time.perf_counter() - t0)
        resumen["dw.hecho_facturacion_linea"] = {"insertados": 0, "actualizados": 0, "eliminados": el, "marcados_eliminados": 0}

    # 5. FACTURA -> dw.hecho_factura_ciclo
    t0 = time.perf_counter()
    nks_fac = [f"FACTURA|{r['nro_factura']}" for r in deletes_por_tabla.get("factura", [])]
    el = _borrar_por_nk("dw.hecho_factura_ciclo", nks_fac)
    if el:
        _registrar_paso(cur, run_id, "delete_hecho:hecho_factura_ciclo", "dw.hecho_factura_ciclo", 0, 0, el, time.perf_counter() - t0)
        resumen["dw.hecho_factura_ciclo"] = {"insertados": 0, "actualizados": 0, "eliminados": el, "marcados_eliminados": 0}

    return resumen, recalcular


def cargar_todos_hechos(cur, run_id: int, cargar_epi: bool) -> dict[str, dict[str, int]]:
    """Ejecuta las cargas SQL set-based stg -> dw para todos los hechos con novedades."""
    bloques = _cargar_bloques_sql()
    resumen: dict[str, dict[str, int]] = {}

    mapa = [
        ("HECHO_DIAGNOSTICO", "dw.hecho_diagnostico", "stg.limpio_hecho_diagnostico", True),
        ("HECHO_TRATAMIENTO", "dw.hecho_tratamiento", "stg.limpio_hecho_tratamiento", True),
        ("HECHO_INTERVENCION", "dw.hecho_intervencion", "stg.limpio_hecho_intervencion", True),
        ("HECHO_FACTURACION_LINEA", "dw.hecho_facturacion_linea", "stg.limpio_hecho_facturacion_linea", True),
        ("HECHO_FACTURA_CICLO", "dw.hecho_factura_ciclo", "stg.limpio_hecho_factura_ciclo", True),
        ("HECHO_EPIDEMIOLOGICO", "dw.hecho_epidemiologico", "stg.limpio_epidemiologia", cargar_epi),
    ]

    for clave_sql, tabla_dw, tabla_stg, ejecutar in mapa:
        if not ejecutar:
            resumen[tabla_dw] = {"insertados": 0, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}
            continue
        cur.execute(f"SELECT COUNT(*) FROM {tabla_stg}")
        n_stg = cur.fetchone()[0]
        if n_stg == 0:
            resumen[tabla_dw] = {"insertados": 0, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}
            continue

        t0 = time.perf_counter()
        cur.execute(bloques[clave_sql], {"run_id": run_id})
        ret = cur.fetchall()
        ins = sum(1 for (es_ins,) in ret if es_ins)
        upd = len(ret) - ins
        _registrar_paso(cur, run_id, f"cargar_hecho:{tabla_dw.split('.')[1]}", tabla_dw, ins, upd, 0, time.perf_counter() - t0)
        resumen[tabla_dw] = {"insertados": ins, "actualizados": upd, "eliminados": 0, "marcados_eliminados": 0}

    return resumen
