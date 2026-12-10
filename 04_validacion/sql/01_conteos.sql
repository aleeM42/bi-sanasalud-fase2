-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 01_conteos.sql: Consultas de reconciliación de conteos OLTP vs DW (V01–V07)
-- =============================================================================

-- [V01_PACIENTES]
SELECT
    (SELECT COUNT(*) FROM oltp.pac) AS oltp_cnt,
    (SELECT COUNT(*) FROM dw.dim_paciente WHERE sk_paciente > 0 AND NOT eliminado_en_origen) AS dw_cnt;

-- [V02_DIAGNOSTICOS]
SELECT
    (SELECT COUNT(*) FROM oltp.realiza) AS oltp_cnt,
    (SELECT COUNT(*) FROM dw.hecho_diagnostico) AS dw_cnt,
    (SELECT COUNT(DISTINCT clave_registro) FROM etl.rechazos WHERE fuente = 'oltp.realiza') AS rech_cnt;

-- [V04_PRESCRIPCIONES]
SELECT
    (SELECT COUNT(*) FROM oltp.prescribe) AS oltp_cnt,
    (SELECT COUNT(*) FROM dw.hecho_tratamiento) AS dw_cnt,
    (SELECT COUNT(*) FROM oltp.prescribe WHERE f_fin < f_inicio) AS rech_cnt;

-- [V05_INTERVENCIONES]
SELECT
    (SELECT COUNT(*) FROM (
        SELECT DISTINCT ci_pac, id_intervencion, f, number_ingreso FROM oltp.practica
    ) ep) AS oltp_cnt,
    (SELECT COUNT(*) FROM dw.hecho_intervencion) AS dw_cnt,
    0 AS rech_cnt;

-- [V06_DETALLE_FACTURA]
SELECT
    (SELECT COUNT(*) FROM oltp.detalle_factura) AS oltp_cnt,
    (SELECT COUNT(*) FROM dw.hecho_facturacion_linea) AS dw_cnt,
    (SELECT COUNT(*) FROM oltp.detalle_factura WHERE monto < 0 OR precio_unitario < 0) AS rech_cnt;

-- [V07_FACTURAS_ESTADO]
WITH oltp_est AS (
    SELECT
        CASE estado
            WHEN 'EMITIDA' THEN 'Emitida'
            WHEN 'ENVIADA' THEN 'Enviada a aseguradora'
            WHEN 'APROBADA' THEN 'Aprobada por aseguradora'
            WHEN 'PAGADA' THEN 'Pagada'
        END AS estado,
        COUNT(*) AS oltp_cnt
    FROM oltp.factura
    GROUP BY 1
),
dw_est AS (
    SELECT ef.estado, COUNT(*) AS dw_cnt
    FROM dw.hecho_factura_ciclo h
    JOIN dw.dim_estado_factura ef ON ef.sk_estado_factura = h.sk_estado_factura
    GROUP BY 1
)
SELECT
    COALESCE(o.estado, d.estado) AS estado,
    COALESCE(o.oltp_cnt, 0) AS oltp_cnt,
    COALESCE(d.dw_cnt, 0) AS dw_cnt
FROM oltp_est o
FULL OUTER JOIN dw_est d ON d.estado = o.estado
ORDER BY 1;
