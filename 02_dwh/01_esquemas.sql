-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 01_esquemas.sql: Creación de esquemas separados del OLTP (stg, dw, etl)
-- =============================================================================

SET client_encoding = 'UTF8';

DROP SCHEMA IF EXISTS dw CASCADE;
DROP SCHEMA IF EXISTS stg CASCADE;
DROP SCHEMA IF EXISTS etl CASCADE;

CREATE SCHEMA stg;
CREATE SCHEMA dw;
CREATE SCHEMA etl;
