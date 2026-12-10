-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 03_indicadores_vs_oltp.sql: Cálculo independiente de los 8 indicadores desde
-- OLTP (sin tocar el esquema dw) vs vistas dw.v_ind1 ... dw.v_ind8 (V14–V21).
-- =============================================================================

-- [V14_IND1_OLTP]
SELECT
    e.descripcion AS especialidad,
    ROUND(SUM(d.costo) / COUNT(*), 4) AS costo_promedio,
    COUNT(*) AS diagnosticos
FROM oltp.realiza r
JOIN oltp.diagn d ON d.id_diagn = r.id_diagn
JOIN oltp.medico m ON m.ci_medico = r.ci_medico
JOIN oltp.especialidad e ON e.id_especialidad = m.id_especialidad
GROUP BY e.descripcion
ORDER BY e.descripcion;

-- [V14_IND1_DW]
SELECT
    especialidad_principal AS especialidad,
    ROUND(SUM(costo_diagnostico) / SUM(cantidad), 4) AS costo_promedio,
    SUM(cantidad) AS diagnosticos
FROM dw.v_ind1
GROUP BY especialidad_principal
ORDER BY especialidad_principal;

-- [V15_IND2_DW]
SELECT
    tipo_diagnostico,
    COUNT(DISTINCT CASE WHEN tiene_comorbilidad THEN ci_pac END) AS pac_comorb,
    COUNT(DISTINCT ci_pac) AS pac_total,
    ROUND(COUNT(DISTINCT CASE WHEN tiene_comorbilidad THEN ci_pac END) * 100.0 / NULLIF(COUNT(DISTINCT ci_pac), 0), 4) AS pct_comorb
FROM dw.v_ind2
GROUP BY tipo_diagnostico
ORDER BY tipo_diagnostico;

-- [V16_IND3_OLTP]
WITH proto AS (
    SELECT
        a.id_tratamiento,
        a.id_medicina,
        (m.precio_unitario * a.dosis_diaria * a.cant_dias) AS costo_m,
        SUM(m.precio_unitario * a.dosis_diaria * a.cant_dias) OVER (PARTITION BY a.id_tratamiento) AS costo_t
    FROM oltp.aplica a
    JOIN oltp.medicina m ON m.id_medicina = a.id_medicina
)
SELECT
    med.nombre AS medicina,
    ROUND(SUM(t.costo * (pr.costo_m / pr.costo_t)), 2) AS costo_asignado
FROM oltp.prescribe p
JOIN oltp.tratamiento t ON t.id_tratamiento = p.id_tratamiento
JOIN proto pr ON pr.id_tratamiento = p.id_tratamiento
JOIN oltp.medicina med ON med.id_medicina = pr.id_medicina
WHERE p.f_fin >= p.f_inicio
GROUP BY med.nombre
ORDER BY med.nombre;

-- [V16_IND3_DW]
SELECT
    medicina,
    ROUND(SUM(costo_asignado), 2) AS costo_asignado
FROM dw.v_ind3
GROUP BY medicina
ORDER BY medicina;

-- [V17_IND4_OLTP]
WITH ep AS (
    SELECT DISTINCT ON (ci_pac, id_intervencion, f, number_ingreso)
           COALESCE(NULLIF(UPPER(TRIM(riesgo)), ''), 'Desconocido') AS nivel_riesgo,
           costo,
           duracion
    FROM oltp.practica
    ORDER BY ci_pac, id_intervencion, f, number_ingreso, es_responsable DESC, ci_medico
)
SELECT
    nivel_riesgo,
    COUNT(*) AS episodios,
    ROUND(SUM(costo) / COUNT(*), 4) AS costo_promedio,
    ROUND(SUM(duracion) / COUNT(*), 4) AS duracion_promedio
FROM ep
GROUP BY nivel_riesgo
ORDER BY nivel_riesgo;

-- [V17_IND4_DW]
SELECT
    nivel_riesgo,
    SUM(cantidad) AS episodios,
    ROUND(SUM(costo) / SUM(cantidad), 4) AS costo_promedio,
    ROUND(SUM(duracion_horas) / SUM(cantidad), 4) AS duracion_promedio
FROM dw.v_ind4
GROUP BY nivel_riesgo
ORDER BY nivel_riesgo;

