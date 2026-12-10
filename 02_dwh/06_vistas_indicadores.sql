-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 06_vistas_indicadores.sql: Vistas dw.v_ind1 ... dw.v_ind8 en grano fino
-- Regla crítica (§9): exponen numerador y denominador junto con todas las
-- columnas filtrables. Nunca precalculan ni promedian ratios.
-- =============================================================================

SET client_encoding = 'UTF8';

-- -----------------------------------------------------------------------------
-- Ind. 1: Costo promedio de diagnóstico por especialidad
-- Fórmula: SUM(costo_diagnostico) / SUM(cantidad)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind1 AS
SELECT
    h.sk_hecho_diagnostico,
    f.fecha,
    f.anio,
    f.semestre,
    f.trimestre,
    f.nombre_trimestre,
    f.mes_num,
    f.anio_mes,
    m.ci_medico,
    m.nombre_completo AS medico,
    m.especialidad_principal,
    d.tipo AS tipo_diagnostico,
    d.nombre AS nombre_diagnostico,
    e.nombre_estado AS estado_paciente,
    e.region AS region_paciente,
    p.ci_pac,
    p.nombre_completo AS paciente,
    h.nro_ingreso,
    h.costo_diagnostico,
    h.cantidad
FROM dw.hecho_diagnostico h
JOIN dw.dim_fecha f       ON f.sk_fecha = h.sk_fecha
JOIN dw.dim_medico m      ON m.sk_medico = h.sk_medico
JOIN dw.dim_diagnostico d ON d.sk_diagnostico = h.sk_diagnostico
JOIN dw.dim_estado e      ON e.sk_estado = h.sk_estado_paciente
JOIN dw.dim_paciente p    ON p.sk_paciente = h.sk_paciente;

-- -----------------------------------------------------------------------------
-- Ind. 2: % de pacientes diagnosticados con comorbilidad previa (HTA o diabetes)
-- Fórmula: COUNT(DISTINCT ci_pac WHERE tiene_comorbilidad) / COUNT(DISTINCT ci_pac) * 100
-- 'Desconocido' no cuenta como SI; se expone indicador de dato desconocido aparte.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind2 AS
SELECT
    h.sk_hecho_diagnostico,
    f.fecha,
    f.anio,
    f.semestre,
    f.trimestre,
    f.anio_mes,
    p.ci_pac,
    p.cedula_formateada,
    p.nombre_completo AS paciente,
    d.tipo AS tipo_diagnostico,
    m.especialidad_principal,
    e.nombre_estado AS estado_paciente,
    e.region AS region_paciente,
    p.hipertenso,
    p.diabetes,
    (p.hipertenso = 'SI' OR p.diabetes = 'SI') AS tiene_comorbilidad,
    (NOT (p.hipertenso = 'SI' OR p.diabetes = 'SI')
     AND (p.hipertenso = 'Desconocido' OR p.diabetes = 'Desconocido')) AS dato_desconocido
FROM dw.hecho_diagnostico h
JOIN dw.dim_fecha f       ON f.sk_fecha = h.sk_fecha
JOIN dw.dim_paciente p    ON p.sk_paciente = h.sk_paciente
JOIN dw.dim_diagnostico d ON d.sk_diagnostico = h.sk_diagnostico
JOIN dw.dim_medico m      ON m.sk_medico = h.sk_medico
JOIN dw.dim_estado e      ON e.sk_estado = h.sk_estado_paciente;

-- -----------------------------------------------------------------------------
-- Ind. 3: Costo de tratamientos asignado por medicina (factor ponderado por costo, C6)
-- Fórmula: SUM(costo_tratamiento * factor_ponderacion)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind3 AS
SELECT
    h.sk_hecho_tratamiento,
    fe.fecha AS fecha_elaboracion,
    fe.anio,
    fe.semestre,
    fe.trimestre,
    fe.anio_mes,
    t.id_tratamiento,
    t.descripcion AS tratamiento,
    me.sk_medicina,
    me.id_medicina,
    me.nombre AS medicina,
    me.presentacion,
    me.proveedor_nombre,
    me.tipo_proveedor,
    m.especialidad_principal,
    p.estado AS estado_paciente,
    p.region AS region_paciente,
    h.cant_dias,
    h.costo_tratamiento,
    b.factor_ponderacion,
    (h.costo_tratamiento * b.factor_ponderacion)::NUMERIC(14, 6) AS costo_asignado,
    h.cantidad
