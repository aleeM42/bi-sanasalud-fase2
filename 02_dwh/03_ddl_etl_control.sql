-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 03_ddl_etl_control.sql: Tablas de control, auditoría, calidad y marca de agua
-- =============================================================================

SET client_encoding = 'UTF8';
SET search_path TO etl, public;

CREATE TABLE etl.ejecucion (
    run_id  BIGSERIAL PRIMARY KEY,
    modo    VARCHAR(20) NOT NULL CHECK (modo IN ('INICIAL', 'INCREMENTAL')),
    inicio  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    fin     TIMESTAMPTZ,
    estado  VARCHAR(20) NOT NULL CHECK (estado IN ('EN_CURSO', 'EXITOSO', 'FALLIDO')),
    mensaje TEXT
);

CREATE TABLE etl.ejecucion_paso (
    id                  BIGSERIAL PRIMARY KEY,
    run_id              BIGINT NOT NULL REFERENCES etl.ejecucion (run_id),
    paso                TEXT NOT NULL,
    tabla_destino       TEXT NOT NULL,
    leidos              INTEGER NOT NULL DEFAULT 0,
    insertados          INTEGER NOT NULL DEFAULT 0,
    actualizados        INTEGER NOT NULL DEFAULT 0,
    eliminados          INTEGER NOT NULL DEFAULT 0,
    marcados_eliminados INTEGER NOT NULL DEFAULT 0,
    rechazados          INTEGER NOT NULL DEFAULT 0,
    corregidos          INTEGER NOT NULL DEFAULT 0,
    descartados         INTEGER NOT NULL DEFAULT 0,
    duracion_seg        NUMERIC(10, 3) NOT NULL DEFAULT 0
);

CREATE TABLE etl.rechazos (
    id             BIGSERIAL PRIMARY KEY,
    run_id         BIGINT NOT NULL REFERENCES etl.ejecucion (run_id),
    fuente         TEXT NOT NULL,
    clave_registro TEXT NOT NULL,
    registro_json  JSONB NOT NULL,
    regla          TEXT NOT NULL,
    motivo         TEXT NOT NULL,
    fecha          TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE etl.calidad_log (
    id              BIGSERIAL PRIMARY KEY,
    run_id          BIGINT NOT NULL REFERENCES etl.ejecucion (run_id),
    fuente          TEXT NOT NULL,
    campo           TEXT NOT NULL,
    regla           TEXT NOT NULL,
    valor_original  TEXT,
    valor_corregido TEXT,
    fecha           TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

-- Marca de agua sobre oltp.log_cambios
CREATE TABLE etl.control_carga (
    fuente           TEXT PRIMARY KEY,
    ultimo_id_cambio BIGINT NOT NULL DEFAULT 0,
    fecha_proceso    TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

-- Auditoría de bajas propagadas al DW (DELETE físico o marcado eliminado_en_origen)
CREATE TABLE etl.registros_eliminados (
    id            BIGSERIAL PRIMARY KEY,
    run_id        BIGINT NOT NULL REFERENCES etl.ejecucion (run_id),
    tabla_dw      TEXT NOT NULL,
    clave_natural TEXT NOT NULL,
    fila_json     JSONB NOT NULL,
    fecha         TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

-- Registro de archivos procesados por hash SHA-256 (idempotencia)
CREATE TABLE etl.archivo_cargado (
    nombre      TEXT PRIMARY KEY,
    hash_sha256 TEXT NOT NULL,
    fecha_corte DATE,
    run_id      BIGINT NOT NULL REFERENCES etl.ejecucion (run_id),
    fecha_carga TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
