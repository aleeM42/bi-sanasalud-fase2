"""Página 6: Vigilancia Epidemiológica (Indicador 8 — C7, mapa y cortes)."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Vigilancia Epidemiológica", "🗺️")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title(f"Vigilancia Epidemiológica (Indicador 8 · Corte {filtros['corte_epi'].strftime('%d/%m/%Y')})")
st.info(
    "**Regla semiaditiva (C7):** `cant_casos` es una fotografía periódica y nunca se suma entre cortes distintos. "
    "El mapa y las barras corresponden exclusivamente al corte seleccionado en la barra lateral."
)

df8_all = consultas.cargar_vista("v_ind8")
enfs = sorted(df8_all["nombre_enfermedad"].dropna().unique().tolist()) if not df8_all.empty else []
sel_enf = st.multiselect("Filtrar por enfermedad (Ind. 8)", options=enfs)

if sel_enf:
    df8_all = df8_all[df8_all["nombre_enfermedad"].isin(sel_enf)]

df8_all_f = consultas.filtrar_df(df8_all, filtros, col_region="region", col_estado="nombre_estado")
df8_corte = df8_all_f[df8_all_f["fecha_corte"] == filtros["corte_epi"]].copy()

if not df8_corte.empty:
    g_est = df8_corte.groupby(
        ["nombre_estado", "region", "capital", "latitud", "longitud", "poblacion", "poblacion_sospechosa"],
        as_index=False,
    ).agg(
        casos_alarma=("casos_alarma", "sum"),
        casos_totales=("cant_casos", "sum"),
    )
    g_est["tasa_100k"] = g_est["casos_alarma"] * 100000.0 / g_est["poblacion"]
    g_est["estado_etiqueta"] = g_est.apply(
        lambda r: f"{r['nombre_estado']} ⚠️" if r["poblacion_sospechosa"] else r["nombre_estado"], axis=1
    )

    sosp_nombres = g_est[g_est["poblacion_sospechosa"]]["nombre_estado"].tolist()
    if sosp_nombres:
        st.warning(
            f"**Advertencia de calidad de datos:** los estados **{', '.join(sosp_nombres)}** registran poblaciones "
            "inferiores a 50.000 habitantes en el archivo fuente (`poblacion_sospechosa = true`), lo que eleva artificialmente "
            "la tasa por 100.000 habitantes. Se muestran marcados con ⚠️ y requieren validación oficial."
        )

    c_m, c_b = st.columns([1.2, 1])
    with c_m:
        try:
            fig_map = px.scatter_geo(
                g_est,
                lat="latitud",
                lon="longitud",
                size=g_est["casos_totales"].clip(lower=3),
                color="tasa_100k",
                text="nombre_estado",
                hover_name="estado_etiqueta",
                hover_data={"casos_alarma": True, "casos_totales": True, "poblacion": True, "tasa_100k": ":.2f", "latitud": False, "longitud": False},
                color_continuous_scale=["#4A90D9", "#D97706", "#DC2626"],
                scope="south america",
                size_max=34,
            )
            fig_map.update_traces(textposition="top center", textfont=dict(size=10, color="#1B365D"))
            fig_map.update_geos(
                lataxis_range=[0.5, 13.0],
                lonaxis_range=[-74.0, -59.0],
                resolution=50,
                showcountries=True,
                countrycolor="#64748B",
                showcoastlines=True,
                coastlinecolor="#475569",
                showland=True,
                landcolor="#EEF2F6",
                showocean=True,
                oceancolor="#DCE8F7",
            )
            estilos.aplicar_layout_plotly(fig_map, "¿Dónde se concentra el riesgo de alarma epidemiológica en Venezuela?", alto=440)
            st.plotly_chart(fig_map, use_container_width=True)
        except Exception:
            st.info("Mapa geográfico no disponible sin conexión; se muestran las barras comparativas.")

    with c_b:
        g_ord = g_est.sort_values("tasa_100k", ascending=True)
        fig_bar = px.bar(
            g_ord,
            x="tasa_100k",
            y="estado_etiqueta",
            orientation="h",
            color="poblacion_sospechosa",
            color_discrete_map={False: estilos.PALETA["primario"], True: estilos.PALETA["alerta"]},
            text=g_ord["tasa_100k"].apply(lambda v: estilos.fmt_es(v, 1)),
            labels={"tasa_100k": "Tasa alarma / 100.000 hab.", "estado_etiqueta": "Estado", "poblacion_sospechosa": "Población sospechosa"},
        )
        max_t = float(g_ord["tasa_100k"].max() or 10.0)
        fig_bar.update_traces(textposition="outside", cliponaxis=False)
        fig_bar.update_xaxes(range=[0, max_t * 1.24])
        estilos.aplicar_layout_plotly(fig_bar, "Tasa de alarma por 100.000 hab. por estado", alto=440)
        st.plotly_chart(fig_bar, use_container_width=True)

    st.markdown("---")
    st.subheader("Comparación de casos por corte epidemiológico (serie temporal sin sumar cortes)")
    g_cortes = df8_all_f.groupby(["fecha_corte", "situacion"], as_index=False)["cant_casos"].sum().sort_values("fecha_corte")
    g_cortes["corte_str"] = g_cortes["fecha_corte"].apply(lambda d: d.strftime("%d/%m/%Y"))
    fig_lin = px.line(
        g_cortes,
        x="corte_str",
        y="cant_casos",
        color="situacion",
        markers=True,
        color_discrete_map={"ALARMA": estilos.PALETA["peligro"], "CONTROLADO": estilos.PALETA["alerta"], "ÉXITO": estilos.PALETA["exito"]},
        labels={"corte_str": "Fecha de corte", "cant_casos": "Casos registrados", "situacion": "Situación"},
    )
    estilos.aplicar_layout_plotly(fig_lin, "Evolución de casos por situación epidemiológica entre cortes", alto=340)
    st.plotly_chart(fig_lin, use_container_width=True)
else:
    st.info("Sin registros epidemiológicos para el corte y filtros seleccionados.")
