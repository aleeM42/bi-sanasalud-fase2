# Guía de Defensa Individual — Fase 2 BI (Hospital SanaSalud)

> **Fecha de defensa:** 14 de diciembre de 2026 · **Cátedra:** Inteligencia de Negocios (UCAB, Profa. Concettina Di Vasta)  
> **Nota:** La defensa es individual. Cada integrante debe dominar la arquitectura, los scripts, las decisiones de diseño y el guion en vivo descrito a continuación.

---

## 1. Mapa de artefactos y cómo demostrarlos

| Artefacto | Qué es | Por qué se diseñó así | Comando / demostración en vivo |
|---|---|---|---|
| `01_oltp/01_ddl_oltp.sql` | Esquema `oltp` con 30 tablas operacionales + `oltp.log_cambios` y triggers CDC | Corrige `DESC` (K1), tipos `FLOAT`→`NUMERIC` (K2), PK con fechas (K3–K4), agrega facturación, pólizas OLTP, efectos, egresos reales y CDC (E1–E10) | Abrir en pgAdmin o correr `python orquestador.py oltp` |
| `01_oltp/02_datos_prueba.sql` | Script SQL determinista (`SEED=2026`) generado por `generar_datos.py` | Garantiza reproducibilidad, 35 pacientes (incluyendo las 26 cédulas CSV), volúmenes ≥ mínimos del enunciado y 7 anomalías controladas | Mostrar los `INSERT` en pgAdmin y `01_oltp/generador/anomalias_inyectadas.csv` |
| `02_dwh/04_ddl_dimensional.sql` | Modelo dimensional v2 en esquema `dw` (19 dimensiones, 2 grupos, 5 puentes, 6 hechos) | Resuelve C1–C10: separa `hecho_facturacion_linea` y `hecho_factura_ciclo`, extrae `dim_historia_medica` y `dim_area`, agrega SK `-1/-2` y `nk_origen` | Mostrar esquema `dw` en pgAdmin o correr `python orquestador.py mostrar-modelo` |
| `02_dwh/06_vistas_indicadores.sql` | Vistas `dw.v_ind1` ... `dw.v_ind8` | Exponen numerador y denominador en grano fino para que el dashboard filtre y agregue sin promediar ratios | Ejecutar `SELECT * FROM dw.v_ind3 LIMIT 10;` en pgAdmin |
| `03_etl/etl/` y `03_etl/sql/` | ETL en Python 3.12 + SQL set-based (`stg → dw`) con carga inicial e incremental CDC | Automatizable, versionable, idempotente y capaz de propagar `INSERT`, `UPDATE` y `DELETE` en menos de 1 segundo | Doble clic en `03_etl/ejecutar_etl_inicial.bat` y `ejecutar_etl_incremental.bat` |
| `04_validacion/validar.py` | Suite de 26 controles automáticos (V01–V26) con SQL independiente en OLTP | Demuestra matemáticamente (tolerancia 0,01) que el DW cuadra con OLTP y los 3 archivos fuente | `python orquestador.py validar` y mostrar `resumen_validacion.md` |
| `05_dashboard/app/Inicio.py` | Portal web Streamlit + Plotly conectado **directamente en vivo** al esquema `dw` | Permite filtros globales, tabla dinámica, búsqueda de hechos y dimensiones, y actualización inmediata con botón "Actualizar datos" | `python orquestador.py dashboard` → `http://localhost:8501` |

---

## 2. Guion paso a paso de la defensa en vivo (orden exacto de la profesora)

