-- =============================================================================
-- Defensa en vivo — Paso 90: Verificación de registros demo en el OLTP y CDC
-- =============================================================================

SET client_encoding = 'UTF8';

-- 1. Paciente demo en OLTP
SELECT p.ci_pac, p.nombre, p.apellido, c.nombre AS ciudad, e.nombre AS estado
FROM oltp.pac p
JOIN oltp.ciudad c ON c.id_ciudad = p.id_ciudad
JOIN oltp.estado e ON e.id_estado = c.id_estado
WHERE p.ci_pac = 99000001;

-- 2. Póliza demo en OLTP
SELECT po.id_poliza, po.ci_pac, a.codigo AS aseguradora, po.tipo_poliza, po.cirugia, po.aprobada, po.monto_cobertura
FROM oltp.poliza po
JOIN oltp.aseguradora a ON a.id_aseguradora = po.id_aseguradora
WHERE po.id_poliza = 990001 OR po.ci_pac = 99000001;

-- 3. Médico demo en OLTP
SELECT m.ci_medico, m.nombre, m.apellido, e.descripcion AS especialidad
FROM oltp.medico m
JOIN oltp.especialidad e ON e.id_especialidad = m.id_especialidad
WHERE m.ci_medico = 99000101;

-- 4. Hecho demo (prescripción + factura 990001) en OLTP
SELECT pr.ci_medico, pr.ci_pac, pr.id_tratamiento, pr.f_elaboracion, pr.cant_dias,
       f.nro_factura, f.estado, f.f_emision, f.f_pago, f.monto_total
FROM oltp.prescribe pr
LEFT JOIN oltp.factura f ON f.nro_factura = 990001
WHERE pr.ci_medico = 12500001
  AND pr.ci_pac = 20364201
  AND pr.id_tratamiento = 7
  AND pr.f_elaboracion = DATE '2026-12-10';

-- 5. Últimos 10 eventos capturados por los triggers CDC en oltp.log_cambios
SELECT id_cambio, tabla, operacion, fecha_cambio, usuario
FROM oltp.log_cambios
ORDER BY id_cambio DESC
LIMIT 10;
