"""Reglas puras de limpieza, normalización y estandarización del ETL (§10.3).

Todas las funciones aquí son deterministas y cuentan con pruebas unitarias en
`03_etl/tests/test_limpieza.py`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from etl import config


def sin_tildes(texto: str) -> str:
    """Elimina tildes y diacríticos para comparaciones normalizadas."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def normalizar_nombre(texto: str | None) -> tuple[str, bool]:
    """TRIM, colapsa espacios internos y aplica Title Case. Devuelve (limpio, fue_corregido)."""
    if texto is None:
        return "", False
    original = str(texto)
    colapsado = re.sub(r"\s+", " ", original.strip())
    # Title Case respetando conectores comunes en español si van en medio
    conectores = {"de", "del", "la", "las", "los", "y", "e"}
    palabras = colapsado.split(" ") if colapsado else []
    resultado_palabras = []
    for i, w in enumerate(palabras):
        wl = w.lower()
        if i > 0 and wl in conectores:
            resultado_palabras.append(wl)
        else:
            resultado_palabras.append(wl.capitalize())
    limpio = " ".join(resultado_palabras)
    return limpio, (limpio != original)


def formatear_cedula(ci: int | str, nacionalidad: str = "Venezolana") -> str:
    """Formatea una cédula con puntos de miles y prefijo V-/E- (p. ej. V-20.364.201)."""
    num = int(str(ci).strip())
    prefijo = "E" if (nacionalidad or "").strip().lower().startswith("ext") or (
        nacionalidad and not nacionalidad.strip().lower().startswith("ven")
    ) else "V"
    con_puntos = f"{num:,}".replace(",", ".")
    return f"{prefijo}-{con_puntos}"


def calcular_banda_etaria(f_nacimiento: dt.date | None, fecha_corte: dt.date) -> str:
    """Deriva la banda etaria a la fecha de corte (D13)."""
    if f_nacimiento is None:
        return "Desconocido"
    edad = fecha_corte.year - f_nacimiento.year - (
        (fecha_corte.month, fecha_corte.day) < (f_nacimiento.month, f_nacimiento.day)
    )
    if edad < 18:
        return "0-17 años"
    if edad <= 29:
        return "18-29 años"
    if edad <= 44:
        return "30-44 años"
    if edad <= 59:
        return "45-59 años"
    return "60+ años"


def parsear_entero_miles(valor: str | None) -> int | None:
    """Convierte enteros con punto de miles ('324.400' -> 324400; jamás 324.4)."""
    if valor is None:
        return None
    s = str(valor).strip()
    if not s:
        return None
    # Validar que el formato con puntos de miles es numérico
    s_limpio = s.replace(".", "").replace(" ", "")
    if not re.fullmatch(r"-?\d+", s_limpio):
        return None
    return int(s_limpio)


