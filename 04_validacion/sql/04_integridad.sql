-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 04_integridad.sql: Referencias a -1 (V13), suma epidemiológica por corte
-- (V08–V10) y sincronía de bajas OLTP vs DW (V24).
-- =============================================================================

-- [V10_EPI_SUMA_POR_CORTE]
SELECT
    fc.fecha AS fecha_corte,
    COUNT(*) AS filas,
    SUM(h.cant_casos) AS total_casos
FROM dw.hecho_epidemiologico h
JOIN dw.dim_fecha fc ON fc.sk_fecha = h.sk_fecha_carga
GROUP BY fc.fecha
ORDER BY fc.fecha;

-- [V13_REFS_MENOS_UNO]
SELECT 'hecho_diagnostico' AS hecho, 'sk_paciente' AS fk_col, COUNT(*) FILTER (WHERE sk_paciente = -1) AS n_menos_1, COUNT(*) AS total FROM dw.hecho_diagnostico
UNION ALL SELECT 'hecho_diagnostico', 'sk_historia_medica', COUNT(*) FILTER (WHERE sk_historia_medica = -1), COUNT(*) FROM dw.hecho_diagnostico
UNION ALL SELECT 'hecho_diagnostico', 'sk_medico', COUNT(*) FILTER (WHERE sk_medico = -1), COUNT(*) FROM dw.hecho_diagnostico
UNION ALL SELECT 'hecho_diagnostico', 'sk_area', COUNT(*) FILTER (WHERE sk_area = -1), COUNT(*) FROM dw.hecho_diagnostico
UNION ALL SELECT 'hecho_diagnostico', 'sk_estado_paciente', COUNT(*) FILTER (WHERE sk_estado_paciente = -1), COUNT(*) FROM dw.hecho_diagnostico
UNION ALL SELECT 'hecho_diagnostico', 'sk_diagnostico', COUNT(*) FILTER (WHERE sk_diagnostico = -1), COUNT(*) FROM dw.hecho_diagnostico
UNION ALL SELECT 'hecho_tratamiento', 'sk_paciente', COUNT(*) FILTER (WHERE sk_paciente = -1), COUNT(*) FROM dw.hecho_tratamiento
UNION ALL SELECT 'hecho_tratamiento', 'sk_historia_medica', COUNT(*) FILTER (WHERE sk_historia_medica = -1), COUNT(*) FROM dw.hecho_tratamiento
UNION ALL SELECT 'hecho_tratamiento', 'sk_medico', COUNT(*) FILTER (WHERE sk_medico = -1), COUNT(*) FROM dw.hecho_tratamiento
UNION ALL SELECT 'hecho_tratamiento', 'sk_area', COUNT(*) FILTER (WHERE sk_area = -1), COUNT(*) FROM dw.hecho_tratamiento
UNION ALL SELECT 'hecho_tratamiento', 'sk_grupo_efecto', COUNT(*) FILTER (WHERE sk_grupo_efecto = -1), COUNT(*) FROM dw.hecho_tratamiento
UNION ALL SELECT 'hecho_intervencion', 'sk_paciente', COUNT(*) FILTER (WHERE sk_paciente = -1), COUNT(*) FROM dw.hecho_intervencion
UNION ALL SELECT 'hecho_intervencion', 'sk_historia_medica', COUNT(*) FILTER (WHERE sk_historia_medica = -1), COUNT(*) FROM dw.hecho_intervencion
UNION ALL SELECT 'hecho_intervencion', 'sk_medico_responsable', COUNT(*) FILTER (WHERE sk_medico_responsable = -1), COUNT(*) FROM dw.hecho_intervencion
UNION ALL SELECT 'hecho_intervencion', 'sk_area', COUNT(*) FILTER (WHERE sk_area = -1), COUNT(*) FROM dw.hecho_intervencion
UNION ALL SELECT 'hecho_intervencion', 'sk_riesgo', COUNT(*) FILTER (WHERE sk_riesgo = -1), COUNT(*) FROM dw.hecho_intervencion
UNION ALL SELECT 'hecho_facturacion_linea', 'sk_poliza_principal', COUNT(*) FILTER (WHERE sk_poliza_principal = -1), COUNT(*) FROM dw.hecho_facturacion_linea
UNION ALL SELECT 'hecho_facturacion_linea', 'sk_poliza_secundaria', COUNT(*) FILTER (WHERE sk_poliza_secundaria = -1), COUNT(*) FROM dw.hecho_facturacion_linea
UNION ALL SELECT 'hecho_facturacion_linea', 'sk_area', COUNT(*) FILTER (WHERE sk_area = -1), COUNT(*) FROM dw.hecho_facturacion_linea
UNION ALL SELECT 'hecho_factura_ciclo', 'sk_fecha_envio (-1 pend / -2 N/A)', COUNT(*) FILTER (WHERE sk_fecha_envio < 0), COUNT(*) FROM dw.hecho_factura_ciclo
UNION ALL SELECT 'hecho_factura_ciclo', 'sk_fecha_aprobacion (-1 pend / -2 N/A)', COUNT(*) FILTER (WHERE sk_fecha_aprobacion < 0), COUNT(*) FROM dw.hecho_factura_ciclo
UNION ALL SELECT 'hecho_factura_ciclo', 'sk_fecha_pago (-1 pend)', COUNT(*) FILTER (WHERE sk_fecha_pago = -1), COUNT(*) FROM dw.hecho_factura_ciclo
ORDER BY 1, 2;

