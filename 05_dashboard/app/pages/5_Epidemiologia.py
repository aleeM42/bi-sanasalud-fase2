"""Página 6: Vigilancia Epidemiológica."""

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

st.title("Vigilancia Epidemiológica")
st.caption(
    f"Panorama sanitario por estado y tasa de alarma por 100.000 habitantes · "
    f"Corte analizado: {filtros['corte_epi'].strftime('%d/%m/%Y')} (fotografía puntual)"
)

df8_all = consultas.cargar_vista("v_ind8")
enfs = sorted(df8_all["nombre_enfermedad"].dropna().unique().tolist()) if not df8_all.empty else []
sel_enf = st.multiselect("Enfermedad", options=enfs, placeholder="Todas las enfermedades")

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
        lambda r: f"{r['nombre_estado']} *" if r["poblacion_sospechosa"] else r["nombre_estado"], axis=1
    )
    g_est["tipo_dato"] = g_est["poblacion_sospechosa"].map(
        {False: "Población estándar", True: "Población atípica (<50.000 hab.)"}
    )

    sosp_nombres = g_est[g_est["poblacion_sospechosa"]]["nombre_estado"].tolist()
    if sosp_nombres:
        st.warning(
            f"**Nota sobre datos de origen:** {', '.join(sosp_nombres)} registran poblaciones inferiores a 50.000 habitantes "
            "en el reporte epidemiológico base (marcados con *), lo que amplifica su tasa relativa por cada 100.000 habitantes."
        )

    c_m, c_b = st.columns([1.15, 1])
    with c_m:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Distribución geográfica del riesgo epidemiológico",
                "Tamaño proporcional al total de casos; color según tasa de alarma por 100.000 hab.",
            )
            try:
                fig_map = px.scatter_geo(
                    g_est,
                    lat="latitud",
                    lon="longitud",
                    size=g_est["casos_totales"].clip(lower=4),
                    color="tasa_100k",
                    text="nombre_estado",
                    hover_name="estado_etiqueta",
                    hover_data={
                        "casos_alarma": True,
                        "casos_totales": True,
                        "poblacion": True,
                        "tasa_100k": ":.2f",
                        "latitud": False,
                        "longitud": False,
                    },
                    color_continuous_scale=["#60A5FA", "#F59E0B", "#E11D48"],
                    scope="south america",
                    size_max=30,
                    labels={"tasa_100k": "Tasa / 100k"},
                )
                fig_map.update_traces(textposition="top center", textfont=dict(size=10, color="#1D1D1F"))
                fig_map.update_geos(
                    lataxis_range=[0.8, 12.8],
                    lonaxis_range=[-73.6, -59.5],
                    showcountries=True,
                    countrycolor="#CBD5E1",
                    showcoastlines=True,
                    coastlinecolor="#94A3B8",
                    showland=True,
                    landcolor="#F5F5F7",
                    showocean=True,
                    oceancolor="#EAF2FB",
                )
                estilos.aplicar_layout_plotly(fig_map, alto=420, mostrar_leyenda=False, margen_bottom=16)
                st.plotly_chart(fig_map, use_container_width=True, config={"displayModeBar": False})
            except Exception:
                st.info("Mapa geográfico no disponible sin conexión a internet; consulte el gráfico comparativo contiguo.")

    with c_b:
        with st.container(border=True):
            estilos.encabezado_grafico(
                "Tasa de alarma por 100.000 habitantes",
                "Comparación entre estados del corte seleccionado",
            )
            g_ord = g_est.sort_values("tasa_100k", ascending=True)
            max_t = float(g_ord["tasa_100k"].max() or 10.0)
            fig_bar = px.bar(
                g_ord,
                x="tasa_100k",
                y="estado_etiqueta",
                orientation="h",
                color="tipo_dato",
                color_discrete_map={
                    "Población estándar": estilos.PALETA["primario"],
                    "Población atípica (<50.000 hab.)": estilos.PALETA["alerta"],
                },
                text=g_ord["tasa_100k"].apply(lambda v: estilos.fmt_es(v, 1)),
                labels={"tasa_100k": "Tasa / 100.000 hab.", "estado_etiqueta": "", "tipo_dato": ""},
            )
            fig_bar.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=5)
            fig_bar.update_xaxes(range=[0, max_t * 1.24])
            estilos.aplicar_layout_plotly(fig_bar, alto=420, mostrar_leyenda=True, margen_bottom=82, leyenda_y=-0.26)
            st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})

    st.markdown("<div style='height: 0.35rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        estilos.encabezado_grafico(
            "Evolución de casos por corte epidemiológico",
            "Comparación histórica entre fotografías periódicas según situación sanitaria",
        )
        g_cortes = df8_all_f.groupby(["fecha_corte", "situacion"], as_index=False)["cant_casos"].sum().sort_values("fecha_corte")
        g_cortes["corte_str"] = g_cortes["fecha_corte"].apply(lambda d: d.strftime("%d/%m/%Y"))
        fig_lin = px.line(
            g_cortes,
            x="corte_str",
            y="cant_casos",
            color="situacion",
            markers=True,
            color_discrete_map={"ALARMA": estilos.PALETA["peligro"], "CONTROLADO": estilos.PALETA["alerta"], "ÉXITO": estilos.PALETA["exito"]},
            labels={"corte_str": "Fecha de corte", "cant_casos": "Casos registrados", "situacion": ""},
        )
        fig_lin.update_traces(line=dict(width=2.6), marker=dict(size=8))
        estilos.aplicar_layout_plotly(fig_lin, alto=320, mostrar_leyenda=True, margen_bottom=60, leyenda_y=-0.22)
        st.plotly_chart(fig_lin, use_container_width=True, config={"displayModeBar": False})
else:
    st.info("Sin registros epidemiológicos para el corte y filtros seleccionados.")