FROM dw.hecho_tratamiento h
JOIN dw.dim_fecha fe                  ON fe.sk_fecha = h.sk_fecha_elaboracion
JOIN dw.dim_tratamiento t             ON t.sk_tratamiento = h.sk_tratamiento
JOIN dw.bridge_tratamiento_medicina b ON b.sk_tratamiento = h.sk_tratamiento
JOIN dw.dim_medicina me               ON me.sk_medicina = b.sk_medicina
JOIN dw.dim_medico m                  ON m.sk_medico = h.sk_medico
JOIN dw.dim_paciente p                ON p.sk_paciente = h.sk_paciente;

-- -----------------------------------------------------------------------------
-- Ind. 4: Costo y duración promedio de intervención por nivel de riesgo
-- Grano: un episodio quirúrgico (sin multiplicar por equipo).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind4 AS
SELECT
    h.sk_hecho_intervencion,
    f.fecha,
    f.anio,
    f.semestre,
    f.trimestre,
    f.anio_mes,
    r.nivel AS nivel_riesgo,
    r.orden AS orden_riesgo,
    i.tipo AS tipo_intervencion,
    i.descripcion AS intervencion,
    a.nombre_area,
    a.especialidad_area,
    m.especialidad_principal,
    m.nombre_completo AS medico_responsable,
    p.estado AS estado_paciente,
    p.region AS region_paciente,
    ge.n_medicos,
    ge.n_personal,
    h.nro_ingreso,
    h.costo,
    h.gasto_equipos,
    h.honorario_equipo,
    h.duracion_horas,
    h.cantidad
FROM dw.hecho_intervencion h
JOIN dw.dim_fecha f        ON f.sk_fecha = h.sk_fecha
JOIN dw.dim_riesgo r       ON r.sk_riesgo = h.sk_riesgo
JOIN dw.dim_intervencion i ON i.sk_intervencion = h.sk_intervencion
JOIN dw.dim_area a         ON a.sk_area = h.sk_area
JOIN dw.dim_medico m       ON m.sk_medico = h.sk_medico_responsable
JOIN dw.dim_paciente p     ON p.sk_paciente = h.sk_paciente
JOIN dw.grupo_equipo ge    ON ge.sk_grupo_equipo = h.sk_grupo_equipo;

-- -----------------------------------------------------------------------------
-- Ind. 5: Relación ingresos–egresos por especialidad y trimestre (C8)
-- Fórmula: SUM(monto_linea) / SUM(monto_egreso) sobre el MISMO conjunto de líneas.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind5 AS
SELECT
    h.sk_hecho_facturacion_linea,
    h.nro_factura,
    h.nro_linea,
    h.nro_ingreso,
    fe.fecha AS fecha_emision,
    fs.fecha AS fecha_servicio,
    fe.anio,
    fe.semestre,
    fe.trimestre,
    fe.nombre_trimestre,
    fe.anio_mes,
    ts.descripcion AS tipo_servicio,
    m.especialidad_principal,
    a.nombre_area,
    a.especialidad_area,
    p.estado AS estado_paciente,
    p.region AS region_paciente,
    c.tipo_cliente,
    c.nombre_cliente,
    CASE WHEN c.codigo LIKE 'A-%' THEN SUBSTRING(c.codigo FROM 3) ELSE NULL END AS aseguradora_codigo,
    h.cantidad,
    h.monto_linea,
    h.monto_egreso,
    h.margen
