# Reporte de Calidad de Datos — Ejecución #2 (INICIAL)

- **Estado:** EXITOSO
- **Inicio:** 2026-12-10 08:55:43.426873-04:00
- **Fin:** 2026-12-10 08:55:44.650804-04:00
- **Total rechazos:** 3
- **Total correcciones/advertencias registradas:** 127
- **Total eliminaciones/bajas lógicas auditadas:** 0

## 1. Resumen por fuente y tabla destino

| Paso / Fuente | Tabla destino | Leídos | Insertados | Actualizados | Eliminados | Marcados elim. | Corregidos | Rechazados | Descartados | Duración (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `extraer_archivo:HISTORIAS_MEDICAS.csv` | `stg.limpio_historias_medicas` | 26 | 26 | 0 | 0 | 0 | 48 | 0 | 0 | 0.049 |
| `extraer_archivo:POLIZAS_DE_SEGUROS.csv` | `stg.limpio_polizas_seguros` | 30 | 26 | 0 | 0 | 0 | 52 | 0 | 4 | 0.023 |
| `extraer_archivo:EPIDEMIOLOGIA.txt` | `stg.limpio_epidemiologia` | 7 | 7 | 0 | 0 | 0 | 21 | 0 | 0 | 0.007 |
| `extraer_oltp:estado` | `stg.limpio_estado` | 24 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0.006 |
| `extraer_oltp:poliza` | `stg.limpio_poliza` | 5 | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `extraer_oltp:pac` | `stg.limpio_paciente` | 35 | 35 | 0 | 0 | 0 | 2 | 0 | 0 | 0.013 |
| `extraer_oltp:medico` | `stg.limpio_medico` | 10 | 10 | 0 | 0 | 0 | 2 | 0 | 0 | 0.009 |
| `cargar_dim:dim_estado` | `dw.dim_estado` | 24 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0.002 |
| `cargar_dim:dim_paciente` | `dw.dim_paciente` | 35 | 35 | 0 | 0 | 0 | 0 | 0 | 0 | 0.004 |
| `cargar_dim:dim_medico` | `dw.dim_medico` | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0.002 |
| `cargar_dim:dim_area` | `dw.dim_area` | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_dim:dim_personal_sanitario` | `dw.dim_personal_sanitario` | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_dim:dim_diagnostico` | `dw.dim_diagnostico` | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_dim:dim_tratamiento` | `dw.dim_tratamiento` | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_dim:dim_medicina` | `dw.dim_medicina` | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0.002 |
| `cargar_dim:dim_efecto_secundario` | `dw.dim_efecto_secundario` | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_dim:dim_intervencion` | `dw.dim_intervencion` | 10 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_dim:dim_cliente` | `dw.dim_cliente` | 42 | 42 | 0 | 0 | 0 | 0 | 0 | 0 | 0.003 |
| `cargar_dim:dim_poliza` | `dw.dim_poliza` | 31 | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0.002 |
| `cargar_dim:dim_historia_medica` | `dw.dim_historia_medica` | 26 | 26 | 0 | 0 | 0 | 0 | 0 | 0 | 0.009 |
| `cargar_dim:dim_enfermedad` | `dw.dim_enfermedad` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0.001 |
| `cargar_puente:tratamiento_medicina` | `dw.bridge_tratamiento_medicina` | 25 | 25 | 0 | 0 | 0 | 0 | 0 | 0 | 0.007 |
| `cargar_puente:medico_especialidad` | `dw.bridge_medico_especialidad` | 17 | 17 | 0 | 0 | 0 | 0 | 0 | 0 | 0.003 |
| `extraer_hecho:realiza` | `stg.limpio_hecho_diagnostico` | 180 | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0.026 |
| `extraer_hecho:prescribe` | `stg.limpio_hecho_tratamiento` | 147 | 145 | 0 | 0 | 0 | 0 | 2 | 0 | 0.027 |
| `extraer_hecho:practica` | `stg.limpio_hecho_intervencion` | 68 | 68 | 0 | 0 | 0 | 2 | 0 | 0 | 0.017 |
| `extraer_hecho:detalle_factura` | `stg.limpio_hecho_facturacion_linea` | 465 | 464 | 0 | 0 | 0 | 0 | 1 | 0 | 0.070 |
| `extraer_hecho:factura` | `stg.limpio_hecho_factura_ciclo` | 464 | 464 | 0 | 0 | 0 | 0 | 0 | 0 | 0.056 |
| `cargar_puente:grupo_efecto` | `dw.grupo_efecto` | 23 | 23 | 0 | 0 | 0 | 0 | 0 | 0 | 0.014 |
| `cargar_puente:grupo_equipo` | `dw.grupo_equipo` | 68 | 68 | 0 | 0 | 0 | 0 | 0 | 0 | 0.053 |
| `cargar_hecho:hecho_diagnostico` | `dw.hecho_diagnostico` | 180 | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0.038 |
| `cargar_hecho:hecho_tratamiento` | `dw.hecho_tratamiento` | 145 | 145 | 0 | 0 | 0 | 0 | 0 | 0 | 0.034 |
| `cargar_hecho:hecho_intervencion` | `dw.hecho_intervencion` | 68 | 68 | 0 | 0 | 0 | 0 | 0 | 0 | 0.024 |
| `cargar_hecho:hecho_facturacion_linea` | `dw.hecho_facturacion_linea` | 464 | 464 | 0 | 0 | 0 | 0 | 0 | 0 | 0.066 |
| `cargar_hecho:hecho_factura_ciclo` | `dw.hecho_factura_ciclo` | 464 | 464 | 0 | 0 | 0 | 0 | 0 | 0 | 0.055 |
| `cargar_hecho:hecho_epidemiologico` | `dw.hecho_epidemiologico` | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0.010 |

## 2. Detalle de registros rechazados

| Fuente | Clave de registro | Regla | Motivo |
|---|---|---|---|
| `oltp.prescribe` | `PRESCRIBE|12500002|20364202|1|2026-04-14` | `PRESCRIBE_FECHAS_COHERENTES` | f_fin (2026-04-10) < f_inicio (2026-04-15) |
| `oltp.prescribe` | `PRESCRIBE|12500003|20364203|2|2026-08-19` | `PRESCRIBE_FECHAS_COHERENTES` | f_fin (2026-08-18) < f_inicio (2026-08-20) |
| `oltp.detalle_factura` | `DETALLE_FACTURA|500009|2` | `MONTO_NO_NEGATIVO` | Línea con monto negativo (-150.00) |

## 3. Detalle de correcciones y observaciones de calidad

| Fuente | Campo | Regla | Valor original | Valor corregido |
|---|---|---|---|---|
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `fecha` | `FECHA_VACIA_VIGENCIA_INICIAL` | `` | `NULL (vigencia desde 2014-01-01)` |
| `HISTORIAS_MEDICAS.csv` | `osteoporosis` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `diabetes` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `HISTORIAS_MEDICAS.csv` | `prob_respiratorios` | `VACIO_A_DESCONOCIDO` | `` | `Desconocido` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `10.000` | `10000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `20.000` | `20000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `30.000` | `30000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'SI '` | `SI` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'SI '` | `SI` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `50.000` | `50000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `60.000` | `60000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'SI '` | `SI` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'SI '` | `SI` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `100.000` | `100000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `10.000` | `10000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `20.000` | `20000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `30.000` | `30000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `50.000` | `50000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `60.000` | `60000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `100.000` | `100000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `10.000` | `10000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `ambulancia` | `NI_A_DESCONOCIDO` | `'NI'` | `Desconocido` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `20.000` | `20000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `30.000` | `30000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `50.000` | `50000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `60.000` | `60000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'SI '` | `SI` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `100.000` | `100000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `ambulancia` | `NI_A_DESCONOCIDO` | `'NI'` | `Desconocido` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `10.000` | `10000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'SI '` | `SI` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `20.000` | `20000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `30.000` | `30000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `hospitalizacion` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `50.000` | `50000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `60.000` | `60000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `ambulancia` | `NI_A_DESCONOCIDO` | `'NI'` | `Desconocido` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `100.000` | `100000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `10.000` | `10000.00` |
| `POLIZAS_DE_SEGUROS.csv` | `radiografias` | `TRIM_ESPACIOS` | `'NO '` | `NO` |
| `POLIZAS_DE_SEGUROS.csv` | `cobertura` | `QUITAR_PUNTO_MILES` | `20.000` | `20000.00` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `2.565` | `2565` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `POBLACION_SOSPECHOSA` | `2565` | `Marcado sospechoso (<50.000) para Amazonas` |
| `EPIDEMIOLOGIA.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `EBOLA` | `Ébola` |
| `EPIDEMIOLOGIA.txt` | `estado` | `NORMALIZAR_ESTADO` | `Anzoategui` | `Anzoátegui` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `1.211` | `1211` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `POBLACION_SOSPECHOSA` | `1211` | `Marcado sospechoso (<50.000) para Anzoátegui` |
| `EPIDEMIOLOGIA.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `FIEMBRE_AMARILLA` | `Fiebre amarilla` |
| `EPIDEMIOLOGIA.txt` | `sit_actual` | `NORMALIZAR_SITUACION` | `EXITO` | `ÉXITO` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `324.400` | `324400` |
| `EPIDEMIOLOGIA.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `EBOLA` | `Ébola` |
| `EPIDEMIOLOGIA.txt` | `estado` | `NORMALIZAR_ESTADO` | `sucre` | `Sucre` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `222.230` | `222230` |
| `EPIDEMIOLOGIA.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `Chingunkunya` | `Chikungunya` |
| `EPIDEMIOLOGIA.txt` | `sit_actual` | `NORMALIZAR_SITUACION` | `EXITO` | `ÉXITO` |
| `EPIDEMIOLOGIA.txt` | `estado` | `NORMALIZAR_ESTADO` | `Vargas` | `La Guaira` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `212.213` | `212213` |
| `EPIDEMIOLOGIA.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `Chingunkunya` | `Chikungunya` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `1.241` | `1241` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `POBLACION_SOSPECHOSA` | `1241` | `Marcado sospechoso (<50.000) para Yaracuy` |
| `EPIDEMIOLOGIA.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `EBOLA` | `Ébola` |
| `EPIDEMIOLOGIA.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `521.872` | `521872` |
| `oltp.pac` | `nombre` | `NORMALIZAR_NOMBRE_TITLE_CASE` | `  carlos   alberto  ` | `Carlos Alberto` |
| `oltp.pac` | `apellido` | `NORMALIZAR_NOMBRE_TITLE_CASE` | `perez   gomez ` | `Perez Gomez` |
| `oltp.medico` | `nombre` | `NORMALIZAR_NOMBRE_TITLE_CASE` | `  maria   elena ` | `Maria Elena` |
| `oltp.medico` | `apellido` | `NORMALIZAR_NOMBRE_TITLE_CASE` | `  rodriguez  ` | `Rodriguez` |
| `oltp.practica` | `riesgo` | `RIESGO_NULL_A_DESCONOCIDO` | `None` | `Desconocido` |
| `oltp.practica` | `medidas_episodio` | `DEDUP_EPISODIO_FILA_RESPONSABLE` | `PRACTICA/20364221/1/2026-03-13/10348 med=12500010 costo=6744.10 dur=7.58` | `Usada fila responsable med=12500001 costo=6294.10 dur=6.08` |
