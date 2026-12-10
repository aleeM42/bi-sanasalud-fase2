"""Página 8: Acerca del Portal — Glosario ejecutivo de indicadores y estado del sistema."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consultas  # noqa: E402
import estilos  # noqa: E402

estilos.configurar_pagina("Acerca del Portal", "📘")
estilos.render_encabezado_vivo(consultas.obtener_ultima_carga_etl())
estilos.render_barra_lateral(consultas.obtener_opciones_filtros())

st.title("Acerca del Portal Analítico")
st.caption("Definición ejecutiva de indicadores, trazabilidad de actualizaciones y fuentes hospitalarias")

with st.container(border=True):
    st.markdown("#### Hospital SanaSalud · Inteligencia de Negocios")
    st.markdown(
        """
        Este cuadro de mando integral consolida en tiempo real la operación asistencial, financiera,
        de pólizas y de vigilancia epidemiológica del **Hospital SanaSalud** directamente desde su almacén
        de datos corporativo.

        - **Institución académica:** Universidad Católica Andrés Bello (UCAB) · Facultad de Ingeniería · Escuela de Ingeniería Informática
        - **Cátedra:** Inteligencia de Negocios · Profa. Concettina Di Vasta
        - **Equipo consultor:** Marín, María Alejandra (C.I. 30.708.209) · Teixeira, Alejandra (C.I. 30.346.546) · Hurtado, Ainhoa (C.I. 30.619.782)
        """
    )

st.markdown("<div style='height: 0.3rem;'></div>", unsafe_allow_html=True)

with st.container(border=True):
    estilos.encabezado_grafico(
        "Glosario de indicadores clave de gestión",
        "Definición de cálculo y propósito ejecutivo de cada métrica del tablero",
    )
    fichas = pd.DataFrame(
        [
            {"#": 1, "Indicador": "Costo promedio de diagnóstico por especialidad", "Cálculo": "Costo total de diagnósticos ÷ cantidad de diagnósticos", "Propósito ejecutivo": "Identificar especialidades con estudios más onerosos y optimizar protocolos"},
            {"#": 2, "Indicador": "Comorbilidad previa (HTA / Diabetes)", "Cálculo": "Pacientes distintos con HTA o diabetes confirmada ÷ pacientes diagnosticados × 100", "Propósito ejecutivo": "Orientar campañas preventivas excluyendo registros sin dato confirmado"},
            {"#": 3, "Indicador": "Gasto terapéutico asignado por medicina", "Cálculo": "Suma del costo de tratamientos ponderado por costo de cada medicina en el protocolo", "Propósito ejecutivo": "Priorizar negociación con laboratorios y proveedores farmacéuticos"},
            {"#": 4, "Indicador": "Costo y duración promedio de intervención", "Cálculo": "Costo total ÷ episodios y duración total ÷ episodios por nivel de riesgo", "Propósito ejecutivo": "Planificar presupuesto quirúrgico y disponibilidad de quirófanos"},
            {"#": 5, "Indicador": "Relación ingresos–egresos por especialidad", "Cálculo": "Ingresos facturados ÷ egresos operativos sobre el mismo conjunto de servicios", "Propósito ejecutivo": "Evaluar rentabilidad real en diagnósticos, tratamientos, cirugías y hospitalización"},
            {"#": 6, "Indicador": "Cartera pendiente > 60 días", "Cálculo": "Facturas pendientes con más de 60 días al corte ÷ total pendientes × 100", "Propósito ejecutivo": "Controlar riesgo de morosidad entre particulares y aseguradoras"},
            {"#": 7, "Indicador": "Tasa de cobertura quirúrgica efectiva", "Cálculo": "Servicios quirúrgicos con póliza aprobada y cobertura activa ÷ servicios evaluados × 100", "Propósito ejecutivo": "Medir respaldo real de convenios con compañías de seguros"},
            {"#": 8, "Indicador": "Tasa de alarma epidemiológica por 100.000 hab.", "Cálculo": "Casos en situación ALARMA del corte seleccionado ÷ población del estado × 100.000", "Propósito ejecutivo": "Comparar riesgo sanitario relativo por estado sin duplicar cortes históricos"},
        ]
    )
    st.dataframe(fichas, use_container_width=True, hide_index=True)

st.markdown("<div style='height: 0.3rem;'></div>", unsafe_allow_html=True)

c_hist, c_fnt = st.columns([1.3, 1])
with c_hist:
    with st.container(border=True):
        estilos.encabezado_grafico(
            "Bitácora de actualizaciones del almacén",
            "Últimas sincronizaciones ejecutadas sobre el repositorio analítico",
        )
        df_h = consultas.obtener_historial_etl().rename(
            columns={
                "run_id": "Lote",
                "modo": "Modo",
                "inicio": "Inicio",
                "fin": "Fin",
                "estado": "Estado",
                "mensaje": "Resultado",
            }
        )
        st.dataframe(df_h, use_container_width=True, hide_index=True)

with c_fnt:
    with st.container(border=True):
        estilos.encabezado_grafico(
            "Fuentes de información integradas",
            "Orígenes clínicos, administrativos y de vigilancia consolidados",
        )
        st.markdown(
            """
            - **Sistema transaccional hospitalario:** atención clínica, diagnósticos, prescripciones, intervenciones quirúrgicas, hospitalizaciones, facturación y pólizas emitidas en sede.
            - **Historias médicas clínicas:** antecedentes crónicos y signos vitales históricos de pacientes.
            - **Registro histórico de pólizas:** coberturas y aprobaciones por aseguradora.
            - **Boletines epidemiológicos nacionales:** seguimiento periódico por estado y patología bajo vigilancia.
            """
        )
