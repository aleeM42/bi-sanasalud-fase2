"""Genera diagramas ER por estrella del esquema dw desde information_schema.

Produce en 02_dwh/capturas/:
- er_estrella_diagnostico.{mmd,png}
- er_estrella_tratamiento.{mmd,png}
- er_estrella_intervencion.{mmd,png}
- er_estrella_facturacion_linea.{mmd,png}
- er_estrella_factura_ciclo.{mmd,png}
- er_estrella_epidemiologia.{mmd,png}
- resumen_estructura_dw.png
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

FASE2_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FASE2_DIR / "03_etl"))

from etl import db  # noqa: E402

CAPTURAS_DIR = Path(__file__).resolve().parent / "capturas"

ESTRELLAS: list[tuple[str, str, list[str]]] = [
    (
        "er_estrella_diagnostico",
        "Estrella 1: Diagnósticos (dw.hecho_diagnostico)",
        [
            "hecho_diagnostico", "dim_paciente", "dim_historia_medica",
            "dim_medico", "dim_area", "dim_estado", "dim_fecha", "dim_diagnostico",
        ],
    ),
    (
        "er_estrella_tratamiento",
        "Estrella 2: Tratamientos (dw.hecho_tratamiento y puentes)",
        [
            "hecho_tratamiento", "dim_paciente", "dim_historia_medica", "dim_medico",
            "dim_area", "dim_fecha", "dim_tratamiento", "bridge_tratamiento_medicina",
            "dim_medicina", "grupo_efecto", "bridge_grupo_efecto", "dim_efecto_secundario",
        ],
    ),
    (
        "er_estrella_intervencion",
        "Estrella 3: Intervenciones Quirúrgicas (dw.hecho_intervencion y equipos)",
        [
            "hecho_intervencion", "dim_paciente", "dim_historia_medica", "dim_medico",
            "dim_area", "dim_fecha", "dim_intervencion", "dim_riesgo", "grupo_equipo",
            "bridge_equipo_medico", "bridge_equipo_personal", "dim_personal_sanitario",
        ],
    ),
    (
        "er_estrella_facturacion_linea",
        "Estrella 4a: Facturación por Línea (dw.hecho_facturacion_linea — Transaccional)",
        [
            "hecho_facturacion_linea", "dim_paciente", "dim_medico", "dim_area",
            "dim_cliente", "dim_poliza", "dim_tipo_servicio", "dim_fecha",
        ],
    ),
    (
        "er_estrella_factura_ciclo",
        "Estrella 4b: Ciclo de Factura (dw.hecho_factura_ciclo — Instantánea Acumulativa)",
        [
            "hecho_factura_ciclo", "dim_paciente", "dim_cliente",
            "dim_estado_factura", "dim_fecha",
        ],
    ),
    (
        "er_estrella_epidemiologia",
        "Estrella 5: Vigilancia Epidemiológica (dw.hecho_epidemiologico — Instantánea Periódica)",
        [
            "hecho_epidemiologico", "dim_estado", "dim_enfermedad",
            "dim_situacion", "dim_fecha",
        ],
    ),
]


def cargar_metadatos_dw() -> tuple[dict[str, list[dict]], list[dict]]:
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute(
            """
            SELECT c.table_name, c.column_name, c.data_type,
                   EXISTS (
                       SELECT 1
                       FROM information_schema.table_constraints tc
                       JOIN information_schema.key_column_usage kcu
                         ON tc.constraint_name = kcu.constraint_name
                        AND tc.table_schema = kcu.table_schema
                       WHERE tc.table_schema = 'dw'
                         AND tc.constraint_type = 'PRIMARY KEY'
                         AND tc.table_name = c.table_name
                         AND kcu.column_name = c.column_name
                   ) AS es_pk
            FROM information_schema.columns c
            WHERE c.table_schema = 'dw'
            ORDER BY c.table_name, c.ordinal_position
            """
        )
        cols: dict[str, list[dict]] = {}
        for r in cur.fetchall():
            cols.setdefault(r["table_name"], []).append(r)

        cur.execute(
            """
            SELECT
                tc.table_name AS tabla_origen,
                kcu.column_name AS col_origen,
                ccu.table_name AS tabla_destino
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name
             AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_name = tc.constraint_name
             AND ccu.table_schema = tc.table_schema
            WHERE tc.table_schema = 'dw'
              AND tc.constraint_type = 'FOREIGN KEY'
            ORDER BY tabla_origen, col_origen
            """
        )
        fks = cur.fetchall()
    return cols, fks


def construir_mermaid(tablas: list[str], cols: dict[str, list[dict]], fks: list[dict]) -> str:
    conjunto = set(tablas)
    lines = ["erDiagram"]
    omitir_audit = {"hash_atributos", "run_id_carga", "fecha_carga", "fecha_actualizacion_dw", "eliminado_en_origen"}
    for t in tablas:
        lines.append(f"    {t} {{")
        for c in cols.get(t, []):
            if c["column_name"] in omitir_audit:
                continue
            dtype = (
                c["data_type"]
                .replace(" ", "_")
                .replace("character_varying", "varchar")
                .replace("timestamp_with_time_zone", "timestamptz")
            )
            pk_tag = " PK" if c["es_pk"] else ""
            lines.append(f"        {dtype} {c['column_name']}{pk_tag}")
        lines.append("    }")

    for fk in fks:
        if fk["tabla_origen"] in conjunto and fk["tabla_destino"] in conjunto:
            etiqueta = fk["col_origen"]
            lines.append(f"    {fk['tabla_destino']} ||--o{{ {fk['tabla_origen']} : {etiqueta}")
    return "\n".join(lines) + "\n"


def render_mermaid_batch(items: list[tuple[str, str, str]]) -> None:
    """Renderiza todos los diagramas Mermaid abriendo una página limpia por estrella."""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for slug, title, mmd in items:
                out_png = CAPTURAS_DIR / f"{slug}.png"
                page = browser.new_page(viewport={"width": 1900, "height": 1200})
                try:
                    html_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<style>
  body {{ font-family: 'Segoe UI', Calibri, sans-serif; background: #ffffff; margin: 24px; color: #1b365d; }}
  h2 {{ margin: 0 0 16px 0; font-size: 20px; border-bottom: 2px solid #1b365d; padding-bottom: 8px; }}
  .mermaid {{ background: #ffffff; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
</head>
<body>
  <h2>{html.escape(title)}</h2>
  <div class="mermaid">{html.escape(mmd)}</div>
  <script>
    mermaid.initialize({{ startOnLoad: true, theme: 'default', securityLevel: 'loose', er: {{ useMaxWidth: false }} }});
  </script>
</body>
</html>"""
                    page.set_content(html_doc, wait_until="networkidle", timeout=30000)
                    page.wait_for_selector(".mermaid svg", timeout=20000)
                    page.wait_for_timeout(500)
                    page.screenshot(path=str(out_png), full_page=True)
                finally:
                    page.close()
            browser.close()
    except Exception as exc:
        print(f"[AVISO] Error renderizando diagramas DWH vía CDN: {exc}. Se conservan los .mmd.")


def main() -> None:
    CAPTURAS_DIR.mkdir(parents=True, exist_ok=True)
    cols, fks = cargar_metadatos_dw()
    batch = []
    for slug, title, tablas in ESTRELLAS:
        mmd = construir_mermaid(tablas, cols, fks)
        (CAPTURAS_DIR / f"{slug}.mmd").write_text(mmd, encoding="utf-8")
        batch.append((slug, title, mmd))
    render_mermaid_batch(batch)
    print(f"[F2] Diagramas ER por estrella generados en {CAPTURAS_DIR}")


if __name__ == "__main__":
    main()
