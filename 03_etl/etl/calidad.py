"""Generación de reportes de calidad (MD, HTML, CSV) y bitácoras de ejecución (§10.8)."""

from __future__ import annotations

import csv
import html
from pathlib import Path

from etl import config, db


def generar_reporte_calidad(run_id: int) -> dict[str, Path]:
    """Genera reporte_calidad_<run_id>.{md,html,csv} a partir de las tablas etl.*."""
    config.REPORTES_DIR.mkdir(parents=True, exist_ok=True)
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute("SELECT * FROM etl.ejecucion WHERE run_id = %s", (run_id,))
        ejec = cur.fetchone()

        cur.execute(
            """
            SELECT paso, tabla_destino, leidos, insertados, actualizados, eliminados,
                   marcados_eliminados, rechazados, corregidos, descartados, duracion_seg
            FROM etl.ejecucion_paso
            WHERE run_id = %s
            ORDER BY id
            """,
            (run_id,),
        )
        pasos = cur.fetchall()

        cur.execute(
            """
            SELECT fuente, clave_registro, regla, motivo, registro_json
            FROM etl.rechazos
            WHERE run_id = %s
            ORDER BY id
            """,
            (run_id,),
        )
        rechazos = cur.fetchall()

        cur.execute(
            """
            SELECT fuente, campo, regla, valor_original, valor_corregido
            FROM etl.calidad_log
            WHERE run_id = %s
            ORDER BY id
            """,
            (run_id,),
        )
        correcciones = cur.fetchall()

        cur.execute(
            """
            SELECT tabla_dw, clave_natural, fecha
            FROM etl.registros_eliminados
            WHERE run_id = %s
            ORDER BY id
            """,
            (run_id,),
        )
        eliminaciones = cur.fetchall()

    # 1. CSV de resumen de pasos
    csv_path = config.REPORTES_DIR / f"reporte_calidad_{run_id}.csv"
    fieldnames = [
        "paso", "tabla_destino", "leidos", "insertados", "actualizados",
        "eliminados", "marcados_eliminados", "corregidos", "rechazados", "descartados", "duracion_seg",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for p in pasos:
            w.writerow({k: p[k] for k in fieldnames})

    # 2. Markdown
    md_path = config.REPORTES_DIR / f"reporte_calidad_{run_id}.md"
    lines = [
        f"# Reporte de Calidad de Datos — Ejecución #{run_id} ({ejec['modo']})",
        "",
        f"- **Estado:** {ejec['estado']}",
        f"- **Inicio:** {ejec['inicio']}",
        f"- **Fin:** {ejec['fin']}",
        f"- **Total rechazos:** {len(rechazos)}",
        f"- **Total correcciones/advertencias registradas:** {len(correcciones)}",
        f"- **Total eliminaciones/bajas lógicas auditadas:** {len(eliminaciones)}",
        "",
        "## 1. Resumen por fuente y tabla destino",
        "",
        "| Paso / Fuente | Tabla destino | Leídos | Insertados | Actualizados | Eliminados | Marcados elim. | Corregidos | Rechazados | Descartados | Duración (s) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p in pasos:
        lines.append(
            f"| `{p['paso']}` | `{p['tabla_destino']}` | {p['leidos']} | {p['insertados']} | "
            f"{p['actualizados']} | {p['eliminados']} | {p['marcados_eliminados']} | "
            f"{p['corregidos']} | {p['rechazados']} | {p['descartados']} | {p['duracion_seg']} |"
        )

    lines += ["", "## 2. Detalle de registros rechazados", ""]
    if rechazos:
        lines += [
            "| Fuente | Clave de registro | Regla | Motivo |",
            "|---|---|---|---|",
        ]
        for r in rechazos:
            lines.append(f"| `{r['fuente']}` | `{r['clave_registro']}` | `{r['regla']}` | {r['motivo']} |")
    else:
        lines.append("No se registraron rechazos en esta ejecución.")

    lines += ["", "## 3. Detalle de correcciones y observaciones de calidad", ""]
    if correcciones:
        lines += [
            "| Fuente | Campo | Regla | Valor original | Valor corregido |",
            "|---|---|---|---|---|",
        ]
        for c in correcciones:
            vo = str(c["valor_original"] or "").replace("|", "/")
            vc = str(c["valor_corregido"] or "").replace("|", "/")
            lines.append(f"| `{c['fuente']}` | `{c['campo']}` | `{c['regla']}` | `{vo}` | `{vc}` |")
    else:
        lines.append("No se registraron correcciones en esta ejecución.")

    if eliminaciones:
        lines += [
            "", "## 4. Auditoría de eliminaciones propagadas", "",
            "| Tabla DW | Clave natural | Fecha |",
            "|---|---|---|",
        ]
        for e in eliminaciones:
            lines.append(f"| `{e['tabla_dw']}` | `{e['clave_natural']}` | {e['fecha']} |")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3. HTML limpio (para consulta o captura)
    html_path = config.REPORTES_DIR / f"reporte_calidad_{run_id}.html"
    pasos_tr = "\n".join(
        f"<tr><td class='mono'>{html.escape(p['paso'])}</td><td class='mono'>{html.escape(p['tabla_destino'])}</td>"
        f"<td class='num'>{p['leidos']}</td><td class='num'>{p['insertados']}</td><td class='num'>{p['actualizados']}</td>"
        f"<td class='num'>{p['eliminados']}</td><td class='num'>{p['marcados_eliminados']}</td>"
        f"<td class='num'>{p['corregidos']}</td><td class='num'>{p['rechazados']}</td><td class='num'>{p['descartados']}</td></tr>"
        for p in pasos
    )
    rech_tr = "\n".join(
        f"<tr><td class='mono'>{html.escape(r['fuente'])}</td><td class='mono'>{html.escape(r['clave_registro'])}</td>"
        f"<td class='mono'>{html.escape(r['regla'])}</td><td>{html.escape(r['motivo'])}</td></tr>"
        for r in rechazos
    ) or "<tr><td colspan='4'>Sin rechazos</td></tr>"

    corr_tr = "\n".join(
        f"<tr><td class='mono'>{html.escape(c['fuente'])}</td><td class='mono'>{html.escape(c['campo'])}</td>"
        f"<td class='mono'>{html.escape(c['regla'])}</td><td class='mono'>{html.escape(str(c['valor_original'] or ''))}</td>"
        f"<td class='mono'>{html.escape(str(c['valor_corregido'] or ''))}</td></tr>"
        for c in correcciones[:60]
    ) or "<tr><td colspan='5'>Sin correcciones</td></tr>"

    html_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8" />
<title>Reporte de Calidad — Run {run_id}</title>
<style>
  body {{ font-family: 'Segoe UI', Calibri, sans-serif; background: #f8fafc; margin: 24px; color: #0f172a; }}
  .box {{ background: #fff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 20px; margin-bottom: 18px; }}
  h1 {{ margin: 0 0 8px 0; color: #1b365d; font-size: 20px; }}
  h2 {{ margin: 16px 0 8px 0; color: #1b365d; font-size: 16px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th {{ background: #1b365d; color: #fff; padding: 6px 8px; text-align: left; }}
  th.num, td.num {{ text-align: right; }}
  td {{ padding: 5px 8px; border-bottom: 1px solid #e2e8f0; }}
  tr:nth-child(even) {{ background: #f1f5f9; }}
  td.mono {{ font-family: Consolas, monospace; font-size: 12px; }}
</style>
</head>
<body>
  <div class="box">
    <h1>Reporte de Calidad de Datos — Ejecución #{run_id} ({html.escape(str(ejec['modo']))})</h1>
    <p>Estado: <strong>{html.escape(str(ejec['estado']))}</strong> · Rechazos: <strong>{len(rechazos)}</strong> · Correcciones: <strong>{len(correcciones)}</strong> · Eliminaciones: <strong>{len(eliminaciones)}</strong></p>
    <h2>1. Resumen por paso</h2>
    <table>
      <thead><tr><th>Paso</th><th>Tabla destino</th><th class="num">Leídos</th><th class="num">Ins.</th><th class="num">Act.</th><th class="num">Elim.</th><th class="num">Marc.</th><th class="num">Corr.</th><th class="num">Rech.</th><th class="num">Desc.</th></tr></thead>
      <tbody>{pasos_tr}</tbody>
    </table>
    <h2>2. Registros rechazados</h2>
    <table>
      <thead><tr><th>Fuente</th><th>Clave</th><th>Regla</th><th>Motivo</th></tr></thead>
      <tbody>{rech_tr}</tbody>
    </table>
    <h2>3. Correcciones de calidad (primeras 60)</h2>
    <table>
      <thead><tr><th>Fuente</th><th>Campo</th><th>Regla</th><th>Original</th><th>Corregido</th></tr></thead>
      <tbody>{corr_tr}</tbody>
    </table>
  </div>
</body>
</html>"""
    html_path.write_text(html_doc, encoding="utf-8")

    return {"md": md_path, "html": html_path, "csv": csv_path}
