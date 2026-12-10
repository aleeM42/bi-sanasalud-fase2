"""Utilidades de conexión PostgreSQL (psycopg 3 y SQLAlchemy 2)."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from sqlalchemy import create_engine, Engine

from etl import config


def get_connection(admin: bool = False, dbname: str | None = None, autocommit: bool = False) -> psycopg.Connection:
    """Abre una conexión directa con psycopg 3."""
    conn = psycopg.connect(
        config.get_dsn(admin=admin, dbname=dbname),
        autocommit=autocommit,
    )
    return conn


@contextmanager
def db_cursor(admin: bool = False, dbname: str | None = None, dict_rows: bool = False) -> Iterator[psycopg.Cursor]:
    """Contexto transaccional seguro que hace commit al salir o rollback en error."""
    conn = get_connection(admin=admin, dbname=dbname, autocommit=False)
    row_factory = dict_row if dict_rows else None
    try:
        with conn.cursor(row_factory=row_factory) as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_engine(admin: bool = False, dbname: str | None = None) -> Engine:
    """Crea un Engine SQLAlchemy 2 para lecturas con pandas o el dashboard."""
    return create_engine(
        config.get_sqlalchemy_url(admin=admin, dbname=dbname),
        pool_pre_ping=True,
    )


def execute_sql_file(sql_path: Path, admin: bool = False, dbname: str | None = None) -> None:
    """Ejecuta un archivo .sql completo usando psycopg 3 (sin depender de psql)."""
    sql_text = sql_path.read_text(encoding="utf-8")
    conn = get_connection(admin=admin, dbname=dbname, autocommit=False)
    try:
        with conn.cursor() as cur:
            cur.execute(sql_text)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def preparar_base_datos() -> str:
    """Crea el rol bi_admin y la base sanasalud_bi si no existen, y devuelve version()."""
    conn_admin = get_connection(admin=True, dbname="postgres", autocommit=True)
    try:
        with conn_admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (config.PGUSER,))
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {} CREATEDB").format(
                        sql.Identifier(config.PGUSER),
                        sql.Literal(config.PGPASSWORD),
                    )
                )
            else:
                cur.execute(
                    sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {} CREATEDB").format(
                        sql.Identifier(config.PGUSER),
                        sql.Literal(config.PGPASSWORD),
                    )
                )

            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (config.PGDATABASE,))
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8'").format(
                        sql.Identifier(config.PGDATABASE),
                        sql.Identifier(config.PGUSER),
                    )
                )
            else:
                cur.execute(
                    sql.SQL("ALTER DATABASE {} OWNER TO {}").format(
                        sql.Identifier(config.PGDATABASE),
                        sql.Identifier(config.PGUSER),
                    )
                )
    finally:
        conn_admin.close()

    # Verificar conexión directa con el rol de aplicación
    conn_app = get_connection(admin=False, dbname=config.PGDATABASE, autocommit=True)
    try:
        with conn_app.cursor() as cur:
            cur.execute("SELECT version()")
            version = cur.fetchone()[0]
            return str(version)
    finally:
        conn_app.close()


def recrear_base_datos() -> str:
    """Elimina y recrea la base de datos sanasalud_bi desde cero (para prueba limpia)."""
    conn_admin = get_connection(admin=True, dbname="postgres", autocommit=True)
    try:
        with conn_admin.cursor() as cur:
            cur.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (config.PGDATABASE,),
            )
            cur.execute(
                sql.SQL("DROP DATABASE IF EXISTS {}").format(
                    sql.Identifier(config.PGDATABASE)
                )
            )
    finally:
        conn_admin.close()
    return preparar_base_datos()
