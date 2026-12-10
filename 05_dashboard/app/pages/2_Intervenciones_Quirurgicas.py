"""Página 3: Intervenciones Quirúrgicas (Indicador 4 + Composición de equipos)."""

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

st.title("Intervenciones Quirúrgicas (Indicador 4 y Equipos)")

df4 = consultas.filtrar_df(consultas.cargar_vista("v_ind4"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")

col_f1, col_f2 = st.columns(2)
tipos_int = sorted(df4["tipo_intervencion"].dropna().unique().tolist()) if not df4.empty else []
sel_ti = col_f1.multiselect("Tipo de intervención", options=tipos_int)
if sel_ti:
    df4 = df4[df4["tipo_intervencion"].isin(sel_ti)]

areas = sorted(df4["nombre_area"].dropna().unique().tolist()) if not df4.empty else []
sel_ar = col_f2.multiselect("Área hospitalaria", options=areas)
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
    m4.metric("Egreso promedio (equipos + hon.)", estilos.fmt_es(eg_prom, 2, " Bs."))

    g4 = df4.groupby(["nivel_riesgo", "orden_riesgo"], as_index=False).agg(
        costo_sum=("costo", "sum"),
        dur_sum=("duracion_horas", "sum"),
        episodios=("cantidad", "sum"),
    )
    g4["costo_promedio"] = g4["costo_sum"] / g4["episodios"]
    g4["duracion_promedio"] = g4["dur_sum"] / g4["episodios"]
    g4 = g4.sort_values("orden_riesgo")

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            name="Costo promedio (Bs.)",
            x=g4["nivel_riesgo"],
            y=g4["costo_promedio"],
            text=g4["costo_promedio"].apply(lambda v: estilos.fmt_es(v, 2, " Bs.")),
            textposition="outside",
            marker_color=estilos.PALETA["primario"],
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
            line=dict(color=estilos.PALETA["alerta"], width=3),
            marker=dict(size=10),
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Costo promedio (Bs.)", secondary_y=False)
    fig.update_yaxes(title_text="Duración promedio (horas)", secondary_y=True)
    estilos.aplicar_layout_plotly(fig, "¿Las intervenciones de mayor riesgo cuestan y duran más?", alto=430)
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")
    st.subheader("Composición de equipos quirúrgicos (consultas independientes por puente)")
    df_med_eq, df_pers_eq = consultas.cargar_composicion_equipos()
    ep_ids = set(df4["sk_hecho_intervencion"].tolist())
    df_med_eq = df_med_eq[df_med_eq["sk_hecho_intervencion"].isin(ep_ids)]
    df_pers_eq = df_pers_eq[df_pers_eq["sk_hecho_intervencion"].isin(ep_ids)]

    ce1, ce2 = st.columns(2)
    with ce1:
        gm = df_med_eq.groupby(["medico", "rol"], as_index=False)["sk_hecho_intervencion"].nunique()
        gm.rename(columns={"sk_hecho_intervencion": "Episodios"}, inplace=True)
        fig_m = px.bar(
            gm,
            x="Episodios",
            y="medico",
            color="rol",
            orientation="h",
            color_discrete_map={"Responsable": estilos.PALETA["primario"], "Asistente": estilos.PALETA["acento"]},
            labels={"medico": "Médico", "rol": "Rol en equipo"},
        )
        estilos.aplicar_layout_plotly(fig_m, "Participación de médicos (Responsable vs Asistente)", alto=380)
        st.plotly_chart(fig_m, use_container_width=True)

    with ce2:
        gp = df_pers_eq.groupby("funcion", as_index=False)["sk_hecho_intervencion"].nunique().sort_values("sk_hecho_intervencion", ascending=True)
        gp.rename(columns={"sk_hecho_intervencion": "Participaciones"}, inplace=True)
        fig_p = px.bar(
            gp,
            x="Participaciones",
            y="funcion",
            orientation="h",
            color_discrete_sequence=[estilos.PALETA["exito"]],
            labels={"funcion": "Función del personal sanitario"},
        )
        estilos.aplicar_layout_plotly(fig_p, "Participación del personal sanitario por función", alto=380)
        st.plotly_chart(fig_p, use_container_width=True)
else:
    st.info("Sin episodios quirúrgicos para los filtros seleccionados.")