def parsear_monto_miles(valor: str | None) -> Decimal | None:
    """Convierte montos con punto de miles ('10.000' -> Decimal('10000.00'))."""
    if valor is None:
        return None
    s = str(valor).strip()
    if not s:
        return None
    # Si trae coma decimal (ej. 10.000,50) quitar puntos de miles y cambiar coma a punto
    if "," in s:
        s_limpio = s.replace(".", "").replace(",", ".")
    else:
        # En los archivos fuente del proyecto el punto es separador de miles ('10.000')
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
            s_limpio = s.replace(".", "")
        else:
            s_limpio = s
    try:
        return Decimal(s_limpio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None


def normalizar_bandera_si_no(valor: str | None) -> tuple[str, str | None]:
    """Normaliza banderas SI/NO a 'SI' | 'NO' | 'Desconocido' (S8).

    Retorna (valor_normalizado, regla_correccion_o_None).
    """
    if valor is None:
        return "Desconocido", "VACIO_A_DESCONOCIDO"
    original = str(valor)
    limpio = original.strip().upper()
    if limpio == "":
        return "Desconocido", "VACIO_A_DESCONOCIDO"
    if limpio == "NI":
        return "Desconocido", "NI_A_DESCONOCIDO"
    if limpio in ("SI", "SÍ", "S"):
        regla = "TRIM_ESPACIOS" if limpio != original else None
        return "SI", regla
    if limpio in ("NO", "N"):
        regla = "TRIM_ESPACIOS" if limpio != original else None
        return "NO", regla
    return "Desconocido", "VALOR_INVALIDO_A_DESCONOCIDO"


def parsear_fecha_ddmmyyyy(valor: str | None) -> tuple[dt.date | None, bool]:
    """Parsea fechas dd/mm/aaaa explícitamente. Retorna (date|None, es_valida)."""
    if valor is None or str(valor).strip() == "":
        return None, True  # Vacío es imputable según regla de historias
    s = str(valor).strip()
    try:
        return dt.datetime.strptime(s, "%d/%m/%Y").date(), True
    except ValueError:
        return None, False


def parsear_tension(valor: str | None) -> tuple[int | None, int | None, str, bool]:
    """Divide '100/60' en (sistolica, diastolica, categoria_tension, es_valida) (D7)."""
    if valor is None or str(valor).strip() == "":
        return None, None, "Desconocido", True
    s = str(valor).strip()
    m = re.fullmatch(r"(\d{2,3})\s*/\s*(\d{2,3})", s)
    if not m:
        return None, None, "Desconocido", False
    sis, dia = int(m.group(1)), int(m.group(2))
    if not (50 <= sis <= 260 and 30 <= dia <= 160 and sis > dia):
        return None, None, "Desconocido", False
    if sis < 120 and dia < 80:
        cat = "Normal"
    elif 120 <= sis <= 129 and dia < 80:
        cat = "Elevada"
    elif (130 <= sis <= 139) or (80 <= dia <= 89):
        cat = "HTA 1"
    else:
        cat = "HTA 2"
    return sis, dia, cat, True


def normalizar_estado_epi(raw_estado: str, estados_oltp: dict[str, tuple[int, str]]) -> tuple[int | None, str | None, bool]:
    """Normaliza el nombre de estado de EPIDEMIOLOGIA.txt contra oltp.estado.

    `estados_oltp` mapea `sin_tildes(nombre).lower() -> (id_estado, nombre_oficial)`.
    Retorna (id_estado, nombre_oficial, fue_corregido).
    """
    orig = raw_estado.strip()
    clave = sin_tildes(orig).lower()
    if clave in config.EQUIV_ESTADOS:
        canon = config.EQUIV_ESTADOS[clave]
        canon_key = sin_tildes(canon).lower()
        if canon_key in estados_oltp:
            id_est, nom_of = estados_oltp[canon_key]
            return id_est, nom_of, (nom_of != orig)
    if clave in estados_oltp:
        id_est, nom_of = estados_oltp[clave]
        return id_est, nom_of, (nom_of != orig)
    return None, None, False


def normalizar_enfermedad_epi(raw_enf: str) -> tuple[str, bool]:
    """Normaliza nombres de enfermedad de EPIDEMIOLOGIA.txt."""
    orig = raw_enf.strip()
    clave = orig.upper()
    if clave in config.EQUIV_ENFERMEDADES:
        limpio = config.EQUIV_ENFERMEDADES[clave]
        return limpio, (limpio != orig)
    limpio = orig.replace("_", " ").strip().capitalize()
    return limpio, (limpio != orig)


def normalizar_situacion_epi(raw_sit: str) -> tuple[str | None, int | None, bool]:
    """Normaliza la situación epidemiológica ('EXITO' -> 'ÉXITO')."""
    orig = raw_sit.strip()
    clave = orig.upper()
    if clave in config.EQUIV_SITUACION:
        sit, sev = config.EQUIV_SITUACION[clave]
        return sit, sev, (sit != orig)
    return None, None, False


def parsear_linea_epidemiologia(
    linea: str,
    estados_oltp: dict[str, tuple[int, str]],
) -> tuple[dict | None, list[tuple[str, str, str, str]], str | None]:
    """Parsea y valida una línea de datos de EPIDEMIOLOGIA.txt.

    Retorna (registro_limpio | None, lista_correcciones[(campo, regla, orig, corr)], motivo_rechazo | None).
    """
    tokens = linea.strip().split()
    if len(tokens) != 5:
        return None, [], f"Se esperaban exactamente 5 tokens y se encontraron {len(tokens)}"

    raw_estado, raw_hab, raw_enf, raw_casos, raw_sit = tokens
    correcciones: list[tuple[str, str, str, str]] = []

    id_estado, nombre_estado, corr_est = normalizar_estado_epi(raw_estado, estados_oltp)
    if id_estado is None or nombre_estado is None:
        return None, [], f"Estado no reconocido en oltp.estado: '{raw_estado}'"
    if corr_est:
        correcciones.append(("estado", "NORMALIZAR_ESTADO", raw_estado, nombre_estado))

    poblacion = parsear_entero_miles(raw_hab)
    if poblacion is None or poblacion <= 0:
        return None, [], f"CANT_HAB inválido: '{raw_hab}'"
    if "." in raw_hab:
        correcciones.append(("cant_hab", "QUITAR_PUNTO_MILES", raw_hab, str(poblacion)))

    poblacion_sospechosa = poblacion < 50_000
    if poblacion_sospechosa:
        correcciones.append(
            ("cant_hab", "POBLACION_SOSPECHOSA", str(poblacion), f"Marcado sospechoso (<50.000) para {nombre_estado}")
        )

    nombre_enf, corr_enf = normalizar_enfermedad_epi(raw_enf)
    if corr_enf:
        correcciones.append(("enfermedad", "NORMALIZAR_ENFERMEDAD", raw_enf, nombre_enf))

    cant_casos = parsear_entero_miles(raw_casos)
    if cant_casos is None or cant_casos < 0:
        return None, [], f"CANT_CASOS inválido: '{raw_casos}'"

    situacion, nivel_sev, corr_sit = normalizar_situacion_epi(raw_sit)
    if situacion is None or nivel_sev is None:
        return None, [], f"SIT_ACTUAL inválida: '{raw_sit}'"
    if corr_sit:
        correcciones.append(("sit_actual", "NORMALIZAR_SITUACION", raw_sit, situacion))

    return (
        {
            "id_estado": id_estado,
            "nombre_estado": nombre_estado,
            "poblacion": poblacion,
            "poblacion_sospechosa": poblacion_sospechosa,
            "nombre_enfermedad": nombre_enf,
            "cant_casos": cant_casos,
            "situacion": situacion,
            "nivel_severidad": nivel_sev,
        },
        correcciones,
        None,
    )


def normalizar_riesgo(valor: str | None) -> tuple[str, bool]:
    """Normaliza PRACTICA.riesgo; NULL o vacío pasa a 'Desconocido'."""
    if valor is None or str(valor).strip() == "":
        return "Desconocido", True
    limpio = str(valor).strip().upper()
    if limpio in ("BAJO", "MEDIO", "ALTO"):
        return limpio, (limpio != str(valor))
    return "Desconocido", True


def calcular_hash_atributos(*valores: object) -> str:
    """Calcula un hash SHA-256 estable de los atributos descriptivos de una dimensión."""
    partes = ["" if v is None else str(v) for v in valores]
    crudo = "|".join(partes).encode("utf-8")
    return hashlib.sha256(crudo).hexdigest()


def extraer_fecha_corte_nombre_archivo(nombre: str, fecha_default: str) -> dt.date:
    """Extrae AAAAMMDD de nombres como EPIDEMIOLOGIA_20261208.txt o usa fecha_default."""
    m = re.search(r"_(\d{8})\.", nombre)
    if m:
        return dt.datetime.strptime(m.group(1), "%Y%m%d").date()
    return dt.date.fromisoformat(fecha_default)
