"""Página 7: Explorador interactivo (Tabla dinámica + Búsqueda de hechos y dimensiones)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Explorador y Tabla Dinámica", "🔎")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
filtros = estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Explorador Interactivo — Tabla Dinámica y Búsqueda en Vivo")

tab_pivot, tab_hechos, tab_dims = st.tabs([
    "Tabla dinámica (Pivot)",
    "Búsqueda en hechos",
    "Búsqueda en dimensiones (Defensa en vivo)",
])

# -----------------------------------------------------------------------------
# 1. Tabla dinámica (pandas.pivot_table) + descarga CSV
# -----------------------------------------------------------------------------
with tab_pivot:
    st.subheader("Construcción libre de tabla dinámica sobre las vistas del DW")
    fuente_sel = st.selectbox(
        "Seleccione el proceso / vista base",
        options=[
            "Facturación por línea (v_ind5)",
            "Diagnósticos (v_ind1)",
            "Tratamientos por medicina (v_ind3)",
            "Intervenciones quirúrgicas (v_ind4)",
            "Ciclo de facturas (v_ind6)",
        ],
    )
    cfg_vistas = {
        "Facturación por línea (v_ind5)": ("v_ind5", ["especialidad_principal", "tipo_servicio", "nombre_trimestre", "tipo_cliente", "region_paciente", "estado_paciente"], ["monto_linea", "monto_egreso", "margen", "cantidad"]),
        "Diagnósticos (v_ind1)": ("v_ind1", ["especialidad_principal", "tipo_diagnostico", "nombre_trimestre", "region_paciente", "estado_paciente"], ["costo_diagnostico", "cantidad"]),
        "Tratamientos por medicina (v_ind3)": ("v_ind3", ["proveedor_nombre", "medicina", "especialidad_principal", "anio_mes"], ["costo_asignado", "costo_tratamiento", "cant_dias"]),
        "Intervenciones quirúrgicas (v_ind4)": ("v_ind4", ["nivel_riesgo", "tipo_intervencion", "nombre_area", "especialidad_principal"], ["costo", "gasto_equipos", "honorario_equipo", "duracion_horas", "cantidad"]),
        "Ciclo de facturas (v_ind6)": ("v_ind6", ["tipo_cliente", "estado_factura", "aseguradora_nombre", "anio_mes"], ["monto_total", "monto_pagado", "saldo_pendiente", "dias_emision_pago"]),
    }
    v_name, dims_disp, meds_disp = cfg_vistas[fuente_sel]
    df_base = consultas.cargar_vista(v_name)

    cp1, cp2, cp3, cp4 = st.columns(4)
    col_filas = cp1.selectbox("Filas", options=dims_disp, index=0)
    col_cols = cp2.selectbox("Columnas", options=["(Ninguna)"] + dims_disp, index=2 if len(dims_disp) > 2 else 0)
    col_med = cp3.selectbox("Medida", options=meds_disp, index=0)
    col_agg = cp4.selectbox("Agregación", options=["sum", "mean", "count", "max", "min"], index=0)

    if not df_base.empty:
        piv = pd.pivot_table(
            df_base,
            index=col_filas,
            columns=None if col_cols == "(Ninguna)" else col_cols,
            values=col_med,
            aggfunc=col_agg,
            fill_value=0,
            margins=True,
            margins_name="Total",
        )
        st.dataframe(piv, use_container_width=True)
        csv_bytes = piv.to_csv().encode("utf-8-sig")
        st.download_button(
            label="Descargar tabla dinámica en CSV",
            data=csv_bytes,
            file_name=f"tabla_dinamica_{v_name}.csv",
            mime="text/csv",
        )

# -----------------------------------------------------------------------------
# 2. Búsqueda de texto sobre hechos (cédula, nombre, nro_factura)
# -----------------------------------------------------------------------------
with tab_hechos:
    st.subheader("Búsqueda rápida en hechos de facturación y diagnósticos")
    q_h = st.text_input("Buscar por cédula, nombre de paciente, médico o número de factura", placeholder="Ej: 20364201, 990001, Mendoza...")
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

    st.markdown(f"**Facturas coincidentes:** {len(mf)}")
    st.dataframe(mf[["nro_factura", "fecha_emision", "tipo_cliente", "nombre_cliente", "paciente", "estado_factura", "monto_total", "saldo_pendiente"]], use_container_width=True, hide_index=True)
    st.download_button("Descargar facturas (CSV)", mf.to_csv(index=False).encode("utf-8-sig"), "busqueda_facturas.csv", "text/csv")

    st.markdown(f"**Diagnósticos coincidentes:** {len(md)}")
    st.dataframe(md[["fecha", "paciente", "medico", "especialidad_principal", "nombre_diagnostico", "costo_diagnostico"]], use_container_width=True, hide_index=True)

# -----------------------------------------------------------------------------
# 3. Búsqueda en dimensiones (Defensa en vivo: paciente, médico y póliza)
# -----------------------------------------------------------------------------
with tab_dims:
    st.subheader("Búsqueda directa en dimensiones del DW (`dim_paciente`, `dim_medico`, `dim_poliza`)")
    st.caption("Utilice esta pestaña durante la defensa para comprobar en vivo la inserción, actualización y eliminación del paciente demo (`99000001`), su póliza (`990001`) y el médico demo (`99000101`).")
    q_d = st.text_input("Buscar por cédula, nombre, ciudad, especialidad o aseguradora", value="", placeholder="Ej: 99000001, Demo Defensa, 20364201...")
    res_d = consultas.buscar_dimensiones(q_d)

    st.markdown(f"**`dw.dim_paciente` ({len(res_d['pacientes'])} coincidencias)**")
    st.dataframe(res_d["pacientes"], use_container_width=True, hide_index=True)

    st.markdown(f"**`dw.dim_poliza` ({len(res_d['polizas'])} coincidencias)**")
    st.dataframe(res_d["polizas"], use_container_width=True, hide_index=True)

    st.markdown(f"**`dw.dim_medico` ({len(res_d['medicos'])} coincidencias)**")
    st.dataframe(res_d["medicos"], use_container_width=True, hide_index=True)
