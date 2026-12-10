-- =============================================================================
-- Defensa en vivo — Paso 50: UPDATE de hecho (Pago de factura 990001)
-- Demuestra el avance de hito en la instantánea acumulativa dw.hecho_factura_ciclo
-- (sk_fecha_pago pasa de -1 a 20261212, saldo_pendiente pasa a 0).
-- =============================================================================

SET client_encoding = 'UTF8';

BEGIN;

UPDATE oltp.factura
SET estado = 'PAGADA',
    f_pago = DATE '2026-12-12'
WHERE nro_factura = 990001;

COMMIT;
