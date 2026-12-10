-- =============================================================================
-- Defensa en vivo — Paso 30: DELETE de dimensiones en el OLTP (orden de FK)
-- Demuestra que el ETL incremental propaga bajas y limpia el DW.
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

-- 1. Eliminar póliza y luego paciente demo
DELETE FROM oltp.poliza
WHERE id_poliza = 990001 OR ci_pac = 99000001;

DELETE FROM oltp.pac
WHERE ci_pac = 99000001;

-- 2. Eliminar historial de trabajo, especialidades y luego médico demo
DELETE FROM oltp.trabaja
WHERE id_medico = 99000101;

DELETE FROM oltp.tiene
WHERE ci_medico = 99000101;

DELETE FROM oltp.medico
WHERE ci_medico = 99000101;

COMMIT;
