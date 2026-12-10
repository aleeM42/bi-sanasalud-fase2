-- =============================================================================
-- Defensa en vivo — Paso 20: UPDATE de dimensiones en el OLTP
-- Actualiza la ciudad del paciente demo, la aprobación de su póliza y la
-- especialidad principal del médico demo (si existen).
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- 1. Cambiar ciudad del paciente demo: de Maracaibo (24) a Caracas (1)
UPDATE oltp.pac
SET id_ciudad = 1
WHERE ci_pac = 99000001;

-- 2. Cambiar aprobación de la póliza demo de 'SI' a 'NO'
UPDATE oltp.poliza
SET aprobada = 'NO'
WHERE id_poliza = 990001;

-- 3. Cambiar especialidad principal del médico demo: de Cardiología (1) a Cirugía General (2)
UPDATE oltp.medico
SET id_especialidad = 2
WHERE ci_medico = 99000101;

COMMIT;
