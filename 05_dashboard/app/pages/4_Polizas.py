"""Página 5: Pólizas de Seguro (Indicador 7 — C10)."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Pólizas y Aseguradoras", "🛡️")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Pólizas de Seguro y Cobertura Quirúrgica (Indicador 7)")

df7 = consultas.filtrar_df(
    consultas.cargar_vista("v_ind7"),
    filtros,
    col_fecha="fecha_emision",
    col_esp="especialidad_principal",
    col_region="region_paciente",
    col_estado="estado_paciente",
    col_aseg="empresa_nombre",
)

tipos_pol = sorted(df7["tipo_poliza"].dropna().unique().tolist()) if not df7.empty else []
sel_tp = st.multiselect("Filtrar por tipo de póliza (Ind. 7)", options=tipos_pol)
if sel_tp:
    df7 = df7[df7["tipo_poliza"].isin(sel_tp)]

if not df7.empty:
    tot_base = int(df7["linea_base"].sum())
    tot_cub = int(df7["tiene_cobertura_efectiva"].sum())
    tasa_global = tot_cub * 100.0 / tot_base if tot_base else 0.0
    monto_aseg_total = float(df7["monto_facturado_aseguradora"].sum())

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Tasa de cobertura efectiva", estilos.fmt_es(tasa_global, 1, " %"))
    k2.metric("Líneas con cirugía aprobada", estilos.fmt_es(tot_cub, 0))
    k3.metric("Líneas base de intervención", estilos.fmt_es(tot_base, 0))
    k4.metric("Monto facturado a aseguradoras (KPI aparte)", estilos.fmt_es(monto_aseg_total, 2, " Bs."))

    g7 = df7.groupby(["empresa_codigo", "empresa_nombre"], as_index=False).agg(
        lineas_cubiertas=("tiene_cobertura_efectiva", "sum"),
        lineas_base=("linea_base", "sum"),
        monto_facturado_aseg=("monto_facturado_aseguradora", "sum"),
    )
    g7["tasa_cobertura_pct"] = g7["lineas_cubiertas"] * 100.0 / g7["lineas_base"]
    g7 = g7.sort_values("tasa_cobertura_pct", ascending=True)

    fig7 = px.bar(
        g7,
        x="tasa_cobertura_pct",
        y="empresa_nombre",
        orientation="h",
        text=g7["tasa_cobertura_pct"].apply(lambda v: estilos.fmt_es(v, 1, "%")),
        color="tasa_cobertura_pct",
        color_continuous_scale=["#9ECAE1", "#1B365D"],
        labels={"tasa_cobertura_pct": "Tasa de cobertura quirúrgica efectiva (%)", "empresa_nombre": "Aseguradora"},
        hover_data=["lineas_cubiertas", "lineas_base", "monto_facturado_aseg"],
    )
    fig7.update_traces(textposition="outside")
    fig7.update_xaxes(range=[0, 115])
    fig7.update_coloraxes(showscale=False)
    estilos.aplicar_layout_plotly(fig7, "¿Qué aseguradoras ofrecen mayor cobertura quirúrgica efectiva?", alto=410)
    st.plotly_chart(fig7, use_container_width=True)

    st.subheader("Detalle por aseguradora (misma unidad en razón + KPI financiero separado)")
    tabla = g7.sort_values("tasa_cobertura_pct", ascending=False).copy()
    tabla["Tasa efectiva (%)"] = tabla["tasa_cobertura_pct"].apply(lambda v: estilos.fmt_es(v, 2, "%"))
    tabla["Facturado a aseguradora (Bs.)"] = tabla["monto_facturado_aseg"].apply(lambda v: estilos.fmt_es(v, 2))
    st.dataframe(
        tabla[["empresa_codigo", "empresa_nombre", "lineas_cubiertas", "lineas_base", "Tasa efectiva (%)", "Facturado a aseguradora (Bs.)"]].rename(
            columns={
                "empresa_codigo": "Código",
                "empresa_nombre": "Aseguradora",
                "lineas_cubiertas": "Líneas cubiertas",
                "lineas_base": "Líneas base",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("Sin líneas de intervención asociadas a pólizas para los filtros activos.")
