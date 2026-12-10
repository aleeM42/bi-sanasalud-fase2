# Resultado del Ensayo Automatizado de Defensa (`ensayo-defensa`)

- **Estado global:** **PASS** (10/10 pasos aprobados)

| Paso | Descripción | Estado | Evidencia observada |
|---|---|---|---|
| `00_BASELINE` | Reset previo y captura de línea base | **PASS** | prescripciones=151, ind3_med12=13720.00 |
| `10_INSERT_PAC_POL` | INSERT Paciente 99000001 + Póliza 990001 | **PASS** | dim_paciente=Paciente Demo Defensa (Maracaibo); dim_poliza=QUALITAS aprobada=SI |
| `20_UPDATE_PAC_POL` | UPDATE ciudad del paciente y aprobación de póliza | **PASS** | ciudad=Caracas (Distrito Capital); poliza.aprobada=NO |
| `30_DELETE_PAC_POL` | DELETE Paciente + Póliza propagado y auditado | **PASS** | dim_paciente=0, dim_poliza=0, auditados_run=2 |
| `11_INSERT_MEDICO` | INSERT Médico 99000101 + TIENE + TRABAJA | **PASS** | dim_medico=Médico Demo Defensa (Cardiología) |
| `20_UPDATE_MEDICO` | UPDATE especialidad principal del médico demo | **PASS** | especialidad=Cirugía General |
| `30_DELETE_MEDICO` | DELETE Médico propagado y auditado | **PASS** | dim_medico=0, auditados_run=1 |
| `40_INSERT_HECHO` | INSERT Prescripción + Efecto + Factura 990001 y verificación en vistas del dashboard | **PASS** | prescripciones +1; v_ind3 Levetiracetam +7.14% (13720.00 -> 14700.00); sk_fecha_pago=-1 |
| `50_UPDATE_PAGO` | UPDATE Factura 990001 a PAGADA (instantánea acumulativa) | **PASS** | sk_fecha_pago=20261212, indicador_pagada=1, dias_emision_pago=2 |
| `60_DELETE_HECHO` | DELETE del hecho demo y retorno exacto a la línea base (conteos e indicadores) | **PASS** | Conteos de las 10 tablas DW y los 8 indicadores idénticos a la línea base |

## Comparación de línea base vs estado final tras el ensayo

| Métrica / Tabla | Línea base | Estado final | Coincide |
|---|---:|---:|---|
| `dw.dim_paciente` | 36 | 36 | PASS |
| `dw.dim_poliza` | 32 | 32 | PASS |
| `dw.dim_medico` | 11 | 11 | PASS |
| `dw.dim_cliente` | 43 | 43 | PASS |
| `dw.hecho_diagnostico` | 192 | 192 | PASS |
| `dw.hecho_tratamiento` | 151 | 151 | PASS |
| `dw.hecho_intervencion` | 72 | 72 | PASS |
| `dw.hecho_facturacion_linea` | 486 | 486 | PASS |
| `dw.hecho_factura_ciclo` | 486 | 486 | PASS |
| `dw.hecho_epidemiologico` | 14 | 14 | PASS |
| `ind1_costo_prom_diag` | 293.0729 | 293.0729 | PASS |
| `ind2_pct_comorbilidad` | 54.2857 | 54.2857 | PASS |
| `ind3_costo_trat_total` | 103550.0 | 103550.0 | PASS |
| `ind3_prescripciones` | 151 | 151 | PASS |
| `ind3_med12_levetiracetam` | 13720.0 | 13720.0 | PASS |
| `ind4_costo_prom_interv` | 4615.354 | 4615.354 | PASS |
| `ind5_relacion_ing_egr` | 1.0998 | 1.0998 | PASS |
| `ind6_pct_pend_mas_60d` | 81.3636 | 81.3636 | PASS |
| `ind7_tasa_cobertura_cirugia` | 49.2063 | 49.2063 | PASS |
| `ind8_casos_ultimo_corte` | 85 | 85 | PASS |
