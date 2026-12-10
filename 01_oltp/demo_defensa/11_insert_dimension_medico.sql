-- =============================================================================
-- Defensa en vivo — Paso 11: INSERT completo de dimensión (Médico + TIENE + TRABAJA)
-- Ejecutable directamente en el Query Tool de pgAdmin 4.
-- Cédula fija reconocible: 99000101 ("Médico Demo Defensa")
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- 1. Insertar médico demo en el OLTP (especialidad 1 = Cardiología, ciudad 1 = Caracas)
INSERT INTO oltp.medico (
    ci_medico,
    cod_colegio_medico,
    nombre,
    apellido,
    f_nacimiento,
    f_contratacion,
    id_sx,
    id_estado_civil,
    id_especialidad,
    id_ciudad
) VALUES (
    99000101,
    99101,
    'Médico',
    'Demo Defensa',
    DATE '1985-08-20',
    DATE '2026-12-01',
    2,
    2,
    1,
    1
);

-- 2. Registrar especialidad y años de experiencia en TIENE
INSERT INTO oltp.tiene (
    ci_medico,
    id_especialidad,
    anos_experiencia
) VALUES (
    99000101,
    1,
    8
);

-- 3. Asignar área de trabajo vigente en TRABAJA (área 1 = Área de Cardiología)
INSERT INTO oltp.trabaja (
    id_medico,
    id_area,
    f
) VALUES (
    99000101,
    1,
    DATE '2026-12-01'
);

COMMIT;
