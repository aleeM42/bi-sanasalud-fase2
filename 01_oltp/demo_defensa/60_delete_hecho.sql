-- =============================================================================
-- Defensa en vivo — Paso 60: DELETE del hecho demo en el OLTP (orden de FK)
-- Al ejecutar el ETL incremental, el DW elimina la prescripción y la factura
-- demo y los indicadores regresan exactamente a la línea base.
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

DELETE FROM oltp.detalle_factura
WHERE nro_factura = 990001;

DELETE FROM oltp.factura
WHERE nro_factura = 990001;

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

COMMIT;
