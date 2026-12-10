# Trazabilidad de Correcciones, Extensiones y Supuestos (Fase 1 → Fase 2)

## 1. Correcciones obligatorias derivadas de la evaluación de la Fase 1 (C1–C11)

| # | Comentario de la profesora (Fase 1) | Corrección implementada en v2 (Fase 2) | Evidencia en el repositorio |
|---|---|---|---|
| **C1** | `HECHO_FACTURACION` mezcla grano de línea con instantánea acumulativa de solo dos hitos | Separado en dos hechos: (a) `dw.hecho_facturacion_linea` (transaccional, grano = línea de factura) y (b) `dw.hecho_factura_ciclo` (instantánea acumulativa, grano = factura con **5 hitos**: emisión, vencimiento, envío a aseguradora, aprobación y pago) | `02_dwh/04_ddl_dimensional.sql`, `03_etl/sql/01_cargar_hechos.sql`, `03_etl/bitacoras/evidencia_incremental.md` |
| **C2** | En `HECHO_TRATAMIENTO`, `CANT_DIAS`, `F_INICIO` y `F_FIN` provenían del protocolo (`APLICA`) y no de la prescripción del paciente | Extensión **E7**: se agregaron `f_inicio`, `f_fin` y `cant_dias` a `oltp.prescribe`. `oltp.aplica` conserva únicamente el protocolo del tratamiento y alimenta el puente de medicinas | `01_oltp/01_ddl_oltp.sql`, `03_etl/etl/extraer_oltp.py` |
| **C3** | `DIM_PACIENTE` y `DIM_MEDICO` mezclaban atributos de historia clínica y de área, complicando el versionado SCD | Se crearon `dw.dim_historia_medica` (versionada por registro con vigencia) y `dw.dim_area` (referenciada por vigencia según `TRABAJA`). `dw.dim_paciente` y `dw.dim_medico` pasan a **Tipo 1** | `02_dwh/04_ddl_dimensional.sql`, `03_etl/etl/cargar_dimensiones.py` |
| **C4** | Jerarquía trivial en `DIM_ESTADO` | `dw.dim_estado` incorpora jerarquía **País → Región → Estado** (regiones administrativas de Venezuela), capital, latitud, longitud y población para los 24 estados (incluyendo La Guaira) | `03_etl/etl/config.py`, `02_dwh/04_ddl_dimensional.sql`, `05_dashboard/app/pages/5_Epidemiologia.py` |
| **C5** | `MONTO_EGRESO_ASOCIADO` era cero fuera de intervenciones | Egreso real en los **4 tipos de servicio** (Diagnóstico, Tratamiento, Intervención y Hospitalización) mediante extensión **E8** (`DIAGN.costo_operativo`, `MEDICINA.precio_unitario`, `APLICA.dosis_diaria`, `AREA.costo_operativo_diario_cama`) | `01_oltp/01_ddl_oltp.sql`, `03_etl/etl/extraer_oltp.py`, `04_validacion/resultados/v18_ind5_dw.csv` |
| **C6** | Factores `1/n` arbitrarios en `bridge_tratamiento_medicina` | `factor_ponderacion` calculado como participación real del costo de cada medicina en el protocolo (`precio_unitario × dosis_diaria × cant_dias_protocolo ÷ Σ`). Validado `Σ = 1 ± 0,000001` | `03_etl/etl/extraer_oltp.py`, `04_validacion/resultados/v11_factores_puente.csv` |
| **C7** | `CANT_CASOS` se declara semiaditiva pero el Ind. 8 no filtraba `SK_FECHA_CARGA` | `dw.v_ind8` expone `fecha_corte`; tanto la validación (V21) como el dashboard fijan obligatoriamente un corte único sin sumar entre cortes | `02_dwh/06_vistas_indicadores.sql`, `05_dashboard/app/pages/5_Epidemiologia.py` |
| **C8** | Ind. 5 dividía ingresos de facturas pagadas entre egresos de todas las facturas (bases inconsistentes) | Ind. 5 = `SUM(monto_linea) / SUM(monto_egreso)` calculado sobre el **mismo conjunto de líneas** de `dw.v_ind5` | `02_dwh/06_vistas_indicadores.sql`, `04_validacion/resultados/v18_ind5_dw.csv` |
| **C9** | Ind. 3 utilizaba reparto `1/n` del costo del tratamiento | Ind. 3 utiliza el factor ponderado real de C6 y valida control `Σ costo_asignado = Σ costo_tratamiento` (V12) | `02_dwh/06_vistas_indicadores.sql`, `04_validacion/resultados/v16_ind3_dw.csv` |
| **C10** | Ind. 7 mezclaba conteo de pólizas distintas con cobertura en la misma razón | Ind. 7 redefinido con numerador y denominador en la **misma unidad** (líneas de facturación de intervención deduplicadas por aseguradora). Monto facturado a la aseguradora mostrado como KPI separado | `02_dwh/06_vistas_indicadores.sql`, `04_validacion/resultados/v20_ind7_dw.csv` |
| **C11** | Erratas en informe ("archive", "trimester"), cédula sin formato (`30619782`) y nombres de tablas partidos | Generación automática del informe con verificación de erratas (`archive`/`trimester`), cédulas con puntos (`30.619.782`) y nombres de tablas en fuente monoespaciada `Consolas` en columnas anchas | `06_docs/generar_informe.py`, `06_docs/informe_tecnico_fase2.docx` |

## 2. Correcciones estructurales al DDL original del OLTP (K1–K5)

