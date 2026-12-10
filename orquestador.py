"""Orquestador maestro del proyecto BI Salud Pública (Hospital SanaSalud — Fase 2).

Comandos disponibles:
  preparar | oltp | dwh | etl-inicial | etl-incremental |
  demo-incremental | demo-defensa | ensayo-defensa | mostrar-modelo |
  validar | dashboard | capturas | docs | zip | todo
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / "03_etl"))

from etl import config, db  # noqa: E402


def _python_exe() -> str:
    venv_py = BASE_DIR / ".venv" / "Scripts" / "python.exe"
    return str(venv_py) if venv_py.exists() else sys.executable


def _run_py(script_or_mod: list[str], cwd: Path | None = None) -> None:
    cmd = [_python_exe(), *script_or_mod]
    res = subprocess.run(cmd, cwd=str(cwd or BASE_DIR), check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Error ejecutando {' '.join(cmd)} (código {res.returncode})")


def cmd_preparar(_args: argparse.Namespace) -> None:
    print("[F0] Verificando entorno y preparando rol bi_admin + base sanasalud_bi...")
    version = db.preparar_base_datos()
    print(f"[F0] Conexión verificada correctamente: {version}")


def cmd_oltp(_args: argparse.Namespace) -> None:
    print("[F1] Generando datos de prueba deterministas (SEED=2026)...")
    _run_py([str(BASE_DIR / "01_oltp" / "generador" / "generar_datos.py")])

    print("[F1] Ejecutando 01_ddl_oltp.sql...")
    db.execute_sql_file(BASE_DIR / "01_oltp" / "01_ddl_oltp.sql")

    print("[F1] Ejecutando 02_datos_prueba.sql...")
    db.execute_sql_file(BASE_DIR / "01_oltp" / "02_datos_prueba.sql")

    print("[F1] Verificando triggers CDC (INSERT/UPDATE/DELETE con reversión)...")
    _verificar_triggers_cdc()

    script_cap = BASE_DIR / "01_oltp" / "generar_capturas_oltp.py"
    if script_cap.exists():
        print("[F1] Generando capturas ER y tabla de conteos del OLTP...")
        _run_py([str(script_cap)])
    print("[F1] OLTP listo.")


def _verificar_triggers_cdc() -> None:
    """Verifica que todas las tablas OLTP tienen triggers CDC y que I/U/D registra 3 filas."""
    conn = db.get_connection(autocommit=False)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(DISTINCT event_object_table)
                FROM information_schema.triggers
                WHERE trigger_schema = 'oltp' AND trigger_name LIKE 'trg_cdc_%'
                """
            )
            n_tablas = cur.fetchone()[0]
            esperadas = len(config.OLTP_PK_MAP)
            assert n_tablas == esperadas, f"Se esperaban {esperadas} tablas con trigger CDC, encontradas {n_tablas}"

            cur.execute("SELECT COALESCE(MAX(id_cambio), 0) FROM oltp.log_cambios")
            max_antes = cur.fetchone()[0]

            # Prueba I/U/D en transacción controlada (se revierte al final)
            cur.execute("INSERT INTO oltp.efecto_secundario (id_efecto, descripcion, gravedad) VALUES (9999, 'Prueba CDC', 'LEVE')")
            cur.execute("UPDATE oltp.efecto_secundario SET gravedad = 'MODERADO' WHERE id_efecto = 9999")
            cur.execute("DELETE FROM oltp.efecto_secundario WHERE id_efecto = 9999")

            cur.execute(
                "SELECT operacion FROM oltp.log_cambios WHERE id_cambio > %s AND tabla = 'efecto_secundario' ORDER BY id_cambio",
                (max_antes,),
            )
            ops = [r[0] for r in cur.fetchall()]
            assert ops == ["I", "U", "D"], f"Secuencia CDC inesperada: {ops}"
        # Revertir la transacción de prueba para dejar el OLTP y log_cambios limpios
        conn.rollback()
        print(f"[F1] Triggers CDC verificados en {n_tablas}/{esperadas} tablas (prueba I/U/D revertida).")
    finally:
        conn.close()


