-- =============================================================================
-- Defensa en vivo — Paso 91: Verificación de registros demo en el DW
-- =============================================================================

SET client_encoding = 'UTF8';

-- 1. Paciente demo en dw.dim_paciente
SELECT sk_paciente, ci_pac, cedula_formateada, nombre_completo, ciudad, estado, tiene_poliza, eliminado_en_origen
FROM dw.dim_paciente
WHERE ci_pac = 99000001;

-- 2. Póliza demo en dw.dim_poliza
SELECT sk_poliza, cedula, empresa_codigo, tipo_poliza, cirugia, aprobada, origen, eliminado_en_origen
FROM dw.dim_poliza
WHERE cedula = 99000001;

-- 3. Médico demo en dw.dim_medico
SELECT sk_medico, ci_medico, nombre_completo, especialidad_principal, eliminado_en_origen
FROM dw.dim_medico
WHERE ci_medico = 99000101;

-- 4. Prescripción demo en dw.hecho_tratamiento
SELECT h.sk_hecho_tratamiento, h.nk_origen, h.costo_tratamiento, h.cant_dias, ge.descripcion_grupo AS efectos
FROM dw.hecho_tratamiento h
JOIN dw.grupo_efecto ge ON ge.sk_grupo_efecto = h.sk_grupo_efecto
WHERE h.nk_origen = 'PRESCRIBE|12500001|20364201|7|2026-12-10';

-- 5. Factura demo 990001 en dw.hecho_factura_ciclo (instantánea acumulativa)
SELECT h.nro_factura, ef.estado, h.sk_fecha_emision, h.sk_fecha_pago,
       h.monto_total, h.monto_pagado, h.saldo_pendiente, h.dias_emision_pago, h.indicador_pagada
FROM dw.hecho_factura_ciclo h
JOIN dw.dim_estado_factura ef ON ef.sk_estado_factura = h.sk_estado_factura
WHERE h.nro_factura = 990001;

-- 6. Impacto en Indicador 3 para Levetiracetam 500 mg (vista dw.v_ind3)
SELECT medicina, COUNT(*) AS prescripciones, SUM(costo_asignado) AS costo_asignado_total
FROM dw.v_ind3
WHERE id_medicina = 12
GROUP BY medicina;

-- 7. Últimas bajas auditadas en etl.registros_eliminados
SELECT id, run_id, tabla_dw, clave_natural, fecha
FROM etl.registros_eliminados
ORDER BY id DESC
LIMIT 10;
