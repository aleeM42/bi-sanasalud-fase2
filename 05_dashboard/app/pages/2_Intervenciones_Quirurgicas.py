"""Página 3: Intervenciones Quirúrgicas y Equipos."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Intervenciones Quirúrgicas", "🏥")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Intervenciones Quirúrgicas")
st.caption("Desempeño económico, tiempos de quirófano por nivel de riesgo y participación de equipos")

df4 = consultas.filtrar_df(consultas.cargar_vista("v_ind4"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")

col_f1, col_f2 = st.columns(2)
tipos_int = sorted(df4["tipo_intervencion"].dropna().unique().tolist()) if not df4.empty else []
sel_ti = col_f1.multiselect("Tipo de intervención", options=tipos_int, placeholder="Todos los tipos")
if sel_ti:
    df4 = df4[df4["tipo_intervencion"].isin(sel_ti)]

areas = sorted(df4["nombre_area"].dropna().unique().tolist()) if not df4.empty else []
sel_ar = col_f2.multiselect("Área hospitalaria", options=areas, placeholder="Todas las áreas")
if sel_ar:
    df4 = df4[df4["nombre_area"].isin(sel_ar)]

if not df4.empty:
    m1, m2, m3, m4 = st.columns(4)
    tot_ep = int(df4["cantidad"].sum())
    c_prom = float(df4["costo"].sum()) / tot_ep
    d_prom = float(df4["duracion_horas"].sum()) / tot_ep
    eg_prom = float((df4["gasto_equipos"] + df4["honorario_equipo"]).sum()) / tot_ep
    m1.metric("Episodios quirúrgicos", estilos.fmt_es(tot_ep, 0))
    m2.metric("Costo promedio", estilos.fmt_es(c_prom, 2, " Bs."))
    m3.metric("Duración promedio", estilos.fmt_es(d_prom, 2, " horas"))
    m4.metric("Egreso promedio (equipos y hon.)", estilos.fmt_es(eg_prom, 2, " Bs."))

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

    g4 = df4.groupby(["nivel_riesgo", "orden_riesgo"], as_index=False).agg(
        costo_sum=("costo", "sum"),
        dur_sum=("duracion_horas", "sum"),
        episodios=("cantidad", "sum"),
    )
    g4["costo_promedio"] = g4["costo_sum"] / g4["episodios"]
    g4["duracion_promedio"] = g4["dur_sum"] / g4["episodios"]
    g4 = g4.sort_values("orden_riesgo")

    max_costo4 = float(g4["costo_promedio"].max() or 100.0)
    max_dur4 = float(g4["duracion_promedio"].max() or 1.0)

    with st.container(border=True):
        estilos.encabezado_grafico(
            "Costo y duración promedio según nivel de riesgo quirúrgico",
            "Relación entre la complejidad de la intervención, el presupuesto y el tiempo de pabellón",
        )
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(
            go.Bar(
                name="Costo promedio (Bs.)",
                x=g4["nivel_riesgo"],
                y=g4["costo_promedio"],
                text=g4["costo_promedio"].apply(lambda v: estilos.fmt_es(v, 2, " Bs.")),
                textposition="inside",
                insidetextanchor="middle",
                textfont=dict(color="#FFFFFF", size=12),
                marker_color=estilos.PALETA["primario"],
                marker_cornerradius=6,
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                name="Duración promedio (horas)",
                x=g4["nivel_riesgo"],
                y=g4["duracion_promedio"],
                mode="lines+markers+text",
                text=g4["duracion_promedio"].apply(lambda v: estilos.fmt_es(v, 2, " h")),
                textposition="top center",
                textfont=dict(color="#9A3412", size=12),
                line=dict(color=estilos.PALETA["alerta"], width=3),
                marker=dict(size=10, color=estilos.PALETA["alerta"], line=dict(width=2, color="#FFFFFF")),
            ),
            secondary_y=True,
        )
        fig.update_yaxes(title_text="Costo promedio (Bs.)", range=[0, max_costo4 * 1.32], secondary_y=False)
        fig.update_yaxes(title_text="Duración promedio (horas)", range=[0, max_dur4 * 1.18], showgrid=False, secondary_y=True)
        estilos.aplicar_layout_plotly(fig, alto=400, mostrar_leyenda=True, margen_bottom=60, leyenda_y=-0.18)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    st.subheader("Composición y participación de equipos en quirófano")
    df_med_eq, df_pers_eq = consultas.cargar_composicion_equipos()
    ep_ids = set(df4["sk_hecho_intervencion"].tolist())
    df_med_eq = df_med_eq[df_med_eq["sk_hecho_intervencion"].isin(ep_ids)]
    df_pers_eq = df_pers_eq[df_pers_eq["sk_hecho_intervencion"].isin(ep_ids)]

    ce1, ce2 = st.columns(2)
    with ce1:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Participación de médicos por rol",
                "Intervenciones lideradas como responsable frente a asistencias",
            )
            gm = df_med_eq.groupby(["medico", "rol"], as_index=False)["sk_hecho_intervencion"].nunique()
            gm.rename(columns={"sk_hecho_intervencion": "Episodios"}, inplace=True)
            fig_m = px.bar(
                gm,
                x="Episodios",
                y="medico",
                color="rol",
                orientation="h",
                color_discrete_map={"Responsable": estilos.PALETA["primario"], "Asistente": estilos.PALETA["acento"]},
                labels={"medico": "", "rol": "Rol"},
            )
            fig_m.update_traces(marker_cornerradius=4)
            estilos.aplicar_layout_plotly(fig_m, alto=380, mostrar_leyenda=True, margen_bottom=64, leyenda_y=-0.18)
            st.plotly_chart(fig_m, use_container_width=True, config={"displayModeBar": False})

    with ce2:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Participación del personal sanitario",
                "Frecuencia de apoyo clínico según función desempeñada",
            )
            gp = df_pers_eq.groupby("funcion", as_index=False)["sk_hecho_intervencion"].nunique().sort_values("sk_hecho_intervencion", ascending=True)
            gp.rename(columns={"sk_hecho_intervencion": "Participaciones"}, inplace=True)
            fig_p = px.bar(
                gp,
                x="Participaciones",
                y="funcion",
                orientation="h",
                color_discrete_sequence=[estilos.PALETA["exito"]],
                labels={"funcion": ""},
            )
            fig_p.update_traces(marker_cornerradius=4)
            estilos.aplicar_layout_plotly(fig_p, alto=380, mostrar_leyenda=False, margen_bottom=34)
            st.plotly_chart(fig_p, use_container_width=True, config={"displayModeBar": False})
else:
    st.info("Sin episodios quirúrgicos para los filtros seleccionados.")
