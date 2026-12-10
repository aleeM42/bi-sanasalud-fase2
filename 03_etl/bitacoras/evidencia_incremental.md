# Evidencia de Carga Incremental e Idempotencia

Nota: los datos del lote incremental (`03_datos_incrementales.sql`, `HISTORIAS_MEDICAS_20261208.csv` y `EPIDEMIOLOGIA_20261208.txt`) son **datos sintéticos generados para la demostración** del período 2026-12-01 al 2026-12-08.

- **Primera ejecución incremental:** `run_id = 2` (total de cambios aplicados: **122**)
- **Segunda ejecución incremental (idempotencia):** `run_id = 3` (total de cambios aplicados: **0** → **PASS**)
- **Facturas pagadas:** 246 → 266 (Δ = +20)
- **Monto pagado acumulado (Bs.):** 302,080.63 → 310,045.63
- **Cortes epidemiológicos cargados:** 1 → 2

## 1. Conteos por tabla del DW (Antes / Después / Delta)

| Tabla (`dw`) | Antes | Después | Delta |
|---|---:|---:|---:|
| `dw.dim_paciente` | 36 | 36 | 0 |
| `dw.dim_historia_medica` | 27 | 30 | +3 |
| `dw.dim_medico` | 11 | 11 | 0 |
| `dw.dim_area` | 9 | 9 | 0 |
| `dw.dim_poliza` | 32 | 32 | 0 |
| `dw.hecho_diagnostico` | 180 | 192 | +12 |
| `dw.hecho_tratamiento` | 145 | 151 | +6 |
| `dw.hecho_intervencion` | 68 | 72 | +4 |
| `dw.hecho_facturacion_linea` | 464 | 486 | +22 |
| `dw.hecho_factura_ciclo` | 464 | 486 | +22 |
| `dw.hecho_epidemiologico` | 7 | 14 | +7 |

## 2. Ejemplos de facturas actualizadas en la instantánea acumulativa (`dw.hecho_factura_ciclo`)

| Nro. Factura | Estado antes | Estado después | `sk_fecha_pago` antes | `sk_fecha_pago` después | Días emisión→pago |
|---:|---|---|---:|---:|---:|
| 500001 | Aprobada por aseguradora | Pagada | -1 | 20261202 | 132 |
| 500002 | Emitida | Pagada | -1 | 20261203 | 15 |
| 500003 | Aprobada por aseguradora | Pagada | -1 | 20261204 | 275 |
| 500004 | Emitida | Pagada | -1 | 20261205 | 337 |
| 500006 | Aprobada por aseguradora | Pagada | -1 | 20261206 | 160 |
| 500009 | Emitida | Pagada | -1 | 20261207 | 245 |
| 500011 | Emitida | Pagada | -1 | 20261202 | 287 |
| 500016 | Aprobada por aseguradora | Pagada | -1 | 20261203 | 298 |
| 500019 | Emitida | Pagada | -1 | 20261204 | 169 |
| 500021 | Aprobada por aseguradora | Pagada | -1 | 20261205 | 356 |
| 500022 | Aprobada por aseguradora | Pagada | -1 | 20261207 | 22 |
| 500023 | Emitida | Pagada | -1 | 20261207 | 205 |

## 3. Verificación de idempotencia (segunda ejecución sin cambios en fuentes)

Al re-ejecutar `python -m etl.main --modo incremental` (`run_id=3`) sin modificaciones nuevas en `oltp.log_cambios` ni en los archivos fuente (mismo hash SHA-256 en `etl.archivo_cargado`), el ETL registró **0 insertados, 0 actualizados, 0 eliminados y 0 marcados**.
