-- =============================================================================
-- Defensa en vivo — Paso 99: Reset idempotente de registros demo en el OLTP
-- Deja el OLTP libre de cualquier resto de los ensayos de la defensa.
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

DELETE FROM oltp.detalle_factura WHERE nro_factura = 990001;
DELETE FROM oltp.factura WHERE nro_factura = 990001;
DELETE FROM oltp.efecto_tratamiento_paciente
WHERE ci_medico = 12500001
  AND ci_pac = 20364201
  AND id_tratamiento = 7
  AND f_elaboracion = DATE '2026-12-10';
DELETE FROM oltp.prescribe
WHERE ci_medico = 12500001
  AND ci_pac = 20364201
  AND id_tratamiento = 7
  AND f_elaboracion = DATE '2026-12-10';

DELETE FROM oltp.poliza WHERE id_poliza = 990001 OR ci_pac = 99000001;
DELETE FROM oltp.pac WHERE ci_pac = 99000001;

DELETE FROM oltp.trabaja WHERE id_medico = 99000101;
DELETE FROM oltp.tiene WHERE ci_medico = 99000101;
DELETE FROM oltp.medico WHERE ci_medico = 99000101;

COMMIT;
