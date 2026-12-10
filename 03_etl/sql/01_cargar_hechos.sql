-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 01_cargar_hechos.sql: Cargas SQL set-based stg.limpio_hecho_* -> dw.hecho_*
-- con búsqueda de claves sustitutas (incluyendo vigencia de historia médica,
-- pólizas principal/secundaria y filas especiales -1 / -2).
-- =============================================================================

-- Este archivo sirve como referencia SQL set-based ejecutada por cargar_hechos.py
-- mediante parámetros %(run_id)s. Las consultas se separan por bloque etiquetado.

-- [HECHO_DIAGNOSTICO]
INSERT INTO dw.hecho_diagnostico (
    nk_origen, sk_paciente, sk_historia_medica, sk_medico, sk_area,
    sk_estado_paciente, sk_fecha, sk_diagnostico, nro_ingreso,
    costo_diagnostico, cantidad, run_id_carga, fecha_carga, fecha_actualizacion_dw
)
SELECT
    s.nk_origen,
    COALESCE(dp.sk_paciente, -1),
    COALESCE((
        SELECT dh.sk_historia_medica
        FROM dw.dim_historia_medica dh
        WHERE dh.ci_pac = s.ci_pac
          AND dh.fecha_ini_vigencia <= s.f_elaboracion
          AND s.f_elaboracion < dh.fecha_fin_vigencia
        ORDER BY dh.fecha_ini_vigencia DESC, dh.nro_historia DESC
        LIMIT 1
    ), -1),
    COALESCE(dm.sk_medico, -1),
    COALESCE(da.sk_area, -1),
    COALESCE(de.sk_estado, -1),
    COALESCE(df.sk_fecha, -1),
    COALESCE(dd.sk_diagnostico, -1),
    s.nro_ingreso,
    s.costo_diagnostico,
    s.cantidad,
    %(run_id)s,
    clock_timestamp(),
    clock_timestamp()
FROM stg.limpio_hecho_diagnostico s
LEFT JOIN dw.dim_paciente dp    ON dp.ci_pac = s.ci_pac
LEFT JOIN dw.dim_medico dm      ON dm.ci_medico = s.ci_medico
LEFT JOIN dw.dim_area da        ON da.id_area = s.id_area
LEFT JOIN dw.dim_estado de      ON de.id_estado = s.id_estado_pac
LEFT JOIN dw.dim_fecha df       ON df.fecha = s.f_elaboracion
LEFT JOIN dw.dim_diagnostico dd ON dd.id_diagn = s.id_diagn
ON CONFLICT (nk_origen) DO UPDATE SET
    sk_paciente            = EXCLUDED.sk_paciente,
    sk_historia_medica     = EXCLUDED.sk_historia_medica,
    sk_medico              = EXCLUDED.sk_medico,
    sk_area                = EXCLUDED.sk_area,
    sk_estado_paciente     = EXCLUDED.sk_estado_paciente,
    sk_fecha               = EXCLUDED.sk_fecha,
    sk_diagnostico         = EXCLUDED.sk_diagnostico,
    nro_ingreso            = EXCLUDED.nro_ingreso,
    costo_diagnostico      = EXCLUDED.costo_diagnostico,
    cantidad               = EXCLUDED.cantidad,
    run_id_carga           = EXCLUDED.run_id_carga,
    fecha_actualizacion_dw = clock_timestamp()
RETURNING (xmax = 0) AS es_insert;