FROM dw.hecho_facturacion_linea h
JOIN dw.dim_fecha fe        ON fe.sk_fecha = h.sk_fecha_emision
JOIN dw.dim_fecha fs        ON fs.sk_fecha = h.sk_fecha_servicio
JOIN dw.dim_tipo_servicio ts ON ts.sk_tipo_servicio = h.sk_tipo_servicio
JOIN dw.dim_medico m        ON m.sk_medico = h.sk_medico
JOIN dw.dim_area a          ON a.sk_area = h.sk_area
JOIN dw.dim_paciente p      ON p.sk_paciente = h.sk_paciente
JOIN dw.dim_cliente c       ON c.sk_cliente = h.sk_cliente;

-- -----------------------------------------------------------------------------
-- Ind. 6: % de facturas pendientes con más de 60 días por tipo de cliente
-- Usa hecho_factura_ciclo (instantánea acumulativa). La fecha_corte se pasa
-- como parámetro al consultar (por defecto MAX(fecha_emision), NUNCA CURRENT_DATE).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind6 AS
SELECT
    h.sk_hecho_factura_ciclo,
    h.nro_factura,
    h.nro_ingreso,
    fe.fecha AS fecha_emision,
    fv.fecha AS fecha_vencimiento,
    fenv.fecha AS fecha_envio,
    fapr.fecha AS fecha_aprobacion,
    fpag.fecha AS fecha_pago,
    fe.anio,
    fe.semestre,
    fe.trimestre,
    fe.anio_mes,
    c.codigo AS codigo_cliente,
    c.tipo_cliente,
    c.nombre_cliente,
    CASE WHEN c.codigo LIKE 'A-%' THEN SUBSTRING(c.codigo FROM 3) ELSE 'Sin aseguradora' END AS aseguradora_codigo,
    CASE WHEN c.tipo_cliente = 'Aseguradora' THEN c.nombre_cliente ELSE 'Sin aseguradora' END AS aseguradora_nombre,
    ef.estado AS estado_factura,
    ef.es_pendiente,
    p.ci_pac,
    p.nombre_completo AS paciente,
    p.estado AS estado_paciente,
    p.region AS region_paciente,
    h.monto_total,
    h.monto_pagado,
    h.saldo_pendiente,
    h.cant_lineas,
    h.dias_emision_envio,
    h.dias_envio_aprobacion,
    h.dias_aprobacion_pago,
    h.dias_emision_pago,
    h.indicador_pagada
FROM dw.hecho_factura_ciclo h
JOIN dw.dim_fecha fe         ON fe.sk_fecha = h.sk_fecha_emision
JOIN dw.dim_fecha fv         ON fv.sk_fecha = h.sk_fecha_vencimiento
JOIN dw.dim_fecha fenv       ON fenv.sk_fecha = h.sk_fecha_envio
JOIN dw.dim_fecha fapr       ON fapr.sk_fecha = h.sk_fecha_aprobacion
JOIN dw.dim_fecha fpag       ON fpag.sk_fecha = h.sk_fecha_pago
JOIN dw.dim_cliente c        ON c.sk_cliente = h.sk_cliente
JOIN dw.dim_estado_factura ef ON ef.sk_estado_factura = h.sk_estado_factura
JOIN dw.dim_paciente p       ON p.sk_paciente = h.sk_paciente;

