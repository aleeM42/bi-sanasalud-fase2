# Resumen de Validación y Reconciliación (V01–V26)

- **Fecha de ejecución:** 2026-12-10 09:12:46
- **Resultado global:** **100% PASS** (26/26 controles aprobados, 0 fallidos)

| ID | Control | Estado | Esperado | Obtenido |
|---|---|---|---|---|
| `V01` | Pacientes en oltp.pac = dim_paciente (sin -1) | **PASS** | 35 | 35 |
| `V02` | Filas de REALIZA = hecho_diagnostico + rechazados | **PASS** | 192 | 192 + 0 |
| `V03` | Σ costo REALIZA = hecho_diagnostico + rechazados | **PASS** | 56270.00 | 56270.00 + 0.00 |
| `V04` | Filas y Σ costo PRESCRIBE = hecho_tratamiento + rechazados | **PASS** | 153 filas / 104910.00 | 151+2 filas / 103550.00+1360.00 |
| `V05` | Episodios y totales PRACTICA = hecho_intervencion | **PASS** | 72 ep / 332305.49 | 72 ep / 332305.49 |
| `V06` | Filas y Σ monto DETALLE_FACTURA = hecho_facturacion_linea + rechazados | **PASS** | 487 / 573064.74 | 486+1 / 573214.74+-150.00 |
| `V07` | Filas, totales y estados de FACTURA = hecho_factura_ciclo | **PASS** | 486 / 573064.74 | 486 / 573064.74 |
| `V08` | Archivo HISTORIAS_MEDICAS: leídos en Python = cargados en DW | **PASS** | 29 | 29 |
| `V09` | Archivo POLIZAS_DE_SEGUROS: leídos (30) = cargados (26) + descartados (4) | **PASS** | 30 | 26 cargados + 4 descartados |
| `V10` | Archivo EPIDEMIOLOGIA: 7 filas y Σ cant_casos = 85 por corte | **PASS** | 7 filas / 85 casos por corte | 2026-11-30: 7/85, 2026-12-08: 7/85 |
| `V11` | Σ factor_ponderacion = 1 (±0,000001) por tratamiento | **PASS** | 1.000000 | max desv = 0.000000 (10 tratamientos) |
| `V12` | Σ costo asignado a medicinas = Σ costo_tratamiento | **PASS** | 103550.00 | 103550.00 |
| `V13` | Auditoría de referencias a -1/-2 en FKs de hechos (0 en FKs obligatorias) | **PASS** | 0 en FKs obligatorias | 0 críticas; detalle en v13_referencias_especiales.csv |
| `V14` | Ind. 1 (OLTP independiente = dw.v_ind1) | **PASS** | Coincidencia exacta | 8 grupos idénticos (tolerancia <= 0.02) |
| `V15` | Ind. 2 (OLTP+CSV independiente = dw.v_ind2) | **PASS** | Coincidencia exacta | 5 grupos idénticos (tolerancia <= 0.02) |
| `V16` | Ind. 3 (OLTP independiente = dw.v_ind3) | **PASS** | Coincidencia exacta | 16 grupos idénticos (tolerancia <= 0.02) |
| `V17` | Ind. 4 (OLTP independiente = dw.v_ind4) | **PASS** | Coincidencia exacta | 4 grupos idénticos (tolerancia <= 0.02) |
| `V18` | Ind. 5 (OLTP independiente = dw.v_ind5) | **PASS** | Coincidencia exacta | 40 grupos idénticos (tolerancia <= 0.02) |
| `V19` | Ind. 6 (OLTP independiente = dw.v_ind6) | **PASS** | Coincidencia exacta | 2 grupos idénticos (tolerancia <= 0.02) |
| `V20` | Ind. 7 (OLTP+CSV independiente = dw.v_ind7) | **PASS** | Coincidencia exacta | 7 grupos idénticos (tolerancia <= 0.02) |
| `V21` | Ind. 8 (EPIDEMIOLOGIA.txt independiente = dw.v_ind8) | **PASS** | Coincidencia exacta | 7 grupos idénticos (tolerancia <= 0.02) |
| `V22` | Idempotencia: segundo incremental insertó/modificó 0 filas | **PASS** | 0 cambios | run_id=3 cambios=0 |
| `V23` | Todas las 26 cédulas de los CSV existen en oltp.pac | **PASS** | 0 faltantes | 0 faltantes (26 verificadas) |
| `V24` | Sincronía de bajas: OLTP y DW sin huérfanos ni faltantes | **PASS** | 0 discrepancias | 0 discrepancias en 8 chequeos |
| `V25` | ensayo-defensa = PASS en todos sus pasos | **PASS** | 100% PASS | 10/10 pasos PASS |
| `V26` | Tras ensayo-defensa, conteos e indicadores DW = línea base | **PASS** | Igualdad exacta | Línea base == estado final |
