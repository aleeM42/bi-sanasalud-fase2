"""Configuración centralizada del proyecto BI Salud Pública (Fase 2)."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Rutas principales del proyecto (todas dentro de fase2/)
BASE_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

OLTP_DIR = BASE_DIR / "01_oltp"
DWH_DIR = BASE_DIR / "02_dwh"
ETL_DIR = BASE_DIR / "03_etl"
VALIDACION_DIR = BASE_DIR / "04_validacion"
DASHBOARD_DIR = BASE_DIR / "05_dashboard"
DOCS_DIR = BASE_DIR / "06_docs"
ENTREGA_DIR = BASE_DIR / "entrega"

FUENTES_DIR = ETL_DIR / "fuentes"
FUENTES_INC_DIR = FUENTES_DIR / "incremental"
BITACORAS_DIR = ETL_DIR / "bitacoras"
REPORTES_DIR = ETL_DIR / "reportes"
ETL_SQL_DIR = ETL_DIR / "sql"

# Parámetros de conexión PostgreSQL
PGHOST = os.getenv("PGHOST", "localhost")
PGPORT = int(os.getenv("PGPORT", "5432"))
PGDATABASE = os.getenv("PGDATABASE", "sanasalud_bi")
PGUSER = os.getenv("PGUSER", "bi_admin")
PGPASSWORD = os.getenv("PGPASSWORD", "bi_admin_sanasalud_2026")
PGADMIN_USER = os.getenv("PGADMIN_USER", "postgres")
PGADMIN_PASSWORD = os.getenv("PGADMIN_PASSWORD", "")

# Parámetros reproducibles
FECHA_CORTE_EPI_INICIAL = os.getenv("FECHA_CORTE_EPI_INICIAL", "2026-11-30")
SEED = int(os.getenv("SEED", "2026"))

# Diccionario de claves primarias OLTP para compactación CDC (oltp.log_cambios)
OLTP_PK_MAP: dict[str, tuple[str, ...]] = {
    "estado": ("id_estado",),
    "ciudad": ("id_ciudad",),
    "tipo_provee": ("id_tipo",),
    "provee": ("id_provee",),
    "especialidad": ("id_especialidad",),
    "sx": ("id_sx",),
    "estado_civil": ("id_estado_civil",),
    "medico": ("ci_medico",),
    "tiene": ("ci_medico", "id_especialidad"),
    "area": ("id_area",),
    "medicina": ("id_medicina",),
    "trabaja": ("id_medico", "id_area", "f"),
    "personal_sanitario": ("ci_personal",),
    "diagn": ("id_diagn",),
    "cama": ("id_number_cama",),
    "tratamiento": ("id_tratamiento",),
    "aplica": ("id_medicina", "id_tratamiento"),
    "pac": ("ci_pac",),
    "intervencion": ("id_intervencion",),
    "prescribe": ("ci_medico", "ci_pac", "id_tratamiento", "f_elaboracion"),
    "practica": ("ci_medico", "ci_pac", "id_intervencion", "ci_personal_sanitario", "f"),
    "realiza": ("ci_medico", "ci_pac", "id_diagn", "f_elaboracion"),
    "ocupa": ("ci_pac", "id_number_cama", "f_inicio"),
    "aseguradora": ("id_aseguradora",),
    "tipo_servicio": ("id_tipo_servicio",),
    "poliza": ("id_poliza",),
    "efecto_secundario": ("id_efecto",),
    "efecto_tratamiento_paciente": ("ci_medico", "ci_pac", "id_tratamiento", "f_elaboracion", "id_efecto"),
    "factura": ("nro_factura",),
    "detalle_factura": ("nro_factura", "nro_linea"),
}

# Catálogo oficial de los 24 estados de Venezuela (región, capital, latitud, longitud)
# Incluye "La Guaira" (anteriormente Vargas) para resolver C4 y la trampa #15.
ESTADOS_VENEZUELA: list[dict[str, object]] = [
    {"id_estado": 1, "nombre": "Distrito Capital", "region": "Capital", "capital": "Caracas", "lat": 10.4806, "lon": -66.9036},
    {"id_estado": 2, "nombre": "Amazonas", "region": "Guayana", "capital": "Puerto Ayacucho", "lat": 5.6639, "lon": -67.6236},
    {"id_estado": 3, "nombre": "Anzoátegui", "region": "Nororiental", "capital": "Barcelona", "lat": 10.1333, "lon": -64.7000},
    {"id_estado": 4, "nombre": "Apure", "region": "Llanos", "capital": "San Fernando de Apure", "lat": 7.8878, "lon": -67.4724},
    {"id_estado": 5, "nombre": "Aragua", "region": "Central", "capital": "Maracay", "lat": 10.2469, "lon": -67.5958},
    {"id_estado": 6, "nombre": "Barinas", "region": "Los Andes", "capital": "Barinas", "lat": 8.6226, "lon": -70.2075},
    {"id_estado": 7, "nombre": "Bolívar", "region": "Guayana", "capital": "Ciudad Bolívar", "lat": 8.1292, "lon": -63.5409},
    {"id_estado": 8, "nombre": "Carabobo", "region": "Central", "capital": "Valencia", "lat": 10.1620, "lon": -68.0077},
    {"id_estado": 9, "nombre": "Cojedes", "region": "Central", "capital": "San Carlos", "lat": 9.6612, "lon": -68.5827},
    {"id_estado": 10, "nombre": "Delta Amacuro", "region": "Guayana", "capital": "Tucupita", "lat": 9.0622, "lon": -62.0500},
    {"id_estado": 11, "nombre": "Falcón", "region": "Centroccidental", "capital": "Coro", "lat": 11.4045, "lon": -69.6734},
    {"id_estado": 12, "nombre": "Guárico", "region": "Llanos", "capital": "San Juan de los Morros", "lat": 9.9115, "lon": -67.3538},
    {"id_estado": 13, "nombre": "La Guaira", "region": "Capital", "capital": "La Guaira", "lat": 10.5990, "lon": -66.9331},
    {"id_estado": 14, "nombre": "Lara", "region": "Centroccidental", "capital": "Barquisimeto", "lat": 10.0678, "lon": -69.3474},
    {"id_estado": 15, "nombre": "Mérida", "region": "Los Andes", "capital": "Mérida", "lat": 8.5897, "lon": -71.1561},
    {"id_estado": 16, "nombre": "Miranda", "region": "Capital", "capital": "Los Teques", "lat": 10.3445, "lon": -67.0433},
    {"id_estado": 17, "nombre": "Monagas", "region": "Nororiental", "capital": "Maturín", "lat": 9.7457, "lon": -63.1832},
    {"id_estado": 18, "nombre": "Nueva Esparta", "region": "Insular", "capital": "La Asunción", "lat": 11.0333, "lon": -63.8628},
    {"id_estado": 19, "nombre": "Portuguesa", "region": "Centroccidental", "capital": "Guanare", "lat": 9.0418, "lon": -69.7421},
    {"id_estado": 20, "nombre": "Sucre", "region": "Nororiental", "capital": "Cumaná", "lat": 10.4539, "lon": -64.1826},
    {"id_estado": 21, "nombre": "Táchira", "region": "Los Andes", "capital": "San Cristóbal", "lat": 7.7669, "lon": -72.2250},
    {"id_estado": 22, "nombre": "Trujillo", "region": "Los Andes", "capital": "Trujillo", "lat": 9.3667, "lon": -70.4331},
    {"id_estado": 23, "nombre": "Yaracuy", "region": "Centroccidental", "capital": "San Felipe", "lat": 10.3399, "lon": -68.7425},
    {"id_estado": 24, "nombre": "Zulia", "region": "Zuliana", "capital": "Maracaibo", "lat": 10.6545, "lon": -71.6406},
]

# Equivalencias comerciales de aseguradoras (código CSV -> nombre oficial y RIF)
ASEGURADORAS_CATALOGO: dict[str, dict[str, object]] = {
    "QUALITAS": {"id": 1, "nombre": "Seguros Qualitas", "rif": "J-30124567-1"},
    "CONSTITUCION": {"id": 2, "nombre": "Seguros Constitución", "rif": "J-30298412-2"},
    "VENEZOLANA": {"id": 3, "nombre": "Seguros Venezuela", "rif": "J-00033821-3"},
    "MERCANTIL": {"id": 4, "nombre": "Mercantil Seguros", "rif": "J-00090180-4"},
    "CARACAS": {"id": 5, "nombre": "Seguros Caracas", "rif": "J-00038923-5"},
    "SANITAS": {"id": 6, "nombre": "Sanitas Venezuela", "rif": "J-30456129-6"},
    "RESCARVEN": {"id": 7, "nombre": "Rescarven Salud", "rif": "J-30567890-7"},
}

# Equivalencias para normalización de archivos externos
EQUIV_ESTADOS: dict[str, str] = {
    "anzoategui": "Anzoátegui",
    "sucre": "Sucre",
    "vargas": "La Guaira",
    "la guaira": "La Guaira",
    "bolivar": "Bolívar",
    "falcon": "Falcón",
    "guarico": "Guárico",
    "merida": "Mérida",
    "tachira": "Táchira",
    "distrito capital": "Distrito Capital",
}

EQUIV_ENFERMEDADES: dict[str, str] = {
    "EBOLA": "Ébola",
    "FIEMBRE_AMARILLA": "Fiebre amarilla",
    "FIEBRE_AMARILLA": "Fiebre amarilla",
    "FIEBRE AMARILLA": "Fiebre amarilla",
    "CHINGUNKUNYA": "Chikungunya",
    "CHIKUNGUNYA": "Chikungunya",
    "ASMA": "Asma",
    "DENGUE": "Dengue",
    "MALARIA": "Malaria",
}

EQUIV_SITUACION: dict[str, tuple[str, int]] = {
    "ALARMA": ("ALARMA", 3),
    "EXITO": ("ÉXITO", 1),
    "ÉXITO": ("ÉXITO", 1),
    "CONTROLADO": ("CONTROLADO", 2),
}


def get_dsn(admin: bool = False, dbname: str | None = None) -> str:
    """Construye el DSN de psycopg para el usuario de aplicación o administrador."""
    user = PGADMIN_USER if admin else PGUSER
    password = PGADMIN_PASSWORD if admin else PGPASSWORD
    db = dbname if dbname is not None else ("postgres" if admin else PGDATABASE)
    return f"host={PGHOST} port={PGPORT} dbname={db} user={user} password={password}"


def get_sqlalchemy_url(admin: bool = False, dbname: str | None = None) -> str:
    """Construye la URL de SQLAlchemy 2 con el controlador psycopg 3."""
    from urllib.parse import quote_plus

    user = PGADMIN_USER if admin else PGUSER
    password = quote_plus(PGADMIN_PASSWORD if admin else PGPASSWORD)
    db = dbname if dbname is not None else ("postgres" if admin else PGDATABASE)
    return f"postgresql+psycopg://{user}:{password}@{PGHOST}:{PGPORT}/{db}"
