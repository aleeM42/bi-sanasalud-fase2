# Dashboard — Hospital SanaSalud (Fase 2 BI)

## Acceso local

1. Asegúrese de haber ejecutado el pipeline de base de datos y ETL (`python orquestador.py todo` o al menos `preparar`, `oltp`, `dwh` y `etl-inicial`).
2. Desde la carpeta `fase2/`, ejecute cualquiera de los dos comandos:

```powershell
.\.venv\Scripts\python.exe orquestador.py dashboard
```

o directamente:

```powershell
.\.venv\Scripts\streamlit.exe run 05_dashboard/app/Inicio.py --server.port 8501
```

3. Abra en el navegador: **http://localhost:8501**

## Conexión en vivo al almacén de datos (`dw`)

- El portal consulta directamente las vistas `dw.v_ind1` ... `dw.v_ind8`, las dimensiones del esquema `dw` y la tabla de auditoría `etl.ejecucion` en PostgreSQL mediante SQLAlchemy 2 (`psycopg 3`).
- Utiliza `@st.cache_data(ttl=30)` e incluye el botón **"Actualizar datos"** en la barra lateral para invalidar la caché de inmediato durante la defensa en vivo.
- El encabezado fijo de todas las páginas muestra el `run_id`, la fecha/hora y el modo de la última carga ETL exitosa.
