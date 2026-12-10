"""Consultas en vivo contra el esquema dw de PostgreSQL (SQLAlchemy 2 + caché 30 s).

Regla crítica (§12): ninguna copia en CSV ni extractos locales; todo se consulta
en vivo sobre `dw.*` y `etl.ejecucion`.
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import text

FASE2_DIR = Path(__file__).resolve().parents[2]
if str(FASE2_DIR / "03_etl") not in sys.path:
    sys.path.insert(0, str(FASE2_DIR / "03_etl"))

from etl import db  # noqa: E402


@st.cache_resource
def obtener_engine():
    return db.get_engine()


@st.cache_data(ttl=30)
def obtener_ultima_carga_etl() -> dict:
    eng = obtener_engine()
    with eng.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT run_id, modo, inicio, fin, estado
                FROM etl.ejecucion
                WHERE estado = 'EXITOSO'
                ORDER BY run_id DESC
                LIMIT 1
                """
            )
        ).mappings().first()
    if not row:
        return {"run_id": "N/D", "modo": "N/D", "fin_txt": "Sin ejecuciones"}
    fin = row["fin"]
    fin_txt = fin.strftime("%d/%m/%Y %H:%M:%S") if fin else "En curso"
    return {"run_id": int(row["run_id"]), "modo": row["modo"], "fin_txt": fin_txt, "estado": row["estado"]}


@st.cache_data(ttl=30)
def obtener_historial_etl() -> pd.DataFrame:
    eng = obtener_engine()
    return pd.read_sql(
        text(
            """
            SELECT run_id, modo, inicio, fin, estado, mensaje
            FROM etl.ejecucion
            ORDER BY run_id DESC
            LIMIT 15
            """
        ),
        eng,
    )


@st.cache_data(ttl=30)
def obtener_opciones_filtros() -> dict:
    eng = obtener_engine()
    with eng.connect() as conn:
        r_fec = conn.execute(
            text(
                """
                SELECT
                    LEAST(
                        (SELECT MIN(fecha) FROM dw.v_ind1),
                        (SELECT MIN(fecha_emision) FROM dw.v_ind5)
                    ) AS f_min,
                    GREATEST(
                        (SELECT MAX(fecha) FROM dw.v_ind1),
                        (SELECT MAX(fecha_emision) FROM dw.v_ind6),
                        (SELECT MAX(fecha_elaboracion) FROM dw.v_ind3)
                    ) AS f_max,
                    (SELECT MAX(fecha_emision) FROM dw.v_ind6) AS f_corte
                """
            )
        ).mappings().first()

        esps = [r[0] for r in conn.execute(text("SELECT DISTINCT especialidad_principal FROM dw.dim_medico WHERE sk_medico > 0 ORDER BY 1"))]
        regs = [r[0] for r in conn.execute(text("SELECT DISTINCT region FROM dw.dim_estado WHERE sk_estado > 0 ORDER BY 1"))]
        ests = [r[0] for r in conn.execute(text("SELECT DISTINCT nombre_estado FROM dw.dim_estado WHERE sk_estado > 0 ORDER BY 1"))]
        asegs = [r[0] for r in conn.execute(text("SELECT DISTINCT empresa_nombre FROM dw.dim_poliza WHERE sk_poliza > 0 ORDER BY 1"))]
        tsrvs = [r[0] for r in conn.execute(text("SELECT descripcion FROM dw.dim_tipo_servicio WHERE sk_tipo_servicio > 0 ORDER BY 1"))]
        cortes = [r[0] for r in conn.execute(text("SELECT DISTINCT fecha_corte FROM dw.v_ind8 ORDER BY 1"))]

    return {
        "fecha_min": r_fec["f_min"] or dt.date(2025, 12, 1),
        "fecha_max": r_fec["f_max"] or dt.date(2026, 12, 31),
        "fecha_corte_default": r_fec["f_corte"] or dt.date(2026, 12, 8),
        "especialidades": esps,
        "regiones": regs,
        "estados": ests,
        "aseguradoras": asegs,
        "tipos_servicio": tsrvs,
        "cortes_epi": cortes or [dt.date(2026, 11, 30)],
    }


@st.cache_data(ttl=30)
def cargar_vista(nombre_vista: str) -> pd.DataFrame:
    permitidas = {"v_ind1", "v_ind2", "v_ind3", "v_ind4", "v_ind5", "v_ind6", "v_ind7", "v_ind8"}
    if nombre_vista not in permitidas:
        raise ValueError(f"Vista no permitida: {nombre_vista}")
    eng = obtener_engine()
    df = pd.read_sql(text(f"SELECT * FROM dw.{nombre_vista}"), eng)
    for col in df.columns:
        if "fecha" in col and not df[col].empty:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.date
    return df


