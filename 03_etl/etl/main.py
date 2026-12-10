"""Punto de entrada principal del ETL (modo inicial e incremental con CDC).

Uso:
  python -m etl.main --modo inicial
  python -m etl.main --modo incremental
"""

from __future__ import annotations

import argparse
import time
from collections import defaultdict
from pathlib import Path

from etl import (
    calidad,
    cargar_dimensiones,
    cargar_hechos,
    cargar_puentes,
    config,
    db,
    extraer_archivos,
    extraer_oltp,
)


def _clave_pk_desde_json(tabla: str, fila_json: dict) -> tuple[str, ...]:
    cols = config.OLTP_PK_MAP[tabla]
    vals = []
    for c in cols:
        v = fila_json.get(c)
        s = str(v)
        # Normalizar fechas ISO YYYY-MM-DD si vienen con timestamp
        if c in ("f", "f_elaboracion", "f_inicio", "f_fin", "f_servicio") and len(s) >= 10:
            s = s[:10]
        vals.append(s)
    return tuple(vals)


def _compactar_cambios_cdc(filas_log: list[tuple]) -> tuple[dict[str, set[tuple]], dict[str, list[dict]]]:
    """Compacta cambios de oltp.log_cambios por (tabla, clave) a su operación neta (§10.5 paso 1).

    Reglas:
    - I -> D = nada
    - I -> U = I
    - U -> D = D
    - D -> I = U
    - U que cambia la PK = D(clave vieja) + I(clave nueva)
    """
    # estado[(tabla, pk)] = {"op": "I"|"U"|"D", "fila_anterior": dict|None, "fila_nueva": dict|None}
    estado: dict[tuple[str, tuple], dict] = {}

    def aplicar(tabla: str, pk: tuple, op: str, ant: dict | None, nva: dict | None) -> None:
        key = (tabla, pk)
        prev = estado.get(key)
        if prev is None:
            estado[key] = {"op": op, "fila_anterior": ant, "fila_nueva": nva}
            return
        prev_op = prev["op"]
        if prev_op == "I" and op == "D":
            del estado[key]
        elif prev_op == "I" and op == "U":
            estado[key] = {"op": "I", "fila_anterior": None, "fila_nueva": nva}
        elif prev_op == "U" and op == "D":
            estado[key] = {"op": "D", "fila_anterior": prev["fila_anterior"] or ant, "fila_nueva": None}
        elif prev_op == "D" and op == "I":
            estado[key] = {"op": "U", "fila_anterior": prev["fila_anterior"], "fila_nueva": nva}
        elif prev_op == "U" and op == "U":
            estado[key] = {"op": "U", "fila_anterior": prev["fila_anterior"], "fila_nueva": nva}
        else:
            estado[key] = {"op": op, "fila_anterior": ant, "fila_nueva": nva}

    for _id_c, tabla, op, ant, nva in filas_log:
        if tabla not in config.OLTP_PK_MAP:
            continue
        if op == "I":
            pk = _clave_pk_desde_json(tabla, nva)
            aplicar(tabla, pk, "I", None, nva)
        elif op == "D":
            pk = _clave_pk_desde_json(tabla, ant)
            aplicar(tabla, pk, "D", ant, None)
        elif op == "U":
            pk_old = _clave_pk_desde_json(tabla, ant)
            pk_new = _clave_pk_desde_json(tabla, nva)
            if pk_old != pk_new:
                aplicar(tabla, pk_old, "D", ant, None)
                aplicar(tabla, pk_new, "I", None, nva)
            else:
                aplicar(tabla, pk_new, "U", ant, nva)

    cambios_iu: dict[str, set[tuple]] = defaultdict(set)
    deletes_por_tabla: dict[str, list[dict]] = defaultdict(list)

    for (tabla, pk), info in estado.items():
        if info["op"] in ("I", "U"):
            cambios_iu[tabla].add(pk)
            if tabla == "practica" and info["fila_nueva"]:
                fn = info["fila_nueva"]
                cambios_iu["practica_episodios"].add(
                    (str(fn["ci_pac"]), str(fn["id_intervencion"]), str(fn["f"])[:10], str(fn["number_ingreso"]))
                )
        elif info["op"] == "D" and info["fila_anterior"]:
            deletes_por_tabla[tabla].append(info["fila_anterior"])

    return cambios_iu, deletes_por_tabla


def _combinar_resumen(destino: dict[str, dict[str, int]], parcial: dict[str, dict[str, int]]) -> None:
    for tbl, cnt in parcial.items():
        acc = destino.setdefault(tbl, {"insertados": 0, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0})
        for k in ("insertados", "actualizados", "eliminados", "marcados_eliminados"):
            acc[k] += int(cnt.get(k, 0))


