-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 00_filas_especiales.sql: Inserción idempotente de filas especiales (-1) y
-- dimensiones estáticas (tipo de servicio, estado de factura, riesgo, situación).
-- =============================================================================

SET client_encoding = 'UTF8';

INSERT INTO dw.dim_estado (
    sk_estado, id_estado, nombre_estado, region, pais, capital, latitud, longitud, poblacion, poblacion_sospechosa, fuente_poblacion, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', 'Venezuela', 'Desconocido', NULL, NULL, NULL, FALSE, 'Especial', 'SPECIAL_-1'
) ON CONFLICT (sk_estado) DO NOTHING;

INSERT INTO dw.dim_paciente (
    sk_paciente, ci_pac, cedula_formateada, nombre, apellido, nombre_completo,
    sexo, estado_civil, nacionalidad, f_nacimiento, banda_etaria, tipo_sangre,
    ciudad, estado, region, hipertenso, artritis, osteoporosis, diabetes,
    tiene_historia, tiene_poliza, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido',
    'Desconocido', 'Desconocido', 'Desconocido', NULL, 'Desconocido', 'Desconocido',
    'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido',
    FALSE, FALSE, 'SPECIAL_-1'
) ON CONFLICT (sk_paciente) DO NOTHING;

INSERT INTO dw.dim_historia_medica (
    sk_historia_medica, ci_pac, nro_historia, fecha_registro, fecha_imputada,
    edad_registrada, peso_actual, peso_ideal, diferencia_peso, tension_texto,
    tension_sistolica, tension_diastolica, categoria_tension, fumador,
    prob_respiratorios, fecha_ini_vigencia, fecha_fin_vigencia, vigente, hash_atributos
) VALUES (
    -1, -1, -1, NULL, FALSE,
    NULL, NULL, NULL, NULL, 'Sin historia',
    NULL, NULL, 'Sin historia', 'Desconocido',
    'Desconocido', DATE '1900-01-01', DATE '9999-12-31', TRUE, 'SPECIAL_-1'
) ON CONFLICT (sk_historia_medica) DO NOTHING;

INSERT INTO dw.dim_medico (
    sk_medico, ci_medico, cod_colegio_medico, nombre, apellido, nombre_completo,
    sexo, estado_civil, f_nacimiento, f_contratacion, especialidad_principal,
    ciudad, estado, region, hash_atributos
) VALUES (
    -1, -1, NULL, 'Desconocido', 'Desconocido', 'Desconocido',
    'Desconocido', 'Desconocido', NULL, NULL, 'Desconocido',
    'Desconocido', 'Desconocido', 'Desconocido', 'SPECIAL_-1'
) ON CONFLICT (sk_medico) DO NOTHING;

INSERT INTO dw.dim_area (
    sk_area, id_area, nombre_area, especialidad_area, piso, pasillo,
    ci_medico_encargado, medico_encargado, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', NULL, NULL,
    NULL, 'Desconocido', 'SPECIAL_-1'
) ON CONFLICT (sk_area) DO NOTHING;

INSERT INTO dw.dim_personal_sanitario (
    sk_personal, ci_personal, nombre_completo, funcion, especialidad_area,
    piso, pasillo, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', 'Desconocido',
    NULL, NULL, 'SPECIAL_-1'
) ON CONFLICT (sk_personal) DO NOTHING;

INSERT INTO dw.dim_diagnostico (
    sk_diagnostico, id_diagn, tipo, nombre, descripcion, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', 'Desconocido', 'SPECIAL_-1'
) ON CONFLICT (sk_diagnostico) DO NOTHING;

INSERT INTO dw.dim_tratamiento (
    sk_tratamiento, id_tratamiento, descripcion, n_medicinas, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 0, 'SPECIAL_-1'
) ON CONFLICT (sk_tratamiento) DO NOTHING;

INSERT INTO dw.dim_medicina (
    sk_medicina, id_medicina, nombre, presentacion, posologia, efectos_secundarios_catalogo,
    proveedor_nombre, proveedor_rif, tipo_proveedor, proveedor_ciudad, proveedor_estado, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido',
    'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido', 'Desconocido', 'SPECIAL_-1'
) ON CONFLICT (sk_medicina) DO NOTHING;

INSERT INTO dw.dim_efecto_secundario (
    sk_efecto, id_efecto, descripcion, gravedad, hash_atributos
) VALUES (
    -1, -1, 'Sin efectos secundarios', 'NINGUNO', 'SPECIAL_-1'
) ON CONFLICT (sk_efecto) DO NOTHING;

INSERT INTO dw.dim_intervencion (
    sk_intervencion, id_intervencion, tipo, descripcion, hash_atributos
) VALUES (
    -1, -1, 'Desconocido', 'Desconocido', 'SPECIAL_-1'
) ON CONFLICT (sk_intervencion) DO NOTHING;