-- [HECHO_TRATAMIENTO]
INSERT INTO dw.hecho_tratamiento (
    nk_origen, sk_paciente, sk_historia_medica, sk_medico, sk_area,
    sk_fecha_elaboracion, sk_fecha_inicio, sk_fecha_fin, sk_tratamiento,
    sk_grupo_efecto, nro_ingreso, costo_tratamiento, cant_dias, cantidad,
    run_id_carga, fecha_carga, fecha_actualizacion_dw
)
SELECT
    s.nk_origen,
    COALESCE(dp.sk_paciente, -1),
    COALESCE((
        SELECT dh.sk_historia_medica
        FROM dw.dim_historia_medica dh
        WHERE dh.ci_pac = s.ci_pac
          AND dh.fecha_ini_vigencia <= s.f_elaboracion
          AND s.f_elaboracion < dh.fecha_fin_vigencia
        ORDER BY dh.fecha_ini_vigencia DESC, dh.nro_historia DESC
        LIMIT 1
    ), -1),
    COALESCE(dm.sk_medico, -1),
    COALESCE(da.sk_area, -1),
    COALESCE(dfe.sk_fecha, -1),
    COALESCE(dfi.sk_fecha, -1),
    COALESCE(dff.sk_fecha, -1),
    COALESCE(dt.sk_tratamiento, -1),
    COALESCE(ge.sk_grupo_efecto, -1),
    s.nro_ingreso,
    s.costo_tratamiento,
    s.cant_dias,
    s.cantidad,
    %(run_id)s,
    clock_timestamp(),
    clock_timestamp()
FROM stg.limpio_hecho_tratamiento s
LEFT JOIN dw.dim_paciente dp    ON dp.ci_pac = s.ci_pac
LEFT JOIN dw.dim_medico dm      ON dm.ci_medico = s.ci_medico
LEFT JOIN dw.dim_area da        ON da.id_area = s.id_area
LEFT JOIN dw.dim_fecha dfe      ON dfe.fecha = s.f_elaboracion
LEFT JOIN dw.dim_fecha dfi      ON dfi.fecha = s.f_inicio
LEFT JOIN dw.dim_fecha dff      ON dff.fecha = s.f_fin
LEFT JOIN dw.dim_tratamiento dt ON dt.id_tratamiento = s.id_tratamiento
LEFT JOIN dw.grupo_efecto ge    ON ge.clave_grupo = s.efectos_clave
ON CONFLICT (nk_origen) DO UPDATE SET
    sk_paciente            = EXCLUDED.sk_paciente,
    sk_historia_medica     = EXCLUDED.sk_historia_medica,
    sk_medico              = EXCLUDED.sk_medico,
    sk_area                = EXCLUDED.sk_area,
    sk_fecha_elaboracion   = EXCLUDED.sk_fecha_elaboracion,
    sk_fecha_inicio        = EXCLUDED.sk_fecha_inicio,
    sk_fecha_fin           = EXCLUDED.sk_fecha_fin,
    sk_tratamiento         = EXCLUDED.sk_tratamiento,
    sk_grupo_efecto        = EXCLUDED.sk_grupo_efecto,
    nro_ingreso            = EXCLUDED.nro_ingreso,
    costo_tratamiento      = EXCLUDED.costo_tratamiento,
    cant_dias              = EXCLUDED.cant_dias,
    cantidad               = EXCLUDED.cantidad,
    run_id_carga           = EXCLUDED.run_id_carga,
    fecha_actualizacion_dw = clock_timestamp()
RETURNING (xmax = 0) AS es_insert;

-- [HECHO_INTERVENCION]
INSERT INTO dw.hecho_intervencion (
    nk_origen, sk_paciente, sk_historia_medica, sk_medico_responsable, sk_area,
    sk_fecha, sk_intervencion, sk_riesgo, sk_grupo_equipo, nro_ingreso,
    costo, gasto_equipos, honorario_equipo, duracion_horas, cantidad,
    run_id_carga, fecha_carga, fecha_actualizacion_dw
)
SELECT
    s.nk_origen,
    COALESCE(dp.sk_paciente, -1),
    COALESCE((
        SELECT dh.sk_historia_medica
        FROM dw.dim_historia_medica dh
        WHERE dh.ci_pac = s.ci_pac
          AND dh.fecha_ini_vigencia <= s.f_intervencion
          AND s.f_intervencion < dh.fecha_fin_vigencia
        ORDER BY dh.fecha_ini_vigencia DESC, dh.nro_historia DESC
        LIMIT 1
    ), -1),
    COALESCE(dm.sk_medico, -1),
    COALESCE(da.sk_area, -1),
    COALESCE(df.sk_fecha, -1),
    COALESCE(di.sk_intervencion, -1),
    COALESCE(dr.sk_riesgo, -1),
    COALESCE(ge.sk_grupo_equipo, -1),
    s.nro_ingreso,
    s.costo,
    s.gasto_equipos,
    s.honorario_equipo,
    s.duracion_horas,
    s.cantidad,
    %(run_id)s,
    clock_timestamp(),
    clock_timestamp()
