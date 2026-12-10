"""Estilos institucionales, formato numérico español y barra lateral global del dashboard."""

from __future__ import annotations

import datetime as dt

import streamlit as st

PALETA = {
    "primario": "#1B365D",
    "secundario": "#2B5B84",
    "acento": "#4A90D9",
    "claro": "#DCE8F7",
    "exito": "#0F766E",
    "alerta": "#D97706",
    "peligro": "#DC2626",
    "neutro": "#64748B",
    "fondo": "#F8FAFC",
}

SECUENCIA_AZULES = ["#1B365D", "#2B5B84", "#4A90D9", "#6BAED6", "#9ECAE1", "#0F766E", "#D97706", "#DC2626"]


def fmt_es(valor: float | int | None, decimales: int = 2, sufijo: str = "") -> str:
    """Formatea un número en formato español (1.234,56)."""
    if valor is None:
        return "N/D"
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return "N/D"
    if decimales == 0:
        s = f"{v:,.0f}".replace(",", ".")
    else:
        s = f"{v:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s}{sufijo}"


def configurar_pagina(titulo: str, icono: str = "🏥") -> None:
    st.set_page_config(
        page_title=f"{titulo} · Hospital SanaSalud BI",
        page_icon=icono,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        .main .block-container { padding-top: 1.1rem; padding-bottom: 2rem; }
        .banner-vivo {
            background: linear-gradient(90deg, #1B365D 0%, #2B5B84 100%);
            color: #FFFFFF;
            padding: 0.65rem 1.1rem;
            border-radius: 8px;
            margin-bottom: 1rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 0.9rem;
        }
        .banner-vivo .titulo-hosp { font-weight: 700; font-size: 1.02rem; }
        .banner-vivo .meta-etl { opacity: 0.95; font-family: Consolas, monospace; font-size: 0.84rem; }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #D8E2EE;
            border-left: 4px solid #1B365D;
            border-radius: 8px;
            padding: 0.75rem 0.9rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetric"] label { color: #334155 !important; font-weight: 600 !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_encabezado_vivo(ultima_carga: dict) -> None:
    run_id = ultima_carga.get("run_id", "—")
    modo = ultima_carga.get("modo", "—")
    fin = ultima_carga.get("fin_txt", "—")
    st.markdown(
        f"""
        <div class="banner-vivo">
            <span class="titulo-hosp">Hospital SanaSalud · Cuadro de Mando Integral (BI)</span>
            <span class="meta-etl">Datos en vivo desde el DW · Última carga ETL: #{run_id}, {fin}, {modo}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_barra_lateral(opciones: dict) -> dict:
    """Renderiza filtros globales persistentes en session_state y botones de control."""
    st.sidebar.markdown("### Control de datos en vivo")
    if st.sidebar.button("Actualizar datos", use_container_width=True, type="primary"):
        st.cache_data.clear()
        st.rerun()

    min_f: dt.date = opciones["fecha_min"]
    max_f: dt.date = opciones["fecha_max"]
    cortes_epi: list[dt.date] = opciones["cortes_epi"]
    ultimo_corte = cortes_epi[-1] if cortes_epi else max_f

    defaults = {
        "f_rango": (min_f, max_f),
        "f_especialidades": [],
        "f_regiones": [],
        "f_estados": [],
        "f_aseguradoras": [],
        "f_tipos_servicio": [],
        "f_fecha_corte": opciones["fecha_corte_default"],
        "f_corte_epi": ultimo_corte,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    if st.sidebar.button("Limpiar filtros", use_container_width=True):
        for k, v in defaults.items():
            st.session_state[k] = v
        st.rerun()

    st.sidebar.markdown("---")
    st.sidebar.markdown("### Filtros globales")

    rango = st.sidebar.date_input(
        "Período de análisis",
        value=st.session_state["f_rango"],
        min_value=min_f,
        max_value=max_f,
        key="w_rango",
    )
    if isinstance(rango, tuple) and len(rango) == 2:
        st.session_state["f_rango"] = rango
    else:
        st.session_state["f_rango"] = (min_f, max_f)

    esp = st.sidebar.multiselect(
        "Especialidad",
        options=opciones["especialidades"],
        default=st.session_state["f_especialidades"],
    )
    st.session_state["f_especialidades"] = esp

    reg = st.sidebar.multiselect(
        "Región",
        options=opciones["regiones"],
        default=st.session_state["f_regiones"],
    )
    st.session_state["f_regiones"] = reg

    est = st.sidebar.multiselect(
        "Estado",
        options=opciones["estados"],
        default=st.session_state["f_estados"],
    )
    st.session_state["f_estados"] = est

    aseg = st.sidebar.multiselect(
        "Aseguradora",
        options=opciones["aseguradoras"],
        default=st.session_state["f_aseguradoras"],
    )
    st.session_state["f_aseguradoras"] = aseg

    tsrv = st.sidebar.multiselect(
        "Tipo de servicio",
        options=opciones["tipos_servicio"],
        default=st.session_state["f_tipos_servicio"],
    )
    st.session_state["f_tipos_servicio"] = tsrv

    st.sidebar.markdown("---")
    st.sidebar.markdown("### Parámetros de corte")
    fc = st.sidebar.date_input(
        "Fecha de corte cobranza (Ind. 6)",
        value=st.session_state["f_fecha_corte"],
        min_value=min_f,
        max_value=dt.date(2027, 12, 31),
    )
    st.session_state["f_fecha_corte"] = fc

    idx_corte = cortes_epi.index(st.session_state["f_corte_epi"]) if st.session_state["f_corte_epi"] in cortes_epi else (len(cortes_epi) - 1)
    corte_epi = st.sidebar.selectbox(
        "Corte epidemiológico (Ind. 8)",
        options=cortes_epi,
        index=max(0, idx_corte),
        format_func=lambda d: d.strftime("%d/%m/%Y"),
    )
    st.session_state["f_corte_epi"] = corte_epi

    return {
        "fecha_ini": st.session_state["f_rango"][0],
        "fecha_fin": st.session_state["f_rango"][1],
        "especialidades": esp,
        "regiones": reg,
        "estados": est,
        "aseguradoras": aseg,
        "tipos_servicio": tsrv,
        "fecha_corte": fc,
        "corte_epi": corte_epi,
    }


def aplicar_layout_plotly(fig, titulo: str, alto: int = 420):
    fig.update_layout(
        title=dict(text=titulo, y=0.97, font=dict(size=14, color=PALETA["primario"])),
        height=alto,
        margin=dict(l=20, r=20, t=78, b=30),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        font=dict(family="Segoe UI, Calibri, sans-serif", color="#1E293B", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, title_text=""),
    )
    return fig
