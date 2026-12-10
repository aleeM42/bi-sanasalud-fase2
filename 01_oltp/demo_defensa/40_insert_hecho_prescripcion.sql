-- =============================================================================
-- Defensa en vivo — Paso 40: INSERT completo de hecho (PRESCRIBE + EFECTO + FACTURA)
-- Utiliza paciente existente (20364201) y médico existente (12500001).
-- Tratamiento 7 (Control Neurológico Anticonvulsivo, Bs. 980,00, 1 medicina:
-- Levetiracetam 500 mg) -> el KPI de prescripciones sube en 1 y el Ind. 3 cambia
-- en más de 5 % para Levetiracetam 500 mg.
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- 1. Insertar prescripción completa (incluye f_inicio, f_fin y cant_dias — E7)
INSERT INTO oltp.prescribe (
    ci_medico,
    ci_pac,
    id_tratamiento,
    number_ingreso,
    f_elaboracion,
    f_inicio,
    f_fin,
    cant_dias
) VALUES (
    12500001,
    20364201,
    7,
    990001,
    DATE '2026-12-10',
    DATE '2026-12-10',
    DATE '2026-12-24',
    14
);

-- 2. Registrar efecto secundario asociado a la prescripción (3 = Somnolencia persistente)
INSERT INTO oltp.efecto_tratamiento_paciente (
    ci_medico,
    ci_pac,
    id_tratamiento,
    f_elaboracion,
    id_efecto,
    f_registro
) VALUES (
    12500001,
    20364201,
    7,
    DATE '2026-12-10',
    3,
    DATE '2026-12-11'
);

-- 3. Emitir factura pendiente (nro_factura = 990001) al cliente Persona
INSERT INTO oltp.factura (
    nro_factura,
    number_ingreso,
    ci_pac,
    tipo_cliente,
    id_aseguradora,
    f_emision,
    f_vencimiento,
    f_envio_aseguradora,
    f_aprobacion,
    f_pago,
    estado,
    monto_total
) VALUES (
    990001,
    990001,
    20364201,
    'PERSONA',
    NULL,
    DATE '2026-12-10',
    DATE '2027-01-09',
    NULL,
    NULL,
    NULL,
    'EMITIDA',
    980.00
);

-- 4. Insertar línea de factura (tipo_servicio 2 = Tratamiento)
INSERT INTO oltp.detalle_factura (
    nro_factura,
    nro_linea,
    id_tipo_servicio,
    ci_pac,
    ci_medico,
    number_ingreso,
    f_servicio,
    id_diagn,
    id_tratamiento,
    id_intervencion,
    id_number_cama,
    cantidad,
    precio_unitario,
    monto
) VALUES (
    990001,
    1,
    2,
    20364201,
    12500001,
    990001,
    DATE '2026-12-10',
    NULL,
    7,
    NULL,
    NULL,
    1.00,
    980.00,
    980.00
);

COMMIT;