FROM stg.limpio_hecho_intervencion s
LEFT JOIN dw.dim_paciente dp     ON dp.ci_pac = s.ci_pac
LEFT JOIN dw.dim_medico dm       ON dm.ci_medico = s.ci_medico_resp
LEFT JOIN dw.dim_area da         ON da.id_area = s.id_area
LEFT JOIN dw.dim_fecha df        ON df.fecha = s.f_intervencion
LEFT JOIN dw.dim_intervencion di ON di.id_intervencion = s.id_intervencion
LEFT JOIN dw.dim_riesgo dr       ON dr.nivel = s.nivel_riesgo
LEFT JOIN dw.grupo_equipo ge     ON ge.clave_grupo = s.nk_origen
ON CONFLICT (nk_origen) DO UPDATE SET
    sk_paciente            = EXCLUDED.sk_paciente,
    sk_historia_medica     = EXCLUDED.sk_historia_medica,
    sk_medico_responsable  = EXCLUDED.sk_medico_responsable,
    sk_area                = EXCLUDED.sk_area,
    sk_fecha               = EXCLUDED.sk_fecha,
    sk_intervencion        = EXCLUDED.sk_intervencion,
    sk_riesgo              = EXCLUDED.sk_riesgo,
    sk_grupo_equipo        = EXCLUDED.sk_grupo_equipo,
    nro_ingreso            = EXCLUDED.nro_ingreso,
    costo                  = EXCLUDED.costo,
    gasto_equipos          = EXCLUDED.gasto_equipos,
    honorario_equipo       = EXCLUDED.honorario_equipo,
    duracion_horas         = EXCLUDED.duracion_horas,
    cantidad               = EXCLUDED.cantidad,
    run_id_carga           = EXCLUDED.run_id_carga,
    fecha_actualizacion_dw = clock_timestamp()
RETURNING (xmax = 0) AS es_insert;

-- [HECHO_FACTURACION_LINEA]
INSERT INTO dw.hecho_facturacion_linea (
    nk_origen, sk_paciente, sk_medico, sk_area, sk_cliente,
    sk_poliza_principal, sk_poliza_secundaria, sk_tipo_servicio,
    sk_fecha_emision, sk_fecha_servicio, nro_factura, nro_linea,
    nro_ingreso, nro_cama, cantidad, monto_linea, monto_egreso, margen,
    run_id_carga, fecha_carga, fecha_actualizacion_dw
)
SELECT
    s.nk_origen,
    COALESCE(dp.sk_paciente, -1),
    COALESCE(dm.sk_medico, -1),
    COALESCE(da.sk_area, -1),
    COALESCE(dc.sk_cliente, -1),
    COALESCE((
        SELECT p1.sk_poliza
        FROM dw.dim_poliza p1
        WHERE p1.cedula = s.ci_pac AND p1.tipo_poliza = 'PRINCIPAL' AND NOT p1.eliminado_en_origen
        ORDER BY CASE WHEN p1.origen = 'OLTP' THEN 0 ELSE 1 END, p1.sk_poliza DESC
        LIMIT 1
    ), -1),
    COALESCE((
        SELECT p2.sk_poliza
        FROM dw.dim_poliza p2
        WHERE p2.cedula = s.ci_pac AND p2.tipo_poliza = 'SECUNDARIA' AND NOT p2.eliminado_en_origen
        ORDER BY CASE WHEN p2.origen = 'OLTP' THEN 0 ELSE 1 END, p2.sk_poliza DESC
        LIMIT 1
    ), -1),
    COALESCE(dts.sk_tipo_servicio, -1),
    COALESCE(dfe.sk_fecha, -1),
    COALESCE(dfs.sk_fecha, -1),
    s.nro_factura,
    s.nro_linea,
    s.nro_ingreso,
    s.nro_cama,
    s.cantidad,
    s.monto_linea,
    s.monto_egreso,
    s.margen,
    %(run_id)s,
    clock_timestamp(),
    clock_timestamp()
