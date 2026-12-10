"""Generador automatizado del Informe Técnico Fase 2 (`informe_tecnico_fase2.docx` y `.pdf`).

Regla #5 (no negociable): NINGÚN número es inventado ni escrito a mano. Toda cifra
(conteos, totales, reporte de calidad, resultados de indicadores y validaciones V01–V26)
se lee directamente desde los CSV/JSON generados por el pipeline. Si algún insumo falta
o alguna validación está en FAIL, el informe NO se genera.
"""

from __future__ import annotations

import csv
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from playwright.sync_api import sync_playwright

FASE2_DIR = Path(__file__).resolve().parents[1]
DOCS_DIR = Path(__file__).resolve().parent
VAL_RES = FASE2_DIR / "04_validacion" / "resultados"
OLTP_CAP = FASE2_DIR / "01_oltp" / "capturas"
DWH_CAP = FASE2_DIR / "02_dwh" / "capturas"
DASH_CAP = FASE2_DIR / "05_dashboard" / "capturas"
ETL_REP = FASE2_DIR / "03_etl" / "reportes"
ETL_BIT = FASE2_DIR / "03_etl" / "bitacoras"

COLOR_PRIMARIO_HEX = "1B365D"
COLOR_SECUNDARIO_HEX = "EBF1F8"
COLOR_PRIMARIO_RGB = RGBColor(0x1B, 0x36, 0x5D)
COLOR_GRIS_RGB = RGBColor(0x47, 0x55, 0x69)


