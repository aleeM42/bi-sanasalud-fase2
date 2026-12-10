"""Carga y sincronización de grupos y tablas puente del esquema dw (§7.2)."""

from __future__ import annotations

import json
import time


def _registrar_paso(cur, run_id: int, paso: str, tabla: str, ins: int, upd: int, elim: int, dur: float) -> None:
    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, 0, 0, 0, 0, %s)
        """,
        (run_id, paso, tabla, ins + upd, ins, upd, elim, round(dur, 3)),
    )


def cargar_puentes_catalogo(cur, run_id: int) -> dict[str, dict[str, int]]:
    """Sincroniza bridge_tratamiento_medicina (C6) y bridge_medico_especialidad."""
    resumen: dict[str, dict[str, int]] = {}

    # 1. bridge_tratamiento_medicina: upsert + borrar ausentes
    t0 = time.perf_counter()
    cur.execute(
        """
        WITH src AS (
            SELECT dt.sk_tratamiento, dm.sk_medicina, s.dosis_diaria,
                   s.cant_dias_protocolo, s.costo_protocolo_medicina, s.factor_ponderacion
            FROM stg.limpio_bridge_tratamiento_medicina s
            JOIN dw.dim_tratamiento dt ON dt.id_tratamiento = s.id_tratamiento
            JOIN dw.dim_medicina dm ON dm.id_medicina = s.id_medicina
        ),
        del AS (
            DELETE FROM dw.bridge_tratamiento_medicina b
            WHERE NOT EXISTS (
                SELECT 1 FROM src WHERE src.sk_tratamiento = b.sk_tratamiento AND src.sk_medicina = b.sk_medicina
            )
            RETURNING 1
        ),
        ins AS (
            INSERT INTO dw.bridge_tratamiento_medicina (
                sk_tratamiento, sk_medicina, dosis_diaria, cant_dias_protocolo,
                costo_protocolo_medicina, factor_ponderacion
            )
            SELECT sk_tratamiento, sk_medicina, dosis_diaria, cant_dias_protocolo,
                   costo_protocolo_medicina, factor_ponderacion
            FROM src
            WHERE NOT EXISTS (
                SELECT 1 FROM dw.bridge_tratamiento_medicina b
                WHERE b.sk_tratamiento = src.sk_tratamiento AND b.sk_medicina = src.sk_medicina
            )
            RETURNING 1
        ),
        upd AS (
            UPDATE dw.bridge_tratamiento_medicina b
            SET dosis_diaria = src.dosis_diaria,
                cant_dias_protocolo = src.cant_dias_protocolo,
                costo_protocolo_medicina = src.costo_protocolo_medicina,
                factor_ponderacion = src.factor_ponderacion
            FROM src
            WHERE b.sk_tratamiento = src.sk_tratamiento AND b.sk_medicina = src.sk_medicina
              AND (
                  b.dosis_diaria IS DISTINCT FROM src.dosis_diaria OR
                  b.cant_dias_protocolo IS DISTINCT FROM src.cant_dias_protocolo OR
                  b.costo_protocolo_medicina IS DISTINCT FROM src.costo_protocolo_medicina OR
                  b.factor_ponderacion IS DISTINCT FROM src.factor_ponderacion
              )
            RETURNING 1
        )
        SELECT (SELECT COUNT(*) FROM ins), (SELECT COUNT(*) FROM upd), (SELECT COUNT(*) FROM del)
        """
    )
    ins, upd, elim = cur.fetchone()

    # Validación obligatoria C6: suma de factor_ponderacion = 1 (±0,000001) por tratamiento
    cur.execute(
        """
        SELECT sk_tratamiento, SUM(factor_ponderacion)
        FROM dw.bridge_tratamiento_medicina
        GROUP BY sk_tratamiento
        HAVING ABS(SUM(factor_ponderacion) - 1.0) > 0.000001
        """
    )
    invalidos = cur.fetchall()
    assert not invalidos, f"Factores de ponderación no suman 1 en bridge_tratamiento_medicina: {invalidos}"

    _registrar_paso(cur, run_id, "cargar_puente:tratamiento_medicina", "dw.bridge_tratamiento_medicina", ins, upd, elim, time.perf_counter() - t0)
    resumen["dw.bridge_tratamiento_medicina"] = {"insertados": ins, "actualizados": upd, "eliminados": elim, "marcados_eliminados": 0}

    # 2. bridge_medico_especialidad
    t0 = time.perf_counter()
    cur.execute(
        """
        WITH src AS (
            SELECT dm.sk_medico, s.especialidad, s.anios_experiencia
            FROM stg.limpio_bridge_medico_especialidad s
            JOIN dw.dim_medico dm ON dm.ci_medico = s.ci_medico
        ),
        del AS (
            DELETE FROM dw.bridge_medico_especialidad b
            WHERE NOT EXISTS (
                SELECT 1 FROM src WHERE src.sk_medico = b.sk_medico AND src.especialidad = b.especialidad
            )
            RETURNING 1
        ),
        ins AS (
            INSERT INTO dw.bridge_medico_especialidad (sk_medico, especialidad, anios_experiencia)
            SELECT sk_medico, especialidad, anios_experiencia FROM src
            WHERE NOT EXISTS (
                SELECT 1 FROM dw.bridge_medico_especialidad b
                WHERE b.sk_medico = src.sk_medico AND b.especialidad = src.especialidad
            )
            RETURNING 1
        ),
        upd AS (
            UPDATE dw.bridge_medico_especialidad b
            SET anios_experiencia = src.anios_experiencia
            FROM src
            WHERE b.sk_medico = src.sk_medico AND b.especialidad = src.especialidad
              AND b.anios_experiencia IS DISTINCT FROM src.anios_experiencia
            RETURNING 1
        )
        SELECT (SELECT COUNT(*) FROM ins), (SELECT COUNT(*) FROM upd), (SELECT COUNT(*) FROM del)
        """
    )
    ins2, upd2, elim2 = cur.fetchone()
    _registrar_paso(cur, run_id, "cargar_puente:medico_especialidad", "dw.bridge_medico_especialidad", ins2, upd2, elim2, time.perf_counter() - t0)
    resumen["dw.bridge_medico_especialidad"] = {"insertados": ins2, "actualizados": upd2, "eliminados": elim2, "marcados_eliminados": 0}

    return resumen


def cargar_grupos_hechos(cur, run_id: int) -> dict[str, dict[str, int]]:
    """Crea/actualiza grupo_efecto + bridge_grupo_efecto y grupo_equipo + bridges para los hechos en stg."""
    resumen: dict[str, dict[str, int]] = {}

    # 1. grupo_efecto + bridge_grupo_efecto desde stg.limpio_hecho_tratamiento
    t0 = time.perf_counter()
    cur.execute("SELECT DISTINCT efectos_clave FROM stg.limpio_hecho_tratamiento WHERE efectos_clave <> 'SIN_EFECTOS'")
    claves_efecto = [r[0] for r in cur.fetchall()]
    ins_ge = ins_bge = 0

    cur.execute("SELECT id_efecto, sk_efecto, descripcion FROM dw.dim_efecto_secundario WHERE sk_efecto > 0")
    efecto_map = {int(r[0]): (int(r[1]), str(r[2])) for r in cur.fetchall()}

    for clave in claves_efecto:
        ids = [int(x) for x in clave.split(",") if x.strip()]
        descs = [efecto_map[i][1] for i in ids if i in efecto_map]
        desc_grupo = " + ".join(descs) if descs else "Sin descripción"
        cur.execute(
            """
            INSERT INTO dw.grupo_efecto (clave_grupo, descripcion_grupo, n_efectos)
            VALUES (%s, %s, %s)
            ON CONFLICT (clave_grupo) DO NOTHING
            RETURNING sk_grupo_efecto
            """,
            (clave, desc_grupo, len(ids)),
        )
        row = cur.fetchone()
        if row is not None:
            ins_ge += 1
            sk_ge = row[0]
            for eid in ids:
                if eid in efecto_map:
                    cur.execute(
                        "INSERT INTO dw.bridge_grupo_efecto (sk_grupo_efecto, sk_efecto) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                        (sk_ge, efecto_map[eid][0]),
                    )
                    ins_bge += cur.rowcount

    _registrar_paso(cur, run_id, "cargar_puente:grupo_efecto", "dw.grupo_efecto", ins_ge, 0, 0, time.perf_counter() - t0)
    resumen["dw.grupo_efecto"] = {"insertados": ins_ge, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}
    resumen["dw.bridge_grupo_efecto"] = {"insertados": ins_bge, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}

    # 2. grupo_equipo + bridge_equipo_medico + bridge_equipo_personal desde stg.limpio_hecho_intervencion
    t0 = time.perf_counter()
    cur.execute("SELECT nk_origen, equipo_medicos_json, equipo_pers_json FROM stg.limpio_hecho_intervencion")
    episodios = cur.fetchall()
    ins_gq = upd_gq = ins_bm = ins_bp = 0

    cur.execute("SELECT ci_medico, sk_medico FROM dw.dim_medico WHERE sk_medico > 0")
    med_sk = {int(r[0]): int(r[1]) for r in cur.fetchall()}
    cur.execute("SELECT ci_personal, sk_personal FROM dw.dim_personal_sanitario WHERE sk_personal > 0")
    pers_sk = {int(r[0]): int(r[1]) for r in cur.fetchall()}

    for nk_ep, eq_med_j, eq_pers_j in episodios:
        eq_med = eq_med_j if isinstance(eq_med_j, list) else json.loads(eq_med_j)
        eq_pers = eq_pers_j if isinstance(eq_pers_j, list) else json.loads(eq_pers_j)
        cur.execute(
            """
            INSERT INTO dw.grupo_equipo (clave_grupo, n_medicos, n_personal)
            VALUES (%s, %s, %s)
            ON CONFLICT (clave_grupo) DO UPDATE SET
                n_medicos = EXCLUDED.n_medicos,
                n_personal = EXCLUDED.n_personal
            RETURNING sk_grupo_equipo, (xmax = 0) AS es_insert
            """,
            (nk_ep, len(eq_med), len(eq_pers)),
        )
        sk_gq, es_ins = cur.fetchone()
        if es_ins:
            ins_gq += 1
        else:
            upd_gq += 1
            cur.execute("DELETE FROM dw.bridge_equipo_medico WHERE sk_grupo_equipo = %s", (sk_gq,))
            cur.execute("DELETE FROM dw.bridge_equipo_personal WHERE sk_grupo_equipo = %s", (sk_gq,))

        for m in eq_med:
            sk_m = med_sk.get(int(m["ci_medico"]), -1)
            cur.execute(
                "INSERT INTO dw.bridge_equipo_medico (sk_grupo_equipo, sk_medico, rol) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (sk_gq, sk_m, m["rol"]),
            )
            ins_bm += cur.rowcount

        for p in eq_pers:
            sk_p = pers_sk.get(int(p["ci_personal"]), -1)
            cur.execute(
                "INSERT INTO dw.bridge_equipo_personal (sk_grupo_equipo, sk_personal, rol) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (sk_gq, sk_p, p["rol"]),
            )
            ins_bp += cur.rowcount

    _registrar_paso(cur, run_id, "cargar_puente:grupo_equipo", "dw.grupo_equipo", ins_gq, upd_gq, 0, time.perf_counter() - t0)
    resumen["dw.grupo_equipo"] = {"insertados": ins_gq, "actualizados": upd_gq, "eliminados": 0, "marcados_eliminados": 0}
    resumen["dw.bridge_equipo_medico"] = {"insertados": ins_bm, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}
    resumen["dw.bridge_equipo_personal"] = {"insertados": ins_bp, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}

    return resumen


def limpiar_grupos_huerfanos(cur) -> dict[str, int]:
    """Elimina grupos de efectos y equipos huérfanos no referenciados por ningún hecho (§10.5 paso 7)."""
    cur.execute(
        """
        DELETE FROM dw.grupo_efecto ge
        WHERE ge.sk_grupo_efecto > 0
          AND NOT EXISTS (SELECT 1 FROM dw.hecho_tratamiento h WHERE h.sk_grupo_efecto = ge.sk_grupo_efecto)
        """
    )
    del_ge = cur.rowcount

    cur.execute(
        """
        DELETE FROM dw.grupo_equipo gq
        WHERE gq.sk_grupo_equipo > 0
          AND NOT EXISTS (SELECT 1 FROM dw.hecho_intervencion h WHERE h.sk_grupo_equipo = gq.sk_grupo_equipo)
        """
    )
    del_gq = cur.rowcount
    return {"dw.grupo_efecto": del_ge, "dw.grupo_equipo": del_gq}