FROM stg.limpio_hecho_facturacion_linea s
LEFT JOIN dw.dim_paciente dp       ON dp.ci_pac = s.ci_pac
LEFT JOIN dw.dim_medico dm         ON dm.ci_medico = s.ci_medico
LEFT JOIN dw.dim_area da           ON da.id_area = s.id_area
LEFT JOIN dw.dim_cliente dc        ON dc.codigo = s.codigo_cliente
LEFT JOIN dw.dim_tipo_servicio dts ON dts.descripcion = s.tipo_servicio
LEFT JOIN dw.dim_fecha dfe         ON dfe.fecha = s.f_emision
LEFT JOIN dw.dim_fecha dfs         ON dfs.fecha = s.f_servicio
ON CONFLICT (nk_origen) DO UPDATE SET
    sk_paciente            = EXCLUDED.sk_paciente,
    sk_medico              = EXCLUDED.sk_medico,
    sk_area                = EXCLUDED.sk_area,
    sk_cliente             = EXCLUDED.sk_cliente,
    sk_poliza_principal    = EXCLUDED.sk_poliza_principal,
    sk_poliza_secundaria   = EXCLUDED.sk_poliza_secundaria,
    sk_tipo_servicio       = EXCLUDED.sk_tipo_servicio,
    sk_fecha_emision       = EXCLUDED.sk_fecha_emision,
    sk_fecha_servicio      = EXCLUDED.sk_fecha_servicio,
    nro_factura            = EXCLUDED.nro_factura,
    nro_linea              = EXCLUDED.nro_linea,
    nro_ingreso            = EXCLUDED.nro_ingreso,
    nro_cama               = EXCLUDED.nro_cama,
    cantidad               = EXCLUDED.cantidad,
    monto_linea            = EXCLUDED.monto_linea,
    monto_egreso           = EXCLUDED.monto_egreso,
    margen                 = EXCLUDED.margen,
    run_id_carga           = EXCLUDED.run_id_carga,
    fecha_actualizacion_dw = clock_timestamp()
RETURNING (xmax = 0) AS es_insert;

-- [HECHO_FACTURA_CICLO]
INSERT INTO dw.hecho_factura_ciclo (
    nk_origen, nro_factura, nro_ingreso, sk_paciente, sk_cliente, sk_estado_factura,
    sk_fecha_emision, sk_fecha_vencimiento, sk_fecha_envio, sk_fecha_aprobacion, sk_fecha_pago,
    monto_total, monto_pagado, saldo_pendiente, cant_lineas,
    dias_emision_envio, dias_envio_aprobacion, dias_aprobacion_pago, dias_emision_pago,
    indicador_pagada, fecha_ultima_actualizacion, run_id_carga, fecha_carga, fecha_actualizacion_dw
)
SELECT
    s.nk_origen,
    s.nro_factura,
    s.nro_ingreso,
    COALESCE(dp.sk_paciente, -1),
    COALESCE(dc.sk_cliente, -1),
    COALESCE(def.sk_estado_factura, -1),
    COALESCE(dfe.sk_fecha, -1),
    COALESCE(dfv.sk_fecha, -1),
    CASE
        WHEN s.tipo_cliente = 'PERSONA' THEN -2
        WHEN s.f_envio IS NULL THEN -1
        ELSE COALESCE(dfenv.sk_fecha, -1)
    END,
    CASE
        WHEN s.tipo_cliente = 'PERSONA' THEN -2
        WHEN s.f_aprobacion IS NULL THEN -1
        ELSE COALESCE(dfapr.sk_fecha, -1)
    END,
    CASE
        WHEN s.f_pago IS NULL THEN -1
        ELSE COALESCE(dfpag.sk_fecha, -1)
    END,
    s.monto_total,
    s.monto_pagado,
    s.saldo_pendiente,
    s.cant_lineas,
    s.dias_emision_envio,
    s.dias_envio_aprobacion,
    s.dias_aprobacion_pago,
    s.dias_emision_pago,
    s.indicador_pagada,
    clock_timestamp(),
    %(run_id)s,
    clock_timestamp(),
    clock_timestamp()
