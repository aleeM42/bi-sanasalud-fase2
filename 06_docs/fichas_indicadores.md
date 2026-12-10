# Fichas Técnicas de los Ocho Indicadores (Versión 2 — Fase 2)

Todas las vistas `dw.v_ind1` ... `dw.v_ind8` exponen numerador y denominador en grano fino junto con todas las columnas filtrables. El dashboard agrega siempre sobre las filas filtradas (`SUM(num) / SUM(den)` o `COUNT(DISTINCT)`) y **nunca promedia ratios precalculados**.

---

## Indicador 1 — Costo promedio de diagnóstico por especialidad

| Campo | Contenido |
|---|---|
| **Nombre** | Costo promedio de diagnóstico por especialidad |
| **Pregunta de negocio** | ¿Qué especialidades generan los diagnósticos más costosos, para priorizar la revisión de protocolos? |
| **Proceso** | Diagnósticos |
| **Fórmula v2** | `SUM(costo_diagnostico) / SUM(cantidad)`, agrupado por `especialidad_principal` |
| **Hechos y dimensiones** | `dw.hecho_diagnostico` (`costo_diagnostico`, `cantidad`); `dw.dim_medico` (`especialidad_principal`), `dw.dim_diagnostico`, `dw.dim_estado`, `dw.dim_fecha` (`dw.v_ind1`) |
| **Filtros** | Período, tipo de diagnóstico, estado y región del paciente |
| **Visualización** | Barras horizontales ordenadas de mayor a menor costo promedio (Bs.) |
| **Interpretación** | Permite identificar especialidades con estudios diagnósticos más onerosos y revisar convenios o protocolos clínicos |
| **Cambio respecto a Fase 1** | Se incorpora `dim_area` y `dim_historia_medica` separadas en el hecho (C3) y filtro por región/estado enriquecido (C4); `dim_medico` pasa a Tipo 1 |

---

## Indicador 2 — Porcentaje de pacientes diagnosticados con comorbilidad previa (HTA o diabetes)

| Campo | Contenido |
|---|---|
| **Nombre** | % de pacientes diagnosticados con comorbilidad previa (HTA o diabetes) |
| **Pregunta de negocio** | ¿Qué porcentaje de los pacientes diagnosticados ya tenía hipertensión o diabetes registrada, según el tipo de diagnóstico, para orientar la prevención dirigida? |
| **Proceso** | Diagnósticos (integrado con `HISTORIAS_MEDICAS.csv`) |
| **Fórmula v2** | `COUNT(DISTINCT ci_pac WHERE hipertenso = 'SI' OR diabetes = 'SI') / COUNT(DISTINCT ci_pac) × 100`, por `tipo_diagnostico`. Los valores `'Desconocido'` no cuentan como `'SI'` y se reporta por separado el % con dato desconocido |
| **Hechos y dimensiones** | `dw.hecho_diagnostico`; `dw.dim_paciente` (`hipertenso`, `diabetes`), `dw.dim_diagnostico` (`tipo`), `dw.dim_fecha` (`dw.v_ind2`) |
| **Filtros** | Período, tipo de diagnóstico, especialidad, región/estado |
| **Visualización** | Tarjetas KPI (con comorbilidad, sin comorbilidad y % desconocido aparte) + gráfico de dona + barras por tipo de diagnóstico |
| **Interpretación** | Un porcentaje elevado justifica programas de control crónico preventivo; el porcentaje de desconocidos evidencia brechas en la captura de historias médicas |
| **Cambio respecto a Fase 1** | Se explicita la visualización separada del porcentaje con dato `'Desconocido'` y `dim_paciente` es Tipo 1 (C3) |

---

## Indicador 3 — Costo de tratamientos asignado por medicina (Top 10)

| Campo | Contenido |
|---|---|
| **Nombre** | Costo de tratamientos asignado por medicina (Top 10) |
| **Pregunta de negocio** | ¿Qué medicinas concentran el mayor gasto de tratamientos, para negociar con los proveedores farmacéuticos? |
| **Proceso** | Tratamientos |
| **Fórmula v2** | `SUM(costo_tratamiento × factor_ponderacion)`, donde `factor_ponderacion = (precio_unitario × dosis_diaria × cant_dias_protocolo) / Σ(protocolo)`. Control de cuadre: `Σ por medicinas = Σ costo_tratamiento` |
| **Hechos y dimensiones** | `dw.hecho_tratamiento`; `dw.bridge_tratamiento_medicina`; `dw.dim_medicina` (incluye proveedor), `dw.dim_fecha` (`dw.v_ind3`) |
| **Filtros** | Período, proveedor farmacéutico, especialidad |
| **Visualización** | Barras horizontales Top 10 + treemap por proveedor y medicina |
| **Interpretación** | Focaliza la negociación de precios por volumen y la evaluación de genéricos en las moléculas de mayor peso económico |
| **Cambio respecto a Fase 1** | Reemplaza el factor `1/n` arbitrario por un factor ponderado real por costo del protocolo (**C6, C9**) y toma `cant_dias`, `f_inicio` y `f_fin` de la prescripción del paciente (**C2 / E7**) |