def cmd_dwh(_args: argparse.Namespace) -> None:
    print("[F2] Construyendo esquemas stg, dw y etl...")
    for fname in [
        "01_esquemas.sql",
        "02_ddl_staging.sql",
        "03_ddl_etl_control.sql",
        "04_ddl_dimensional.sql",
        "05_dim_fecha.sql",
        "06_vistas_indicadores.sql",
    ]:
        fpath = BASE_DIR / "02_dwh" / fname
        print(f"[F2] Ejecutando {fname}...")
        db.execute_sql_file(fpath)

    script_cap = BASE_DIR / "02_dwh" / "generar_capturas_dwh.py"
    if script_cap.exists():
        print("[F2] Generando diagramas ER por estrella del DW...")
        _run_py([str(script_cap)])
    print("[F2] DWH listo.")


def cmd_etl_inicial(_args: argparse.Namespace) -> None:
    print("[F3] Ejecutando ETL en modo INICIAL...")
    _run_py(["-m", "etl.main", "--modo", "inicial"], cwd=BASE_DIR / "03_etl")


def cmd_etl_incremental(_args: argparse.Namespace) -> None:
    print("[F4] Ejecutando ETL en modo INCREMENTAL...")
    _run_py(["-m", "etl.main", "--modo", "incremental"], cwd=BASE_DIR / "03_etl")


def cmd_demo_incremental(_args: argparse.Namespace) -> None:
    print("[F4] Ejecutando demostración de carga incremental...")
    _run_py(["-m", "etl.demo_incremental"], cwd=BASE_DIR / "03_etl")


def cmd_demo_defensa(args: argparse.Namespace) -> None:
    cmd = ["-m", "etl.demo_defensa"]
    if args.paso:
        cmd += ["--paso", str(args.paso)]
    _run_py(cmd, cwd=BASE_DIR / "03_etl")


def cmd_ensayo_defensa(_args: argparse.Namespace) -> None:
    print("[F4] Ejecutando ensayo automatizado de defensa (ensayo-defensa)...")
    _run_py(["-m", "etl.ensayo_defensa"], cwd=BASE_DIR / "03_etl")