-- [V18_IND5_OLTP]
WITH costo_diario_trat AS (
    SELECT a.id_tratamiento, SUM(m.precio_unitario * a.dosis_diaria) AS costo_dia
    FROM oltp.aplica a
    JOIN oltp.medicina m ON m.id_medicina = a.id_medicina
    GROUP BY a.id_tratamiento
),
ep_egreso AS (
    SELECT DISTINCT ON (ci_pac, id_intervencion, f, number_ingreso)
           ci_pac, id_intervencion, f, number_ingreso, (gasto_equipos + honorario_equipo) AS egreso_ep
    FROM oltp.practica
    ORDER BY ci_pac, id_intervencion, f, number_ingreso, es_responsable DESC, ci_medico
),
lineas AS (
    SELECT
        e.descripcion AS especialidad,
        'T' || EXTRACT(QUARTER FROM f.f_emision)::INTEGER::TEXT || '-' || EXTRACT(YEAR FROM f.f_emision)::INTEGER::TEXT AS nombre_trimestre,
        df.monto AS ingreso,
        CASE df.id_tipo_servicio
            WHEN 1 THEN d.costo_operativo * df.cantidad
            WHEN 2 THEN COALESCE(cdt.costo_dia, 0) * COALESCE(pr.cant_dias, 1)
            WHEN 3 THEN COALESCE(ep.egreso_ep, 0)
            WHEN 4 THEN df.cantidad * COALESCE(ar.costo_operativo_diario_cama, 0)
        END AS egreso
    FROM oltp.detalle_factura df
    JOIN oltp.factura f ON f.nro_factura = df.nro_factura
    JOIN oltp.medico m ON m.ci_medico = df.ci_medico
    JOIN oltp.especialidad e ON e.id_especialidad = m.id_especialidad
    LEFT JOIN oltp.diagn d ON d.id_diagn = df.id_diagn
    LEFT JOIN costo_diario_trat cdt ON cdt.id_tratamiento = df.id_tratamiento
    LEFT JOIN oltp.prescribe pr
      ON pr.ci_medico = df.ci_medico AND pr.ci_pac = df.ci_pac
     AND pr.id_tratamiento = df.id_tratamiento AND pr.f_elaboracion = df.f_servicio
    LEFT JOIN ep_egreso ep
      ON ep.ci_pac = df.ci_pac AND ep.id_intervencion = df.id_intervencion
     AND ep.f = df.f_servicio AND ep.number_ingreso = df.number_ingreso
    LEFT JOIN oltp.cama cama ON cama.id_number_cama = df.id_number_cama
    LEFT JOIN oltp.area ar ON ar.id_area = cama.id_area_hospital
    WHERE df.monto >= 0 AND df.precio_unitario >= 0
)
SELECT
    especialidad,
    nombre_trimestre,
    ROUND(SUM(ingreso), 2) AS ingresos,
    ROUND(SUM(egreso), 2) AS egresos,
    ROUND(SUM(ingreso) / NULLIF(SUM(egreso), 0), 4) AS relacion
FROM lineas
GROUP BY especialidad, nombre_trimestre
ORDER BY especialidad, nombre_trimestre;

-- [V18_IND5_DW]
SELECT
    especialidad_principal AS especialidad,
    nombre_trimestre,
    ROUND(SUM(monto_linea), 2) AS ingresos,
    ROUND(SUM(monto_egreso), 2) AS egresos,
    ROUND(SUM(monto_linea) / NULLIF(SUM(monto_egreso), 0), 4) AS relacion
FROM dw.v_ind5
GROUP BY especialidad_principal, nombre_trimestre
ORDER BY especialidad_principal, nombre_trimestre;

-- [V19_IND6_OLTP]
WITH corte AS (SELECT MAX(f_emision) AS fc FROM oltp.factura)
SELECT
    CASE tipo_cliente WHEN 'PERSONA' THEN 'Persona' ELSE 'Aseguradora' END AS tipo_cliente,
    COUNT(*) FILTER (WHERE estado <> 'PAGADA' AND (corte.fc - f_emision) > 60) AS pend_mas_60,
    COUNT(*) FILTER (WHERE estado <> 'PAGADA') AS pend_total,
    ROUND(
        COUNT(*) FILTER (WHERE estado <> 'PAGADA' AND (corte.fc - f_emision) > 60) * 100.0
        / NULLIF(COUNT(*) FILTER (WHERE estado <> 'PAGADA'), 0), 4
    ) AS pct_mas_60
FROM oltp.factura, corte
GROUP BY 1
ORDER BY 1;

-- [V19_IND6_DW]
WITH corte AS (SELECT MAX(fecha_emision) AS fc FROM dw.v_ind6)
SELECT
    tipo_cliente,
    COUNT(*) FILTER (WHERE es_pendiente AND (corte.fc - fecha_emision) > 60) AS pend_mas_60,
    COUNT(*) FILTER (WHERE es_pendiente) AS pend_total,
    ROUND(
        COUNT(*) FILTER (WHERE es_pendiente AND (corte.fc - fecha_emision) > 60) * 100.0
        / NULLIF(COUNT(*) FILTER (WHERE es_pendiente), 0), 4
    ) AS pct_mas_60
FROM dw.v_ind6, corte
GROUP BY 1
ORDER BY 1;

-- [V20_IND7_DW]
SELECT
    empresa_codigo,
    SUM(tiene_cobertura_efectiva) AS cubiertas,
    SUM(linea_base) AS total_lineas,
    ROUND(SUM(tiene_cobertura_efectiva) * 100.0 / NULLIF(SUM(linea_base), 0), 4) AS tasa_cobertura
FROM dw.v_ind7
GROUP BY empresa_codigo
ORDER BY empresa_codigo;

-- [V21_IND8_DW]
WITH corte AS (SELECT MAX(fecha_corte) AS fc FROM dw.v_ind8)
SELECT
    nombre_estado,
    SUM(casos_alarma) AS casos_alarma,
    poblacion,
    ROUND(SUM(casos_alarma) * 100000.0 / NULLIF(poblacion, 0), 4) AS tasa_100k
FROM dw.v_ind8, corte
WHERE fecha_corte = corte.fc
GROUP BY nombre_estado, poblacion
ORDER BY nombre_estado;
