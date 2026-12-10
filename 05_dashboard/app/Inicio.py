"""Página principal del Dashboard: Resumen Ejecutivo (8 KPIs + 2 gráficos clave)."""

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

st.title("Resumen Ejecutivo — Hospital SanaSalud")
st.caption(
    f"Período activo: {filtros['fecha_ini'].strftime('%d/%m/%Y')} al {filtros['fecha_fin'].strftime('%d/%m/%Y')} · "
    f"Corte cobranza: {filtros['fecha_corte'].strftime('%d/%m/%Y')} · "
    f"Corte epidemiológico: {filtros['corte_epi'].strftime('%d/%m/%Y')}"
)

# Cargar vistas filtradas en grano fino (nunca promediar ratios precalculados)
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
    return f"{signo}{estilos.fmt_es(diff_pct, 1, '%')} S2 vs S1"


# --- Cálculo de los 8 KPIs ---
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

# --- Fila 1 de KPIs (Ind. 1–4) ---
r1 = st.columns(4)
r1[0].metric(
    "Ind. 1 · Costo prom. diagnóstico",
    estilos.fmt_es(kpi1, 2, " Bs."),
    delta=_delta_semestres(df1, "costo_diagnostico", "cantidad"),
    help="Fórmula: Σ costo_diagnostico ÷ Σ cantidad (hecho_diagnostico).",
)
r1[1].metric(
    "Ind. 2 · Comorbilidad previa",
    estilos.fmt_es(kpi2, 1, " %"),
    delta=f"{pac_com2} de {pac_tot2} pacientes",
    delta_color="off",
    help="Fórmula: pacientes distintos con HTA o diabetes='SI' ÷ pacientes distintos diagnosticados × 100.",
)
r1[2].metric(
    "Ind. 3 · Costo tratamientos",
    estilos.fmt_es(kpi3, 2, " Bs."),
    delta=f"{n_presc} prescripciones",
    delta_color="off",
    help="Fórmula: Σ (costo_tratamiento × factor_ponderacion por costo de protocolo, C6).",
)
r1[3].metric(
    "Ind. 4 · Costo prom. intervención",
    estilos.fmt_es(kpi4_costo, 2, " Bs."),
    delta=f"{estilos.fmt_es(kpi4_dur, 2, ' h')} prom. ({int(df4['cantidad'].sum()) if not df4.empty else 0} ep.)",
    delta_color="off",
    help="Fórmula: Σ costo ÷ Σ cantidad y Σ duracion_horas ÷ Σ cantidad (un episodio por fila).",
)

# --- Fila 2 de KPIs (Ind. 5–8) ---
r2 = st.columns(4)
r2[0].metric(
    "Ind. 5 · Relación Ingresos / Egresos",
    estilos.fmt_es(kpi5, 2, "x"),
    delta=_delta_semestres(df5, "monto_linea", "monto_egreso"),
    help="Fórmula: Σ monto_linea ÷ Σ monto_egreso sobre el mismo conjunto de líneas (C8).",
)
r2[1].metric(
    "Ind. 6 · Facturas pend. > 60 días",
    estilos.fmt_es(kpi6, 1, " %"),
    delta=f"{len(pend6)} pendientes al corte",
    delta_color="off",
    help="Fórmula: facturas pendientes con (fecha_corte − fecha_emision) > 60 ÷ facturas pendientes × 100.",
)
r2[2].metric(
    "Ind. 7 · Cobertura quirúrgica efectiva",
    estilos.fmt_es(kpi7, 1, " %"),
    delta=f"{int(df7['linea_base'].sum()) if not df7.empty else 0} líneas base",
    delta_color="off",
    help="Fórmula: líneas de intervención con póliza cirugía='SI' y aprobada='SI' ÷ líneas base × 100 (C10).",
)
r2[3].metric(
    "Ind. 8 · Tasa alarma epidemiológica",
    estilos.fmt_es(kpi8, 2, " /100k"),
    delta=f"{int(alarma_tot8)} casos en ALARMA",
    delta_color="off",
    help="Fórmula: Σ cant_casos en ALARMA del corte seleccionado ÷ población × 100.000 (C7, semiaditiva).",
)

st.markdown("---")

# --- 2 Gráficos ejecutivos clave ---
col_g1, col_g2 = st.columns(2)

with col_g1:
    if not df5.empty:
        g_esp = (
            df5.groupby("especialidad_principal", as_index=False)[["monto_linea", "monto_egreso"]]
            .sum()
            .sort_values("monto_linea", ascending=False)
        )
        g_esp["relacion"] = g_esp["monto_linea"] / g_esp["monto_egreso"].replace(0, pd.NA)
        fig1 = go.Figure()
        fig1.add_trace(go.Bar(name="Ingresos (Bs.)", x=g_esp["especialidad_principal"], y=g_esp["monto_linea"], marker_color=estilos.PALETA["primario"]))
        fig1.add_trace(go.Bar(name="Egresos (Bs.)", x=g_esp["especialidad_principal"], y=g_esp["monto_egreso"], marker_color=estilos.PALETA["acento"]))
        fig1.update_layout(barmode="group", yaxis_title="Bolívares (Bs.)", xaxis_tickangle=-25)
        estilos.aplicar_layout_plotly(fig1, "¿Qué especialidades generan mayores ingresos frente a sus egresos?")
        st.plotly_chart(fig1, use_container_width=True)
    else:
        st.info("Sin datos de facturación para los filtros seleccionados.")

with col_g2:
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
            labels={"anio_mes": "Año-Mes", "value": "Bolívares (Bs.)", "variable": "Concepto"},
        )
        fig2.for_each_trace(lambda t: t.update(name={"monto_linea": "Ingresos", "monto_egreso": "Egresos", "margen": "Margen neto"}[t.name]))
        estilos.aplicar_layout_plotly(fig2, "¿Cómo evolucionan los ingresos, egresos y el margen mensual?")
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.info("Sin datos mensuales para los filtros seleccionados.")