FROM stg.limpio_hecho_factura_ciclo s
LEFT JOIN dw.dim_paciente dp        ON dp.ci_pac = s.ci_pac
LEFT JOIN dw.dim_cliente dc         ON dc.codigo = s.codigo_cliente
LEFT JOIN dw.dim_estado_factura def ON def.estado = s.estado_factura
LEFT JOIN dw.dim_fecha dfe          ON dfe.fecha = s.f_emision
LEFT JOIN dw.dim_fecha dfv          ON dfv.fecha = s.f_vencimiento
LEFT JOIN dw.dim_fecha dfenv        ON dfenv.fecha = s.f_envio
LEFT JOIN dw.dim_fecha dfapr        ON dfapr.fecha = s.f_aprobacion
LEFT JOIN dw.dim_fecha dfpag        ON dfpag.fecha = s.f_pago
ON CONFLICT (nro_factura) DO UPDATE SET
    sk_paciente                = EXCLUDED.sk_paciente,
    sk_cliente                 = EXCLUDED.sk_cliente,
    sk_estado_factura          = EXCLUDED.sk_estado_factura,
    sk_fecha_emision           = EXCLUDED.sk_fecha_emision,
    sk_fecha_vencimiento       = EXCLUDED.sk_fecha_vencimiento,
    sk_fecha_envio             = EXCLUDED.sk_fecha_envio,
    sk_fecha_aprobacion        = EXCLUDED.sk_fecha_aprobacion,
    sk_fecha_pago              = EXCLUDED.sk_fecha_pago,
    monto_total                = EXCLUDED.monto_total,
    monto_pagado               = EXCLUDED.monto_pagado,
    saldo_pendiente            = EXCLUDED.saldo_pendiente,
    cant_lineas                = EXCLUDED.cant_lineas,
    dias_emision_envio         = EXCLUDED.dias_emision_envio,
    dias_envio_aprobacion      = EXCLUDED.dias_envio_aprobacion,
    dias_aprobacion_pago       = EXCLUDED.dias_aprobacion_pago,
    dias_emision_pago          = EXCLUDED.dias_emision_pago,
    indicador_pagada           = EXCLUDED.indicador_pagada,
    fecha_ultima_actualizacion = clock_timestamp(),
    run_id_carga               = EXCLUDED.run_id_carga,
    fecha_actualizacion_dw     = clock_timestamp()
RETURNING (xmax = 0) AS es_insert;

-- [HECHO_EPIDEMIOLOGICO]
INSERT INTO dw.hecho_epidemiologico (
    nk_origen, sk_estado, sk_enfermedad, sk_situacion, sk_fecha_carga,
    archivo_origen, cant_casos, run_id_carga, fecha_carga, fecha_actualizacion_dw
)
SELECT
    'EPI|' || s.id_estado::TEXT || '|' || s.nombre_enfermedad || '|' || TO_CHAR(s.fecha_corte, 'YYYY-MM-DD'),
    COALESCE(de.sk_estado, -1),
    COALESCE(denf.sk_enfermedad, -1),
    COALESCE(ds.sk_situacion, -1),
    COALESCE(df.sk_fecha, -1),
    s.archivo_origen,
    s.cant_casos,
    %(run_id)s,
    clock_timestamp(),
    clock_timestamp()
FROM stg.limpio_epidemiologia s
LEFT JOIN dw.dim_estado de       ON de.id_estado = s.id_estado
LEFT JOIN dw.dim_enfermedad denf ON denf.nombre_enfermedad = s.nombre_enfermedad
LEFT JOIN dw.dim_situacion ds    ON ds.situacion = s.situacion
LEFT JOIN dw.dim_fecha df        ON df.fecha = s.fecha_corte
ON CONFLICT (nk_origen) DO UPDATE SET
    sk_situacion           = EXCLUDED.sk_situacion,
    archivo_origen         = EXCLUDED.archivo_origen,
    cant_casos             = EXCLUDED.cant_casos,
    run_id_carga           = EXCLUDED.run_id_carga,
    fecha_actualizacion_dw = clock_timestamp()
RETURNING (xmax = 0) AS es_insert;
