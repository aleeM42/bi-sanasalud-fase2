"""Generador automático de capturas del Dashboard Streamlit usando Playwright (§12).

Levanta Streamlit en segundo plano, espera `[data-testid="stAppViewContainer"]`
más 4 s de renderizado, captura las 8 páginas completas (1600x1000) y 2 vistas
con filtros aplicados, y detiene el proceso al terminar.
"""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

DASH_DIR = Path(__file__).resolve().parent
APP_PATH = DASH_DIR / "app" / "Inicio.py"
CAPTURAS_DIR = DASH_DIR / "capturas"
PORT = 8511
BASE_URL = f"http://localhost:{PORT}"

PAGINAS = [
    ("01_resumen_ejecutivo", "/"),
    ("02_diagnosticos_y_tratamientos", "/Diagnosticos_y_Tratamientos"),
    ("03_intervenciones_quirurgicas", "/Intervenciones_Quirurgicas"),
    ("04_facturacion_y_cobranza", "/Facturacion_y_Cobranza"),
    ("05_polizas", "/Polizas"),
    ("06_epidemiologia", "/Epidemiologia"),
    ("07_explorador", "/Explorador"),
    ("08_acerca_de", "/Acerca_de"),
]


def _esperar_servidor(timeout_seg: int = 35) -> None:
    inicio = time.time()
    while time.time() - inicio < timeout_seg:
        try:
            with urllib.request.urlopen(f"{BASE_URL}/_stcore/health", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.6)
    raise RuntimeError(f"Streamlit no respondió en {BASE_URL} después de {timeout_seg}s")


def capturar_todas() -> list[Path]:
    CAPTURAS_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(APP_PATH),
            "--server.port", str(PORT),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
        ],
        cwd=str(DASH_DIR.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    generadas: list[Path] = []
    try:
        _esperar_servidor()
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1600, "height": 1450})

            def _esperar_render_streamlit() -> None:
                page.wait_for_selector('[data-testid="stAppViewContainer"]', timeout=25000)
                page.wait_for_selector(".topbar-apple", timeout=25000)
                # Esperar a que desaparezca el spinner de ejecución si está activo
                try:
                    page.wait_for_selector('[data-testid="stStatusWidget"]', state="hidden", timeout=15000)
                except Exception:
                    pass
                page.wait_for_timeout(4500)

            for slug, ruta in PAGINAS:
                page.goto(f"{BASE_URL}{ruta}", wait_until="domcontentloaded", timeout=30000)
                _esperar_render_streamlit()
                # Verificar que no haya excepciones de Streamlit en pantalla
                exc_loc = page.locator('[data-testid="stException"]')
                if exc_loc.count() > 0:
                    raise RuntimeError(f"Excepción detectada en página {slug}: {exc_loc.first.inner_text()[:400]}")
                out_png = CAPTURAS_DIR / f"{slug}.png"
                page.screenshot(path=str(out_png), full_page=True)
                generadas.append(out_png)
                print(f"[F6] Capturada: {out_png.name}")

            # Captura adicional 1 con filtro aplicado: Resumen Ejecutivo filtrando Especialidad = Cardiología
            page.goto(f"{BASE_URL}/", wait_until="domcontentloaded", timeout=30000)
            _esperar_render_streamlit()
            sb = page.locator('[data-testid="stSidebar"]')
            esp_input = sb.locator('input[aria-label*="Especialidad"]').first
            if esp_input.count() > 0:
                esp_input.click()
                esp_input.fill("Cardiología")
                page.keyboard.press("Enter")
                page.keyboard.press("Escape")
                page.wait_for_timeout(4000)
            out_f1 = CAPTURAS_DIR / "09_filtro_especialidad_cardiologia.png"
            page.screenshot(path=str(out_f1), full_page=True)
            generadas.append(out_f1)
            print(f"[F6] Capturada (filtro 1): {out_f1.name}")

            # Captura adicional 2 con filtro aplicado: Explorador -> pestaña Directorio de pacientes con '20364201'
            page.goto(f"{BASE_URL}/Explorador", wait_until="domcontentloaded", timeout=30000)
            _esperar_render_streamlit()
            tab_btn = page.get_by_role("tab", name="Directorio de pacientes, pólizas y médicos")
            if tab_btn.count() > 0:
                tab_btn.click()
                page.wait_for_timeout(1500)
                inp = page.locator('input[placeholder*="99000001"]').first
                if inp.count() > 0:
                    inp.fill("20364201")
                    page.keyboard.press("Enter")
                    page.wait_for_timeout(3500)
            out_f2 = CAPTURAS_DIR / "10_explorador_busqueda_dimensiones.png"
            page.screenshot(path=str(out_f2), full_page=True)
            generadas.append(out_f2)
            print(f"[F6] Capturada (filtro 2): {out_f2.name}")

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()

    print(f"[F6] Total capturas generadas: {len(generadas)} en {CAPTURAS_DIR}")
    return generadas


if __name__ == "__main__":
    capturar_todas()
