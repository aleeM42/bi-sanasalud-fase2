"""Sistema visual minimalista inspirado en Apple para Hospital SanaSalud."""

from __future__ import annotations

import datetime as dt

import streamlit as st

PALETA = {
    "primario": "#0071E3",      # Apple Blue
    "tinta": "#1D1D1F",         # Apple Ink
    "secundario": "#2E5A88",    # Azul clínico profundo
    "acento": "#5AC8FA",        # Apple Cyan
    "exito": "#0D9488",         # Verde clínico
    "alerta": "#D97706",        # Ámbar suave
    "peligro": "#E11D48",       # Coral clínico
    "neutro": "#86868B",        # Apple Secondary Gray
    "borde": "#E5E5EA",         # Apple Divider
    "fondo": "#F5F5F7",         # Apple Canvas
    "superficie": "#FFFFFF",    # Card Surface
}

SECUENCIA_CLINICA = [
    "#0071E3",
    "#1D4ED8",
    "#0D9488",
    "#5AC8FA",
    "#6366F1",
    "#D97706",
    "#64748B",
    "#E11D48",
]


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
        page_title=f"{titulo} · Hospital SanaSalud",
        page_icon=icono,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """
        <style>
        /* Tipografía y lienzo base estilo macOS / Apple Health */
        html, body, [class*="css"] {
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            color: #1D1D1F;
        }
        [data-testid="stAppViewContainer"] {
            background-color: #F5F5F7;
        }
        [data-testid="stHeader"] {
            background-color: rgba(245, 245, 247, 0.78);
            backdrop-filter: blur(14px);
        }
        [data-testid="stSidebar"] {
            background-color: #FBFBFD;
            border-right: 1px solid #E5E5EA;
        }
        [data-testid="stSidebarNav"] a {
            border-radius: 10px;
            margin: 2px 8px;
            font-size: 0.9rem;
            color: #1D1D1F;
        }
        [data-testid="stSidebarNav"] a[aria-current="page"] {
            background-color: rgba(0, 113, 227, 0.10);
            color: #0071E3;
            font-weight: 600;
        }
        .main .block-container {
            padding-top: 1.2rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }

        /* Títulos con jerarquía limpia */
        h1 {
            font-weight: 700 !important;
            letter-spacing: -0.025em !important;
            color: #1D1D1F !important;
            font-size: 2rem !important;
            margin-bottom: 0.15rem !important;
        }
        h2, h3 {
            font-weight: 600 !important;
            letter-spacing: -0.015em !important;
            color: #1D1D1F !important;
        }

        /* Barra superior sutil tipo glass pill */
        .topbar-apple {
            background: rgba(255, 255, 255, 0.88);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(0, 0, 0, 0.06);
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.03);
            border-radius: 14px;
            padding: 0.7rem 1.15rem;
            margin-bottom: 1.15rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.6rem;
        }
        .topbar-brand {
            display: flex;
            align-items: center;
            gap: 0.6rem;
            font-weight: 650;
            font-size: 0.98rem;
            color: #1D1D1F;
            letter-spacing: -0.01em;
        }
        .topbar-dot {
            width: 9px;
            height: 9px;
            border-radius: 50%;
            background-color: #10B981;
            box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.18);
            display: inline-block;
        }
        .topbar-status {
            background-color: #F2F2F7;
            color: #515154;
            border-radius: 999px;
            padding: 0.28rem 0.8rem;
            font-size: 0.8rem;
            font-weight: 500;
            font-variant-numeric: tabular-nums;
        }

        /* Tarjetas métricas estilo Apple */
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid rgba(0, 0, 0, 0.06);
            border-radius: 16px;
            padding: 1rem 1.1rem;
            box-shadow: 0 2px 12px rgba(0, 0, 0, 0.035);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        div[data-testid="stMetric"]:hover {
            box-shadow: 0 6px 20px rgba(0, 0, 0, 0.06);
        }
        div[data-testid="stMetric"] label {
            color: #6E6E73 !important;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
            letter-spacing: -0.005em !important;
        }
        div[data-testid="stMetricValue"] {
            color: #1D1D1F !important;
            font-weight: 700 !important;
            font-variant-numeric: tabular-nums !important;
            letter-spacing: -0.02em !important;
        }

        /* Tarjetas de gráficos y contenedores con borde */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border: 1px solid rgba(0, 0, 0, 0.06) !important;
            border-radius: 18px !important;
            padding: 0.35rem 0.5rem 0.2rem 0.5rem !important;
            box-shadow: 0 2px 14px rgba(0, 0, 0, 0.035);
        }
        .chart-card-head {
            padding: 0.35rem 0.45rem 0.2rem 0.45rem;
        }
        .chart-card-title {
            font-size: 1.02rem;
            font-weight: 650;
            color: #1D1D1F;
            letter-spacing: -0.015em;
            margin: 0;
            line-height: 1.3;
        }
        .chart-card-sub {
            font-size: 0.82rem;
            color: #6E6E73;
            margin: 0.15rem 0 0 0;
            line-height: 1.35;
        }

        /* Botones refinados Apple */
        button[kind="primary"] {
            background-color: #0071E3 !important;
            border-color: #0071E3 !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            box-shadow: 0 1px 4px rgba(0, 113, 227, 0.22) !important;
        }
        button[kind="primary"]:hover {
            background-color: #0062C4 !important;
            border-color: #0062C4 !important;
        }
        button[kind="secondary"] {
            background-color: #FFFFFF !important;
            border: 1px solid #D2D2D7 !important;
            color: #1D1D1F !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
        }

        /* Pestañas limpias */
        button[data-baseweb="tab"] {
            font-weight: 600 !important;
            color: #6E6E73 !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #0071E3 !important;
        }
        div[data-baseweb="tab-highlight"] {
            background-color: #0071E3 !important;
        }

        /* Divisores suaves */
        hr {
            border-color: #E5E5EA !important;
            margin: 1.35rem 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_encabezado_vivo(ultima_carga: dict) -> None:
    run_id = ultima_carga.get("run_id", "—")
    modo = str(ultima_carga.get("modo", "—")).capitalize()
    fin = ultima_carga.get("fin_txt", "—")
    st.markdown(
        f"""
        <div class="topbar-apple">
            <div class="topbar-brand">
                <span class="topbar-dot"></span>
                <span>Hospital SanaSalud · Analítica Clínica y Financiera</span>
            </div>
            <div class="topbar-status">
                Conexión en vivo · Actualización #{run_id} · {fin} · {modo}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def encabezado_grafico(titulo: str, subtitulo: str = "") -> None:
    """Renderiza el título del gráfico fuera del lienzo Plotly para evitar cualquier solapamiento."""
    sub_html = f"<p class='chart-card-sub'>{subtitulo}</p>" if subtitulo else ""
    st.markdown(
        f"<div class='chart-card-head'><p class='chart-card-title'>{titulo}</p>{sub_html}</div>",
        unsafe_allow_html=True,
    )


