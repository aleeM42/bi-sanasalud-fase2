-- =============================================================================
-- Defensa en vivo — Paso 10: INSERT completo de dimensión (Paciente + Póliza)
-- Ejecutable directamente en el Query Tool de pgAdmin 4.
-- Cédula fija reconocible: 99000001 ("Paciente Demo Defensa")
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- 1. Insertar paciente demo en el OLTP (ciudad 24 = Maracaibo, estado Zulia)
INSERT INTO oltp.pac (
    ci_pac,
    nombre,
    apellido,
    f_nacimiento,
    tipo_sangre,
    nacionalidad,
    id_estado_civil,
    id_sx,
    id_ciudad
) VALUES (
    99000001,
    'Paciente',
    'Demo Defensa',
    DATE '1992-05-15',
    'O+',
    'Venezolana',
    1,
    1,
    24
);

-- 2. Insertar póliza OLTP principal aprobada con cobertura de cirugía (Qualitas)
INSERT INTO oltp.poliza (
    id_poliza,
    ci_pac,
    id_aseguradora,
    tipo_poliza,
    es_titular,
    hospitalizacion,
    cirugia,
    maternidad,
    radiografias,
    examenes,
    ambulancia,
    monto_cobertura,
    aprobada
) VALUES (
    990001,
    99000001,
    1,
    'PRINCIPAL',
    'SI',
    'SI',
    'SI',
    'NO',
    'SI',
    'SI',
    'SI',
    75000.00,
    'SI'
);

COMMIT;