@st.cache_data(ttl=30)
def cargar_composicion_equipos() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Consulta por separado los dos puentes de equipo (nunca unidos juntos — trampa #7)."""
    eng = obtener_engine()
    df_med = pd.read_sql(
        text(
            """
            SELECT f.fecha, r.nivel AS nivel_riesgo, i.tipo AS tipo_intervencion,
                   m.nombre_completo AS medico, m.especialidad_principal, bem.rol,
                   h.sk_hecho_intervencion
            FROM dw.hecho_intervencion h
            JOIN dw.dim_fecha f ON f.sk_fecha = h.sk_fecha
            JOIN dw.dim_riesgo r ON r.sk_riesgo = h.sk_riesgo
            JOIN dw.dim_intervencion i ON i.sk_intervencion = h.sk_intervencion
            JOIN dw.bridge_equipo_medico bem ON bem.sk_grupo_equipo = h.sk_grupo_equipo
            JOIN dw.dim_medico m ON m.sk_medico = bem.sk_medico
            """
        ),
        eng,
    )
    df_pers = pd.read_sql(
        text(
            """
            SELECT f.fecha, r.nivel AS nivel_riesgo, i.tipo AS tipo_intervencion,
                   ps.nombre_completo AS personal, bep.rol AS funcion,
                   h.sk_hecho_intervencion
            FROM dw.hecho_intervencion h
            JOIN dw.dim_fecha f ON f.sk_fecha = h.sk_fecha
            JOIN dw.dim_riesgo r ON r.sk_riesgo = h.sk_riesgo
            JOIN dw.dim_intervencion i ON i.sk_intervencion = h.sk_intervencion
            JOIN dw.bridge_equipo_personal bep ON bep.sk_grupo_equipo = h.sk_grupo_equipo
            JOIN dw.dim_personal_sanitario ps ON ps.sk_personal = bep.sk_personal
            """
        ),
        eng,
    )
    for df in (df_med, df_pers):
        df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.date
    return df_med, df_pers


@st.cache_data(ttl=30)
def buscar_dimensiones(termino: str) -> dict[str, pd.DataFrame]:
    """Búsqueda en vivo sobre dim_paciente, dim_medico y dim_poliza (clave en la defensa)."""
    eng = obtener_engine()
    patron = f"%{termino.strip()}%"
    with eng.connect() as conn:
        df_pac = pd.read_sql(
            text(
                """
                SELECT sk_paciente, ci_pac, cedula_formateada, nombre_completo, ciudad, estado,
                       region, tipo_sangre, hipertenso, diabetes, tiene_historia, tiene_poliza, eliminado_en_origen
                FROM dw.dim_paciente
                WHERE sk_paciente > 0
                  AND (CAST(ci_pac AS TEXT) ILIKE :p OR nombre_completo ILIKE :p OR ciudad ILIKE :p OR estado ILIKE :p)
                ORDER BY ci_pac DESC
                """
            ),
            conn,
            params={"p": patron},
        )
        df_med = pd.read_sql(
            text(
                """
                SELECT sk_medico, ci_medico, cod_colegio_medico, nombre_completo,
                       especialidad_principal, ciudad, estado, eliminado_en_origen
                FROM dw.dim_medico
                WHERE sk_medico > 0
                  AND (CAST(ci_medico AS TEXT) ILIKE :p OR nombre_completo ILIKE :p OR especialidad_principal ILIKE :p)
                ORDER BY ci_medico DESC
                """
            ),
            conn,
            params={"p": patron},
        )
        df_pol = pd.read_sql(
            text(
                """
                SELECT sk_poliza, cedula, empresa_codigo, empresa_nombre, tipo_poliza,
                       hospitalizacion, cirugia, examenes, monto_cobertura, aprobada, origen, eliminado_en_origen
                FROM dw.dim_poliza
                WHERE sk_poliza > 0
                  AND (CAST(cedula AS TEXT) ILIKE :p OR empresa_codigo ILIKE :p OR empresa_nombre ILIKE :p)
                ORDER BY cedula DESC, tipo_poliza
                """
            ),
            conn,
            params={"p": patron},
        )
    return {"pacientes": df_pac, "medicos": df_med, "polizas": df_pol}


def filtrar_df(
    df: pd.DataFrame,
    filtros: dict,
    col_fecha: str | None = None,
    col_esp: str | None = None,
    col_region: str | None = None,
    col_estado: str | None = None,
    col_aseg: str | None = None,
    col_tsrv: str | None = None,
) -> pd.DataFrame:
    out = df.copy()
    if col_fecha and col_fecha in out.columns:
        out = out[(out[col_fecha] >= filtros["fecha_ini"]) & (out[col_fecha] <= filtros["fecha_fin"])]
    if col_esp and col_esp in out.columns and filtros["especialidades"]:
        out = out[out[col_esp].isin(filtros["especialidades"])]
    if col_region and col_region in out.columns and filtros["regiones"]:
        out = out[out[col_region].isin(filtros["regiones"])]
    if col_estado and col_estado in out.columns and filtros["estados"]:
        out = out[out[col_estado].isin(filtros["estados"])]
    if col_aseg and col_aseg in out.columns and filtros["aseguradoras"]:
        out = out[out[col_aseg].isin(filtros["aseguradoras"])]
    if col_tsrv and col_tsrv in out.columns and filtros["tipos_servicio"]:
        out = out[out[col_tsrv].isin(filtros["tipos_servicio"])]
    return out