-- -----------------------------------------------------------------------------
-- Ind. 7: Tasa de cobertura quirúrgica efectiva por aseguradora (C10)
-- Base: líneas de Intervención de pacientes con póliza (principal o secundaria)
-- de la aseguradora X, SIN duplicar líneas si ambas pólizas son de la misma
-- aseguradora. Numerador: líneas cuya póliza tiene cirugia='SI' y aprobada='SI'.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind7 AS
WITH lineas_poliza AS (
    SELECT
        h.sk_hecho_facturacion_linea,
        h.nro_factura,
        h.nro_linea,
        fe.fecha AS fecha_emision,
        fs.fecha AS fecha_servicio,
        fe.anio,
        fe.semestre,
        fe.trimestre,
        fe.anio_mes,
        p.empresa_codigo,
        p.empresa_nombre,
        p.tipo_poliza,
        p.cirugia,
        p.aprobada,
        CASE WHEN p.cirugia = 'SI' AND p.aprobada = 'SI' THEN 1 ELSE 0 END AS tiene_cobertura_efectiva,
        h.monto_linea,
        CASE
            WHEN c.codigo = 'A-' || p.empresa_codigo THEN h.monto_linea
            ELSE 0::NUMERIC(14, 2)
        END AS monto_facturado_aseguradora,
        pac.estado AS estado_paciente,
        pac.region AS region_paciente,
        m.especialidad_principal,
        ROW_NUMBER() OVER (
            PARTITION BY h.sk_hecho_facturacion_linea, p.empresa_codigo
            ORDER BY
                CASE WHEN p.cirugia = 'SI' AND p.aprobada = 'SI' THEN 0 ELSE 1 END,
                CASE WHEN p.tipo_poliza = 'PRINCIPAL' THEN 0 ELSE 1 END
        ) AS rn
    FROM dw.hecho_facturacion_linea h
    JOIN dw.dim_tipo_servicio ts ON ts.sk_tipo_servicio = h.sk_tipo_servicio
    JOIN dw.dim_fecha fe         ON fe.sk_fecha = h.sk_fecha_emision
    JOIN dw.dim_fecha fs         ON fs.sk_fecha = h.sk_fecha_servicio
    JOIN dw.dim_cliente c        ON c.sk_cliente = h.sk_cliente
    JOIN dw.dim_paciente pac     ON pac.sk_paciente = h.sk_paciente
    JOIN dw.dim_medico m         ON m.sk_medico = h.sk_medico
    JOIN LATERAL (
        VALUES (h.sk_poliza_principal), (h.sk_poliza_secundaria)
    ) AS roles(sk_pol) ON TRUE
    JOIN dw.dim_poliza p ON p.sk_poliza = roles.sk_pol
    WHERE ts.descripcion = 'Intervención'
      AND p.sk_poliza <> -1
)
SELECT
    sk_hecho_facturacion_linea,
    nro_factura,
    nro_linea,
    fecha_emision,
    fecha_servicio,
    anio,
    semestre,
    trimestre,
    anio_mes,
    empresa_codigo,
    empresa_nombre,
    tipo_poliza,
    cirugia,
    aprobada,
    tiene_cobertura_efectiva,
    1 AS linea_base,
    monto_linea,
    monto_facturado_aseguradora,
    estado_paciente,
    region_paciente,
    especialidad_principal
FROM lineas_poliza
WHERE rn = 1;

-- -----------------------------------------------------------------------------
-- Ind. 8: Tasa de alarma epidemiológica por 100.000 habitantes (C7)
-- Semiaditiva: filtrar siempre por un corte (fecha_carga) antes de agregar.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dw.v_ind8 AS
SELECT
    h.sk_hecho_epi,
    fc.fecha AS fecha_corte,
    h.archivo_origen,
    e.id_estado,
    e.nombre_estado,
    e.region,
    e.pais,
    e.capital,
    e.latitud,
    e.longitud,
    e.poblacion,
    e.poblacion_sospechosa,
    e.fuente_poblacion,
    enf.nombre_enfermedad,
    s.situacion,
    s.nivel_severidad,
    h.cant_casos,
    CASE WHEN s.situacion = 'ALARMA' THEN h.cant_casos ELSE 0 END AS casos_alarma
FROM dw.hecho_epidemiologico h
JOIN dw.dim_fecha fc      ON fc.sk_fecha = h.sk_fecha_carga
JOIN dw.dim_estado e      ON e.sk_estado = h.sk_estado
JOIN dw.dim_enfermedad enf ON enf.sk_enfermedad = h.sk_enfermedad
JOIN dw.dim_situacion s   ON s.sk_situacion = h.sk_situacion;