def cmd_mostrar_modelo(_args: argparse.Namespace) -> None:
    """Muestra en consola las tablas de hechos, dimensiones y puentes con sus conteos."""
    with db.db_cursor(dict_rows=True) as cur:
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'dw' AND table_type = 'BASE TABLE'
            ORDER BY
                CASE
                    WHEN table_name LIKE 'hecho_%' THEN 1
                    WHEN table_name LIKE 'dim_%' THEN 2
                    WHEN table_name LIKE 'grupo_%' THEN 3
                    ELSE 4
                END,
                table_name
            """
        )
        tablas = [r["table_name"] for r in cur.fetchall()]
        print(f"\n{'Tabla (dw)':<35} | {'Tipo':<12} | {'Filas':>10}")
        print("-" * 64)
        for t in tablas:
            cur.execute(f"SELECT COUNT(*) AS c FROM dw.{t}")
            c = cur.fetchone()["c"]
            tipo = (
                "Hecho" if t.startswith("hecho_")
                else "Dimensión" if t.startswith("dim_")
                else "Grupo" if t.startswith("grupo_")
                else "Puente"
            )
            print(f"{t:<35} | {tipo:<12} | {c:>10}")


def cmd_validar(_args: argparse.Namespace) -> None:
    print("[F5] Ejecutando suite de validación V01–V26...")
    _run_py([str(BASE_DIR / "04_validacion" / "validar.py")])


def cmd_dashboard(_args: argparse.Namespace) -> None:
    app_path = BASE_DIR / "05_dashboard" / "app" / "Inicio.py"
    print(f"[F6] Iniciando Streamlit en http://localhost:8501 ({app_path})...")
    subprocess.run(
        [_python_exe(), "-m", "streamlit", "run", str(app_path), "--server.port", "8501"],
        cwd=str(BASE_DIR),
        check=False,
    )


def cmd_capturas(_args: argparse.Namespace) -> None:
    print("[F6] Capturando pantallas del dashboard con Playwright...")
    _run_py([str(BASE_DIR / "05_dashboard" / "capturar.py")])


def cmd_docs(_args: argparse.Namespace) -> None:
    print("[F7] Generando documentación técnica y fichas desde resultados reales...")
    _run_py([str(BASE_DIR / "06_docs" / "generar_informe.py")])


def cmd_zip(_args: argparse.Namespace) -> None:
    print("[F8] Empaquetando entrega final (.zip)...")
    config.ENTREGA_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = config.ENTREGA_DIR / "BI_Salud_Fase2_Marin_Teixeira_Hurtado.zip"
    if zip_path.exists():
        zip_path.unlink()

    excluir_dirs = {".venv", "__pycache__", ".git", ".pytest_cache", "entrega"}
    excluir_archivos = {".env"}
    excluir_rutas = {
        "06_docs/guia_defensa.md",
        "06_docs/arquitectura_solucion.png",
    }

    carpetas_incluir = [".streamlit", "01_oltp", "02_dwh", "03_etl", "04_validacion", "05_dashboard", "06_docs"]
    archivos_raiz = ["README.md", "orquestador.py", "requirements.txt", ".env.example", "docker-compose.yml"]

    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in archivos_raiz:
            fpath = BASE_DIR / fname
            if fpath.exists():
                zf.write(fpath, arcname=fname)
                count += 1
        for folder in carpetas_incluir:
            root_folder = BASE_DIR / folder
            if not root_folder.exists():
                continue
            for root, dirs, files in os.walk(root_folder):
                dirs[:] = [d for d in dirs if d not in excluir_dirs]
                for file in files:
                    if file in excluir_archivos or file.endswith((".pyc", ".pyo")):
                        continue
                    full = Path(root) / file
                    rel_posix = full.relative_to(BASE_DIR).as_posix()
                    if rel_posix in excluir_rutas:
                        continue
                    zf.write(full, arcname=rel_posix)
                    count += 1

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"[F8] Archivo generado: {zip_path} ({count} archivos, {size_mb:.2f} MB)")


def cmd_todo(args: argparse.Namespace) -> None:
    cmd_preparar(args)
    cmd_oltp(args)
    cmd_dwh(args)
    cmd_etl_inicial(args)
    cmd_demo_incremental(args)
    cmd_ensayo_defensa(args)
    cmd_validar(args)
    cmd_capturas(args)
    cmd_docs(args)
    cmd_zip(args)
    print("\n[OK] Pipeline completo (F0–F8) ejecutado satisfactoriamente.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestador Fase 2 — Proyecto BI Hospital SanaSalud")
    sub = parser.add_subparsers(dest="comando", required=True)

    sub.add_parser("preparar", help="Prepara el rol bi_admin y la base sanasalud_bi")
    sub.add_parser("oltp", help="Genera datos de prueba, carga OLTP, verifica CDC y genera capturas")
    sub.add_parser("dwh", help="Crea esquemas stg/dw/etl, modelo dimensional, dim_fecha, vistas y capturas")
    sub.add_parser("etl-inicial", help="Ejecuta el ETL de carga inicial")
    sub.add_parser("etl-incremental", help="Ejecuta el ETL de carga incremental")
    sub.add_parser("demo-incremental", help="Ejecuta la demostración de carga incremental e idempotencia")

    p_demo = sub.add_parser("demo-defensa", help="Ejecuta la demostración interactiva de defensa")
    p_demo.add_argument("--paso", choices=["10", "11", "20", "30", "40", "50", "60", "90", "91", "99"], default=None)

    sub.add_parser("ensayo-defensa", help="Ejecuta el ensayo automatizado de defensa con aserciones")
    sub.add_parser("mostrar-modelo", help="Muestra las tablas de hechos, dimensiones y conteos del DW")
    sub.add_parser("validar", help="Ejecuta la suite de validación V01–V26")
    sub.add_parser("dashboard", help="Inicia el dashboard Streamlit en http://localhost:8501")
    sub.add_parser("capturas", help="Genera capturas del dashboard con Playwright")
    sub.add_parser("docs", help="Genera el informe técnico (.docx/.pdf) y documentación")
    sub.add_parser("zip", help="Empaqueta el entregable final .zip")
    sub.add_parser("todo", help="Ejecuta todo el pipeline de punta a punta")

    args = parser.parse_args()
    handlers = {
        "preparar": cmd_preparar,
        "oltp": cmd_oltp,
        "dwh": cmd_dwh,
        "etl-inicial": cmd_etl_inicial,
        "etl-incremental": cmd_etl_incremental,
        "demo-incremental": cmd_demo_incremental,
        "demo-defensa": cmd_demo_defensa,
        "ensayo-defensa": cmd_ensayo_defensa,
        "mostrar-modelo": cmd_mostrar_modelo,
        "validar": cmd_validar,
        "dashboard": cmd_dashboard,
        "capturas": cmd_capturas,
        "docs": cmd_docs,
        "zip": cmd_zip,
        "todo": cmd_todo,
    }
    handlers[args.comando](args)


if __name__ == "__main__":
    main()
