"""Página 8: Acerca de — Fichas de los 8 indicadores, historial ETL y fuentes."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Acerca de y Fichas", "📘")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Acerca del Cuadro de Mando Integral y Fichas de Indicadores")

st.markdown(
    """
    **Proyecto:** Caso de Estudio Salud Pública — Hospital SanaSalud (Fase 2: Implementación BI)  
    **Universidad:** Universidad Católica Andrés Bello · Facultad de Ingeniería · Escuela de Ingeniería Informática  
    **Cátedra:** Inteligencia de Negocios · Profa. Concettina Di Vasta  
    **Equipo:** Marín, María Alejandra (C.I. 30.708.209) · Teixeira, Alejandra (C.I. 30.346.546) · Hurtado, Ainhoa (C.I. 30.619.782)
    """
)

st.subheader("1. Fichas resumidas de los 8 indicadores v2")
fichas = pd.DataFrame(
    [
        {"#": 1, "Indicador": "Costo promedio de diagnóstico por especialidad", "Fórmula v2": "Σ costo_diagnostico ÷ Σ cantidad", "Vista DW": "dw.v_ind1", "Cambio Fase 2": "Se integra dim_area y dim_historia_medica separadas (C3)"},
        {"#": 2, "Indicador": "% de pacientes con comorbilidad previa (HTA/Diabetes)", "Fórmula v2": "COUNT(DISTINCT ci_pac con SI) ÷ COUNT(DISTINCT ci_pac) × 100", "Vista DW": "dw.v_ind2", "Cambio Fase 2": "'Desconocido' no cuenta como SI y se reporta por separado"},
        {"#": 3, "Indicador": "Costo de tratamientos asignado por medicina", "Fórmula v2": "Σ (costo_tratamiento × factor_ponderacion por costo protocolo)", "Vista DW": "dw.v_ind3", "Cambio Fase 2": "Factor real basado en precio×dosis×días (C6, C9), reemplaza 1/n"},
        {"#": 4, "Indicador": "Costo y duración promedio de intervención por riesgo", "Fórmula v2": "Σ costo ÷ Σ cantidad y Σ duracion_horas ÷ Σ cantidad", "Vista DW": "dw.v_ind4", "Cambio Fase 2": "Deduplicación por episodio con es_responsable (E9)"},
        {"#": 5, "Indicador": "Relación ingresos–egresos por especialidad y trimestre", "Fórmula v2": "Σ monto_linea ÷ Σ monto_egreso sobre las mismas líneas", "Vista DW": "dw.v_ind5", "Cambio Fase 2": "Egresos reales en los 4 servicios (C5) y misma base num/den (C8)"},
        {"#": 6, "Indicador": "% de facturas pendientes > 60 días por tipo de cliente", "Fórmula v2": "Pendientes (fecha_corte − f_emision > 60) ÷ total pendientes × 100", "Vista DW": "dw.v_ind6", "Cambio Fase 2": "Usa hecho_factura_ciclo acumulativo de 5 hitos (C1) y fecha_corte parametrizada"},
        {"#": 7, "Indicador": "Tasa de cobertura quirúrgica efectiva por aseguradora", "Fórmula v2": "Líneas intervención con cirugía='SI' y aprobada='SI' ÷ líneas base × 100", "Vista DW": "dw.v_ind7", "Cambio Fase 2": "Misma unidad (líneas) sin duplicar y KPI financiero aparte (C10)"},
        {"#": 8, "Indicador": "Tasa de alarma epidemiológica por 100.000 habitantes", "Fórmula v2": "Σ cant_casos ALARMA (corte fijo) ÷ población × 100.000", "Vista DW": "dw.v_ind8", "Cambio Fase 2": "Respeta semiaditividad filtrando corte (C7) + jerarquía País→Región→Estado (C4)"},
    ]
)
st.dataframe(fichas, use_container_width=True, hide_index=True)

st.subheader("2. Historial de ejecuciones ETL en vivo (`etl.ejecucion`)")
st.dataframe(consultas.obtener_historial_etl(), use_container_width=True, hide_index=True)

st.subheader("3. Fuentes integradas")
st.markdown(
    """
    - **Base transaccional PostgreSQL (`oltp.*`):** 30 tablas operacionales con CDC por triggers (`oltp.log_cambios`).
    - **`HISTORIAS_MEDICAS.csv`:** 26 registros históricos (+ 3 registros sintéticos en `HISTORIAS_MEDICAS_20261208.csv` para demostración incremental).
    - **`POLIZAS_DE_SEGUROS.csv`:** 26 pólizas históricas válidas (4 filas vacías descartadas) integradas con `oltp.poliza`.
    - **`EPIDEMIOLOGIA.txt`:** 7 registros (Σ = 85 casos) + 2do corte simulado `EPIDEMIOLOGIA_20261208.txt` (Σ = 85 casos) para demostración incremental.
    """
)