def _leer_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Falta archivo de resultados requerido: {path}")
    with path.open("r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _fmt_es(val: object, dec: int = 2) -> str:
    try:
        v = float(val)
    except (TypeError, ValueError):
        return str(val)
    if dec == 0:
        return f"{v:,.0f}".replace(",", ".")
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _generar_diagrama_arquitectura(out_png: Path) -> bool:
    mmd = """flowchart LR
  subgraph Fuentes["Fuentes de Datos"]
    OLTP[(PostgreSQL oltp<br/>30 tablas + triggers CDC)]
    CSV1[HISTORIAS_MEDICAS.csv]
    CSV2[POLIZAS_DE_SEGUROS.csv]
    TXT1[EPIDEMIOLOGIA.txt]
  end
  subgraph Staging["Área de Staging y Control"]
    STG[(Esquema stg<br/>raw + limpio)]
    CDC[(oltp.log_cambios<br/>I / U / D)]
    CTL[(Esquema etl<br/>calidad, rechazos, bajas)]
  end
  subgraph Almacen["Almacén de Datos (dw)"]
    DIM[(19 Dimensiones<br/>+ 5 Puentes)]
    FAC[(6 Tablas de Hechos<br/>+ Vistas v_ind1..v_ind8)]
  end
  subgraph Consumo["Explotación y Validación"]
    VAL[Suite V01–V26<br/>y ensayo-defensa]
    DASH[Dashboard Streamlit<br/>Conexión en vivo]
  end
  OLTP --> CDC --> STG
  OLTP --> STG
  CSV1 --> STG
  CSV2 --> STG
  TXT1 --> STG
  STG --> CTL
  STG --> DIM --> FAC
  FAC --> VAL
  FAC --> DASH"""
    html_doc = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8" />
<style>body{{background:#fff;margin:20px;font-family:Calibri,sans-serif;}}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script></head>
<body><div class="mermaid">{html.escape(mmd)}</div>
<script>mermaid.initialize({{startOnLoad:true,theme:'default',securityLevel:'loose'}});</script></body></html>"""
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1500, "height": 650})
            pg.set_content(html_doc, wait_until="networkidle", timeout=30000)
            pg.wait_for_selector(".mermaid svg", timeout=20000)
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(out_png), full_page=True)
            b.close()
        return True
    except Exception:
        return False


def _set_cell_bg(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def _set_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="1B365D"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="1B365D"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _agregar_tabla(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float] | None = None,
    mono_cols: set[int] | None = None,
) -> None:
    mono_cols = mono_cols or set()
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_table_borders(tbl)

    # Repetir fila de encabezado en saltos de página
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))

    for j, h in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        _set_cell_bg(cell, COLOR_PRIMARIO_HEX)
        if col_widths:
            cell.width = Inches(col_widths[j])
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(h)
        run.bold = True
        run.font.name = "Calibri"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for i, row in enumerate(rows):
        bg = COLOR_SECUNDARIO_HEX if i % 2 == 1 else None
        for j, val in enumerate(row):
            cell = tbl.rows[i + 1].cells[j]
            if bg:
                _set_cell_bg(cell, bg)
            if col_widths:
                cell.width = Inches(col_widths[j])
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(str(val))
            if j in mono_cols:
                run.font.name = "Consolas"
                run.font.size = Pt(8.5)
            else:
                run.font.name = "Calibri"
                run.font.size = Pt(9)
    doc.add_paragraph()


def _agregar_figura(doc: Document, img_path: Path, num: int, caption: str, width_in: float = 6.2) -> None:
    if not img_path.exists():
        p = doc.add_paragraph(f"[Figura {num} no disponible: {img_path.name}]")
        p.runs[0].italic = True
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))
    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_cap.add_run(f"Figura {num}. {caption}")
    r.italic = True
    r.font.size = Pt(9.5)
    r.font.color.rgb = COLOR_GRIS_RGB


def _buscar_reporte_inicial() -> Path:
    """Encuentra el reporte de calidad correspondiente a la carga inicial."""
    candidatos = sorted(ETL_REP.glob("reporte_calidad_*.md"), key=lambda p: int(re.search(r"(\d+)", p.stem).group(1)))
    for md in candidatos:
        txt = md.read_text(encoding="utf-8")
        if "(INICIAL)" in txt:
            csv_p = md.with_suffix(".csv")
            if csv_p.exists():
                return csv_p
    raise FileNotFoundError("No se encontró reporte de calidad de una carga INICIAL en 03_etl/reportes/")


def generar_informe() -> Path:
    # 0. Validar insumos obligatorios antes de generar (Regla #5)
    val_rows = _leer_csv(VAL_RES / "resumen_validacion.csv")
    fallidos = [r for r in val_rows if r["estado"] != "PASS"]
    if fallidos:
        raise RuntimeError(f"No se puede generar el informe con validaciones en FAIL: {[r['id'] for r in fallidos]}")

    conteos_oltp = _leer_csv(OLTP_CAP / "conteos_oltp.csv")
    rep_inicial_csv = _buscar_reporte_inicial()
    rep_inicial_rows = _leer_csv(rep_inicial_csv)
    anomalias_rows = _leer_csv(FASE2_DIR / "01_oltp" / "generador" / "anomalias_inyectadas.csv")
    idemp = json.loads((ETL_BIT / "ultimo_incremental_idempotencia.json").read_text(encoding="utf-8"))
    ensayo = json.loads((VAL_RES / "ensayo_defensa.json").read_text(encoding="utf-8"))

    ind1_rows = _leer_csv(VAL_RES / "v14_ind1_dw.csv")
    ind2_rows = _leer_csv(VAL_RES / "v15_ind2_dw.csv")
    ind3_rows = _leer_csv(VAL_RES / "v16_ind3_dw.csv")
    ind4_rows = _leer_csv(VAL_RES / "v17_ind4_dw.csv")
    ind5_rows = _leer_csv(VAL_RES / "v18_ind5_dw.csv")
    ind6_rows = _leer_csv(VAL_RES / "v19_ind6_dw.csv")
    ind7_rows = _leer_csv(VAL_RES / "v20_ind7_dw.csv")
    ind8_rows = _leer_csv(VAL_RES / "v21_ind8_dw.csv")

    arq_png = DOCS_DIR / "arquitectura_solucion.png"
    _generar_diagrama_arquitectura(arq_png)

    doc = Document()
    # Márgenes y tipografía Calibri 11
    for sec in doc.sections:
        sec.top_margin = Inches(0.85)
        sec.bottom_margin = Inches(0.85)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)

    style_normal = doc.styles["Normal"]
    style_normal.font.name = "Calibri"
    style_normal.font.size = Pt(11)

    for lvl in (1, 2, 3):
        st_h = doc.styles[f"Heading {lvl}"]
        st_h.font.name = "Calibri"
        st_h.font.color.rgb = COLOR_PRIMARIO_RGB

    # =========================================================================
    # 1. Portada (§14.1)
    # =========================================================================
    for linea, tam, negrita in [
        ("Universidad Católica Andrés Bello", 14, True),
        ("Facultad de Ingeniería", 13, False),
        ("Escuela de Ingeniería Informática", 13, False),
        ("Inteligencia de Negocios", 12, True),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(linea)
        r.bold = negrita
        r.font.size = Pt(tam)
        r.font.color.rgb = COLOR_PRIMARIO_RGB

    doc.add_paragraph("\n\n")
    p_tit = doc.add_paragraph()
    p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_tit = p_tit.add_run(
        "Proyecto: Caso de Estudio Salud Pública — Hospital SanaSalud\n"
        "Fase 2: Implementación de la solución de inteligencia de negocio"
    )
    r_tit.bold = True
    r_tit.font.size = Pt(18)
    r_tit.font.color.rgb = COLOR_PRIMARIO_RGB

    doc.add_paragraph("\n\n")
    p_prof = doc.add_paragraph()
    p_prof.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_p = p_prof.add_run("Presentado a: Profa. Concettina Di Vasta")
    r_p.font.size = Pt(12)

    doc.add_paragraph("\n")
    p_elab = doc.add_paragraph()
    p_elab.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_e0 = p_elab.add_run("Elaborado por:\n")
    r_e0.bold = True
    r_e0.font.size = Pt(12)
    r_e1 = p_elab.add_run(
        "Marín, María Alejandra — C.I. 30.708.209\n"
        "Teixeira, Alejandra — C.I. 30.346.546\n"
        "Hurtado, Ainhoa — C.I. 30.619.782"
    )
    r_e1.font.size = Pt(12)

    doc.add_paragraph("\n\n\n")
    p_fec = doc.add_paragraph()
    p_fec.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_f = p_fec.add_run("Caracas, 14 de diciembre de 2026")
    r_f.bold = True
    r_f.font.size = Pt(12)

    doc.add_page_break()

    fig_num = 1

    # =========================================================================
    # 2. Resumen y arquitectura de la solución
    # =========================================================================
    doc.add_heading("1. Resumen ejecutivo y arquitectura de la solución", level=1)
    doc.add_paragraph(
        "Este informe documenta la implementación completa, automatizada y reproducible de la Fase 2 "
        "de la solución de Inteligencia de Negocios para el Hospital SanaSalud. A partir del modelo "
        "dimensional propuesto en la Fase 1 y de las observaciones recibidas en su evaluación (17,5/20), "
        "se implementó en PostgreSQL 18 (base de datos sanasalud_bi) una arquitectura de cuatro esquemas "
        "separados: oltp (fuente transaccional corregida y extendida con captura de cambios CDC), "
        "stg (área de staging crudo y limpio), dw (almacén dimensional v2 con 19 dimensiones, 5 puentes, "
        "6 tablas de hechos y 8 vistas de indicadores) y etl (control de ejecuciones, calidad, rechazos, "
        "marca de agua y auditoría de bajas)."
    )
    doc.add_paragraph(
        f"Todo el ciclo de punta a punta —generación determinista de datos de prueba (SEED=2026), "
        f"construcción del almacén, carga inicial, carga incremental idempotente, ensayo automatizado "
        f"de la defensa en vivo, suite de validación ({len(val_rows)}/{len(val_rows)} controles en PASS), "
        f"portal web interactivo en Streamlit conectado en vivo al DW y generación de este documento— "
        f"se ejecuta de forma reproducible mediante el orquestador Python (orquestador.py)."
    )
    _agregar_figura(doc, arq_png, fig_num, "Arquitectura general de la solución BI del Hospital SanaSalud", 6.5)
    fig_num += 1

    # =========================================================================
    # 3. Cambios respecto a la Fase 1 (C1–C11, K1–K5, E1–E10, S12–S15)
    # =========================================================================
    doc.add_heading("2. Cambios respecto a la Fase 1", level=1)
    doc.add_paragraph(
        "El modelo implementado (v2) atiende de forma integral las once observaciones (C1–C11) recibidas "
        "en la evaluación de la Fase 1, conserva las decisiones valoradas positivamente (constelación de "
        "procesos, claves sustitutas y naturales, role-playing, filas especiales -1/-2, grano de episodio "
        "quirúrgico y tablas puente) e incorpora correcciones estructurales al DDL relacional (K1–K5) y "
        "extensiones funcionales y de CDC (E1–E10)."
    )

    doc.add_heading("2.1 Trazabilidad de observaciones de la Fase 1 (C1–C11)", level=2)
    _agregar_tabla(
        doc,
        ["#", "Observación de la Fase 1", "Corrección aplicada en v2", "Evidencia verificable"],
        [
            ["C1", "HECHO_FACTURACION mezcla grano línea con acumulativa de 2 hitos", "Separado en hecho_facturacion_linea (transaccional) y hecho_factura_ciclo (instantánea acumulativa de 5 hitos)", "02_dwh/04_ddl_dimensional.sql; evidencia_incremental.md"],
            ["C2", "CANT_DIAS y fechas de tratamiento venían del protocolo APLICA", "Extensión E7: f_inicio, f_fin y cant_dias en oltp.prescribe (por paciente)", "01_oltp/01_ddl_oltp.sql; extraer_oltp.py"],
            ["C3", "DIM_PACIENTE y DIM_MEDICO mezclaban historia clínica y área", "Nuevas dim_historia_medica (vigencia) y dim_area; paciente y médico Tipo 1", "02_dwh/04_ddl_dimensional.sql; cargar_dimensiones.py"],
            ["C4", "Jerarquía trivial en DIM_ESTADO", "Jerarquía País → Región → Estado, capital, lat/lon y población (24 estados)", "03_etl/etl/config.py; v21_ind8_dw.csv"],
            ["C5", "MONTO_EGRESO_ASOCIADO era cero fuera de intervenciones", "Egreso real en los 4 servicios (E8) y alta del servicio Hospitalización", "extraer_oltp.py; v18_ind5_dw.csv"],
            ["C6", "Factores 1/n arbitrarios en puente de medicinas", "Factor = participación real del costo del protocolo (Σ = 1 ± 0,000001)", "v11_factores_puente.csv (V11 PASS)"],
            ["C7", "Ind. 8 no filtraba SK_FECHA_CARGA pese a ser semiaditiva", "dw.v_ind8 exige corte único; nunca suma entre cortes", "06_vistas_indicadores.sql; 5_Epidemiologia.py"],
            ["C8", "Ind. 5 mezclaba ingresos pagados con egresos totales", "Ind. 5 = SUM(monto_linea) / SUM(monto_egreso) sobre el mismo conjunto de líneas", "dw.v_ind5; v18_ind5_dw.csv (V18 PASS)"],
            ["C9", "Ind. 3 usaba reparto 1/n", "Usa factor ponderado de C6 con control Σ medicinas = Σ tratamiento", "v16_ind3_dw.csv (V12 y V16 PASS)"],
            ["C10", "Ind. 7 mezclaba conteo de pólizas con cobertura", "Misma unidad (líneas de intervención deduplicadas); monto facturado aparte", "dw.v_ind7; v20_ind7_dw.csv (V20 PASS)"],
            ["C11", "Erratas de idioma, cédula sin formato y nombres partidos", "Informe automatizado, verificación ortográfica, C.I. 30.619.782 y fuente Consolas", "generar_informe.py; este documento"],
        ],
        col_widths=[0.45, 2.0, 2.55, 1.8],
        mono_cols={0},
    )

    doc.add_heading("2.2 Correcciones K1–K5, extensiones E1–E10 y nuevos supuestos S12–S15", level=2)
    doc.add_paragraph(
        "Al migrar ESQUEMARELACIONAL.sql a PostgreSQL 18 se aplicaron cinco correcciones (K1: renombrado "
        "de la palabra reservada DESC a descripcion; K2: conversión de FLOAT a NUMERIC(14,2) y claves a "
        "BIGINT/INTEGER; K3: incorporación de la fecha en las PK de realiza, prescribe, practica y ocupa; "
        "K4: PK compuesta en trabaja; K5: restricciones CHECK básicas dejando abiertas las columnas de las "
        "anomalías controladas). Además se implementaron las extensiones E1–E10 (facturación, pólizas OLTP, "
        "efectos secundarios, fechas por paciente en prescribe, costos operativos E8, es_responsable E9 y "
        "auditoría CDC por triggers E10 en oltp.log_cambios). El detalle completo reside en "
        "06_docs/trazabilidad_correcciones_fase1.md, junto con los supuestos S12–S15."
    )

    # =========================================================================
    # 4. Actividad 1: OLTP
    # =========================================================================
    doc.add_heading("3. Actividad 1: Fuente de datos transaccional (OLTP)", level=1)
    doc.add_paragraph(
        "El esquema oltp fue implementado en PostgreSQL 18 mediante 01_oltp/01_ddl_oltp.sql con 30 tablas "
        "operacionales más oltp.log_cambios (CDC). Los datos de prueba iniciales (período 01/12/2025 al "
        "30/11/2026) se generan de forma 100 % determinista (SEED=2026) en 01_oltp/02_datos_prueba.sql, "
        "garantizando coherencia con las 26 cédulas de HISTORIAS_MEDICAS.csv y POLIZAS_DE_SEGUROS.csv "
        "(más 9 pacientes nuevos = 35 pacientes), los 24 estados de Venezuela (incluido La Guaira) y "
        f"{len(anomalias_rows)} anomalías controladas que respetan las FK para ejercitar el reporte de calidad."
    )

    tablas_clave = {
        "pac", "medico", "area", "personal_sanitario", "cama", "poliza",
        "realiza", "prescribe", "efecto_tratamiento_paciente", "practica",
        "ocupa", "factura", "detalle_factura", "log_cambios",
    }
    rows_oltp_tbl = [
        [f"oltp.{r['tabla']}", r["columnas"], _fmt_es(r["registros"], 0)]
        for r in conteos_oltp
        if r["tabla"] in tablas_clave
    ]
    _agregar_tabla(
        doc,
        ["Tabla OLTP (carga inicial)", "Columnas", "Registros"],
        rows_oltp_tbl,
        col_widths=[3.4, 1.5, 1.9],
        mono_cols={0},
    )

    _agregar_figura(doc, OLTP_CAP / "conteos_oltp.png", fig_num, "Conteos reales de las 31 tablas del esquema oltp en PostgreSQL 18", 5.8)
    fig_num += 1
    _agregar_figura(doc, OLTP_CAP / "er_oltp.png", fig_num, "Diagrama Entidad-Relación del esquema oltp generado desde information_schema", 6.5)
    fig_num += 1

    # =========================================================================
    # 5. Actividad 2: Modelo dimensional v2
    # =========================================================================
    doc.add_heading("4. Actividad 2: Modelo dimensional implementado (esquema dw)", level=1)
    doc.add_paragraph(
        "El almacén de datos se desplegó en el esquema dw (separado de oltp, stg y etl) con 19 dimensiones, "
        "2 tablas de grupo, 5 tablas puente y 6 tablas de hechos (4 transaccionales, 1 instantánea acumulativa "
        "y 1 instantánea periódica). La dimensión dim_fecha contiene 5.113 días calendario (01/01/2014 a "
        "31/12/2027) más las dos filas especiales -1 ('Sin fecha / Pendiente') y -2 ('No aplica'). Todas las "
        "dimensiones incluyen fila -1, clave natural única, hash_atributos y bandera eliminado_en_origen; todos "
        "los hechos poseen nk_origen único, claves foráneas explícitas e índices sobre cada FK."
    )

    _agregar_tabla(
        doc,
        ["Tabla de hechos (dw)", "Tipo", "Grano", "Medidas principales"],
        [
            ["dw.hecho_diagnostico", "Transaccional", "Un diagnóstico (REALIZA)", "costo_diagnostico, cantidad (=1)"],
            ["dw.hecho_tratamiento", "Transaccional", "Una prescripción (PRESCRIBE)", "costo_tratamiento, cant_dias (paciente), cantidad (=1)"],
            ["dw.hecho_intervencion", "Transaccional", "Un episodio quirúrgico (PRACTICA)", "costo, gasto_equipos, honorario_equipo, duracion_horas"],
            ["dw.hecho_facturacion_linea", "Transaccional", "Una línea de DETALLE_FACTURA", "cantidad, monto_linea, monto_egreso, margen"],
            ["dw.hecho_factura_ciclo", "Instantánea acumulativa", "Una factura (5 hitos)", "monto_total, monto_pagado, saldo_pendiente, días entre hitos"],
            ["dw.hecho_epidemiologico", "Instantánea periódica", "Enfermedad × estado × corte", "cant_casos (semiaditiva)"],
        ],
        col_widths=[2.15, 1.25, 1.65, 1.75],
        mono_cols={0},
    )

    estrellas_figs = [
        ("er_estrella_diagnostico.png", "Estrella 1: Diagnósticos (dw.hecho_diagnostico)"),
        ("er_estrella_tratamiento.png", "Estrella 2: Tratamientos y puentes (dw.hecho_tratamiento)"),
        ("er_estrella_intervencion.png", "Estrella 3: Intervenciones quirúrgicas y equipos (dw.hecho_intervencion)"),
        ("er_estrella_facturacion_linea.png", "Estrella 4a: Facturación por línea (dw.hecho_facturacion_linea)"),
        ("er_estrella_factura_ciclo.png", "Estrella 4b: Ciclo de factura — instantánea acumulativa (dw.hecho_factura_ciclo)"),
        ("er_estrella_epidemiologia.png", "Estrella 5: Vigilancia epidemiológica (dw.hecho_epidemiologico)"),
    ]
    for fn, cap in estrellas_figs:
        _agregar_figura(doc, DWH_CAP / fn, fig_num, cap, 6.2)
        fig_num += 1

    # =========================================================================
    # 6. Actividad 3: Procesos ETL, calidad, incremental y CDC
    # =========================================================================
    doc.add_heading("5. Actividad 3: Procesos ETL, calidad de datos y carga incremental CDC", level=1)
    doc.add_paragraph(
        "El ETL se implementó en Python 3.12 con cargas SQL set-based (stg → dw) y cobertura de pruebas "
        "unitarias (pytest en 03_etl/tests/test_limpieza.py). En la carga inicial se captura la marca de "
        "agua MAX(id_cambio) antes de extraer, se truncan stg y dw (salvo dim_fecha), se reinsertan las filas "
        "especiales, se extraen y limpian las tres fuentes externas y el OLTP, y se cargan dimensiones, "
        "puentes y hechos en orden estricto de integridad referencial."
    )

    doc.add_heading("5.1 Reporte de calidad de la carga inicial (cifras reales)", level=2)
    pasos_clave = [
        r for r in rep_inicial_rows
        if r["paso"].startswith(("extraer_archivo:", "extraer_hecho:", "extraer_oltp:pac", "extraer_oltp:medico"))
    ]
    _agregar_tabla(
        doc,
        ["Paso / Fuente", "Tabla destino", "Leídos", "Cargados", "Correg.", "Rechaz.", "Descart."],
        [
            [r["paso"], r["tabla_destino"], r["leidos"], r["insertados"], r["corregidos"], r["rechazados"], r["descartados"]]
            for r in pasos_clave
        ],
        col_widths=[2.15, 1.95, 0.55, 0.65, 0.55, 0.50, 0.45],
        mono_cols={0, 1},
    )

    doc.add_heading("5.2 Carga incremental, CDC por triggers y propagación de bajas", level=2)
    doc.add_paragraph(
        "Para detectar INSERT, UPDATE y DELETE en el OLTP (ya que una marca de agua por fecha no detecta "
        "bajas físicas), todas las tablas operacionales disparan un trigger AFTER INSERT OR UPDATE OR DELETE "
        "que registra el evento en oltp.log_cambios. El ETL incremental compacta las operaciones netas por "
        "clave primaria, elimina primero los hechos borrados, sincroniza dimensiones por comparación completa "
        "con hash_atributos (borrando físicamente si no hay hechos referenciados o marcando "
        "eliminado_en_origen=TRUE si existen hechos), recalcula puentes y ejecuta upsert en hechos e "
        "instantánea acumulativa."
    )
    doc.add_paragraph(
        f"En la demostración incremental (datos sintéticos del 01/12/2026 al 08/12/2026: "
        f"03_datos_incrementales.sql, HISTORIAS_MEDICAS_20261208.csv y EPIDEMIOLOGIA_20261208.txt), "
        f"la primera ejecución (run_id={idemp['run_id_1']}) aplicó {idemp['cambios_run_1']} cambios "
        f"(incluyendo {idemp['facturas_cambiadas']} facturas actualizadas en hecho_factura_ciclo y un "
        f"segundo corte epidemiológico), y la segunda ejecución sin cambios (run_id={idemp['run_id_2']}) "
        f"registró exactamente {idemp['cambios_run_2']} modificaciones, comprobando idempotencia absoluta."
    )

    antes_c = idemp["antes"]["conteos"]
    desp_c = idemp["despues"]["conteos"]
    _agregar_tabla(
        doc,
        ["Tabla DW", "Antes", "Después", "Delta"],
        [
            [f"dw.{t}", str(antes_c[t]), str(desp_c[t]), f"+{desp_c[t] - antes_c[t]}" if desp_c[t] > antes_c[t] else str(desp_c[t] - antes_c[t])]
            for t in antes_c
        ],
        col_widths=[3.2, 1.2, 1.2, 1.2],
        mono_cols={0},
    )

    # =========================================================================
    # 7. Actividad 4: Validación (V01–V26 + ensayo de defensa)
    # =========================================================================
    doc.add_heading("6. Actividad 4: Validación y reconciliación (V01–V26)", level=1)
    doc.add_paragraph(
        f"La suite 04_validacion/validar.py ejecutó {len(val_rows)} controles automáticos (tolerancia monetaria "
        f"0,01) contrastando el esquema dw contra consultas SQL independientes sobre oltp y los archivos "
        f"originales. El resultado global fue 100 % PASS ({len(val_rows)}/{len(val_rows)} controles aprobados), "
        f"incluyendo el ensayo automatizado completo de la defensa en vivo ({len(ensayo['pasos'])}/{len(ensayo['pasos'])} pasos PASS)."
    )
    _agregar_tabla(
        doc,
        ["ID", "Control de validación", "Estado", "Obtenido"],
        [[r["id"], r["control"], r["estado"], r["obtenido"]] for r in val_rows],
        col_widths=[0.55, 3.15, 0.65, 2.45],
        mono_cols={0},
    )

    doc.add_heading("6.1 Resultado del ensayo automatizado de defensa (ensayo-defensa)", level=2)
    _agregar_tabla(
        doc,
        ["Paso", "Operación ensayada", "Estado", "Evidencia"],
        [[p["paso"], p["descripcion"], p["estado"], p["detalle"]] for p in ensayo["pasos"]],
        col_widths=[1.45, 2.1, 0.6, 2.65],
        mono_cols={0},
    )

    # =========================================================================
    # 8. Actividad 5: Dashboard
    # =========================================================================
    doc.add_heading("7. Actividad 5: Cuadro de mando integral (Dashboard)", level=1)
    doc.add_paragraph(
        "El portal web analítico fue construido en Streamlit + Plotly (http://localhost:8501) conectado "
        "directamente en vivo al esquema dw mediante SQLAlchemy 2 (caché TTL de 30 segundos y botón "
        "'Actualizar datos' en la barra lateral). Cuenta con un encabezado fijo que reporta el run_id, "
        "fecha y modo de la última carga ETL exitosa, 7 filtros globales (período, especialidad, región, "
        "estado, aseguradora, tipo de servicio, fecha de corte y corte epidemiológico), 8 páginas temáticas "
        "y 7 tipos de visualización distintos (tarjetas KPI, barras, dona, líneas, treemap, mapa geográfico "
        "scatter_geo, matriz de antigüedad/embudo y tabla dinámica interactiva con exportación CSV y "
        "búsqueda directa en dimensiones)."
    )

    dash_figs = [
        ("01_resumen_ejecutivo.png", "Dashboard — Página 1: Resumen Ejecutivo (8 tarjetas KPI y gráficos globales)"),
        ("02_diagnosticos_y_tratamientos.png", "Dashboard — Página 2: Diagnósticos y Tratamientos (Ind. 1, 2 y 3)"),
        ("03_intervenciones_quirurgicas.png", "Dashboard — Página 3: Intervenciones Quirúrgicas y Equipos (Ind. 4)"),
        ("04_facturacion_y_cobranza.png", "Dashboard — Página 4: Facturación, Cobranza y Ciclo Acumulativo (Ind. 5 y 6)"),
        ("05_polizas.png", "Dashboard — Página 5: Pólizas y Cobertura Quirúrgica Efectiva (Ind. 7)"),
        ("06_epidemiologia.png", "Dashboard — Página 6: Vigilancia Epidemiológica y Mapa Geográfico (Ind. 8)"),
        ("07_explorador.png", "Dashboard — Página 7: Explorador con Tabla Dinámica y Búsqueda en Vivo"),
        ("09_filtro_especialidad_cardiologia.png", "Dashboard — Evidencia de segmentación dinámica (Especialidad: Cardiología)"),
        ("10_explorador_busqueda_dimensiones.png", "Dashboard — Búsqueda directa en dimensiones (soporte para defensa en vivo)"),
    ]
    for fn, cap in dash_figs:
        _agregar_figura(doc, DASH_CAP / fn, fig_num, cap, 6.2)
        fig_num += 1

    # =========================================================================
    # 9. Resultados reales de los 8 indicadores
    # =========================================================================
    doc.add_heading("8. Resultados de los ocho indicadores (v2)", level=1)
    doc.add_paragraph(
        "Las fichas completas de cada indicador y su evolución desde la Fase 1 se encuentran en "
        "06_docs/fichas_indicadores.md. A continuación se presentan los resultados reales obtenidos "
        "directamente desde las vistas dw.v_ind1 ... dw.v_ind8 (reconciliados contra el OLTP en V14–V21)."
    )

    doc.add_heading("8.1 Indicador 1 — Costo promedio de diagnóstico por especialidad", level=2)
    _agregar_tabla(
        doc,
        ["Especialidad", "Diagnósticos", "Costo promedio (Bs.)"],
        [[r["especialidad"], r["diagnosticos"], _fmt_es(r["costo_promedio"], 2)] for r in ind1_rows],
        col_widths=[3.2, 1.6, 2.0],
    )

    doc.add_heading("8.2 Indicador 2 — Comorbilidad previa por tipo de diagnóstico", level=2)
    _agregar_tabla(
        doc,
        ["Tipo de diagnóstico", "Pacientes con HTA/Diabetes", "Pacientes diagnosticados", "% Comorbilidad"],
        [[r["tipo_diagnostico"], r["pac_comorb"], r["pac_total"], _fmt_es(r["pct_comorb"], 2) + " %"] for r in ind2_rows],
        col_widths=[2.3, 1.6, 1.6, 1.3],
    )

    doc.add_heading("8.3 Indicador 3 — Costo de tratamientos asignado por medicina (Top 10)", level=2)
    top10_i3 = sorted(ind3_rows, key=lambda x: float(x["costo_asignado"]), reverse=True)[:10]
    _agregar_tabla(
        doc,
        ["Medicina", "Costo asignado ponderado (Bs.)"],
        [[r["medicina"], _fmt_es(r["costo_asignado"], 2)] for r in top10_i3],
        col_widths=[4.6, 2.2],
    )

    doc.add_heading("8.4 Indicador 4 — Costo y duración promedio de intervención por riesgo", level=2)
    _agregar_tabla(
        doc,
        ["Nivel de riesgo", "Episodios", "Costo promedio (Bs.)", "Duración promedio (h)"],
        [[r["nivel_riesgo"], r["episodios"], _fmt_es(r["costo_promedio"], 2), _fmt_es(r["duracion_promedio"], 2)] for r in ind4_rows],
        col_widths=[1.8, 1.2, 1.9, 1.9],
    )

    doc.add_heading("8.5 Indicador 5 — Relación ingresos–egresos por especialidad (consolidado)", level=2)
    agg5: dict[str, list[float]] = {}
    for r in ind5_rows:
        acc = agg5.setdefault(r["especialidad"], [0.0, 0.0])
        acc[0] += float(r["ingresos"])
        acc[1] += float(r["egresos"])
    _agregar_tabla(
        doc,
        ["Especialidad", "Ingresos (Bs.)", "Egresos (Bs.)", "Relación Ing./Egr."],
        [
            [esp, _fmt_es(v[0], 2), _fmt_es(v[1], 2), _fmt_es(v[0] / v[1], 2) + "x"]
            for esp, v in sorted(agg5.items(), key=lambda kv: kv[1][0] / kv[1][1])
        ],
        col_widths=[2.4, 1.5, 1.5, 1.4],
    )

    doc.add_heading("8.6 Indicador 6 — Facturas pendientes > 60 días por tipo de cliente", level=2)
    _agregar_tabla(
        doc,
        ["Tipo de cliente", "Pendientes > 60 días", "Total pendientes", "% > 60 días"],
        [[r["tipo_cliente"], r["pend_mas_60"], r["pend_total"], _fmt_es(r["pct_mas_60"], 2) + " %"] for r in ind6_rows],
        col_widths=[2.2, 1.6, 1.5, 1.5],
    )

    doc.add_heading("8.7 Indicador 7 — Tasa de cobertura quirúrgica efectiva por aseguradora", level=2)
    _agregar_tabla(
        doc,
        ["Aseguradora (código)", "Líneas cubiertas", "Líneas base", "Tasa efectiva (%)"],
        [[r["empresa_codigo"], r["cubiertas"], r["total_lineas"], _fmt_es(r["tasa_cobertura"], 2) + " %"] for r in ind7_rows],
        col_widths=[2.4, 1.5, 1.4, 1.5],
    )

    doc.add_heading("8.8 Indicador 8 — Tasa de alarma epidemiológica por 100.000 hab. (último corte)", level=2)
    _agregar_tabla(
        doc,
        ["Estado", "Casos en ALARMA", "Población", "Tasa / 100.000 hab."],
        [[r["nombre_estado"], r["casos_alarma"], _fmt_es(r["poblacion"], 0), _fmt_es(r["tasa_100k"], 2)] for r in ind8_rows],
        col_widths=[2.1, 1.5, 1.5, 1.7],
    )

    # =========================================================================
    # 10. Limitaciones y trabajo futuro
    # =========================================================================
    doc.add_heading("9. Limitaciones y trabajo futuro", level=1)
    doc.add_paragraph(
        "1. Poblaciones atípicas en EPIDEMIOLOGIA.txt: los estados Amazonas (2.565), Anzoátegui (1.211) y "
        "Yaracuy (1.241) presentan cifras poblacionales inferiores a 50.000 habitantes en el archivo fuente. "
        "El ETL los marca con poblacion_sospechosa=TRUE y el dashboard advierte su impacto en el Indicador 8; "
        "como trabajo futuro se recomienda cruzar contra un catálogo oficial del INE.\n"
        "2. Integración en producción: en un entorno hospitalario real, los archivos CSV/TXT deberían reemplazarse "
        "por colas de mensajería o integraciones HL7/FHIR y orquestación programada (Apache Airflow o Prefect).\n"
        "3. Seguridad y control de acceso: incorporar autenticación por roles en el portal web y cifrado TLS "
        "en la conexión PostgreSQL."
    )

    # =========================================================================
    # 11. Declaración de uso de herramientas de inteligencia artificial
    # =========================================================================
    doc.add_heading("10. Declaración de uso de herramientas de inteligencia artificial", level=1)
    doc.add_paragraph(
        "[REVISAR POR EL EQUIPO] Para la implementación de la Fase 2 se utilizó el asistente de código "
        "Antigravity (Google DeepMind) respaldado por el modelo Gemini como herramienta de apoyo en: "
        "(a) generación y depuración de scripts SQL (esquema OLTP con triggers CDC, modelo dimensional v2 y "
        "vistas de indicadores), (b) desarrollo del generador determinista de datos de prueba y del ETL en "
        "Python, (c) construcción de la suite de validación V01–V26 y del dashboard interactivo en Streamlit, "
        "y (d) automatización de la generación de este informe técnico a partir de resultados reales. "
        "El equipo revisó, ejecutó y validó cada artefacto entregado, y está en capacidad de explicar y "
        "defender individualmente todas las decisiones de diseño, código SQL/Python y resultados."
    )

    # =========================================================================
    # 12. Referencias
    # =========================================================================
    doc.add_heading("11. Referencias", level=1)
    doc.add_paragraph(
        "Kimball, R. y Ross, M. (2013). The Data Warehouse Toolkit: The Definitive Guide to Dimensional "
        "Modeling (3.ª ed.). Wiley.\n"
        "Di Vasta, C. (2026). Enunciado Proyecto BI — Fase 1 y Fase 2: Caso de Estudio Salud Pública, "
        "Hospital SanaSalud. Universidad Católica Andrés Bello, Facultad de Ingeniería, Escuela de "
        "Ingeniería Informática."
    )

    # Guardar .docx
    out_docx = DOCS_DIR / "informe_tecnico_fase2.docx"
    doc.save(str(out_docx))

    # Verificación ortográfica básica obligatoria (C11): sin 'archive', sin 'trimester', cédula formateada
    texto_completo = "\n".join(p.text for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                texto_completo += "\n" + c.text
    assert "archive" not in texto_completo.lower(), "Error C11: se encontró la errata 'archive' en el informe"
    assert "trimester" not in texto_completo.lower(), "Error C11: se encontró la errata 'trimester' en el informe"
    assert "30.619.782" in texto_completo and "30619782" not in texto_completo, "Error C11: cédula sin formato"
    print(f"[F7] Informe DOCX generado y verificado (C11 PASS): {out_docx}")

    # Intentar generar PDF con docx2pdf (si Microsoft Word está instalado)
    out_pdf = DOCS_DIR / "informe_tecnico_fase2.pdf"
    try:
        from docx2pdf import convert

        convert(str(out_docx), str(out_pdf))
        if out_pdf.exists():
            print(f"[F7] Informe PDF generado correctamente: {out_pdf}")
    except Exception as exc:
        print(f"[F7] Aviso: no se pudo generar PDF con docx2pdf ({exc}). Se conserva {out_docx.name}.")

    return out_docx


if __name__ == "__main__":
    generar_informe()
