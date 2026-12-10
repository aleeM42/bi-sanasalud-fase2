-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 05_dim_fecha.sql: Poblado de dim_fecha (2014-01-01 a 2027-12-31 = 5.113 días)
-- más filas especiales (-1 Sin fecha / Pendiente, -2 No aplica).
-- Nombres en español generados por código (independientes del locale del SO).
-- =============================================================================

SET client_encoding = 'UTF8';

TRUNCATE TABLE dw.dim_fecha CASCADE;

INSERT INTO dw.dim_fecha (
    sk_fecha, fecha, dia, dia_semana_num, dia_semana_nombre, semana_anio,
    mes_num, mes_nombre, anio_mes, trimestre, nombre_trimestre, semestre, anio, es_fin_semana
) VALUES
    (-1, NULL, NULL, NULL, 'Sin fecha / Pendiente', NULL, NULL, 'Sin fecha', 'Sin fecha', NULL, 'Sin fecha', NULL, NULL, FALSE),
    (-2, NULL, NULL, NULL, 'No aplica', NULL, NULL, 'No aplica', 'No aplica', NULL, 'No aplica', NULL, NULL, FALSE);

INSERT INTO dw.dim_fecha (
    sk_fecha, fecha, dia, dia_semana_num, dia_semana_nombre, semana_anio,
    mes_num, mes_nombre, anio_mes, trimestre, nombre_trimestre, semestre, anio, es_fin_semana
)
SELECT
    TO_CHAR(d, 'YYYYMMDD')::INTEGER AS sk_fecha,
    d::DATE AS fecha,
    EXTRACT(DAY FROM d)::INTEGER AS dia,
    EXTRACT(ISODOW FROM d)::INTEGER AS dia_semana_num,
    CASE EXTRACT(ISODOW FROM d)::INTEGER
        WHEN 1 THEN 'Lunes'
        WHEN 2 THEN 'Martes'
        WHEN 3 THEN 'Miércoles'
        WHEN 4 THEN 'Jueves'
        WHEN 5 THEN 'Viernes'
        WHEN 6 THEN 'Sábado'
        WHEN 7 THEN 'Domingo'
    END AS dia_semana_nombre,
    EXTRACT(WEEK FROM d)::INTEGER AS semana_anio,
    EXTRACT(MONTH FROM d)::INTEGER AS mes_num,
    CASE EXTRACT(MONTH FROM d)::INTEGER
        WHEN 1 THEN 'Enero'
        WHEN 2 THEN 'Febrero'
        WHEN 3 THEN 'Marzo'
        WHEN 4 THEN 'Abril'
        WHEN 5 THEN 'Mayo'
        WHEN 6 THEN 'Junio'
        WHEN 7 THEN 'Julio'
        WHEN 8 THEN 'Agosto'
        WHEN 9 THEN 'Septiembre'
        WHEN 10 THEN 'Octubre'
        WHEN 11 THEN 'Noviembre'
        WHEN 12 THEN 'Diciembre'
    END AS mes_nombre,
    TO_CHAR(d, 'YYYY-MM') AS anio_mes,
    EXTRACT(QUARTER FROM d)::INTEGER AS trimestre,
    'T' || EXTRACT(QUARTER FROM d)::INTEGER::TEXT || '-' || EXTRACT(YEAR FROM d)::INTEGER::TEXT AS nombre_trimestre,
    CASE WHEN EXTRACT(MONTH FROM d) <= 6 THEN 1 ELSE 2 END AS semestre,
    EXTRACT(YEAR FROM d)::INTEGER AS anio,
    EXTRACT(ISODOW FROM d)::INTEGER IN (6, 7) AS es_fin_semana
FROM generate_series('2014-01-01'::DATE, '2027-12-31'::DATE, INTERVAL '1 day') AS d;