---

## Indicador 4 — Costo y duración promedio de intervención por nivel de riesgo

| Campo | Contenido |
|---|---|
| **Nombre** | Costo y duración promedio de intervención por nivel de riesgo |
| **Pregunta de negocio** | ¿Las intervenciones de mayor riesgo cuestan y duran más, para anticipar presupuesto y uso de quirófano? |
| **Proceso** | Intervenciones Quirúrgicas |
| **Fórmula v2** | `SUM(costo) / SUM(cantidad)` y `SUM(duracion_horas) / SUM(cantidad)` por `nivel_riesgo` (grano: un episodio quirúrgico, sin multiplicar por miembros del equipo) |
| **Hechos y dimensiones** | `dw.hecho_intervencion`; `dw.dim_riesgo`, `dw.dim_intervencion`, `dw.dim_area`, `dw.dim_fecha` (`dw.v_ind4`) |
| **Filtros** | Período, tipo de intervención, área hospitalaria |
| **Visualización** | Gráfico combinado de columnas (costo promedio, Bs.) + línea en doble eje (duración promedio, horas), complementado con la composición de equipos |
| **Interpretación** | Permite verificar coherencia tarifaria frente a la complejidad clínica y planificar la ocupación de pabellones |
| **Cambio respecto a Fase 1** | Se incorpora `es_responsable` (**E9**) para deduplicar episodios quirúrgicos y `dim_area` directa en el hecho (**C3**) |

---

## Indicador 5 — Relación ingresos–egresos por especialidad y trimestre

| Campo | Contenido |
|---|---|
| **Nombre** | Relación ingresos–egresos por especialidad y trimestre |
| **Pregunta de negocio** | ¿Qué especialidades son rentables y cómo evoluciona su margen por trimestre? |
| **Proceso** | Facturación (4 tipos de servicio: Diagnóstico, Tratamiento, Intervención y Hospitalización) |
| **Fórmula v2** | `SUM(monto_linea) / SUM(monto_egreso)` calculado sobre el **mismo conjunto de líneas** por `especialidad_principal` y `nombre_trimestre` |
| **Hechos y dimensiones** | `dw.hecho_facturacion_linea`; `dw.dim_medico`, `dw.dim_tipo_servicio`, `dw.dim_area`, `dw.dim_fecha` (`dw.v_ind5`) |
| **Filtros** | Período, tipo de servicio, especialidad, región/estado |
| **Visualización** | Barras agrupadas de ingresos vs egresos por especialidad + línea de evolución trimestral con referencia de equilibrio (`1,0x`) |
| **Interpretación** | Una relación `< 1,0` señala especialidades deficitarias donde los egresos operativos superan el ingreso facturado y exige revisión de tarifas o eficiencia |
| **Cambio respecto a Fase 1** | Corrige la inconsistencia de bases entre numerador y denominador (**C8**) e incorpora egresos reales para los cuatro tipos de servicio, incluida Hospitalización (**C5 / E8**) |

---

## Indicador 6 — Porcentaje de facturas pendientes con más de 60 días por tipo de cliente

