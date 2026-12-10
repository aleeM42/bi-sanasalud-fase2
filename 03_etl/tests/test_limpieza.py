"""Pruebas unitarias para las reglas de limpieza y estandarización del ETL (§10.3)."""

from __future__ import annotations

import datetime as dt
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etl import config, limpiar  # noqa: E402


def _estados_oltp_mock() -> dict[str, tuple[int, str]]:
    return {
        limpiar.sin_tildes(str(e["nombre"])).lower(): (int(e["id_estado"]), str(e["nombre"]))
        for e in config.ESTADOS_VENEZUELA
    }


def test_parsear_entero_miles_no_confunde_decimal():
    assert limpiar.parsear_entero_miles("324.400") == 324400
    assert limpiar.parsear_entero_miles("2.565") == 2565
    assert limpiar.parsear_entero_miles("10") == 10
    assert limpiar.parsear_entero_miles("abc") is None


def test_parsear_monto_miles():
    assert limpiar.parsear_monto_miles("10.000") == Decimal("10000.00")
    assert limpiar.parsear_monto_miles("100.000") == Decimal("100000.00")
    assert limpiar.parsear_monto_miles("50.000") == Decimal("50000.00")


def test_normalizar_bandera_si_no():
    assert limpiar.normalizar_bandera_si_no("NO ") == ("NO", "TRIM_ESPACIOS")
    assert limpiar.normalizar_bandera_si_no("SI ") == ("SI", "TRIM_ESPACIOS")
    assert limpiar.normalizar_bandera_si_no("NI") == ("Desconocido", "NI_A_DESCONOCIDO")
    assert limpiar.normalizar_bandera_si_no("") == ("Desconocido", "VACIO_A_DESCONOCIDO")
    assert limpiar.normalizar_bandera_si_no(None) == ("Desconocido", "VACIO_A_DESCONOCIDO")
    assert limpiar.normalizar_bandera_si_no("SI") == ("SI", None)


def test_parsear_fecha_ddmmyyyy_explicit():
    d, ok = limpiar.parsear_fecha_ddmmyyyy("12/09/2014")
    assert ok and d == dt.date(2014, 9, 12)
    d2, ok2 = limpiar.parsear_fecha_ddmmyyyy("")
    assert ok2 and d2 is None
    d3, ok3 = limpiar.parsear_fecha_ddmmyyyy("2014-09-12")
    assert not ok3 and d3 is None


def test_parsear_tension():
    assert limpiar.parsear_tension("100/60") == (100, 60, "Normal", True)
    assert limpiar.parsear_tension("125/75") == (125, 75, "Elevada", True)
    assert limpiar.parsear_tension("130/80") == (130, 80, "HTA 1", True)
    assert limpiar.parsear_tension("150/95") == (150, 95, "HTA 2", True)
    assert limpiar.parsear_tension("invalida") == (None, None, "Desconocido", False)


def test_epidemiologia_reglas_completas():
    estados = _estados_oltp_mock()

    # Vargas -> La Guaira, Chingunkunya -> Chikungunya, 212.213 -> 212213
    reg, corr, err = limpiar.parsear_linea_epidemiologia("Vargas 212.213 Chingunkunya 30 ALARMA", estados)
    assert err is None and reg is not None
    assert reg["nombre_estado"] == "La Guaira"
    assert reg["poblacion"] == 212213
    assert reg["poblacion_sospechosa"] is False
    assert reg["nombre_enfermedad"] == "Chikungunya"
    assert reg["cant_casos"] == 30
    assert reg["situacion"] == "ALARMA"
    assert len(corr) >= 2

    # Anzoategui -> Anzoátegui, FIEMBRE_AMARILLA -> Fiebre amarilla, EXITO -> ÉXITO, población sospechosa
    reg2, corr2, err2 = limpiar.parsear_linea_epidemiologia("Anzoategui 1.211 FIEMBRE_AMARILLA 20 EXITO", estados)
    assert err2 is None and reg2 is not None
    assert reg2["nombre_estado"] == "Anzoátegui"
    assert reg2["poblacion"] == 1211
    assert reg2["poblacion_sospechosa"] is True
    assert reg2["nombre_enfermedad"] == "Fiebre amarilla"
    assert reg2["situacion"] == "ÉXITO"

    # Tokens inválidos -> rechazo
    reg3, _, err3 = limpiar.parsear_linea_epidemiologia("Zulia 521.872 Asma 10", estados)
    assert reg3 is None and err3 is not None

    # Estado inexistente -> rechazo
    reg4, _, err4 = limpiar.parsear_linea_epidemiologia("Atlantida 500.000 EBOLA 5 ALARMA", estados)
    assert reg4 is None and err4 is not None


def test_normalizar_nombre_y_cedula():
    limpio, corr = limpiar.normalizar_nombre("  carlos   alberto  ")
    assert limpio == "Carlos Alberto" and corr is True
    assert limpiar.formatear_cedula(30619782) == "V-30.619.782"
    assert limpiar.formatear_cedula(20364201, "Colombiana") == "E-20.364.201"


def test_normalizar_riesgo_y_fecha_archivo():
    assert limpiar.normalizar_riesgo(None) == ("Desconocido", True)
    assert limpiar.normalizar_riesgo("ALTO") == ("ALTO", False)
    assert limpiar.extraer_fecha_corte_nombre_archivo("EPIDEMIOLOGIA_20261208.txt", "2026-11-30") == dt.date(2026, 12, 8)
    assert limpiar.extraer_fecha_corte_nombre_archivo("EPIDEMIOLOGIA.txt", "2026-11-30") == dt.date(2026, 11, 30)