INSERT INTO dw.dim_riesgo (sk_riesgo, nivel, orden, hash_atributos) VALUES
    (-1, 'Desconocido', 0, 'SPECIAL_-1'),
    (1, 'BAJO', 1, 'RIESGO_BAJO'),
    (2, 'MEDIO', 2, 'RIESGO_MEDIO'),
    (3, 'ALTO', 3, 'RIESGO_ALTO')
ON CONFLICT (sk_riesgo) DO NOTHING;

INSERT INTO dw.dim_cliente (sk_cliente, codigo, tipo_cliente, nombre_cliente, hash_atributos) VALUES
    (-1, 'DESCONOCIDO', 'Desconocido', 'Desconocido', 'SPECIAL_-1')
ON CONFLICT (sk_cliente) DO NOTHING;

INSERT INTO dw.dim_poliza (
    sk_poliza, cedula, empresa_codigo, empresa_nombre, tipo_poliza,
    es_titular, hospitalizacion, cirugia, maternidad, radiografias,
    examenes, ambulancia, monto_cobertura, aprobada, origen, hash_atributos
) VALUES (
    -1, -1, 'SIN_POLIZA', 'Sin póliza', 'NINGUNA',
    'NO', 'NO', 'NO', 'NO', 'NO',
    'NO', 'NO', 0, 'NO', 'SISTEMA', 'SPECIAL_-1'
) ON CONFLICT (sk_poliza) DO NOTHING;

INSERT INTO dw.dim_tipo_servicio (sk_tipo_servicio, descripcion, hash_atributos) VALUES
    (-1, 'Desconocido', 'SPECIAL_-1'),
    (1, 'Diagnóstico', 'TS_1'),
    (2, 'Tratamiento', 'TS_2'),
    (3, 'Intervención', 'TS_3'),
    (4, 'Hospitalización', 'TS_4')
ON CONFLICT (sk_tipo_servicio) DO NOTHING;

INSERT INTO dw.dim_estado_factura (sk_estado_factura, estado, es_pendiente, hash_atributos) VALUES
    (-1, 'Desconocido', TRUE, 'SPECIAL_-1'),
    (1, 'Emitida', TRUE, 'EF_1'),
    (2, 'Enviada a aseguradora', TRUE, 'EF_2'),
    (3, 'Aprobada por aseguradora', TRUE, 'EF_3'),
    (4, 'Pagada', FALSE, 'EF_4')
ON CONFLICT (sk_estado_factura) DO NOTHING;

INSERT INTO dw.dim_enfermedad (sk_enfermedad, nombre_enfermedad, hash_atributos) VALUES
    (-1, 'Desconocido', 'SPECIAL_-1')
ON CONFLICT (sk_enfermedad) DO NOTHING;

INSERT INTO dw.dim_situacion (sk_situacion, situacion, nivel_severidad, hash_atributos) VALUES
    (-1, 'Desconocido', 0, 'SPECIAL_-1'),
    (1, 'ÉXITO', 1, 'SIT_1'),
    (2, 'CONTROLADO', 2, 'SIT_2'),
    (3, 'ALARMA', 3, 'SIT_3')
ON CONFLICT (sk_situacion) DO NOTHING;

INSERT INTO dw.grupo_efecto (sk_grupo_efecto, clave_grupo, descripcion_grupo, n_efectos) VALUES
    (-1, 'SIN_EFECTOS', 'Sin efectos secundarios', 0)
ON CONFLICT (sk_grupo_efecto) DO NOTHING;

INSERT INTO dw.grupo_equipo (sk_grupo_equipo, clave_grupo, n_medicos, n_personal) VALUES
    (-1, 'SIN_EQUIPO', 0, 0)
ON CONFLICT (sk_grupo_equipo) DO NOTHING;

-- Asegurar secuencias IDENTITY por encima de las filas estáticas insertadas
SELECT setval(pg_get_serial_sequence('dw.dim_riesgo', 'sk_riesgo'), GREATEST(10, (SELECT COALESCE(MAX(sk_riesgo), 1) FROM dw.dim_riesgo)));
SELECT setval(pg_get_serial_sequence('dw.dim_tipo_servicio', 'sk_tipo_servicio'), GREATEST(10, (SELECT COALESCE(MAX(sk_tipo_servicio), 1) FROM dw.dim_tipo_servicio)));
SELECT setval(pg_get_serial_sequence('dw.dim_estado_factura', 'sk_estado_factura'), GREATEST(10, (SELECT COALESCE(MAX(sk_estado_factura), 1) FROM dw.dim_estado_factura)));
SELECT setval(pg_get_serial_sequence('dw.dim_situacion', 'sk_situacion'), GREATEST(10, (SELECT COALESCE(MAX(sk_situacion), 1) FROM dw.dim_situacion)));