def _formatear_tabla_resumen(run_id: int, modo: str, duracion: float, resumen: dict[str, dict[str, int]]) -> str:
    lines = [
        f"\n=== RESUMEN ETL ({modo}) — run_id={run_id} · duración={duracion:.2f} s ===",
        f"{'tabla_dw':<36} | {'insertados':>10} | {'actualizados':>12} | {'eliminados':>10} | {'marcados_eliminados':>19}",
        "-" * 99,
    ]
    tot = {"insertados": 0, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}
    for tbl in sorted(resumen.keys()):
        c = resumen[tbl]
        for k in tot:
            tot[k] += c[k]
        lines.append(
            f"{tbl:<36} | {c['insertados']:>10} | {c['actualizados']:>12} | {c['eliminados']:>10} | {c['marcados_eliminados']:>19}"
        )
    lines.append("-" * 99)
    lines.append(
        f"{'TOTAL':<36} | {tot['insertados']:>10} | {tot['actualizados']:>12} | {tot['eliminados']:>10} | {tot['marcados_eliminados']:>19}"
    )
    return "\n".join(lines)


def ejecutar_etl(modo: str) -> tuple[int, dict[str, dict[str, int]]]:
    modo_upper = modo.upper()
    assert modo_upper in ("INICIAL", "INCREMENTAL"), f"Modo inválido: {modo}"

    t_inicio = time.perf_counter()
    # Registrar inicio de ejecución en transacción independiente para que persista aun si falla
    with db.db_cursor() as cur_reg:
        cur_reg.execute(
            "INSERT INTO etl.ejecucion (modo, estado, mensaje) VALUES (%s, 'EN_CURSO', %s) RETURNING run_id",
            (modo_upper, f"Ejecución ETL {modo_upper} iniciada"),
        )
        run_id = int(cur_reg.fetchone()[0])

    resumen_dw: dict[str, dict[str, int]] = {}
    conn = db.get_connection(autocommit=False)
    try:
        with conn.cursor() as cur:
            if modo_upper == "INICIAL":
                # 1. Leer max(id_cambio) ANTES de extraer (trampa #18)
                cur.execute("SELECT COALESCE(MAX(id_cambio), 0) FROM oltp.log_cambios")
                marca_agua = int(cur.fetchone()[0])

                # 2. TRUNCATE de stg y dw (salvo dim_fecha) + archivo_cargado
                cur.execute(
                    """
                    TRUNCATE TABLE
                        dw.hecho_diagnostico,
                        dw.hecho_tratamiento,
                        dw.hecho_intervencion,
                        dw.hecho_facturacion_linea,
                        dw.hecho_factura_ciclo,
                        dw.hecho_epidemiologico,
                        dw.bridge_tratamiento_medicina,
                        dw.bridge_grupo_efecto,
                        dw.bridge_equipo_medico,
                        dw.bridge_equipo_personal,
                        dw.bridge_medico_especialidad,
                        dw.grupo_efecto,
                        dw.grupo_equipo,
                        dw.dim_paciente,
                        dw.dim_historia_medica,
                        dw.dim_medico,
                        dw.dim_area,
                        dw.dim_personal_sanitario,
                        dw.dim_estado,
                        dw.dim_diagnostico,
                        dw.dim_tratamiento,
                        dw.dim_medicina,
                        dw.dim_efecto_secundario,
                        dw.dim_intervencion,
                        dw.dim_riesgo,
                        dw.dim_cliente,
                        dw.dim_poliza,
                        dw.dim_tipo_servicio,
                        dw.dim_estado_factura,
                        dw.dim_enfermedad,
                        dw.dim_situacion,
                        etl.archivo_cargado
                    RESTART IDENTITY CASCADE
                    """
                )
                cargar_dimensiones.insertar_filas_especiales(cur)

                # 3. Extraer y limpiar archivos + OLTP dimensiones
                novedades_arch = extraer_archivos.extraer_y_limpiar_archivos(cur, run_id, "INICIAL")
                extraer_oltp.extraer_dimensiones_oltp(cur, run_id, "INICIAL", novedades_arch)

                # 4. Cargar dimensiones -> puentes de catálogo -> hechos -> grupos -> hechos
                _combinar_resumen(resumen_dw, cargar_dimensiones.cargar_todas_dimensiones(cur, run_id, "INICIAL", novedades_arch))
                _combinar_resumen(resumen_dw, cargar_puentes.cargar_puentes_catalogo(cur, run_id))

                extraer_oltp.extraer_hechos_oltp(cur, run_id, "INICIAL")
                _combinar_resumen(resumen_dw, cargar_puentes.cargar_grupos_hechos(cur, run_id))
                _combinar_resumen(resumen_dw, cargar_hechos.cargar_todos_hechos(cur, run_id, cargar_epi=True))

                # 5. Guardar marca de agua leída en paso 1
                cur.execute(
                    """
                    INSERT INTO etl.control_carga (fuente, ultimo_id_cambio, fecha_proceso)
                    VALUES ('oltp.log_cambios', %s, clock_timestamp())
                    ON CONFLICT (fuente) DO UPDATE SET
                        ultimo_id_cambio = EXCLUDED.ultimo_id_cambio,
                        fecha_proceso = clock_timestamp()
                    """,
                    (marca_agua,),
                )
            else:
                # MODO INCREMENTAL (§10.5 — orden estricto para respetar FK del DW)
                cur.execute("SELECT COALESCE(ultimo_id_cambio, 0) FROM etl.control_carga WHERE fuente = 'oltp.log_cambios'")
                row_wm = cur.fetchone()
                ultimo_id = int(row_wm[0]) if row_wm else 0

                cur.execute(
                    """
                    SELECT id_cambio, tabla, operacion, fila_anterior, fila_nueva
                    FROM oltp.log_cambios
                    WHERE id_cambio > %s
                    ORDER BY id_cambio ASC
                    """,
                    (ultimo_id,),
                )
                filas_log = cur.fetchall()
                nuevo_max_id = int(filas_log[-1][0]) if filas_log else ultimo_id

                # Paso 1: compactar cambios CDC
                cambios_iu, deletes_por_tabla = _compactar_cambios_cdc(filas_log)

                # Paso 2: DELETE de hechos ANTES de sincronizar dimensiones
                res_del, recalcular = cargar_hechos.eliminar_hechos_cdc(cur, run_id, deletes_por_tabla)
                _combinar_resumen(resumen_dw, res_del)
                for k, v in recalcular.items():
                    cambios_iu[k].update(v)

                # Paso 3: Archivos incrementales nuevos (solo si cambia el hash)
                novedades_arch = extraer_archivos.extraer_y_limpiar_archivos(cur, run_id, "INCREMENTAL")

                # Paso 4: Sincronizar dimensiones (comparación completa por hash)
                extraer_oltp.extraer_dimensiones_oltp(cur, run_id, "INCREMENTAL", novedades_arch)
                _combinar_resumen(resumen_dw, cargar_dimensiones.cargar_todas_dimensiones(cur, run_id, "INCREMENTAL", novedades_arch))

                # Paso 5: Puentes de catálogo (protocolo y especialidades)
                _combinar_resumen(resumen_dw, cargar_puentes.cargar_puentes_catalogo(cur, run_id))

                # Paso 6: Extraer hechos I/U, actualizar grupos y UPSERT en hechos
                extraer_oltp.extraer_hechos_oltp(cur, run_id, "INCREMENTAL", cambios_iu)
                _combinar_resumen(resumen_dw, cargar_puentes.cargar_grupos_hechos(cur, run_id))
                _combinar_resumen(
                    resumen_dw,
                    cargar_hechos.cargar_todos_hechos(cur, run_id, cargar_epi=novedades_arch.get("epidemiologia", False)),
                )

                # Paso 7: Limpiar grupos huérfanos y avanzar marca de agua en la misma transacción
                huerfanos = cargar_puentes.limpiar_grupos_huerfanos(cur)
                for tbl_h, cnt_h in huerfanos.items():
                    if cnt_h > 0:
                        _combinar_resumen(resumen_dw, {tbl_h: {"insertados": 0, "actualizados": 0, "eliminados": cnt_h, "marcados_eliminados": 0}})

                cur.execute(
                    """
                    INSERT INTO etl.control_carga (fuente, ultimo_id_cambio, fecha_proceso)
                    VALUES ('oltp.log_cambios', %s, clock_timestamp())
                    ON CONFLICT (fuente) DO UPDATE SET
                        ultimo_id_cambio = EXCLUDED.ultimo_id_cambio,
                        fecha_proceso = clock_timestamp()
                    """,
                    (nuevo_max_id,),
                )

            cur.execute(
                "UPDATE etl.ejecucion SET fin = clock_timestamp(), estado = 'EXITOSO', mensaje = %s WHERE run_id = %s",
                (f"ETL {modo_upper} finalizado correctamente", run_id),
            )
        conn.commit()
    except Exception as exc:
        conn.rollback()
        with db.db_cursor() as cur_err:
            cur_err.execute(
                "UPDATE etl.ejecucion SET fin = clock_timestamp(), estado = 'FALLIDO', mensaje = %s WHERE run_id = %s",
                (str(exc), run_id),
            )
        raise
    finally:
        conn.close()

    duracion = time.perf_counter() - t_inicio
    tabla_txt = _formatear_tabla_resumen(run_id, modo_upper, duracion, resumen_dw)
    print(tabla_txt)

    # Guardar bitácora y reporte de calidad
    config.BITACORAS_DIR.mkdir(parents=True, exist_ok=True)
    config.REPORTES_DIR.mkdir(parents=True, exist_ok=True)
    if modo_upper == "INICIAL":
        for old_rep in config.REPORTES_DIR.glob("reporte_calidad_*"):
            old_rep.unlink(missing_ok=True)
        for old_log in config.BITACORAS_DIR.glob("etl_*.log"):
            old_log.unlink(missing_ok=True)
    log_path = config.BITACORAS_DIR / f"etl_{modo_upper.lower()}_run_{run_id}.log"
    log_path.write_text(tabla_txt + "\n", encoding="utf-8")

    rutas_rep = calidad.generar_reporte_calidad(run_id)
    print(f"Reporte de calidad generado: {rutas_rep['md']}")
    return run_id, resumen_dw


def main() -> None:
    parser = argparse.ArgumentParser(description="ETL Hospital SanaSalud (Fase 2 BI)")
    parser.add_argument("--modo", choices=["inicial", "incremental"], required=True)
    args = parser.parse_args()
    ejecutar_etl(args.modo)


if __name__ == "__main__":
    main()
