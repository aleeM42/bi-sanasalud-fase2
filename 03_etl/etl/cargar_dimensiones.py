"""Carga y sincronización completa de dimensiones (Tipo 1 y dim_historia_medica).

Implementa comparación completa contra la fuente con hash de atributos (§10.5):
- Nuevas: INSERT
- Cambiadas: UPDATE Tipo 1
- Ausentes en la fuente: DELETE físico si ningún hecho las referencia, o
  eliminado_en_origen = TRUE si existen hechos que las referencian (Kimball).
Todo borrado o marcado queda auditado en etl.registros_eliminados.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

from etl import config


@dataclass
class DimSpec:
    tabla_dw: str
    tabla_stg: str
    sk_col: str
    nk_cols: tuple[str, ...]
    attr_cols: tuple[str, ...]
    referencias_hechos: tuple[tuple[str, str], ...]
    puentes_previos_borrar: tuple[tuple[str, str], ...] = ()


DIM_SPECS: list[DimSpec] = [
    DimSpec(
        tabla_dw="dim_estado",
        tabla_stg="limpio_estado",
        sk_col="sk_estado",
        nk_cols=("id_estado",),
        attr_cols=("nombre_estado", "region", "pais", "capital", "latitud", "longitud", "poblacion", "poblacion_sospechosa", "fuente_poblacion"),
        referencias_hechos=(("dw.hecho_diagnostico", "sk_estado_paciente"), ("dw.hecho_epidemiologico", "sk_estado")),
    ),
    DimSpec(
        tabla_dw="dim_paciente",
        tabla_stg="limpio_paciente",
        sk_col="sk_paciente",
        nk_cols=("ci_pac",),
        attr_cols=(
            "cedula_formateada", "nombre", "apellido", "nombre_completo", "sexo", "estado_civil",
            "nacionalidad", "f_nacimiento", "banda_etaria", "tipo_sangre", "ciudad", "estado",
            "region", "hipertenso", "artritis", "osteoporosis", "diabetes", "tiene_historia", "tiene_poliza",
        ),
        referencias_hechos=(
            ("dw.hecho_diagnostico", "sk_paciente"),
            ("dw.hecho_tratamiento", "sk_paciente"),
            ("dw.hecho_intervencion", "sk_paciente"),
            ("dw.hecho_facturacion_linea", "sk_paciente"),
            ("dw.hecho_factura_ciclo", "sk_paciente"),
        ),
    ),
    DimSpec(
        tabla_dw="dim_medico",
        tabla_stg="limpio_medico",
        sk_col="sk_medico",
        nk_cols=("ci_medico",),
        attr_cols=(
            "cod_colegio_medico", "nombre", "apellido", "nombre_completo", "sexo", "estado_civil",
            "f_nacimiento", "f_contratacion", "especialidad_principal", "ciudad", "estado", "region",
        ),
        referencias_hechos=(
            ("dw.hecho_diagnostico", "sk_medico"),
            ("dw.hecho_tratamiento", "sk_medico"),
            ("dw.hecho_intervencion", "sk_medico_responsable"),
            ("dw.hecho_facturacion_linea", "sk_medico"),
            ("dw.bridge_equipo_medico", "sk_medico"),
        ),
        puentes_previos_borrar=(("dw.bridge_medico_especialidad", "sk_medico"),),
    ),
    DimSpec(
        tabla_dw="dim_area",
        tabla_stg="limpio_area",
        sk_col="sk_area",
        nk_cols=("id_area",),
        attr_cols=("nombre_area", "especialidad_area", "piso", "pasillo", "ci_medico_encargado", "medico_encargado"),
        referencias_hechos=(
            ("dw.hecho_diagnostico", "sk_area"),
            ("dw.hecho_tratamiento", "sk_area"),
            ("dw.hecho_intervencion", "sk_area"),
            ("dw.hecho_facturacion_linea", "sk_area"),
        ),
    ),
    DimSpec(
        tabla_dw="dim_personal_sanitario",
        tabla_stg="limpio_personal_sanitario",
        sk_col="sk_personal",
        nk_cols=("ci_personal",),
        attr_cols=("nombre_completo", "funcion", "especialidad_area", "piso", "pasillo"),
        referencias_hechos=(("dw.bridge_equipo_personal", "sk_personal"),),
    ),
    DimSpec(
        tabla_dw="dim_diagnostico",
        tabla_stg="limpio_diagnostico",
        sk_col="sk_diagnostico",
        nk_cols=("id_diagn",),
        attr_cols=("tipo", "nombre", "descripcion"),
        referencias_hechos=(("dw.hecho_diagnostico", "sk_diagnostico"),),
    ),
    DimSpec(
        tabla_dw="dim_tratamiento",
        tabla_stg="limpio_tratamiento",
        sk_col="sk_tratamiento",
        nk_cols=("id_tratamiento",),
        attr_cols=("descripcion", "n_medicinas"),
        referencias_hechos=(("dw.hecho_tratamiento", "sk_tratamiento"),),
        puentes_previos_borrar=(("dw.bridge_tratamiento_medicina", "sk_tratamiento"),),
    ),
    DimSpec(
        tabla_dw="dim_medicina",
        tabla_stg="limpio_medicina",
        sk_col="sk_medicina",
        nk_cols=("id_medicina",),
        attr_cols=(
            "nombre", "presentacion", "posologia", "efectos_secundarios_catalogo",
            "proveedor_nombre", "proveedor_rif", "tipo_proveedor", "proveedor_ciudad", "proveedor_estado",
        ),
        referencias_hechos=(("dw.bridge_tratamiento_medicina", "sk_medicina"),),
    ),
    DimSpec(
        tabla_dw="dim_efecto_secundario",
        tabla_stg="limpio_efecto_secundario",
        sk_col="sk_efecto",
        nk_cols=("id_efecto",),
        attr_cols=("descripcion", "gravedad"),
        referencias_hechos=(("dw.bridge_grupo_efecto", "sk_efecto"),),
    ),
    DimSpec(
        tabla_dw="dim_intervencion",
        tabla_stg="limpio_intervencion",
        sk_col="sk_intervencion",
        nk_cols=("id_intervencion",),
        attr_cols=("tipo", "descripcion"),
        referencias_hechos=(("dw.hecho_intervencion", "sk_intervencion"),),
    ),
    DimSpec(
        tabla_dw="dim_cliente",
        tabla_stg="limpio_cliente",
        sk_col="sk_cliente",
        nk_cols=("codigo",),
        attr_cols=("tipo_cliente", "nombre_cliente"),
        referencias_hechos=(
            ("dw.hecho_facturacion_linea", "sk_cliente"),
            ("dw.hecho_factura_ciclo", "sk_cliente"),
        ),
    ),
    DimSpec(
        tabla_dw="dim_poliza",
        tabla_stg="limpio_poliza",
        sk_col="sk_poliza",
        nk_cols=("cedula", "empresa_codigo", "tipo_poliza"),
        attr_cols=(
            "empresa_nombre", "es_titular", "hospitalizacion", "cirugia", "maternidad",
            "radiografias", "examenes", "ambulancia", "monto_cobertura", "aprobada", "origen",
        ),
        referencias_hechos=(
            ("dw.hecho_facturacion_linea", "sk_poliza_principal"),
            ("dw.hecho_facturacion_linea", "sk_poliza_secundaria"),
        ),
    ),
]


def insertar_filas_especiales(cur) -> None:
    sql_text = (config.ETL_SQL_DIR / "00_filas_especiales.sql").read_text(encoding="utf-8")
    cur.execute(sql_text)


def _hash_expr(alias: str, cols: tuple[str, ...]) -> str:
    partes = ", ".join(f"COALESCE({alias}.{c}::TEXT, '')" for c in cols)
    return f"md5(concat_ws('|', {partes}))"


def _sincronizar_dim_tipo1(cur, spec: DimSpec, run_id: int) -> dict[str, int]:
    t0 = time.perf_counter()
    todas_cols = spec.nk_cols + spec.attr_cols
    cols_csv = ", ".join(todas_cols)
    s_cols_csv = ", ".join(f"s.{c}" for c in todas_cols)
    hash_s = _hash_expr("s", spec.attr_cols)
    join_nk = " AND ".join(f"d.{c} = s.{c}" for c in spec.nk_cols)

    # 1. INSERT de nuevas claves naturales
    cur.execute(
        f"""
        INSERT INTO dw.{spec.tabla_dw} (
            {cols_csv}, hash_atributos, eliminado_en_origen, run_id_carga, fecha_carga, fecha_actualizacion_dw
        )
        SELECT
            {s_cols_csv}, {hash_s}, FALSE, %s, clock_timestamp(), clock_timestamp()
        FROM stg.{spec.tabla_stg} s
        WHERE NOT EXISTS (
            SELECT 1 FROM dw.{spec.tabla_dw} d WHERE {join_nk}
        )
        """,
        (run_id,),
    )
    insertados = cur.rowcount

    # 2. UPDATE Tipo 1 solo cuando cambia hash_atributos o se reactiva un registro
    set_attrs = ", ".join(f"{c} = s.{c}" for c in spec.attr_cols)
    cur.execute(
        f"""
        UPDATE dw.{spec.tabla_dw} d
        SET {set_attrs},
            hash_atributos = {hash_s},
            eliminado_en_origen = FALSE,
            run_id_carga = %s,
            fecha_actualizacion_dw = clock_timestamp()
        FROM stg.{spec.tabla_stg} s
        WHERE {join_nk}
          AND (d.hash_atributos IS DISTINCT FROM {hash_s} OR d.eliminado_en_origen = TRUE)
        """,
        (run_id,),
    )
    actualizados = cur.rowcount

    # 3. Detectar registros ausentes en la fuente (excluyendo filas especiales sk < 0)
    cur.execute(
        f"""
        SELECT d.{spec.sk_col}, to_jsonb(d), concat_ws('|', {", ".join(f"d.{c}::TEXT" for c in spec.nk_cols)})
        FROM dw.{spec.tabla_dw} d
        WHERE d.{spec.sk_col} > 0
          AND d.eliminado_en_origen = FALSE
          AND NOT EXISTS (
              SELECT 1 FROM stg.{spec.tabla_stg} s WHERE {join_nk}
          )
        """
    )
    ausentes = cur.fetchall()
    eliminados = 0
    marcados = 0

    for sk_val, fila_json, nk_txt in ausentes:
        # Verificar si algún hecho (o puente de hechos) referencia este SK
        referenciado = False
        for tbl_ref, col_ref in spec.referencias_hechos:
            cur.execute(f"SELECT EXISTS (SELECT 1 FROM {tbl_ref} WHERE {col_ref} = %s)", (sk_val,))
            if cur.fetchone()[0]:
                referenciado = True
                break

        if not referenciado:
            # Limpiar puentes de catálogo que solo dependían de esta dimensión
            for tbl_p, col_p in spec.puentes_previos_borrar:
                cur.execute(f"DELETE FROM {tbl_p} WHERE {col_p} = %s", (sk_val,))
            cur.execute(f"DELETE FROM dw.{spec.tabla_dw} WHERE {spec.sk_col} = %s", (sk_val,))
            eliminados += 1
            cur.execute(
                "INSERT INTO etl.registros_eliminados (run_id, tabla_dw, clave_natural, fila_json) VALUES (%s,%s,%s,%s)",
                (run_id, f"dw.{spec.tabla_dw}", nk_txt, json.dumps(fila_json, ensure_ascii=False, default=str)),
            )
        else:
            cur.execute(
                f"""
                UPDATE dw.{spec.tabla_dw}
                SET eliminado_en_origen = TRUE,
                    run_id_carga = %s,
                    fecha_actualizacion_dw = clock_timestamp()
                WHERE {spec.sk_col} = %s
                """,
                (run_id, sk_val),
            )
            marcados += 1
            cur.execute(
                "INSERT INTO etl.registros_eliminados (run_id, tabla_dw, clave_natural, fila_json) VALUES (%s,%s,%s,%s)",
                (run_id, f"dw.{spec.tabla_dw}", nk_txt, json.dumps({**fila_json, "_accion": "MARCADO_ELIMINADO_EN_ORIGEN"}, ensure_ascii=False, default=str)),
            )
            cur.execute(
                "INSERT INTO etl.calidad_log (run_id, fuente, campo, regla, valor_original, valor_corregido) VALUES (%s,%s,%s,%s,%s,%s)",
                (run_id, f"dw.{spec.tabla_dw}", spec.sk_col, "BAJA_LOGICA_CON_HECHOS_REFERENCIADOS", nk_txt, "eliminado_en_origen=TRUE"),
            )

    cur.execute(f"SELECT COUNT(*) FROM stg.{spec.tabla_stg}")
    leidos = cur.fetchone()[0]
    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0, 0, 0, %s)
        """,
        (run_id, f"cargar_dim:{spec.tabla_dw}", f"dw.{spec.tabla_dw}", leidos, insertados, actualizados, eliminados, marcados, round(time.perf_counter() - t0, 3)),
    )
    return {"insertados": insertados, "actualizados": actualizados, "eliminados": eliminados, "marcados_eliminados": marcados}


