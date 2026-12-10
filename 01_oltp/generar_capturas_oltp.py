"""Genera capturas de implementación del esquema OLTP desde la base real.

Produce en 01_oltp/capturas/:
- er_oltp.mmd y er_oltp.png (diagrama ER introspectado de information_schema)
- conteos_oltp.csv y conteos_oltp.png (tabla de volúmenes reales por tabla)
"""

from __future__ import annotations

import csv
import html
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

FASE2_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FASE2_DIR / "03_etl"))

from etl import db  # noqa: E402

CAPTURAS_DIR = Path(__file__).resolve().parent / "capturas"


def generar_mermaid_oltp() -> str:
    """Introspecta information_schema para construir el erDiagram de oltp."""
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'oltp' AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
        tablas = [r["table_name"] for r in cur.fetchall()]

        cur.execute(
            """
            SELECT c.table_name, c.column_name, c.data_type,
                   EXISTS (
                       SELECT 1
                       FROM information_schema.table_constraints tc
                       JOIN information_schema.key_column_usage kcu
                         ON tc.constraint_name = kcu.constraint_name
                        AND tc.table_schema = kcu.table_schema
                       WHERE tc.table_schema = 'oltp'
                         AND tc.constraint_type = 'PRIMARY KEY'
                         AND tc.table_name = c.table_name
                         AND kcu.column_name = c.column_name
                   ) AS es_pk
            FROM information_schema.columns c
            WHERE c.table_schema = 'oltp'
            ORDER BY c.table_name, c.ordinal_position
            """
        )
        cols_por_tabla: dict[str, list[dict]] = {}
        for r in cur.fetchall():
            cols_por_tabla.setdefault(r["table_name"], []).append(r)

        cur.execute(
            """
            SELECT DISTINCT
                tc.table_name AS tabla_origen,
                ccu.table_name AS tabla_destino,
                tc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_name = tc.constraint_name
             AND ccu.table_schema = tc.table_schema
            WHERE tc.table_schema = 'oltp'
              AND tc.constraint_type = 'FOREIGN KEY'
            ORDER BY tabla_origen, tabla_destino
            """
        )
        fks = cur.fetchall()

    lines = ["erDiagram"]
    for t in tablas:
        lines.append(f"    {t} {{")
        for c in cols_por_tabla.get(t, []):
            dtype = c["data_type"].replace(" ", "_").replace("character_varying", "varchar").replace("timestamp_with_time_zone", "timestamptz")
            pk_tag = " PK" if c["es_pk"] else ""
            lines.append(f"        {dtype} {c['column_name']}{pk_tag}")
        lines.append("    }")

    pares_vistos: set[tuple[str, str]] = set()
    for fk in fks:
        par = (fk["tabla_destino"], fk["tabla_origen"])
        if par not in pares_vistos:
            pares_vistos.add(par)
            lines.append(f"    {fk['tabla_destino']} ||--o{{ {fk['tabla_origen']} : fk")

    return "\n".join(lines) + "\n"