def render_barra_lateral(opciones: dict) -> dict:
    """Renderiza filtros globales persistentes en session_state y botones de control."""
    st.sidebar.markdown("#### Datos en vivo")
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
    st.sidebar.markdown("#### Segmentación")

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
        placeholder="Todas las especialidades",
    )
    st.session_state["f_especialidades"] = esp

    reg = st.sidebar.multiselect(
        "Región",
        options=opciones["regiones"],
        default=st.session_state["f_regiones"],
        placeholder="Todas las regiones",
    )
    st.session_state["f_regiones"] = reg

    est = st.sidebar.multiselect(
        "Estado",
        options=opciones["estados"],
        default=st.session_state["f_estados"],
        placeholder="Todos los estados",
    )
    st.session_state["f_estados"] = est

    aseg = st.sidebar.multiselect(
        "Aseguradora",
        options=opciones["aseguradoras"],
        default=st.session_state["f_aseguradoras"],
        placeholder="Todas las aseguradoras",
    )
    st.session_state["f_aseguradoras"] = aseg

    tsrv = st.sidebar.multiselect(
        "Tipo de servicio",
        options=opciones["tipos_servicio"],
        default=st.session_state["f_tipos_servicio"],
        placeholder="Todos los servicios",
    )
    st.session_state["f_tipos_servicio"] = tsrv

    st.sidebar.markdown("---")
    st.sidebar.markdown("#### Cortes de referencia")
    fc = st.sidebar.date_input(
        "Fecha de corte de cobranza",
        value=st.session_state["f_fecha_corte"],
        min_value=min_f,
        max_value=dt.date(2027, 12, 31),
    )
    st.session_state["f_fecha_corte"] = fc

    idx_corte = cortes_epi.index(st.session_state["f_corte_epi"]) if st.session_state["f_corte_epi"] in cortes_epi else (len(cortes_epi) - 1)
    corte_epi = st.sidebar.selectbox(
        "Corte epidemiológico",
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


def aplicar_layout_plotly(
    fig,
    alto: int = 380,
    mostrar_leyenda: bool = True,
    margen_bottom: int = 62,
    leyenda_y: float = -0.22,
):
    """Aplica estilo Apple minimalista a Plotly con leyenda abajo para cero solapamientos."""
    layout_kwargs = dict(
        title=None,
        height=alto,
        margin=dict(l=18, r=22, t=18, b=margen_bottom if mostrar_leyenda else 28),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FAFAFC",
        font=dict(
            family='-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif',
            color="#1D1D1F",
            size=12,
        ),
        showlegend=mostrar_leyenda,
        hoverlabel=dict(bgcolor="#1D1D1F", font_color="#FFFFFF", font_size=12),
    )
    if mostrar_leyenda:
        layout_kwargs["legend"] = dict(
            orientation="h",
            yanchor="top",
            y=leyenda_y,
            xanchor="center",
            x=0.5,
            title_text="",
            bgcolor="rgba(255,255,255,0)",
            font=dict(size=11.5, color="#515154"),
        )
    fig.update_layout(**layout_kwargs)
    fig.update_xaxes(showgrid=False, linecolor="#E5E5EA", tickfont=dict(color="#515154", size=11))
    fig.update_yaxes(gridcolor="#EFEFF4", zerolinecolor="#E5E5EA", tickfont=dict(color="#515154", size=11))
    return fig