| Código | Problema en `ESQUEMARELACIONAL.sql` | Corrección aplicada en `01_oltp/01_ddl_oltp.sql` |
|---|---|---|
| **K1** | `DESC` es palabra reservada en PostgreSQL y provoca error de sintaxis | Renombrada a `descripcion` en `tipo_provee`, `especialidad`, `sx`, `estado_civil`, `diagn`, `tratamiento` e `intervencion` |
| **K2** | Montos en `FLOAT` (imprecisión binaria) y claves en `NUMERIC` sin precisión | Montos convertidos a `NUMERIC(14,2)`; cédulas a `BIGINT`; identificadores de catálogo a `INTEGER` |
| **K3** | Faltaba la fecha en la PK de `REALIZA`, `PRESCRIBE`, `PRACTICA` y `OCUPA` (impedía repetir un servicio en fechas distintas) | Incluidas `f_elaboracion` (`realiza`, `prescribe`), `f` (`practica`) y `f_inicio` (`ocupa`) en las claves primarias |
| **K4** | `TRABAJA` carecía de clave primaria | Definida `PRIMARY KEY (id_medico, id_area, f)` |
| **K5** | Falta de restricciones `CHECK` básicas | Agregados `CHECK` para montos/cantidades no negativos y dominios cerrados; se dejan abiertas `prescribe.f_fin >= f_inicio`, `practica.riesgo` y `detalle_factura.monto >= 0` para permitir inyectar las anomalías controladas (§8.4) que valida el ETL |

## 3. Extensiones al modelo transaccional (E1–E10)

| Código | Extensión | Propósito |
|---|---|---|
| **E1** | `number_ingreso` en `practica` y `ocupa` | Uniformizar el número de ingreso como dimensión degenerada en todos los procesos |
| **E2** | Tablas `aseguradora`, `tipo_servicio`, `factura` (5 hitos) y `detalle_factura` (con `CHECK` de exclusividad por tipo de servicio) | Soportar facturación por línea, ciclo acumulativo de 5 hitos y los 4 tipos de servicio |
| **E3** | Tabla `oltp.poliza` integrada con `POLIZAS_DE_SEGUROS.csv` | Registrar pólizas nuevas desde el sistema hospitalario (en `dim_poliza` con `origen='OLTP'|'ARCHIVO'`; prevalece OLTP en conflicto) |
| **E4** | Tablas `efecto_secundario` y `efecto_tratamiento_paciente` (con FK a `prescribe`) | Registrar efectos secundarios reales por prescripción y paciente |
| **E5 (ajustada)** | Población NO almacenada en `oltp.estado` | Proviene directamente de `EPIDEMIOLOGIA.txt` vía ETL hacia `dw.dim_estado` |
| **E6** | Integrada en **K3** | Fechas incorporadas en las PK de las tablas transaccionales |
| **E7** | `f_inicio`, `f_fin` y `cant_dias` en `oltp.prescribe` | Resolver C2 con fechas y duración reales por paciente |
| **E8** | `diagn.costo_operativo`, `medicina.precio_unitario`, `aplica.dosis_diaria`, `area.costo_operativo_diario_cama` | Resolver C5 y C6 con egresos reales y factores ponderados por costo |
| **E9** | `practica.es_responsable BOOLEAN` | Identificar sin ambigüedad al médico responsable del episodio quirúrgico |
| **E10** | Tabla `oltp.log_cambios` y triggers `AFTER INSERT OR UPDATE OR DELETE FOR EACH ROW` en las 30 tablas OLTP | Captura de datos de cambio (CDC) que permite propagar INSERT, UPDATE y DELETE hacia el DW |

## 4. Supuestos adicionales de la Fase 2 (S12–S15)

| Código | Supuesto | Justificación |
|---|---|---|
| **S12** | Para las 12 historias médicas sin `FECHA` en `HISTORIAS_MEDICAS.csv` (cédulas `20364215`–`20364226`), el generador calcula `PAC.f_nacimiento` tomando `2014-10-13` (última fecha del archivo) como referencia, y el ETL asigna inicio de vigencia `2014-01-01` sin inventar fecha de registro (`fecha_registro = NULL`, `fecha_imputada = TRUE`) | Mantiene coherencia entre `EDAD` del CSV y `PAC.f_nacimiento` sin falsificar la fecha clínica |
| **S13** | El nombre oficial vigente del antiguo estado Vargas es **La Guaira**; `EPIDEMIOLOGIA.txt` se normaliza mediante tabla de equivalencias (`Vargas → La Guaira`) | Garantiza conformidad geográfica con la división político-territorial vigente de Venezuela |
| **S14** | La población en `dw.dim_estado` se modela como atributo Tipo 1 (último valor conocido del registro epidemiológico) y los cortes históricos comparten la población vigente; valores inferiores a 50.000 habitantes se marcan como `poblacion_sospechosa = TRUE` | Evita rechazar registros reales de `EPIDEMIOLOGIA.txt` alertando explícitamente sobre su impacto en el Indicador 8 |
| **S15** | Los lotes incrementales (`03_datos_incrementales.sql`, `HISTORIAS_MEDICAS_20261208.csv` y `EPIDEMIOLOGIA_20261208.txt`) corresponden a datos sintéticos simulados (período 01/12/2026–08/12/2026) diseñados exclusivamente para demostrar la carga incremental, la instantánea acumulativa y el segundo corte epidemiológico | Diferencia con transparencia los archivos originales suministrados por la cátedra de los lotes sintéticos de demostración |