def render_mermaid_to_png(mmd_text: str, title: str, out_png: Path, width: int = 2400) -> bool:
    """Renderiza un diagrama Mermaid a PNG usando Playwright y mermaid.min.js desde CDN."""
    html_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<style>
  body {{ font-family: 'Segoe UI', Calibri, sans-serif; background: #ffffff; margin: 24px; color: #1b365d; }}
  h2 {{ margin: 0 0 16px 0; font-size: 22px; border-bottom: 2px solid #1b365d; padding-bottom: 8px; }}
  .mermaid {{ background: #ffffff; }}
</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
</head>
<body>
  <h2>{html.escape(title)}</h2>
  <div class="mermaid">{html.escape(mmd_text)}</div>
  <script>
    mermaid.initialize({{ startOnLoad: true, theme: 'default', securityLevel: 'loose', er: {{ useMaxWidth: false }} }});
  </script>
</body>
</html>"""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": width, "height": 1400})
            page.set_content(html_doc, wait_until="networkidle", timeout=30000)
            page.wait_for_selector(".mermaid svg", timeout=20000)
            page.wait_for_timeout(1000)
            page.screenshot(path=str(out_png), full_page=True)
            browser.close()
        return True
    except Exception as exc:
        print(f"[AVISO] No se pudo renderizar Mermaid vía CDN ({exc}). Se conserva el archivo .mmd.")
        return False


def generar_conteos_oltp() -> list[dict[str, object]]:
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'oltp' AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
        tablas = [r["table_name"] for r in cur.fetchall()]
        rows = []
        for t in tablas:
            cur.execute(f"SELECT COUNT(*) AS c FROM oltp.{t}")
            c = cur.fetchone()["c"]
            cur.execute(
                """
                SELECT COUNT(*) AS n_cols
                FROM information_schema.columns
                WHERE table_schema = 'oltp' AND table_name = %s
                """,
                (t,),
            )
            n_cols = cur.fetchone()["n_cols"]
            rows.append({"esquema": "oltp", "tabla": t, "columnas": n_cols, "registros": c})
    return rows


def render_conteos_png(rows: list[dict[str, object]], out_png: Path) -> None:
    total_regs = sum(int(r["registros"]) for r in rows if r["tabla"] != "log_cambios")
    tr_html = "\n".join(
        f"<tr><td class='mono'>{r['esquema']}.{r['tabla']}</td><td class='num'>{r['columnas']}</td><td class='num'>{int(r['registros']):,}</td></tr>".replace(",", ".")
        for r in rows
    )
    html_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<style>
  body {{ font-family: 'Segoe UI', Calibri, sans-serif; background: #f8fafc; margin: 28px; color: #0f172a; }}
  .card {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 24px; max-width: 820px; }}
  h1 {{ margin: 0 0 6px 0; font-size: 20px; color: #1b365d; }}
  p.sub {{ margin: 0 0 18px 0; font-size: 13px; color: #475569; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ background: #1b365d; color: #ffffff; text-align: left; padding: 8px 12px; }}
  th.num, td.num {{ text-align: right; }}
  td {{ padding: 6px 12px; border-bottom: 1px solid #e2e8f0; }}
  tr:nth-child(even) {{ background: #f1f5f9; }}
  td.mono {{ font-family: Consolas, monospace; font-size: 12.5px; }}
  .summary {{ margin-top: 14px; font-size: 13px; font-weight: 600; color: #1b365d; }}
</style>
</head>
<body>
  <div class="card">
    <h1>Hospital SanaSalud — Conteos Reales del Esquema OLTP (PostgreSQL 18)</h1>
    <p class="sub">Base de datos: sanasalud_bi · Esquema: oltp · Total de tablas: {len(rows)} (30 operacionales + log_cambios CDC)</p>
    <table>
      <thead>
        <tr><th>Tabla</th><th class="num">Columnas</th><th class="num">Registros</th></tr>
      </thead>
      <tbody>{tr_html}</tbody>
    </table>
    <div class="summary">Total de registros operacionales (excluyendo log_cambios): {total_regs:,}</div>
  </div>
</body>
</html>""".replace(f"{total_regs:,}", f"{total_regs:,}".replace(",", "."))

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 920, "height": 1100})
        page.set_content(html_doc, wait_until="load")
        page.screenshot(path=str(out_png), full_page=True)
        browser.close()


def main() -> None:
    CAPTURAS_DIR.mkdir(parents=True, exist_ok=True)
    mmd = generar_mermaid_oltp()
    mmd_path = CAPTURAS_DIR / "er_oltp.mmd"
    mmd_path.write_text(mmd, encoding="utf-8")
    render_mermaid_to_png(
        mmd,
        "Hospital SanaSalud — Diagrama Entidad-Relación del Esquema OLTP (PostgreSQL)",
        CAPTURAS_DIR / "er_oltp.png",
        width=2600,
    )

    rows = generar_conteos_oltp()
    csv_path = CAPTURAS_DIR / "conteos_oltp.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["esquema", "tabla", "columnas", "registros"])
        w.writeheader()
        w.writerows(rows)

    render_conteos_png(rows, CAPTURAS_DIR / "conteos_oltp.png")
    print(f"[F1] Capturas OLTP generadas en {CAPTURAS_DIR}")


if __name__ == "__main__":
    main()