| Campo | Contenido |
|---|---|
| **Nombre** | % de facturas pendientes con más de 60 días por tipo de cliente |
| **Pregunta de negocio** | ¿Qué proporción de las facturas pendientes lleva más de 60 días sin cobrarse y cómo se comporta el ciclo de cobranza entre personas y aseguradoras? |
| **Proceso** | Facturación y Cobranza |
| **Fórmula v2** | `COUNT(pendientes WHERE fecha_corte − fecha_emision > 60) / COUNT(pendientes) × 100`, con `fecha_corte` parametrizada (por defecto `MAX(fecha_emision)` del DW, nunca `CURRENT_DATE`). Complementos: monto vencido, matriz de antigüedad (`0–30`, `31–60`, `61–90`, `> 90`) y días promedio emisión→pago |
| **Hechos y dimensiones** | `dw.hecho_factura_ciclo` (instantánea acumulativa de 5 hitos); `dw.dim_cliente`, `dw.dim_estado_factura`, `dw.dim_fecha` (`dw.v_ind6`) |
| **Filtros** | Fecha de corte, tipo de cliente, aseguradora, período |
| **Visualización** | Barras comparativas por tipo de cliente + matriz de antigüedad de saldos + embudo del ciclo de 5 hitos |
| **Interpretación** | Cuantifica el riesgo de cartera vencida y permite distinguir cuellos de botella en envío, aprobación o pago |
| **Cambio respecto a Fase 1** | Migra al nuevo hecho `hecho_factura_ciclo` con grano = factura y 5 hitos (**C1**) y elimina `CURRENT_DATE` a favor de un parámetro reproducible `fecha_corte` |

---

## Indicador 7 — Tasa de cobertura quirúrgica efectiva por aseguradora

| Campo | Contenido |
|---|---|
| **Nombre** | Tasa de cobertura quirúrgica efectiva por aseguradora |
| **Pregunta de negocio** | ¿Qué aseguradoras ofrecen cobertura efectiva de cirugía aprobada sobre las intervenciones de sus asegurados y cuál es el volumen facturado a cada una? |
| **Proceso** | Facturación e Intervenciones (integrado con pólizas CSV + OLTP) |
| **Fórmula v2** | **Base:** líneas de facturación de tipo Intervención de pacientes con póliza (principal o secundaria) de la aseguradora X, sin duplicar líneas si ambas pólizas pertenecen a la misma aseguradora. **Numerador:** líneas de esa base cuya póliza tiene `cirugia = 'SI'` y `aprobada = 'SI'`. **KPI aparte:** monto facturado a la aseguradora |
| **Hechos y dimensiones** | `dw.hecho_facturacion_linea`; `dw.dim_poliza` (role-playing principal y secundaria), `dw.dim_tipo_servicio`, `dw.dim_cliente`, `dw.dim_fecha` (`dw.v_ind7`) |
| **Filtros** | Período, aseguradora, tipo de póliza |
| **Visualización** | Barras horizontales por aseguradora + tabla detallada con líneas cubiertas, líneas base, tasa (%) y monto facturado como columna independiente |
| **Interpretación** | Identifica aseguradoras con alta aprobación quirúrgica efectiva para orientar convenios y asesorar a los pacientes |
| **Cambio respecto a Fase 1** | Unifica numerador y denominador en la misma unidad (líneas de intervención) sin duplicar y separa el monto facturado como KPI independiente (**C10**) |

---

## Indicador 8 — Tasa de alarma epidemiológica por 100.000 habitantes

| Campo | Contenido |
|---|---|
| **Nombre** | Tasa de alarma epidemiológica por 100.000 habitantes |
| **Pregunta de negocio** | ¿En qué estados la situación de alarma representa mayor riesgo relativo a su población en el corte vigente, para priorizar recursos preventivos? |
| **Proceso** | Vigilancia Epidemiológica (fuente externa `EPIDEMIOLOGIA.txt` y cortes incrementales) |
| **Fórmula v2** | `SUM(cant_casos WHERE situacion = 'ALARMA' AND fecha_corte = corte_seleccionado) / poblacion × 100.000` |
| **Hechos y dimensiones** | `dw.hecho_epidemiologico`; `dw.dim_estado` (región, lat/lon, población, `poblacion_sospechosa`), `dw.dim_enfermedad`, `dw.dim_situacion`, `dw.dim_fecha` (`dw.v_ind8`) |
| **Filtros** | Corte epidemiológico (obligatorio), enfermedad, región, estado |
| **Visualización** | Mapa geográfico de burbujas por estado (`scatter_geo`) + barras horizontales con marca ⚠️ en poblaciones sospechosas + serie de comparación entre cortes |
| **Interpretación** | Permite asignar campañas preventivas comparando tasas estandarizadas y alertando sobre estados cuya población en el archivo fuente es sospechosamente baja (`< 50.000`) |
| **Cambio respecto a Fase 1** | Respeta estrictamente la semiaditividad fijando el corte (**C7**), enriquece `dim_estado` con jerarquía País→Región→Estado y coordenadas (**C4**) y normaliza `Vargas → La Guaira` |
