-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 02_totales.sql: Consultas de reconciliación de totales monetarios y puentes
-- =============================================================================

-- [V03_TOTAL_DIAGNOSTICOS]
SELECT
    (SELECT COALESCE(SUM(d.costo), 0) FROM oltp.realiza r JOIN oltp.diagn d ON d.id_diagn = r.id_diagn) AS oltp_total,
    (SELECT COALESCE(SUM(costo_diagnostico), 0) FROM dw.hecho_diagnostico) AS dw_total,
    0::NUMERIC(14, 2) AS rech_total;

-- [V04B_TOTAL_PRESCRIPCIONES]
SELECT
    (SELECT COALESCE(SUM(t.costo), 0) FROM oltp.prescribe p JOIN oltp.tratamiento t ON t.id_tratamiento = p.id_tratamiento) AS oltp_total,
    (SELECT COALESCE(SUM(costo_tratamiento), 0) FROM dw.hecho_tratamiento) AS dw_total,
    (SELECT COALESCE(SUM(t.costo), 0) FROM oltp.prescribe p JOIN oltp.tratamiento t ON t.id_tratamiento = p.id_tratamiento WHERE p.f_fin < p.f_inicio) AS rech_total;

-- [V05B_TOTAL_INTERVENCIONES]
WITH ep AS (
    SELECT DISTINCT ON (ci_pac, id_intervencion, f, number_ingreso)
           costo, gasto_equipos, honorario_equipo
    FROM oltp.practica
    ORDER BY ci_pac, id_intervencion, f, number_ingreso, es_responsable DESC, ci_medico
)
SELECT
    (SELECT COALESCE(SUM(costo), 0) FROM ep) AS oltp_costo,
    (SELECT COALESCE(SUM(costo), 0) FROM dw.hecho_intervencion) AS dw_costo,
    (SELECT COALESCE(SUM(gasto_equipos), 0) FROM ep) AS oltp_gasto_eq,
    (SELECT COALESCE(SUM(gasto_equipos), 0) FROM dw.hecho_intervencion) AS dw_gasto_eq,
    (SELECT COALESCE(SUM(honorario_equipo), 0) FROM ep) AS oltp_hon,
    (SELECT COALESCE(SUM(honorario_equipo), 0) FROM dw.hecho_intervencion) AS dw_hon;

-- [V06B_TOTAL_DETALLE_FACTURA]
SELECT
    (SELECT COALESCE(SUM(monto), 0) FROM oltp.detalle_factura) AS oltp_total,
    (SELECT COALESCE(SUM(monto_linea), 0) FROM dw.hecho_facturacion_linea) AS dw_total,
    (SELECT COALESCE(SUM(monto), 0) FROM oltp.detalle_factura WHERE monto < 0 OR precio_unitario < 0) AS rech_total;

-- [V07B_TOTAL_FACTURA]
SELECT
    (SELECT COALESCE(SUM(monto_total), 0) FROM oltp.factura) AS oltp_total,
    (SELECT COALESCE(SUM(monto_total), 0) FROM dw.hecho_factura_ciclo) AS dw_total;

-- [V11_SUMA_FACTORES_PUENTE]
SELECT
    dt.id_tratamiento,
    dt.descripcion,
    SUM(b.factor_ponderacion) AS suma_factor,
    ABS(SUM(b.factor_ponderacion) - 1.0) AS desviacion
FROM dw.bridge_tratamiento_medicina b
JOIN dw.dim_tratamiento dt ON dt.sk_tratamiento = b.sk_tratamiento
GROUP BY dt.id_tratamiento, dt.descripcion
ORDER BY dt.id_tratamiento;

-- [V12_CONTROL_COSTO_ASIGNADO_MEDICINAS]
SELECT
    (SELECT COALESCE(SUM(costo_tratamiento), 0) FROM dw.hecho_tratamiento) AS total_hecho,
    (SELECT COALESCE(SUM(costo_asignado), 0) FROM dw.v_ind3) AS total_asignado_medicinas;
