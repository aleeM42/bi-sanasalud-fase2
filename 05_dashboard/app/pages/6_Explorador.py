"""Página 7: Explorador interactivo (Tabla dinámica y búsqueda de registros)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Explorador de Datos", "🔎")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Explorador de Datos")
st.caption("Análisis multidimensional personalizado y consulta directa de pacientes, médicos, pólizas y facturas")

tab_pivot, tab_hechos, tab_dims = st.tabs([
    "Tabla dinámica",
    "Búsqueda en servicios y facturas",
    "Directorio de pacientes, pólizas y médicos",
])

# -----------------------------------------------------------------------------
# 1. Tabla dinámica (pandas.pivot_table) + descarga CSV
# -----------------------------------------------------------------------------
with tab_pivot:
    with st.container(border=True):
        estilos.encabezado_grafico(
            "Tabla dinámica interactiva",
            "Combine dimensiones y métricas operativas según su necesidad de análisis",
        )
        fuente_sel = st.selectbox(
            "Área de análisis",
            options=[
                "Facturación e ingresos por servicio",
                "Diagnósticos clínicos",
                "Tratamientos y medicinas",
                "Intervenciones quirúrgicas",
                "Ciclo de cobranza y facturas",
            ],
        )
        cfg_vistas = {
            "Facturación e ingresos por servicio": (
                "v_ind5",
                {
                    "especialidad_principal": "Especialidad",
                    "tipo_servicio": "Tipo de servicio",
                    "nombre_trimestre": "Trimestre",
                    "tipo_cliente": "Tipo de cliente",
                    "region_paciente": "Región",
                    "estado_paciente": "Estado",
                },
                {
                    "monto_linea": "Ingresos (Bs.)",
                    "monto_egreso": "Egresos (Bs.)",
                    "margen": "Margen neto (Bs.)",
                    "cantidad": "Cantidad",
                },
            ),
            "Diagnósticos clínicos": (
                "v_ind1",
                {
                    "especialidad_principal": "Especialidad",
                    "tipo_diagnostico": "Tipo de diagnóstico",
                    "nombre_trimestre": "Trimestre",
                    "region_paciente": "Región",
                    "estado_paciente": "Estado",
                },
                {
                    "costo_diagnostico": "Costo diagnóstico (Bs.)",
                    "cantidad": "Diagnósticos",
                },
            ),
            "Tratamientos y medicinas": (
                "v_ind3",
                {
                    "proveedor_nombre": "Proveedor",
                    "medicina": "Medicina",
                    "especialidad_principal": "Especialidad",
                    "anio_mes": "Año-Mes",
                },
                {
                    "costo_asignado": "Costo asignado (Bs.)",
                    "costo_tratamiento": "Costo tratamiento (Bs.)",
                    "cant_dias": "Días prescritos",
                },
            ),
            "Intervenciones quirúrgicas": (
                "v_ind4",
                {
                    "nivel_riesgo": "Nivel de riesgo",
                    "tipo_intervencion": "Tipo de intervención",
                    "nombre_area": "Área hospitalaria",
                    "especialidad_principal": "Especialidad",
                },
                {
                    "costo": "Costo intervención (Bs.)",
                    "gasto_equipos": "Gasto equipos (Bs.)",
                    "honorario_equipo": "Honorarios (Bs.)",
                    "duracion_horas": "Duración (horas)",
                    "cantidad": "Episodios",
                },
            ),
            "Ciclo de cobranza y facturas": (
                "v_ind6",
                {
                    "tipo_cliente": "Tipo de cliente",
                    "estado_factura": "Estado de factura",
                    "aseguradora_nombre": "Aseguradora",
                    "anio_mes": "Año-Mes",
                },
                {
                    "monto_total": "Monto facturado (Bs.)",
                    "monto_pagado": "Monto cobrado (Bs.)",
                    "saldo_pendiente": "Saldo pendiente (Bs.)",
                    "dias_emision_pago": "Días hasta cobro",
                },
            ),
        }
        v_name, dims_map, meds_map = cfg_vistas[fuente_sel]
        df_base = consultas.cargar_vista(v_name).rename(columns={**dims_map, **meds_map})
        dims_disp = list(dims_map.values())
        meds_disp = list(meds_map.values())

        cp1, cp2, cp3, cp4 = st.columns(4)
        col_filas = cp1.selectbox("Filas", options=dims_disp, index=0)
        col_cols = cp2.selectbox("Columnas", options=["(Ninguna)"] + dims_disp, index=2 if len(dims_disp) > 2 else 0)
        col_med = cp3.selectbox("Métrica", options=meds_disp, index=0)
        agg_map = {"Suma": "sum", "Promedio": "mean", "Conteo": "count", "Máximo": "max", "Mínimo": "min"}
        col_agg_lbl = cp4.selectbox("Operación", options=list(agg_map.keys()), index=0)

        if not df_base.empty:
            piv = pd.pivot_table(
                df_base,
                index=col_filas,
                columns=None if col_cols == "(Ninguna)" else col_cols,
                values=col_med,
                aggfunc=agg_map[col_agg_lbl],
                fill_value=0,
                margins=True,
                margins_name="Total",
            )
            st.dataframe(piv, use_container_width=True)
            csv_bytes = piv.to_csv().encode("utf-8-sig")
            st.download_button(
                label="Exportar tabla a CSV",
                data=csv_bytes,
                file_name=f"tabla_dinamica_{v_name}.csv",
                mime="text/csv",
            )

# -----------------------------------------------------------------------------
# 2. Búsqueda de texto sobre facturas y diagnósticos
# -----------------------------------------------------------------------------
with tab_hechos:
    st.subheader("Consulta de facturas y diagnósticos")
    q_h = st.text_input("Buscar por cédula, paciente, médico o número de factura", placeholder="Ej: 20364201, 500001, Mendoza...")
    df_fac = consultas.cargar_vista("v_ind6")
    df_diag = consultas.cargar_vista("v_ind1")
    if q_h.strip():
        t = q_h.strip().lower()
        mf = df_fac[
            df_fac["nro_factura"].astype(str).str.contains(t, case=False, na=False)
            | df_fac["ci_pac"].astype(str).str.contains(t, case=False, na=False)
            | df_fac["paciente"].astype(str).str.lower().str.contains(t, na=False)
            | df_fac["nombre_cliente"].astype(str).str.lower().str.contains(t, na=False)
        ]
        md = df_diag[
            df_diag["ci_pac"].astype(str).str.contains(t, case=False, na=False)
            | df_diag["paciente"].astype(str).str.lower().str.contains(t, na=False)
            | df_diag["medico"].astype(str).str.lower().str.contains(t, na=False)
        ]
    else:
        mf = df_fac.head(25)
        md = df_diag.head(25)

    st.markdown(f"**Facturas encontradas ({len(mf)})**")
    st.dataframe(
        mf[["nro_factura", "fecha_emision", "tipo_cliente", "nombre_cliente", "paciente", "estado_factura", "monto_total", "saldo_pendiente"]].rename(
            columns={
                "nro_factura": "Nro. Factura",
                "fecha_emision": "Fecha emisión",
                "tipo_cliente": "Tipo cliente",
                "nombre_cliente": "Cliente",
                "paciente": "Paciente",
                "estado_factura": "Estado",
                "monto_total": "Monto total (Bs.)",
                "saldo_pendiente": "Saldo pendiente (Bs.)",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )
    st.download_button("Exportar facturas (CSV)", mf.to_csv(index=False).encode("utf-8-sig"), "consulta_facturas.csv", "text/csv")

    st.markdown(f"**Diagnósticos encontrados ({len(md)})**")
    st.dataframe(
        md[["fecha", "paciente", "medico", "especialidad_principal", "nombre_diagnostico", "costo_diagnostico"]].rename(
            columns={
                "fecha": "Fecha",
                "paciente": "Paciente",
                "medico": "Médico",
                "especialidad_principal": "Especialidad",
                "nombre_diagnostico": "Diagnóstico",
                "costo_diagnostico": "Costo (Bs.)",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

# -----------------------------------------------------------------------------
# 3. Directorio de pacientes, pólizas y médicos (búsqueda en vivo sobre dimensiones)
# -----------------------------------------------------------------------------
with tab_dims:
    st.subheader("Directorio maestro de pacientes, pólizas y cuerpo médico")
    st.caption("Consulte en tiempo real cualquier registro por cédula, nombre, ciudad, especialidad o aseguradora.")
    q_d = st.text_input("Buscar registro maestro", value="", placeholder="Ej: 20364201, 99000001, Cardiología, Qualitas...")
    res_d = consultas.buscar_dimensiones(q_d)

    st.markdown(f"**Pacientes registrados ({len(res_d['pacientes'])})**")
    df_p_show = res_d["pacientes"][
        ["cedula_formateada", "nombre_completo", "ciudad", "estado", "region", "tipo_sangre", "hipertenso", "diabetes", "tiene_historia", "tiene_poliza"]
    ].rename(
        columns={
            "cedula_formateada": "Cédula",
            "nombre_completo": "Nombre completo",
            "ciudad": "Ciudad",
            "estado": "Estado",
            "region": "Región",
            "tipo_sangre": "Tipo sangre",
            "hipertenso": "Hipertenso",
            "diabetes": "Diabetes",
            "tiene_historia": "Con historia",
            "tiene_poliza": "Con póliza",
        }
    )
    st.dataframe(df_p_show, use_container_width=True, hide_index=True)

    st.markdown(f"**Pólizas de seguro ({len(res_d['polizas'])})**")
    df_pol_show = res_d["polizas"][
        ["cedula", "empresa_nombre", "tipo_poliza", "hospitalizacion", "cirugia", "examenes", "monto_cobertura", "aprobada", "origen"]
    ].rename(
        columns={
            "cedula": "Cédula asegurado",
            "empresa_nombre": "Aseguradora",
            "tipo_poliza": "Tipo",
            "hospitalizacion": "Hospitalización",
            "cirugia": "Cirugía",
            "examenes": "Exámenes",
            "monto_cobertura": "Cobertura (Bs.)",
            "aprobada": "Aprobada",
            "origen": "Origen",
        }
    )
    st.dataframe(df_pol_show, use_container_width=True, hide_index=True)

    st.markdown(f"**Cuerpo médico ({len(res_d['medicos'])})**")
    df_m_show = res_d["medicos"][
        ["ci_medico", "cod_colegio_medico", "nombre_completo", "especialidad_principal", "ciudad", "estado"]
    ].rename(
        columns={
            "ci_medico": "Cédula",
            "cod_colegio_medico": "Cód. Colegio",
            "nombre_completo": "Médico",
            "especialidad_principal": "Especialidad principal",
            "ciudad": "Ciudad",
            "estado": "Estado",
        }
    )
    st.dataframe(df_m_show, use_container_width=True, hide_index=True)
