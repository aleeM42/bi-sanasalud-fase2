"""Página 4: Facturación y Cobranza."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Facturación y Cobranza", "💳")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Facturación y Cobranza")
st.caption("Rentabilidad operativa por especialidad y seguimiento de cartera pendiente")

df5 = consultas.filtrar_df(
    consultas.cargar_vista("v_ind5"),
    filtros,
    col_fecha="fecha_emision",
    col_esp="especialidad_principal",
    col_region="region_paciente",
    col_estado="estado_paciente",
    col_tsrv="tipo_servicio",
)
df6 = consultas.filtrar_df(
    consultas.cargar_vista("v_ind6"),
    filtros,
    col_fecha="fecha_emision",
    col_region="region_paciente",
    col_estado="estado_paciente",
    col_aseg="aseguradora_nombre",
)

# -----------------------------------------------------------------------------
# Sección 1: Relación ingresos–egresos por especialidad y trimestre
# -----------------------------------------------------------------------------
st.subheader("Rentabilidad por especialidad y trimestre")
if not df5.empty:
    ing_t = float(df5["monto_linea"].sum())
    egr_t = float(df5["monto_egreso"].sum())
    rel_t = ing_t / egr_t if egr_t > 0 else 0.0
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ingresos facturados", estilos.fmt_es(ing_t, 2, " Bs."))
    k2.metric("Egresos asociados", estilos.fmt_es(egr_t, 2, " Bs."))
    k3.metric("Margen neto", estilos.fmt_es(ing_t - egr_t, 2, " Bs."))
    k4.metric("Relación ingresos / egresos", estilos.fmt_es(rel_t, 2, "x"))

    st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
    c5_a, c5_b = st.columns(2)
    with c5_a:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Ingresos frente a egresos por especialidad",
                "Comparación directa sobre el mismo conjunto de servicios facturados",
            )
            ge = df5.groupby("especialidad_principal", as_index=False)[["monto_linea", "monto_egreso"]].sum()
            ge["relacion"] = ge["monto_linea"] / ge["monto_egreso"].replace(0, pd.NA)
            ge = ge.sort_values("relacion", ascending=True)
            fig5a = go.Figure()
            fig5a.add_trace(go.Bar(name="Ingresos", x=ge["especialidad_principal"], y=ge["monto_linea"], marker_color=estilos.PALETA["primario"], marker_cornerradius=5))
            fig5a.add_trace(go.Bar(name="Egresos", x=ge["especialidad_principal"], y=ge["monto_egreso"], marker_color=estilos.PALETA["alerta"], marker_cornerradius=5))
            fig5a.update_layout(barmode="group", yaxis_title="Bolívares (Bs.)", xaxis_tickangle=-25)
            estilos.aplicar_layout_plotly(fig5a, alto=390, mostrar_leyenda=True, margen_bottom=94, leyenda_y=-0.34)
            st.plotly_chart(fig5a, use_container_width=True, config={"displayModeBar": False})

    with c5_b:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Evolución trimestral de la relación ingresos / egresos",
                "Valores sobre 1,0x indican operación superavitaria",
            )
            gt = df5.groupby(["anio", "trimestre", "nombre_trimestre"], as_index=False)[["monto_linea", "monto_egreso"]].sum()
            gt = gt.sort_values(["anio", "trimestre"])
            gt["relacion"] = gt["monto_linea"] / gt["monto_egreso"].replace(0, pd.NA)
            min_r = min(0.92, float(gt["relacion"].min() or 1.0) - 0.06)
            max_r = float(gt["relacion"].max() or 1.2) + 0.08
            fig5b = px.line(
                gt,
                x="nombre_trimestre",
                y="relacion",
                markers=True,
                text=gt["relacion"].apply(lambda v: estilos.fmt_es(v, 2, "x")),
                color_discrete_sequence=[estilos.PALETA["primario"]],
                labels={"nombre_trimestre": "", "relacion": "Relación Ingresos / Egresos"},
            )
            fig5b.add_hline(
                y=1.0,
                line_dash="dot",
                line_color=estilos.PALETA["peligro"],
                annotation_text="Equilibrio (1,0x)",
                annotation_position="bottom left",
            )
            fig5b.update_traces(textposition="top center", line=dict(width=2.8), marker=dict(size=8))
            fig5b.update_yaxes(range=[min_r, max_r])
            estilos.aplicar_layout_plotly(fig5b, alto=390, mostrar_leyenda=False, margen_bottom=40)
            st.plotly_chart(fig5b, use_container_width=True, config={"displayModeBar": False})
else:
    st.info("Sin líneas de facturación para los filtros activos.")

st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Sección 2: Cartera pendiente y ciclo de factura
# -----------------------------------------------------------------------------
st.subheader(f"Cartera pendiente y ciclo de cobranza (corte {filtros['fecha_corte'].strftime('%d/%m/%Y')})")

if not df6.empty:
    tipos_cli = sorted(df6["tipo_cliente"].dropna().unique().tolist())
    sel_tc = st.multiselect("Tipo de cliente", options=tipos_cli, placeholder="Todos los clientes")
    if sel_tc:
        df6 = df6[df6["tipo_cliente"].isin(sel_tc)]

    pend = df6[df6["es_pendiente"]].copy()
    pagadas = df6[~df6["es_pendiente"]].copy()
    if not pend.empty:
        pend["antiguedad_dias"] = pend["fecha_emision"].apply(lambda d: (filtros["fecha_corte"] - d).days)
        pend["tramo"] = pd.cut(
            pend["antiguedad_dias"],
            bins=[-99999, 30, 60, 90, 99999],
            labels=["0–30 días", "31–60 días", "61–90 días", "> 90 días"],
        )
        monto_vencido = float(pend[pend["antiguedad_dias"] > 60]["saldo_pendiente"].sum())
        pct_60_global = float((pend["antiguedad_dias"] > 60).sum()) * 100.0 / float(len(pend))
    else:
        monto_vencido = 0.0
        pct_60_global = 0.0

    dias_prom_pago = float(pagadas["dias_emision_pago"].dropna().mean()) if not pagadas.empty and pagadas["dias_emision_pago"].notna().any() else 0.0

    c6k1, c6k2, c6k3, c6k4 = st.columns(4)
    c6k1.metric("Pendientes > 60 días", estilos.fmt_es(pct_60_global, 1, " %"))
    c6k2.metric("Saldo vencido (> 60 días)", estilos.fmt_es(monto_vencido, 2, " Bs."))
    c6k3.metric("Facturas pendientes", estilos.fmt_es(len(pend), 0))
    c6k4.metric("Tiempo medio de cobro", estilos.fmt_es(dias_prom_pago, 1, " días"))

    st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
    col6a, col6b = st.columns(2)
    with col6a:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Morosidad superior a 60 días por tipo de cliente",
                "Porcentaje de facturas pendientes vencidas en particulares frente a aseguradoras",
            )
            if not pend.empty:
                g6 = pend.groupby("tipo_cliente", as_index=False).agg(
                    pend_mas_60=("antiguedad_dias", lambda s: int((s > 60).sum())),
                    pend_total=("nro_factura", "count"),
                    saldo_vencido=("saldo_pendiente", lambda s: float(s[pend.loc[s.index, "antiguedad_dias"] > 60].sum())),
                )
                g6["pct_mas_60"] = g6["pend_mas_60"] * 100.0 / g6["pend_total"]
                fig6 = px.bar(
                    g6,
                    x="tipo_cliente",
                    y="pct_mas_60",
                    text=g6["pct_mas_60"].apply(lambda v: estilos.fmt_es(v, 1, "%")),
                    color="tipo_cliente",
                    color_discrete_map={"Persona": estilos.PALETA["primario"], "Aseguradora": estilos.PALETA["alerta"]},
                    labels={"tipo_cliente": "", "pct_mas_60": "% pendientes > 60 días"},
                    hover_data=["pend_mas_60", "pend_total", "saldo_vencido"],
                )
                fig6.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=6)
                fig6.update_yaxes(range=[0, 110])
                estilos.aplicar_layout_plotly(fig6, alto=350, mostrar_leyenda=False, margen_bottom=34)
                st.plotly_chart(fig6, use_container_width=True, config={"displayModeBar": False})

    with col6b:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Matriz de antigüedad de saldos pendientes",
                "Monto por cobrar distribuido por tramo de días (Bs.)",
            )
            if not pend.empty:
                mat = pd.pivot_table(
                    pend,
                    index="tipo_cliente",
                    columns="tramo",
                    values="saldo_pendiente",
                    aggfunc="sum",
                    fill_value=0.0,
                    observed=False,
                )
                fig_mat = px.imshow(
                    mat,
                    text_auto=".2f",
                    color_continuous_scale=["#EFF6FF", "#93C5FD", "#0071E3"],
                    aspect="auto",
                    labels=dict(x="", y="", color="Saldo (Bs.)"),
                )
                estilos.aplicar_layout_plotly(fig_mat, alto=350, mostrar_leyenda=False, margen_bottom=34)
                st.plotly_chart(fig_mat, use_container_width=True, config={"displayModeBar": False})

    with st.container(border=True):
        estilos.encabezado_grafico(
            "Ciclo de vida de las facturas",
            "Distribución actual de facturas según su etapa de gestión y cobro",
        )
        est_orden = ["Emitida", "Enviada a aseguradora", "Aprobada por aseguradora", "Pagada"]
        emb = df6.groupby("estado_factura", as_index=False).agg(facturas=("nro_factura", "count"), monto=("monto_total", "sum"))
        emb["orden"] = emb["estado_factura"].apply(lambda x: est_orden.index(x) if x in est_orden else 99)
        emb = emb.sort_values("orden")
        fig_emb = px.funnel(
            emb,
            x="facturas",
            y="estado_factura",
            color_discrete_sequence=[estilos.PALETA["primario"]],
            hover_data={"monto": ":.2f"},
            labels={"estado_factura": ""},
        )
        estilos.aplicar_layout_plotly(fig_emb, alto=310, mostrar_leyenda=False, margen_bottom=24)
        st.plotly_chart(fig_emb, use_container_width=True, config={"displayModeBar": False})
else:
    st.info("Sin facturas para los filtros activos.")