**Preparación 5 minutos antes de pasar:**
1. Abrir **pgAdmin 4** conectado a `localhost:5432` → base `sanasalud_bi` (usuario `bi_admin`).
2. Abrir una pestaña del navegador en `http://localhost:8501` (ejecutando `.\.venv\Scripts\python.exe orquestador.py dashboard` en una terminal).
3. Tener abierto el Explorador de Windows en `fase2\03_etl\` para dar doble clic a `ejecutar_etl_incremental.bat`.
4. Verificar estado limpio ejecutando `99_reset_demo.sql` en pgAdmin y luego `ejecutar_etl_incremental.bat`.

### Bloque 1 — Modelo dimensional en pgAdmin (~3 min)
1. Expandir `sanasalud_bi → Schemas → dw → Tables` en pgAdmin y señalar:
   - Las **6 tablas de hechos**: `hecho_diagnostico`, `hecho_tratamiento`, `hecho_intervencion`, `hecho_facturacion_linea` (transaccional), `hecho_factura_ciclo` (instantánea acumulativa de 5 hitos) y `hecho_epidemiologico` (instantánea periódica).
   - Las **19 dimensiones** (destacando `dim_historia_medica`, `dim_area`, `dim_estado` con jerarquía País→Región→Estado y `dim_fecha` con 5.113 días + `-1/-2`) y los **puentes** (`bridge_tratamiento_medicina` con factor C6, equipos y efectos).
2. Respaldo rápido por consola: `python orquestador.py mostrar-modelo`.

### Bloque 2 — Llenado del OLTP, carga inicial y carga incremental (~4 min)
1. Abrir `01_oltp/02_datos_prueba.sql` y mostrar los `INSERT` deterministas generados por `generar_datos.py` (35 pacientes con las 26 cédulas CSV, 12 meses de servicios, 7 anomalías controladas).
2. Explicar la **carga inicial** (`03_etl/ejecutar_etl_inicial.bat`): lee `MAX(id_cambio)` antes de extraer, limpia `stg` y `dw` (salvo `dim_fecha`), reinserta filas especiales `-1/-2`, extrae OLTP + 3 archivos a `stg`, limpia y genera el reporte de calidad (`03_etl/reportes/reporte_calidad_*.md`), carga dimensiones → puentes → hechos y guarda la marca de agua.
3. Explicar la **carga incremental** mostrando en pgAdmin:
   - `SELECT * FROM etl.control_carga;` (marca de agua `ultimo_id_cambio`).
   - `SELECT id_cambio, tabla, operacion, fecha_cambio FROM oltp.log_cambios ORDER BY id_cambio DESC LIMIT 10;` (triggers CDC registrando `I`, `U`, `D`).
   - Mostrar `03_etl/bitacoras/evidencia_incremental.md` (primera ejecución con deltas > 0 y segunda ejecución con **0 cambios** = idempotencia).

### Bloque 3 — Ciclo en vivo de DIMENSIÓN: INSERT → UPDATE → DELETE (~4 min)
1. **INSERT:** abrir y ejecutar `01_oltp/demo_defensa/10_insert_dimension_paciente_poliza.sql` en pgAdmin (crea `PAC 99000001` "Paciente Demo Defensa" en Maracaibo + `POLIZA 990001`).
2. Doble clic en `03_etl/ejecutar_etl_incremental.bat` → se observa `dw.dim_paciente: +1`, `dw.dim_poliza: +1`, `dw.dim_cliente: +1` en < 1 segundo.
3. Ejecutar `91_verificar_dw.sql` en pgAdmin (o ir al Dashboard → **Explorador → Directorio de pacientes, pólizas y médicos**, pulsar **"Actualizar datos"** y buscar `99000001`): el paciente y su póliza aparecen en vivo.
4. **UPDATE:** ejecutar `20_update_dimension.sql` en pgAdmin (cambia ciudad de Maracaibo a Caracas y `aprobada` de `'SI'` a `'NO'`). Correr `ejecutar_etl_incremental.bat` → `dw.dim_paciente: 1 actualizado`, `dw.dim_poliza: 1 actualizado`. Verificar en `91_verificar_dw.sql` y en el Dashboard.
5. **DELETE:** ejecutar `30_delete_dimension.sql` en pgAdmin (borra póliza y paciente demo). Correr `ejecutar_etl_incremental.bat` → `dw.dim_paciente: 1 eliminado`, `dw.dim_poliza: 1 eliminado`, `dw.dim_cliente: 1 eliminado`. Ejecutar `91_verificar_dw.sql`: desaparecieron del DW y quedaron auditados en `etl.registros_eliminados`.
6. *(Opcional si la profesora pide médico)*: repetir el ciclo con `11_insert_dimension_medico.sql` → `20` → `30`.

### Bloque 4 — Ciclo en vivo de HECHO + Dashboard en tiempo real (~4 min)
1. En el Dashboard (**Resumen Ejecutivo** y **Diagnósticos y Tratamientos**), anotar el KPI de prescripciones y el costo asignado de **Levetiracetam 500 mg** (Ind. 3).
2. **INSERT de hecho:** ejecutar `01_oltp/demo_defensa/40_insert_hecho_prescripcion.sql` en pgAdmin (inserta prescripción de tratamiento 7 + efecto secundario + factura `990001` `EMITIDA` por Bs. 980,00).
3. Doble clic en `03_etl/ejecutar_etl_incremental.bat` → se observa `+1` en `hecho_tratamiento`, `hecho_facturacion_linea` y `hecho_factura_ciclo`.
4. En el Dashboard, pulsar **"Actualizar datos"**:
   - El encabezado muestra el nuevo `run_id` y hora de la carga ETL.
   - El conteo de prescripciones sube en **+1** y **Levetiracetam 500 mg** en el Ind. 3 aumenta en más de **5 %** (+Bs. 980,00).
   - En `91_verificar_dw.sql`, la factura `990001` aparece con `sk_fecha_pago = -1` (Pendiente).
5. **UPDATE de hito (instantánea acumulativa):** ejecutar `50_update_hecho_pago_factura.sql` (paga la factura `990001` el `2026-12-12`) → correr `ejecutar_etl_incremental.bat` → `dw.hecho_factura_ciclo: 1 actualizado`, `sk_fecha_pago` pasa de `-1` a `20261212`, `saldo_pendiente = 0`, `dias_emision_pago = 2`.
6. **DELETE de hecho:** ejecutar `60_delete_hecho.sql` → correr `ejecutar_etl_incremental.bat` → `3 eliminados` (`hecho_tratamiento`, `hecho_facturacion_linea`, `hecho_factura_ciclo`). Pulsar **"Actualizar datos"** en el Dashboard y confirmar que todo volvió exactamente a la línea base.

---

## 3. Protocolo "Si algo falla en vivo"

1. **Error de clave duplicada en un script demo (por haberlo ejecutado dos veces):**
   - Ejecutar `01_oltp/demo_defensa/99_reset_demo.sql` en pgAdmin.
   - Ejecutar `03_etl/ejecutar_etl_incremental.bat`.
   - Reintentar el paso desde cero.
2. **El dashboard no refleja el cambio inmediatamente:**
   - Pulsar el botón **"Actualizar datos"** en la barra lateral (limpia `@st.cache_data` y fuerza `st.rerun()`). Verificar que el número de `run_id` en el encabezado azul subió.
3. **Último recurso (estado inconsistente):**
   - Ejecutar `01_oltp/demo_defensa/99_reset_demo.sql` en pgAdmin y luego doble clic en `03_etl/ejecutar_etl_inicial.bat` (tarda ~1,5 segundos y reconstruye todo el DW limpiamente).

---

## 4. Veinticinco preguntas probables de defensa y sus respuestas

1. **¿Por qué separaron `HECHO_FACTURACION` en dos tablas de hechos (C1)?**  
   Porque en la Fase 1 mezclábamos dos granos y comportamientos distintos: la línea de servicio es un hecho **transaccional** (inmutable, donde viven ingresos, egresos y margen por servicio), mientras que el ciclo de cobranza tiene grano **factura** y es una **instantánea acumulativa** de 5 hitos (emisión, vencimiento, envío a aseguradora, aprobación y pago) que se actualiza vía upsert conforme avanza la cobranza.
2. **¿Qué es una medida semiaditiva y cómo la respeta el Indicador 8 (C7)?**  
   Una medida semiaditiva se puede sumar a través de algunas dimensiones (estados, enfermedades), pero **no a través del tiempo** porque cada carga es una fotografía del momento. Por eso `dw.v_ind8` expone `fecha_corte` y tanto las consultas de validación como el dashboard obligan a filtrar un corte específico y nunca suman `cant_casos` entre cortes distintos.
3. **¿Cómo se calcula `factor_ponderacion` en `bridge_tratamiento_medicina` (C6)?**  
   Cada medicina del protocolo tiene `costo_protocolo_medicina = precio_unitario × dosis_diaria × cant_dias_protocolo`. El factor es ese costo dividido entre la suma total del protocolo del tratamiento. Se ajusta el redondeo de 6 decimales en la medicina de mayor peso para garantizar `Σ = 1,000000` (validado en V11) y así repartir `costo_tratamiento` sin duplicarlo (validado en V12).
4. **¿Por qué una marca de agua por fecha no detecta los `DELETE`?**  
   Cuando una fila se elimina físicamente del OLTP, su registro desaparece de la tabla origen, así que una consulta `WHERE updated_at > ultima_fecha` nunca la verá. Con CDC por triggers (`oltp.log_cambios`), el trigger `AFTER DELETE FOR EACH ROW` guarda el `OLD` completo en JSONB antes de que desaparezca, permitiendo al ETL borrar la fila en el DW y auditarla.
5. **¿Qué pasa en el ETL incremental si se borra en el OLTP un médico que ya tiene hechos cargados en el DW?**  
   Para respetar la integridad referencial y la historia del negocio (práctica de Kimball), el ETL verifica si alguna tabla de hechos o puente de hechos referencia ese `sk_medico`. Si **no** tiene hechos (como el médico demo `99000101`), ejecuta un `DELETE` físico; si **sí** tiene hechos, conserva la fila y marca `eliminado_en_origen = TRUE`, auditando ambos casos en `etl.registros_eliminados`.
6. **¿Por qué el ETL incremental borra primero los hechos y después sincroniza las dimensiones?**  
   Por el orden de las claves foráneas (`FK`) en el DW: si intentáramos borrar una dimensión antes de borrar los hechos que la referencian, PostgreSQL rechazaría el `DELETE` por violación de FK. El orden obligatorio es: `DELETE hechos → Sync dimensiones → Sync puentes → INSERT/UPDATE hechos → Limpieza de huérfanos`.
7. **¿Por qué crearon `dim_historia_medica` aparte en vez de usar SCD Tipo 2 dentro de `dim_paciente` (C3)?**  
   Porque `dim_paciente` tiene atributos demográficos y comorbilidades fijas (Tipo 1), mientras que la historia clínica registra mediciones variables en el tiempo (peso, tensión, fumador). Separarla evita multiplicar versiones de `dim_paciente` y permite enlazar cada hecho directamente a la historia vigente en la fecha del servicio (`fecha_ini_vigencia ≤ fecha < fecha_fin_vigencia`).
8. **¿Por qué extrajeron `dim_area` como dimensión separada de `dim_medico` (C3)?**  
   Un médico puede cambiar de área hospitalaria en el tiempo (`oltp.trabaja`), y además las hospitalizaciones usan el área de la cama (`oltp.cama`). Al separar `dim_area`, `dim_medico` permanece Tipo 1 y cada hecho guarda la `sk_area` vigente al momento exacto del evento, sin duplicar filas de médicos.
9. **¿Qué ocurre si se ejecuta el ETL incremental dos veces seguidas sin cambios en las fuentes?**  
   Es 100 % **idempotente**: `oltp.log_cambios` no tiene registros con `id_cambio > ultimo_id_cambio`, el hash SHA-256 de los archivos ya existe en `etl.archivo_cargado` y la comparación por `hash_atributos` de dimensiones detecta cero diferencias. El resultado es exactamente **0 insertados, 0 actualizados, 0 eliminados y 0 marcados** (validado en V22).
10. **¿Cómo compacta el ETL múltiples cambios consecutivos sobre la misma fila en `oltp.log_cambios`?**  
    Ordena por `id_cambio ASC` y reduce cada par `(tabla, clave)` a su operación neta: `I→D` se cancela (nada), `I→U` queda `I`, `U→D` queda `D`, `D→I` queda `U`, y un `UPDATE` que cambia la clave primaria se descompone en `D(clave vieja) + I(clave nueva)`.
11. **¿Por qué la carga inicial lee `MAX(id_cambio)` ANTES de extraer los datos?**  
    Porque la carga masiva de `02_datos_prueba.sql` también dispara los triggers y llena `oltp.log_cambios`. Al fijar la marca de agua inicial en ese `MAX(id_cambio)`, el primer incremental solo procesará los cambios posteriores y no reprocesará los datos iniciales.
12. **¿Cómo resolvieron el problema del script original `ESQUEMARELACIONAL.sql` en PostgreSQL (K1–K5)?**  
    La columna `DESC` es palabra reservada en SQL/PostgreSQL y fallaba al ejecutarse; se renombró a `descripcion` (K1). Además se cambiaron montos `FLOAT` a `NUMERIC(14,2)` (K2), se incluyeron las fechas en las PK transaccionales (K3) y se creó PK en `TRABAJA` (K4).
13. **¿Cómo se calculan los egresos reales en los cuatro tipos de servicio (C5)?**  
    Diagnóstico usa `DIAGN.costo_operativo`; Tratamiento suma `MEDICINA.precio_unitario × APLICA.dosis_diaria × PRESCRIBE.cant_dias` (del paciente); Intervención usa `gasto_equipos + honorario_equipo` del episodio; y Hospitalización multiplica días facturados por `AREA.costo_operativo_diario_cama`.
14. **¿Qué cambió en el Indicador 5 respecto a la Fase 1 (C8)?**  
    En Fase 1 se dividían ingresos de facturas pagadas entre egresos de todas las facturas (bases distintas). Ahora tanto el numerador (`SUM(monto_linea)`) como el denominador (`SUM(monto_egreso)`) se calculan sobre el **mismo conjunto de líneas** filtradas en `dw.v_ind5`.
15. **¿Por qué el Indicador 6 usa un parámetro `fecha_corte` en vez de `CURRENT_DATE`?**  
    Usar `CURRENT_DATE` haría que el resultado cambie cada día y rompería la reproducibilidad de las validaciones. Con el parámetro `fecha_corte` (por defecto la fecha máxima de emisión en el DW), el indicador es determinista y el usuario puede simular cualquier corte en el dashboard.
16. **¿Cómo evita el Indicador 7 duplicar líneas cuando un paciente tiene póliza principal y secundaria (C10)?**  
    `dw.v_ind7` despliega los dos roles (`sk_poliza_principal`, `sk_poliza_secundaria`) y aplica `ROW_NUMBER() OVER (PARTITION BY sk_hecho_facturacion_linea, empresa_codigo ...)` para conservar una sola fila por línea y aseguradora, priorizando cobertura quirúrgica efectiva. Además separa el monto facturado como KPI aparte.
17. **¿Por qué nunca se deben promediar porcentajes o ratios precalculados en el dashboard?**  
    Porque el promedio simple de ratios de grupos con tamaños distintos produce sesgo (paradoja de Simpson). Por eso todas las vistas `dw.v_ind1`–`dw.v_ind8` entregan grano fino con numerador y denominador, y el dashboard siempre recalcula `SUM(num) / SUM(den)` sobre los datos filtrados.
18. **¿Por qué no se deben unir dos tablas puente en la misma consulta?**  
    Unir dos puentes (por ejemplo `bridge_equipo_medico` y `bridge_equipo_personal`) sobre el mismo hecho genera un producto cartesiano que multiplica las medidas. En la página de Intervenciones consultamos cada puente en una consulta independiente.
19. **¿Qué papel cumplen las filas especiales `-1` y `-2` en el almacén?**  
    Evitan valores `NULL` en las FK de los hechos (lo que rompería `INNER JOIN`). `-1` significa "Desconocido" / "Sin póliza" / "Sin historia" / "Sin fecha o Pendiente"; `-2` en `dim_fecha` significa "No aplica" (por ejemplo, fecha de envío o aprobación a aseguradora en facturas de clientes Persona).
20. **¿Cómo se garantiza que los datos de `EPIDEMIOLOGIA.txt` con puntos de miles no se lean como decimales?**  
    Nunca se deja que `pandas` infiera tipos: se lee todo como texto (`str`), se valida que haya exactamente 5 tokens por línea (`split()`) y `parsear_entero_miles` elimina los puntos de miles (`'324.400' → 324400`, jamás `324,4`).
21. **¿Por qué `Vargas` se mapea a `La Guaira` y qué pasa con las poblaciones sospechosas?**  
    Desde 2019 el nombre oficial del estado es La Guaira; la tabla de equivalencias normaliza `Vargas → La Guaira`, `Anzoategui → Anzoátegui` y `sucre → Sucre`. Poblaciones `< 50.000` (Amazonas, Anzoátegui, Yaracuy) no se rechazan porque vienen del archivo oficial del caso, pero se marcan con `poblacion_sospechosa = TRUE` y se advierten en pantalla con ⚠️.
22. **¿Cómo se manejan las anomalías controladas inyectadas en el OLTP?**  
    Se inyectan 7 anomalías respetando las FK (espacios/minúsculas en nombres, 2 prescripciones con `f_fin < f_inicio`, riesgo `NULL`, fila asistente con medidas discrepantes en un episodio y 1 línea de factura con monto negativo). Los errores de formato/episodio se corrigen y loguean en `etl.calidad_log`; los registros inválidos se rechazan en `etl.rechazos` y cuadran exactamente en validación (`OLTP = DW + rechazados`).
23. **¿Cómo coexisten las pólizas de `POLIZAS_DE_SEGUROS.csv` con `oltp.poliza`?**  
    `dim_poliza` es la unión de ambas fuentes con la columna `origen` (`'ARCHIVO'` o `'OLTP'`). Si una misma clave natural `(cedula, empresa_codigo, tipo_poliza)` existe en ambas fuentes, prevalece el OLTP y se registra en `etl.calidad_log`. Las pólizas de archivo no se borran en el incremental a menos que cambie el archivo.
24. **¿Por qué `dim_area` no almacena `costo_operativo_diario_cama` (D14)?**  
    Siguiendo a Kimball (D14), los costos monetarios son medidas o insumos de cálculo que cambian en el tiempo y no deben vivir como atributos en una dimensión; se usan en el ETL para derivar `monto_egreso` en la fecha del servicio y quedan congelados en `dw.hecho_facturacion_linea`.
25. **¿Cómo demuestra el equipo que el dashboard está conectado directamente al DW y no usa extractos?**  
    En `05_dashboard/app/consultas.py` todas las consultas usan SQLAlchemy contra `dw.v_ind*` y `etl.ejecucion`. Durante la defensa se inserta una prescripción en pgAdmin, se corre `ejecutar_etl_incremental.bat`, se pulsa **"Actualizar datos"** y se ve subir inmediatamente tanto el `run_id` del encabezado como los KPIs e Indicador 3.
