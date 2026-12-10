# Proyecto BI Salud Pública — Hospital SanaSalud (Fase 2)

Implementación automatizada, reproducible e idempotente de la solución de Inteligencia de Negocios para el **Hospital SanaSalud** (UCAB · Inteligencia de Negocios · Profa. Concettina Di Vasta).

**Equipo:**
- Marín, María Alejandra — C.I. 30.708.209
- Teixeira, Alejandra — C.I. 30.346.546
- Hurtado, Ainhoa — C.I. 30.619.782

---

## 1. Prerrequisitos

- **Windows** (PowerShell 5.1) con **Python 3.12+**
- **PostgreSQL 18 local** corriendo en `localhost:5432` (recomendado para la defensa con **pgAdmin 4**) — o alternativamente Docker Desktop con `docker-compose.yml` (`postgres:17`, puerto host `5444`)

## 2. Instalación y ejecución rápida (2 comandos principales)

Desde la carpeta `fase2/`:

```powershell
# 1. Crear entorno virtual e instalar dependencias (si no existe .venv)
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\playwright.exe install chromium

# 2. Configurar credenciales de PostgreSQL
copy .env.example .env
# Edite .env y coloque la contraseña del usuario postgres en PGADMIN_PASSWORD=

# 3. Ejecutar todo de punta a punta (OLTP -> DWH -> ETL inicial -> incremental -> ensayo defensa -> validación -> capturas -> docs -> zip)
.\.venv\Scripts\python.exe orquestador.py todo
```

### Comandos individuales del orquestador

```powershell
.\.venv\Scripts\python.exe orquestador.py preparar          # Crea rol bi_admin y base sanasalud_bi
.\.venv\Scripts\python.exe orquestador.py oltp              # DDL OLTP + generador SEED=2026 + CDC + capturas
.\.venv\Scripts\python.exe orquestador.py dwh               # Esquemas stg/dw/etl + modelo dimensional + dim_fecha + vistas + ER
.\.venv\Scripts\python.exe orquestador.py etl-inicial       # Carga inicial completa + reporte de calidad
.\.venv\Scripts\python.exe orquestador.py etl-incremental   # Carga incremental CDC (INSERT/UPDATE/DELETE)
.\.venv\Scripts\python.exe orquestador.py demo-incremental  # Demostración incremental + idempotencia (2do run = 0)
.\.venv\Scripts\python.exe orquestador.py demo-defensa      # Demo interactiva paso a paso (--paso 10|11|20|30|40|50|60)
.\.venv\Scripts\python.exe orquestador.py ensayo-defensa    # Ensayo automatizado completo con aserciones (PASS)
.\.venv\Scripts\python.exe orquestador.py mostrar-modelo    # Tabla de hechos, dimensiones y conteos en consola
.\.venv\Scripts\python.exe orquestador.py validar           # Suite de reconciliación V01–V26
.\.venv\Scripts\python.exe orquestador.py dashboard         # Levanta el portal en http://localhost:8501
.\.venv\Scripts\python.exe orquestador.py capturas          # Capturas automáticas del dashboard con Playwright
.\.venv\Scripts\python.exe orquestador.py docs              # Genera informe_tecnico_fase2.docx (+ PDF si hay Word)
.\.venv\Scripts\python.exe orquestador.py zip               # Empaqueta entrega/BI_Salud_Fase2_Marin_Teixeira_Hurtado.zip
```

También puede levantar el dashboard directamente con:

```powershell
.\.venv\Scripts\streamlit.exe run 05_dashboard/app/Inicio.py
```

## 3. Conexión desde pgAdmin 4 (para la defensa)

1. Abrir **pgAdmin 4** → *Register → Server*.
2. **Host:** `localhost` · **Port:** `5432` · **Maintenance database:** `sanasalud_bi` · **Username:** `bi_admin` · **Password:** valor de `PGPASSWORD` en `.env`.
3. En la base `sanasalud_bi` verá los cuatro esquemas separados: `oltp`, `stg`, `dw` y `etl`.
4. Los scripts de la defensa viven en `01_oltp/demo_defensa/` (`10` a `99`) y están listos para abrirse y ejecutarse directamente en el Query Tool de pgAdmin. Para correr el ETL con doble clic, use `03_etl/ejecutar_etl_incremental.bat`.

## 4. Estructura de carpetas

```text
fase2/
├── README.md
├── orquestador.py
├── requirements.txt  .env.example  docker-compose.yml  .gitignore
├── 01_oltp/          # DDL corregido + CDC, datos de prueba/incrementales, demo_defensa/, capturas/
├── 02_dwh/           # Esquemas, staging, control ETL, modelo dimensional v2, dim_fecha, vistas v_ind1..8, capturas/
├── 03_etl/           # Paquete Python etl/, SQL set-based, copias de fuentes, .bat, bitácoras, reportes, tests/
├── 04_validacion/    # Consultas SQL independientes, validar.py y resultados/ (V01–V26 + ensayo_defensa)
├── 05_dashboard/     # App multipágina Streamlit + Plotly conectada en vivo al DW, capturar.py y capturas/
└── 06_docs/          # Informe técnico (.docx/.pdf), fichas_indicadores.md, trazabilidad y guia_defensa.md
```

## 5. Solución de problemas frecuentes

- **Error de autenticación PostgreSQL:** verifique `PGADMIN_PASSWORD` y `PGPORT` en `.env` y asegúrese de que el servicio `postgresql-x64-18` esté activo (`Get-Service *postgres*`).
- **El dashboard no refleja un cambio recién cargado:** pulse el botón **"Actualizar datos"** en la barra lateral (invalida la caché TTL de 30 s y recarga desde PostgreSQL).
- **Política de ejecución de PowerShell:** ejecute siempre a través de `.\.venv\Scripts\python.exe orquestador.py <comando>` o mediante los `.bat` de `03_etl/`.
- **Reset de los ensayos de defensa:** ejecute `01_oltp/demo_defensa/99_reset_demo.sql` en pgAdmin y luego `03_etl/ejecutar_etl_incremental.bat`.
