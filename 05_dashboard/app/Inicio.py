"""Página principal del Portal Analítico: Resumen Ejecutivo de Hospital SanaSalud."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import consultas
import estilos

estilos.configurar_pagina("Resumen Ejecutivo")
ultima = consultas.obtener_ultima_carga_etl()
estilos.render_encabezado_vivo(ultima)
opciones = consultas.obtener_opciones_filtros()
filtros = estilos.render_barra_lateral(opciones)

st.title("Resumen Ejecutivo")
st.caption(
    f"Período: {filtros['fecha_ini'].strftime('%d/%m/%Y')} al {filtros['fecha_fin'].strftime('%d/%m/%Y')} · "
    f"Corte de cobranza: {filtros['fecha_corte'].strftime('%d/%m/%Y')} · "
    f"Corte epidemiológico: {filtros['corte_epi'].strftime('%d/%m/%Y')}"
)

df1 = consultas.filtrar_df(consultas.cargar_vista("v_ind1"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df2 = consultas.filtrar_df(consultas.cargar_vista("v_ind2"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df3 = consultas.filtrar_df(consultas.cargar_vista("v_ind3"), filtros, "fecha_elaboracion", "especialidad_principal", "region_paciente", "estado_paciente")
df4 = consultas.filtrar_df(consultas.cargar_vista("v_ind4"), filtros, "fecha", "especialidad_principal", "region_paciente", "estado_paciente")
df5 = consultas.filtrar_df(consultas.cargar_vista("v_ind5"), filtros, "fecha_emision", "especialidad_principal", "region_paciente", "estado_paciente", col_tsrv="tipo_servicio")
df6 = consultas.filtrar_df(consultas.cargar_vista("v_ind6"), filtros, "fecha_emision", col_region="region_paciente", col_estado="estado_paciente", col_aseg="aseguradora_nombre")
df7 = consultas.filtrar_df(consultas.cargar_vista("v_ind7"), filtros, "fecha_emision", "especialidad_principal", "region_paciente", "estado_paciente", col_aseg="empresa_nombre")
df8_all = consultas.cargar_vista("v_ind8")
df8 = consultas.filtrar_df(df8_all[df8_all["fecha_corte"] == filtros["corte_epi"]], filtros, col_region="region", col_estado="nombre_estado")


def _delta_semestres(df: pd.DataFrame, col_num: str, col_den: str | None = None, pct: bool = False) -> str | None:
    if df.empty or "semestre" not in df.columns:
        return None
    s1 = df[df["semestre"] == 1]
    s2 = df[df["semestre"] == 2]
    if s1.empty or s2.empty:
        return None
    if col_den:
        d1, d2 = float(s1[col_den].sum()), float(s2[col_den].sum())
        if d1 == 0 or d2 == 0:
            return None
        v1 = float(s1[col_num].sum()) / d1 * (100.0 if pct else 1.0)
        v2 = float(s2[col_num].sum()) / d2 * (100.0 if pct else 1.0)
    else:
        v1, v2 = float(s1[col_num].sum()), float(s2[col_num].sum())
    if v1 == 0:
        return None
    diff_pct = (v2 - v1) / abs(v1) * 100.0
    signo = "+" if diff_pct >= 0 else ""
    return f"{signo}{estilos.fmt_es(diff_pct, 1, '%')} vs 1.er semestre"


kpi1 = float(df1["costo_diagnostico"].sum()) / float(df1["cantidad"].sum()) if not df1.empty and df1["cantidad"].sum() > 0 else 0.0
pac_tot2 = df2["ci_pac"].nunique() if not df2.empty else 0
pac_com2 = df2[df2["tiene_comorbilidad"]]["ci_pac"].nunique() if not df2.empty else 0
kpi2 = (pac_com2 * 100.0 / pac_tot2) if pac_tot2 > 0 else 0.0
kpi3 = float(df3["costo_asignado"].sum()) if not df3.empty else 0.0
n_presc = int(df3["sk_hecho_tratamiento"].nunique()) if not df3.empty else 0
kpi4_costo = float(df4["costo"].sum()) / float(df4["cantidad"].sum()) if not df4.empty and df4["cantidad"].sum() > 0 else 0.0
kpi4_dur = float(df4["duracion_horas"].sum()) / float(df4["cantidad"].sum()) if not df4.empty and df4["cantidad"].sum() > 0 else 0.0
ing5 = float(df5["monto_linea"].sum()) if not df5.empty else 0.0
egr5 = float(df5["monto_egreso"].sum()) if not df5.empty else 0.0
kpi5 = (ing5 / egr5) if egr5 > 0 else 0.0

pend6 = df6[df6["es_pendiente"]].copy() if not df6.empty else pd.DataFrame()
if not pend6.empty:
    pend6["antiguedad"] = pend6["fecha_emision"].apply(lambda d: (filtros["fecha_corte"] - d).days)
    kpi6 = float((pend6["antiguedad"] > 60).sum()) * 100.0 / float(len(pend6))
else:
    kpi6 = 0.0

kpi7 = (float(df7["tiene_cobertura_efectiva"].sum()) * 100.0 / float(df7["linea_base"].sum())) if not df7.empty and df7["linea_base"].sum() > 0 else 0.0
if not df8.empty:
    est_epi = df8.groupby(["nombre_estado", "poblacion"], as_index=False)["casos_alarma"].sum()
    pob_tot8 = float(est_epi["poblacion"].dropna().sum())
    alarma_tot8 = float(est_epi["casos_alarma"].sum())
    kpi8 = (alarma_tot8 * 100000.0 / pob_tot8) if pob_tot8 > 0 else 0.0
else:
    kpi8 = 0.0
    alarma_tot8 = 0.0

# --- Fila 1: Indicadores clínicos ---
r1 = st.columns(4)
r1[0].metric(
    "Costo promedio de diagnóstico",
    estilos.fmt_es(kpi1, 2, " Bs."),
    delta=_delta_semestres(df1, "costo_diagnostico", "cantidad"),
    help="Fórmula: suma del costo de diagnósticos dividida entre el total de diagnósticos realizados.",
)
r1[1].metric(
    "Comorbilidad previa (HTA / Diabetes)",
    estilos.fmt_es(kpi2, 1, " %"),
    delta=f"{pac_com2} de {pac_tot2} pacientes",
    delta_color="off",
    help="Fórmula: pacientes diagnosticados con hipertensión o diabetes confirmada entre total de pacientes diagnosticados × 100.",
)
r1[2].metric(
    "Gasto total en tratamientos",
    estilos.fmt_es(kpi3, 2, " Bs."),
    delta=f"{n_presc} prescripciones",
    delta_color="off",
    help="Fórmula: suma del costo de tratamientos ponderado por la participación de cada medicamento en su protocolo.",
)
r1[3].metric(
    "Costo promedio de intervención",
    estilos.fmt_es(kpi4_costo, 2, " Bs."),
    delta=f"{estilos.fmt_es(kpi4_dur, 2, ' h')} prom. ({int(df4['cantidad'].sum()) if not df4.empty else 0} cirugías)",
    delta_color="off",
    help="Fórmula: costo y duración promedio por episodio quirúrgico.",
)

# --- Fila 2: Indicadores financieros, pólizas y salud pública ---
r2 = st.columns(4)
r2[0].metric(
    "Relación ingresos / egresos",
    estilos.fmt_es(kpi5, 2, "x"),
    delta=_delta_semestres(df5, "monto_linea", "monto_egreso"),
    help="Fórmula: ingresos facturados entre egresos operativos asociados sobre el mismo conjunto de servicios.",
)
r2[1].metric(
    "Cartera pendiente > 60 días",
    estilos.fmt_es(kpi6, 1, " %"),
    delta=f"{len(pend6)} facturas pendientes",
    delta_color="off",
    help="Fórmula: facturas pendientes con más de 60 días desde su emisión respecto al total de facturas pendientes al corte.",
)
r2[2].metric(
    "Cobertura quirúrgica efectiva",
    estilos.fmt_es(kpi7, 1, " %"),
    delta=f"{int(df7['linea_base'].sum()) if not df7.empty else 0} servicios evaluados",
    delta_color="off",
    help="Fórmula: servicios quirúrgicos con póliza aprobada y cobertura de cirugía activa entre el total de servicios de asegurados × 100.",
)
r2[3].metric(
    "Tasa de alarma epidemiológica",
    estilos.fmt_es(kpi8, 2, " /100k"),
    delta=f"{int(alarma_tot8)} casos en alerta",
    delta_color="off",
    help="Fórmula: casos en situación de alarma en el corte seleccionado entre población total × 100.000 habitantes.",
)

st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)

# --- 2 Gráficos ejecutivos en tarjetas limpias ---
col_g1, col_g2 = st.columns(2)

with col_g1:
    with st.container(border=True):
        estilos.encabezado_grafico(
            "Balance financiero por especialidad",
            "Comparación directa entre ingresos facturados y egresos operativos (Bs.)",
        )
        if not df5.empty:
            g_esp = (
                df5.groupby("especialidad_principal", as_index=False)[["monto_linea", "monto_egreso"]]
                .sum()
                .sort_values("monto_linea", ascending=False)
            )
            fig1 = go.Figure()
            fig1.add_trace(
                go.Bar(
                    name="Ingresos",
                    x=g_esp["especialidad_principal"],
                    y=g_esp["monto_linea"],
                    marker_color=estilos.PALETA["primario"],
                    marker_cornerradius=5,
                )
            )
            fig1.add_trace(
                go.Bar(
                    name="Egresos",
                    x=g_esp["especialidad_principal"],
                    y=g_esp["monto_egreso"],
                    marker_color=estilos.PALETA["acento"],
                    marker_cornerradius=5,
                )
            )
            fig1.update_layout(barmode="group", yaxis_title="Bolívares (Bs.)", xaxis_tickangle=-25)
            estilos.aplicar_layout_plotly(fig1, alto=380, mostrar_leyenda=True, margen_bottom=92, leyenda_y=-0.34)
            st.plotly_chart(fig1, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Sin datos de facturación para los filtros seleccionados.")

with col_g2:
    with st.container(border=True):
        estilos.encabezado_grafico(
            "Evolución mensual de ingresos, egresos y margen",
            "Tendencia operativa del hospital durante el período seleccionado",
        )
        if not df5.empty:
            g_mes = (
                df5.groupby("anio_mes", as_index=False)[["monto_linea", "monto_egreso", "margen"]]
                .sum()
                .sort_values("anio_mes")
            )
            fig2 = px.line(
                g_mes,
                x="anio_mes",
                y=["monto_linea", "monto_egreso", "margen"],
                markers=True,
                color_discrete_map={
                    "monto_linea": estilos.PALETA["primario"],
                    "monto_egreso": estilos.PALETA["alerta"],
                    "margen": estilos.PALETA["exito"],
                },
                labels={"anio_mes": "Mes", "value": "Bolívares (Bs.)", "variable": ""},
            )
            fig2.update_traces(line=dict(width=2.6), marker=dict(size=7))
            nombres_tr = {"monto_linea": "Ingresos", "monto_egreso": "Egresos", "margen": "Margen neto"}
            fig2.for_each_trace(lambda t: t.update(name=nombres_tr.get(t.name, t.name)))
            estilos.aplicar_layout_plotly(fig2, alto=380, mostrar_leyenda=True, margen_bottom=72, leyenda_y=-0.22)
            st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Sin datos mensuales para los filtros seleccionados.")
