"""Página 2: Diagnósticos y Tratamientos (Indicadores 1, 2 y 3)."""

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

st.title("Diagnósticos y Tratamientos (Indicadores 1, 2 y 3)")

df1 = consultas.filtrar_df(consultas.cargar_vista("v_ind1"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df2 = consultas.filtrar_df(consultas.cargar_vista("v_ind2"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df3 = consultas.filtrar_df(consultas.cargar_vista("v_ind3"), filtros, "fecha_elaboracion", "especialidad_principal", "region_paciente", "estado_paciente")

# Filtros locales complementarios
col_fl1, col_fl2 = st.columns(2)
tipos_diag = sorted(df1["tipo_diagnostico"].dropna().unique().tolist()) if not df1.empty else []
sel_td = col_fl1.multiselect("Filtrar por tipo de diagnóstico (Ind. 1 y 2)", options=tipos_diag)
if sel_td:
    df1 = df1[df1["tipo_diagnostico"].isin(sel_td)]
    df2 = df2[df2["tipo_diagnostico"].isin(sel_td)]

provs = sorted(df3["proveedor_nombre"].dropna().unique().tolist()) if not df3.empty else []
sel_prov = col_fl2.multiselect("Filtrar por proveedor farmacéutico (Ind. 3)", options=provs)
if sel_prov:
    df3 = df3[df3["proveedor_nombre"].isin(sel_prov)]

# -----------------------------------------------------------------------------
# Indicador 1: Costo promedio de diagnóstico por especialidad
# -----------------------------------------------------------------------------
st.subheader("Indicador 1 · Costo promedio de diagnóstico por especialidad")
if not df1.empty:
    g1 = df1.groupby("especialidad_principal", as_index=False).agg(
        costo_total=("costo_diagnostico", "sum"),
        diagnosticos=("cantidad", "sum"),
    )
    g1["costo_promedio"] = g1["costo_total"] / g1["diagnosticos"]
    g1 = g1.sort_values("costo_promedio", ascending=True)
    fig1 = px.bar(
        g1,
        x="costo_promedio",
        y="especialidad_principal",
        orientation="h",
        text=g1["costo_promedio"].apply(lambda v: estilos.fmt_es(v, 2, " Bs.")),
        color="costo_promedio",
        color_continuous_scale=["#6BAED6", "#1B365D"],
        labels={"costo_promedio": "Costo promedio (Bs.)", "especialidad_principal": "Especialidad"},
        hover_data={"diagnosticos": True, "costo_total": ":.2f"},
    )
    fig1.update_traces(textposition="outside")
    fig1.update_coloraxes(showscale=False)
    estilos.aplicar_layout_plotly(fig1, "¿Qué especialidades generan los diagnósticos más costosos?", alto=390)
    st.plotly_chart(fig1, use_container_width=True)
else:
    st.info("Sin registros de diagnósticos para los filtros activos.")

st.markdown("---")

# -----------------------------------------------------------------------------
# Indicador 2: % de pacientes diagnosticados con comorbilidad previa (HTA o diabetes)
# -----------------------------------------------------------------------------
st.subheader("Indicador 2 · Comorbilidad previa (HTA o diabetes) en pacientes diagnosticados")
if not df2.empty:
    pac_unicos = df2.drop_duplicates(subset=["ci_pac"])
    n_tot = len(pac_unicos)
    n_com = int(pac_unicos["tiene_comorbilidad"].sum())
    n_desc = int(pac_unicos["dato_desconocido"].sum())
    n_sin = n_tot - n_com - n_desc

    k1, k2, k3 = st.columns(3)
    k1.metric("Con HTA o Diabetes ('SI')", estilos.fmt_es(n_com * 100.0 / n_tot, 1, " %"), f"{n_com} de {n_tot} pacientes", delta_color="off")
    k2.metric("Sin comorbilidad confirmada", estilos.fmt_es(n_sin * 100.0 / n_tot, 1, " %"), f"{n_sin} pacientes", delta_color="off")
    k3.metric("Con dato 'Desconocido' (aparte)", estilos.fmt_es(n_desc * 100.0 / n_tot, 1, " %"), f"{n_desc} pacientes (no cuentan como SI)", delta_color="off")

    c2_a, c2_b = st.columns([1, 1.4])
    with c2_a:
        dona_df = pd.DataFrame(
            {
                "Condición": ["Con comorbilidad (HTA/Diabetes)", "Sin comorbilidad", "Dato desconocido"],
                "Pacientes": [n_com, n_sin, n_desc],
            }
        )
        fig_dona = px.pie(
            dona_df,
            names="Condición",
            values="Pacientes",
            hole=0.52,
            color="Condición",
            color_discrete_map={
                "Con comorbilidad (HTA/Diabetes)": estilos.PALETA["primario"],
                "Sin comorbilidad": estilos.PALETA["exito"],
                "Dato desconocido": estilos.PALETA["neutro"],
            },
        )
        estilos.aplicar_layout_plotly(fig_dona, "Distribución global de comorbilidad previa", alto=360)
        st.plotly_chart(fig_dona, use_container_width=True)

    with c2_b:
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
                    "% Desconocido": round(desc * 100.0 / tot, 2) if tot else 0.0,
                }
            )
        df_td = pd.DataFrame(filas_t).sort_values("% Comorbilidad", ascending=False)
        fig_td = px.bar(
            df_td,
            x="Tipo de diagnóstico",
            y="% Comorbilidad",
            text=df_td["% Comorbilidad"].apply(lambda v: estilos.fmt_es(v, 1, "%")),
            color_discrete_sequence=[estilos.PALETA["secundario"]],
            hover_data=["Pacientes", "% Desconocido"],
        )
        fig_td.update_traces(textposition="outside")
        fig_td.update_yaxes(range=[0, 108], title="% de pacientes distintos")
        estilos.aplicar_layout_plotly(fig_td, "¿Qué tipos de diagnóstico concentran mayor comorbilidad previa?", alto=360)
        st.plotly_chart(fig_td, use_container_width=True)
else:
    st.info("Sin datos de comorbilidad para los filtros activos.")

st.markdown("---")

# -----------------------------------------------------------------------------
# Indicador 3: Costo de tratamientos asignado por medicina (Top 10 + Treemap)
# -----------------------------------------------------------------------------
st.subheader("Indicador 3 · Costo de tratamientos asignado por medicina (factor ponderado C6)")
if not df3.empty:
    total_asignado = float(df3["costo_asignado"].sum())
    n_presc = int(df3["sk_hecho_tratamiento"].nunique())
    st.caption(
        f"Control de cuadre C6: total asignado por medicinas = **{estilos.fmt_es(total_asignado, 2, ' Bs.')}** "
        f"en **{n_presc}** prescripciones (sin duplicación del costo de tratamiento)."
    )

    g3 = (
        df3.groupby(["medicina", "proveedor_nombre"], as_index=False)["costo_asignado"]
        .sum()
        .sort_values("costo_asignado", ascending=False)
    )
    top10 = g3.head(10).sort_values("costo_asignado", ascending=True)

    c3_a, c3_b = st.columns(2)
    with c3_a:
        fig3 = px.bar(
            top10,
            x="costo_asignado",
            y="medicina",
            orientation="h",
            color="proveedor_nombre",
            text=top10["costo_asignado"].apply(lambda v: estilos.fmt_es(v, 2, " Bs.")),
            color_discrete_sequence=estilos.SECUENCIA_AZULES,
            labels={"costo_asignado": "Costo asignado (Bs.)", "medicina": "Medicina", "proveedor_nombre": "Proveedor"},
        )
        fig3.update_traces(textposition="outside")
        estilos.aplicar_layout_plotly(fig3, "Top 10 medicinas por gasto ponderado de tratamientos", alto=430)
        st.plotly_chart(fig3, use_container_width=True)

    with c3_b:
        fig_tm = px.treemap(
            g3,
            path=["proveedor_nombre", "medicina"],
            values="costo_asignado",
            color="costo_asignado",
            color_continuous_scale=["#9ECAE1", "#1B365D"],
        )
        fig_tm.update_coloraxes(showscale=False)
        estilos.aplicar_layout_plotly(fig_tm, "¿Qué proveedores y medicinas concentran el gasto farmacéutico?", alto=430)
        st.plotly_chart(fig_tm, use_container_width=True)
else:
    st.info("Sin registros de tratamientos para los filtros activos.")
