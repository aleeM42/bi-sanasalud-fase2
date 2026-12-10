"""Página 2: Diagnósticos y Tratamientos."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Diagnósticos y Tratamientos", "🩺")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Diagnósticos y Tratamientos")
st.caption("Análisis de costos diagnósticos, antecedentes clínicos crónicos y consumo terapéutico")

df1 = consultas.filtrar_df(consultas.cargar_vista("v_ind1"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df2 = consultas.filtrar_df(consultas.cargar_vista("v_ind2"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df3 = consultas.filtrar_df(consultas.cargar_vista("v_ind3"), filtros, "fecha_elaboracion", "especialidad_principal", "region_paciente", "estado_paciente")

col_fl1, col_fl2 = st.columns(2)
tipos_diag = sorted(df1["tipo_diagnostico"].dropna().unique().tolist()) if not df1.empty else []
sel_td = col_fl1.multiselect("Tipo de diagnóstico", options=tipos_diag, placeholder="Todos los tipos")
if sel_td:
    df1 = df1[df1["tipo_diagnostico"].isin(sel_td)]
    df2 = df2[df2["tipo_diagnostico"].isin(sel_td)]

provs = sorted(df3["proveedor_nombre"].dropna().unique().tolist()) if not df3.empty else []
sel_prov = col_fl2.multiselect("Proveedor farmacéutico", options=provs, placeholder="Todos los proveedores")
if sel_prov:
    df3 = df3[df3["proveedor_nombre"].isin(sel_prov)]

# -----------------------------------------------------------------------------
# Sección 1: Costo promedio de diagnóstico por especialidad
# -----------------------------------------------------------------------------
with st.container(border=True):
    estilos.encabezado_grafico(
        "Costo promedio de diagnóstico por especialidad",
        "¿Qué especialidades generan los estudios y valoraciones diagnósticas más costosas?",
    )
    if not df1.empty:
        g1 = df1.groupby("especialidad_principal", as_index=False).agg(
            costo_total=("costo_diagnostico", "sum"),
            diagnosticos=("cantidad", "sum"),
        )
        g1["costo_promedio"] = g1["costo_total"] / g1["diagnosticos"]
        g1 = g1.sort_values("costo_promedio", ascending=True)
        max_c1 = float(g1["costo_promedio"].max() or 10.0)
        fig1 = px.bar(
            g1,
            x="costo_promedio",
            y="especialidad_principal",
            orientation="h",
            text=g1["costo_promedio"].apply(lambda v: estilos.fmt_es(v, 2, " Bs.")),
            color="costo_promedio",
            color_continuous_scale=["#93C5FD", "#0071E3", "#1E3A8A"],
            labels={"costo_promedio": "Costo promedio (Bs.)", "especialidad_principal": ""},
            hover_data={"diagnosticos": True, "costo_total": ":.2f"},
        )
        fig1.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=6)
        fig1.update_xaxes(range=[0, max_c1 * 1.18])
        fig1.update_coloraxes(showscale=False)
        estilos.aplicar_layout_plotly(fig1, alto=360, mostrar_leyenda=False, margen_bottom=32)
        st.plotly_chart(fig1, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Sin registros de diagnósticos para los filtros activos.")

st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Sección 2: Comorbilidad previa (HTA o diabetes)
# -----------------------------------------------------------------------------
st.subheader("Prevalencia de comorbilidad previa (Hipertensión o Diabetes)")
if not df2.empty:
    pac_unicos = df2.drop_duplicates(subset=["ci_pac"])
    n_tot = len(pac_unicos)
    n_com = int(pac_unicos["tiene_comorbilidad"].sum())
    n_desc = int(pac_unicos["dato_desconocido"].sum())
    n_sin = n_tot - n_com - n_desc

    k1, k2, k3 = st.columns(3)
    k1.metric("Con HTA o diabetes confirmada", estilos.fmt_es(n_com * 100.0 / n_tot, 1, " %"), f"{n_com} de {n_tot} pacientes", delta_color="off")
    k2.metric("Sin comorbilidad previa", estilos.fmt_es(n_sin * 100.0 / n_tot, 1, " %"), f"{n_sin} pacientes", delta_color="off")
    k3.metric("Sin antecedente registrado", estilos.fmt_es(n_desc * 100.0 / n_tot, 1, " %"), f"{n_desc} pacientes (excluidos de positivos)", delta_color="off")

    c2_a, c2_b = st.columns([1, 1.35])
    with c2_a:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Distribución de pacientes por antecedente",
                "Proporción sobre pacientes únicos diagnosticados",
            )
            dona_df = pd.DataFrame(
                {
                    "Condición": ["Con comorbilidad", "Sin comorbilidad", "Sin registro"],
                    "Pacientes": [n_com, n_sin, n_desc],
                }
            )
            fig_dona = px.pie(
                dona_df,
                names="Condición",
                values="Pacientes",
                hole=0.58,
                color="Condición",
                color_discrete_map={
                    "Con comorbilidad": estilos.PALETA["primario"],
                    "Sin comorbilidad": estilos.PALETA["exito"],
                    "Sin registro": estilos.PALETA["neutro"],
                },
            )
            fig_dona.update_traces(textposition="inside", textinfo="percent")
            estilos.aplicar_layout_plotly(fig_dona, alto=360, mostrar_leyenda=True, margen_bottom=76, leyenda_y=-0.04)
            st.plotly_chart(fig_dona, use_container_width=True, config={"displayModeBar": False})

    with c2_b:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Comorbilidad por tipo de diagnóstico",
                "Porcentaje de pacientes con hipertensión o diabetes según categoría",
            )
            filas_t = []
            for td, grp in df2.groupby("tipo_diagnostico"):
                u = grp.drop_duplicates(subset=["ci_pac"])
                tot = len(u)
                com = int(u["tiene_comorbilidad"].sum())
                desc = int(u["dato_desconocido"].sum())
                filas_t.append(
                    {
                        "Tipo de diagnóstico": td,
                        "Pacientes": tot,
                        "% Comorbilidad": round(com * 100.0 / tot, 2) if tot else 0.0,
                        "% Sin registro": round(desc * 100.0 / tot, 2) if tot else 0.0,
                    }
                )
            df_td = pd.DataFrame(filas_t).sort_values("% Comorbilidad", ascending=False)
            fig_td = px.bar(
                df_td,
                x="Tipo de diagnóstico",
                y="% Comorbilidad",
                text=df_td["% Comorbilidad"].apply(lambda v: estilos.fmt_es(v, 1, "%")),
                color_discrete_sequence=[estilos.PALETA["primario"]],
                hover_data=["Pacientes", "% Sin registro"],
            )
            fig_td.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=6)
            fig_td.update_yaxes(range=[0, 108], title="% de pacientes")
            fig_td.update_xaxes(title="")
            estilos.aplicar_layout_plotly(fig_td, alto=360, mostrar_leyenda=False, margen_bottom=34)
            st.plotly_chart(fig_td, use_container_width=True, config={"displayModeBar": False})
else:
    st.info("Sin datos de comorbilidad para los filtros activos.")

st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Sección 3: Costo de tratamientos asignado por medicina (Top 10 + Treemap)
# -----------------------------------------------------------------------------
st.subheader("Distribución del gasto terapéutico por medicina y proveedor")
if not df3.empty:
    total_asignado = float(df3["costo_asignado"].sum())
    n_presc = int(df3["sk_hecho_tratamiento"].nunique())
    st.caption(
        f"Gasto total en tratamientos: **{estilos.fmt_es(total_asignado, 2, ' Bs.')}** "
        f"distribuidos en **{n_presc}** prescripciones clínicas según el peso de cada fármaco."
    )

    g3 = (
        df3.groupby(["medicina", "proveedor_nombre"], as_index=False)["costo_asignado"]
        .sum()
        .sort_values("costo_asignado", ascending=False)
    )
    top10 = g3.head(10).sort_values("costo_asignado", ascending=True)
    max_g3 = float(top10["costo_asignado"].max() or 10.0)

    c3_a, c3_b = st.columns([1.15, 1])
    with c3_a:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Top 10 medicinas por gasto terapéutico",
                "Importe ponderado acumulado por fármaco (Bs.)",
            )
            fig3 = px.bar(
                top10,
                x="costo_asignado",
                y="medicina",
                orientation="h",
                color="proveedor_nombre",
                text=top10["costo_asignado"].apply(lambda v: estilos.fmt_es(v, 2, " Bs.")),
                color_discrete_sequence=estilos.SECUENCIA_CLINICA,
                labels={"costo_asignado": "Costo asignado (Bs.)", "medicina": "", "proveedor_nombre": "Proveedor"},
            )
            fig3.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=5)
            fig3.update_xaxes(range=[0, max_g3 * 1.24])
            estilos.aplicar_layout_plotly(fig3, alto=420, mostrar_leyenda=True, margen_bottom=96, leyenda_y=-0.22)
            st.plotly_chart(fig3, use_container_width=True, config={"displayModeBar": False})

    with c3_b:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Concentración por proveedor farmacéutico",
                "Mapa jerárquico de gasto por laboratorio y medicamento",
            )
            fig_tm = px.treemap(
                g3,
                path=["proveedor_nombre", "medicina"],
                values="costo_asignado",
                color="costo_asignado",
                color_continuous_scale=["#DBEAFE", "#0071E3", "#1E3A8A"],
            )
            fig_tm.update_coloraxes(showscale=False)
            estilos.aplicar_layout_plotly(fig_tm, alto=420, mostrar_leyenda=False, margen_bottom=16)
            st.plotly_chart(fig_tm, use_container_width=True, config={"displayModeBar": False})
else:
    st.info("Sin registros de tratamientos para los filtros activos.")