def _cargar_dim_historia_medica(cur, run_id: int, hay_novedades: bool) -> dict[str, int]:
    """Carga dim_historia_medica cerrando la vigencia anterior al llegar un nuevo registro."""
    if not hay_novedades:
        return {"insertados": 0, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}

    t0 = time.perf_counter()
    cur.execute(
        """
        SELECT ci_pac, nro_historia, fecha_registro, fecha_imputada, edad_registrada,
               peso_actual, peso_ideal, diferencia_peso, tension_texto, tension_sistolica,
               tension_diastolica, categoria_tension, fumador, prob_respiratorios,
               fecha_ini_vigencia, fecha_fin_vigencia, vigente
        FROM stg.limpio_historias_medicas
        ORDER BY ci_pac, fecha_ini_vigencia, nro_historia
        """
    )
    filas = cur.fetchall()
    insertados = 0
    actualizados = 0

    for r in filas:
        ci_pac, nro_h = int(r[0]), int(r[1])
        f_ini_nueva = r[14]
        # Cerrar versión vigente anterior del paciente si existe
        cur.execute(
            """
            UPDATE dw.dim_historia_medica
            SET fecha_fin_vigencia = GREATEST(fecha_ini_vigencia, %s),
                vigente = FALSE,
                run_id_carga = %s,
                fecha_actualizacion_dw = clock_timestamp()
            WHERE ci_pac = %s AND vigente = TRUE AND nro_historia < %s
            """,
            (f_ini_nueva, run_id, ci_pac, nro_h),
        )
        actualizados += cur.rowcount

        cur.execute(
            """
            INSERT INTO dw.dim_historia_medica (
                ci_pac, nro_historia, fecha_registro, fecha_imputada, edad_registrada,
                peso_actual, peso_ideal, diferencia_peso, tension_texto, tension_sistolica,
                tension_diastolica, categoria_tension, fumador, prob_respiratorios,
                fecha_ini_vigencia, fecha_fin_vigencia, vigente, hash_atributos,
                eliminado_en_origen, run_id_carga, fecha_carga, fecha_actualizacion_dw
            ) VALUES (
                %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                md5(concat_ws('|', %s::TEXT, %s::TEXT, %s::TEXT, %s::TEXT)),
                FALSE, %s, clock_timestamp(), clock_timestamp()
            )
            ON CONFLICT (ci_pac, nro_historia) DO NOTHING
            """,
            (
                ci_pac, nro_h, r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9],
                r[10], r[11], r[12], r[13], r[14], r[15], r[16],
                r[5], r[6], r[8], r[12], run_id,
            ),
        )
        insertados += cur.rowcount

    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, 'cargar_dim:dim_historia_medica', 'dw.dim_historia_medica', %s, %s, %s, 0, 0, 0, 0, 0, %s)
        """,
        (run_id, len(filas), insertados, actualizados, round(time.perf_counter() - t0, 3)),
    )
    return {"insertados": insertados, "actualizados": actualizados, "eliminados": 0, "marcados_eliminados": 0}


def _cargar_dim_enfermedad(cur, run_id: int, hay_novedades: bool) -> dict[str, int]:
    if not hay_novedades:
        return {"insertados": 0, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}
    t0 = time.perf_counter()
    cur.execute(
        """
        INSERT INTO dw.dim_enfermedad (nombre_enfermedad, hash_atributos, run_id_carga, fecha_carga, fecha_actualizacion_dw)
        SELECT e.nombre_enfermedad, md5(e.nombre_enfermedad), %s, clock_timestamp(), clock_timestamp()
        FROM (SELECT DISTINCT nombre_enfermedad FROM stg.limpio_epidemiologia) e
        WHERE NOT EXISTS (SELECT 1 FROM dw.dim_enfermedad d WHERE d.nombre_enfermedad = e.nombre_enfermedad)
        ON CONFLICT (nombre_enfermedad) DO NOTHING
        """,
        (run_id,),
    )
    ins = cur.rowcount
    cur.execute(
        """
        INSERT INTO etl.ejecucion_paso (
            run_id, paso, tabla_destino, leidos, insertados, actualizados,
            eliminados, marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
        ) VALUES (%s, 'cargar_dim:dim_enfermedad', 'dw.dim_enfermedad', %s, %s, 0, 0, 0, 0, 0, 0, %s)
        """,
        (run_id, ins, ins, round(time.perf_counter() - t0, 3)),
    )
    return {"insertados": ins, "actualizados": 0, "eliminados": 0, "marcados_eliminados": 0}


def cargar_todas_dimensiones(
    cur,
    run_id: int,
    modo: str,
    novedades_archivos: dict[str, bool],
) -> dict[str, dict[str, int]]:
    """Sincroniza todas las dimensiones del DW y retorna conteos por tabla."""
    resumen: dict[str, dict[str, int]] = {}
    for spec in DIM_SPECS:
        resumen[f"dw.{spec.tabla_dw}"] = _sincronizar_dim_tipo1(cur, spec, run_id)

    resumen["dw.dim_historia_medica"] = _cargar_dim_historia_medica(
        cur, run_id, hay_novedades=(modo == "INICIAL" or novedades_archivos.get("historias", False))
    )
    resumen["dw.dim_enfermedad"] = _cargar_dim_enfermedad(
        cur, run_id, hay_novedades=(modo == "INICIAL" or novedades_archivos.get("epidemiologia", False))
    )
    return resumen
