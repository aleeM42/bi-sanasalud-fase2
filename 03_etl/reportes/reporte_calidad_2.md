# Reporte de Calidad de Datos — Ejecución #2 (INCREMENTAL)

- **Estado:** EXITOSO
- **Inicio:** 2026-12-10 09:12:22.114864-04:00
- **Fin:** 2026-12-10 09:12:23.349923-04:00
- **Total rechazos:** 0
- **Total correcciones/advertencias registradas:** 21
- **Total eliminaciones/bajas lógicas auditadas:** 0

## 1. Resumen por fuente y tabla destino

| Paso / Fuente | Tabla destino | Leídos | Insertados | Actualizados | Eliminados | Marcados elim. | Corregidos | Rechazados | Descartados | Duración (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `extraer_archivo:HISTORIAS_MEDICAS_20261208.csv` | `stg.limpio_historias_medicas` | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0.049 |
| `extraer_archivo:EPIDEMIOLOGIA_20261208.txt` | `stg.limpio_epidemiologia` | 7 | 7 | 0 | 0 | 0 | 21 | 0 | 0 | 0.046 |
| `cargar_dim:dim_estado` | `dw.dim_estado` | 24 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0.006 |
| `cargar_dim:dim_paciente` | `dw.dim_paciente` | 35 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.007 |
| `cargar_dim:dim_medico` | `dw.dim_medico` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.010 |
| `cargar_dim:dim_area` | `dw.dim_area` | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.009 |
| `cargar_dim:dim_personal_sanitario` | `dw.dim_personal_sanitario` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.010 |
| `cargar_dim:dim_diagnostico` | `dw.dim_diagnostico` | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.009 |
| `cargar_dim:dim_tratamiento` | `dw.dim_tratamiento` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.008 |
| `cargar_dim:dim_medicina` | `dw.dim_medicina` | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.008 |
| `cargar_dim:dim_efecto_secundario` | `dw.dim_efecto_secundario` | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.010 |
| `cargar_dim:dim_intervencion` | `dw.dim_intervencion` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.010 |
| `cargar_dim:dim_cliente` | `dw.dim_cliente` | 42 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.010 |
| `cargar_dim:dim_poliza` | `dw.dim_poliza` | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.005 |
| `cargar_dim:dim_historia_medica` | `dw.dim_historia_medica` | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0.008 |
| `cargar_dim:dim_enfermedad` | `dw.dim_enfermedad` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.007 |
| `cargar_puente:tratamiento_medicina` | `dw.bridge_tratamiento_medicina` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.009 |
| `cargar_puente:medico_especialidad` | `dw.bridge_medico_especialidad` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.006 |
| `extraer_hecho:realiza` | `stg.limpio_hecho_diagnostico` | 12 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0.017 |
| `extraer_hecho:prescribe` | `stg.limpio_hecho_tratamiento` | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0.018 |
| `extraer_hecho:practica` | `stg.limpio_hecho_intervencion` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0.013 |
| `extraer_hecho:detalle_factura` | `stg.limpio_hecho_facturacion_linea` | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0.043 |
| `extraer_hecho:factura` | `stg.limpio_hecho_factura_ciclo` | 38 | 38 | 0 | 0 | 0 | 0 | 0 | 0 | 0.036 |
| `cargar_puente:grupo_efecto` | `dw.grupo_efecto` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.008 |
| `cargar_puente:grupo_equipo` | `dw.grupo_equipo` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0.041 |
| `cargar_hecho:hecho_diagnostico` | `dw.hecho_diagnostico` | 12 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0.039 |
| `cargar_hecho:hecho_tratamiento` | `dw.hecho_tratamiento` | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0.037 |
| `cargar_hecho:hecho_intervencion` | `dw.hecho_intervencion` | 4 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0.037 |
| `cargar_hecho:hecho_facturacion_linea` | `dw.hecho_facturacion_linea` | 22 | 22 | 0 | 0 | 0 | 0 | 0 | 0 | 0.047 |
| `cargar_hecho:hecho_factura_ciclo` | `dw.hecho_factura_ciclo` | 38 | 22 | 16 | 0 | 0 | 0 | 0 | 0 | 0.042 |
| `cargar_hecho:hecho_epidemiologico` | `dw.hecho_epidemiologico` | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0.017 |

## 2. Detalle de registros rechazados

No se registraron rechazos en esta ejecución.

## 3. Detalle de correcciones y observaciones de calidad

| Fuente | Campo | Regla | Valor original | Valor corregido |
|---|---|---|---|---|
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `2.565` | `2565` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `POBLACION_SOSPECHOSA` | `2565` | `Marcado sospechoso (<50.000) para Amazonas` |
| `EPIDEMIOLOGIA_20261208.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `EBOLA` | `Ébola` |
| `EPIDEMIOLOGIA_20261208.txt` | `estado` | `NORMALIZAR_ESTADO` | `Anzoategui` | `Anzoátegui` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `1.211` | `1211` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `POBLACION_SOSPECHOSA` | `1211` | `Marcado sospechoso (<50.000) para Anzoátegui` |
| `EPIDEMIOLOGIA_20261208.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `FIEMBRE_AMARILLA` | `Fiebre amarilla` |
| `EPIDEMIOLOGIA_20261208.txt` | `sit_actual` | `NORMALIZAR_SITUACION` | `EXITO` | `ÉXITO` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `324.400` | `324400` |
| `EPIDEMIOLOGIA_20261208.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `EBOLA` | `Ébola` |
| `EPIDEMIOLOGIA_20261208.txt` | `estado` | `NORMALIZAR_ESTADO` | `sucre` | `Sucre` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `222.230` | `222230` |
| `EPIDEMIOLOGIA_20261208.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `Chingunkunya` | `Chikungunya` |
| `EPIDEMIOLOGIA_20261208.txt` | `sit_actual` | `NORMALIZAR_SITUACION` | `EXITO` | `ÉXITO` |
| `EPIDEMIOLOGIA_20261208.txt` | `estado` | `NORMALIZAR_ESTADO` | `Vargas` | `La Guaira` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `212.213` | `212213` |
| `EPIDEMIOLOGIA_20261208.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `Chingunkunya` | `Chikungunya` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `1.241` | `1241` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `POBLACION_SOSPECHOSA` | `1241` | `Marcado sospechoso (<50.000) para Yaracuy` |
| `EPIDEMIOLOGIA_20261208.txt` | `enfermedad` | `NORMALIZAR_ENFERMEDAD` | `EBOLA` | `Ébola` |
| `EPIDEMIOLOGIA_20261208.txt` | `cant_hab` | `QUITAR_PUNTO_MILES` | `521.872` | `521872` |
