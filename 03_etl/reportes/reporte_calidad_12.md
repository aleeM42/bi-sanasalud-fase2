# Reporte de Calidad de Datos — Ejecución #12 (INCREMENTAL)

- **Estado:** EXITOSO
- **Inicio:** 2026-12-10 09:12:39.524218-04:00
- **Fin:** 2026-12-10 09:12:40.335623-04:00
- **Total rechazos:** 0
- **Total correcciones/advertencias registradas:** 0
- **Total eliminaciones/bajas lógicas auditadas:** 0

## 1. Resumen por fuente y tabla destino

| Paso / Fuente | Tabla destino | Leídos | Insertados | Actualizados | Eliminados | Marcados elim. | Corregidos | Rechazados | Descartados | Duración (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cargar_dim:dim_estado` | `dw.dim_estado` | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.006 |
| `cargar_dim:dim_paciente` | `dw.dim_paciente` | 35 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.006 |
| `cargar_dim:dim_medico` | `dw.dim_medico` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_dim:dim_area` | `dw.dim_area` | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_dim:dim_personal_sanitario` | `dw.dim_personal_sanitario` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_dim:dim_diagnostico` | `dw.dim_diagnostico` | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.011 |
| `cargar_dim:dim_tratamiento` | `dw.dim_tratamiento` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.011 |
| `cargar_dim:dim_medicina` | `dw.dim_medicina` | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_dim:dim_efecto_secundario` | `dw.dim_efecto_secundario` | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_dim:dim_intervencion` | `dw.dim_intervencion` | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.014 |
| `cargar_dim:dim_cliente` | `dw.dim_cliente` | 42 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_dim:dim_poliza` | `dw.dim_poliza` | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.007 |
| `cargar_puente:tratamiento_medicina` | `dw.bridge_tratamiento_medicina` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.012 |
| `cargar_puente:medico_especialidad` | `dw.bridge_medico_especialidad` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.006 |
| `extraer_hecho:factura` | `stg.limpio_hecho_factura_ciclo` | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0.020 |
| `cargar_puente:grupo_efecto` | `dw.grupo_efecto` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.005 |
| `cargar_puente:grupo_equipo` | `dw.grupo_equipo` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.008 |
| `cargar_hecho:hecho_factura_ciclo` | `dw.hecho_factura_ciclo` | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0.032 |

## 2. Detalle de registros rechazados

No se registraron rechazos en esta ejecución.

## 3. Detalle de correcciones y observaciones de calidad

No se registraron correcciones en esta ejecución.