-- [V24_SINCRONIA_BAJAS]
SELECT 'dim_paciente_huerfanos_en_dw' AS chequeo, COUNT(*) AS discrepancias
FROM dw.dim_paciente d
WHERE d.sk_paciente > 0 AND NOT d.eliminado_en_origen
  AND NOT EXISTS (SELECT 1 FROM oltp.pac o WHERE o.ci_pac = d.ci_pac)
UNION ALL
SELECT 'pac_faltantes_en_dw', COUNT(*)
FROM oltp.pac o
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_paciente d WHERE d.ci_pac = o.ci_pac AND NOT d.eliminado_en_origen)
UNION ALL
SELECT 'dim_medico_huerfanos_en_dw', COUNT(*)
FROM dw.dim_medico d
WHERE d.sk_medico > 0 AND NOT d.eliminado_en_origen
  AND NOT EXISTS (SELECT 1 FROM oltp.medico o WHERE o.ci_medico = d.ci_medico)
UNION ALL
SELECT 'medico_faltantes_en_dw', COUNT(*)
FROM oltp.medico o
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_medico d WHERE d.ci_medico = o.ci_medico AND NOT d.eliminado_en_origen)
UNION ALL
SELECT 'dim_poliza_oltp_huerfanos_en_dw', COUNT(*)
FROM dw.dim_poliza d
WHERE d.sk_poliza > 0 AND d.origen = 'OLTP' AND NOT d.eliminado_en_origen
  AND NOT EXISTS (
      SELECT 1 FROM oltp.poliza p
      JOIN oltp.aseguradora a ON a.id_aseguradora = p.id_aseguradora
      WHERE p.ci_pac = d.cedula AND a.codigo = d.empresa_codigo AND p.tipo_poliza = d.tipo_poliza
  )
UNION ALL
SELECT 'hecho_diagnostico_huerfanos_en_dw', COUNT(*)
FROM dw.hecho_diagnostico h
WHERE NOT EXISTS (
    SELECT 1 FROM oltp.realiza r
    WHERE h.nk_origen = 'REALIZA|' || r.ci_medico || '|' || r.ci_pac || '|' || r.id_diagn || '|' || TO_CHAR(r.f_elaboracion, 'YYYY-MM-DD')
)
UNION ALL
SELECT 'hecho_tratamiento_huerfanos_en_dw', COUNT(*)
FROM dw.hecho_tratamiento h
WHERE NOT EXISTS (
    SELECT 1 FROM oltp.prescribe p
    WHERE h.nk_origen = 'PRESCRIBE|' || p.ci_medico || '|' || p.ci_pac || '|' || p.id_tratamiento || '|' || TO_CHAR(p.f_elaboracion, 'YYYY-MM-DD')
)
UNION ALL
SELECT 'hecho_factura_ciclo_huerfanos_en_dw', COUNT(*)
FROM dw.hecho_factura_ciclo h
WHERE NOT EXISTS (SELECT 1 FROM oltp.factura f WHERE f.nro_factura = h.nro_factura);
