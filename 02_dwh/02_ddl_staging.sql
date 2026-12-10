-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 02_ddl_staging.sql: Área de staging (datos crudos de archivos y tablas limpias)
-- =============================================================================

SET client_encoding = 'UTF8';
SET search_path TO stg, public;

-- -----------------------------------------------------------------------------
-- 1. Staging crudo de archivos externos
-- -----------------------------------------------------------------------------

CREATE TABLE stg.raw_historias_medicas (
    id_fila            SERIAL PRIMARY KEY,
    archivo_origen     TEXT NOT NULL,
    cedula             TEXT,
    edad               TEXT,
    peso_actual        TEXT,
    peso_ideal         TEXT,
    tension            TEXT,
    tipo_sangre        TEXT,
    fumador            TEXT,
    hipertenso         TEXT,
    artritis           TEXT,
    osteoporosis       TEXT,
    diabetes           TEXT,
    prob_respiratorios TEXT,
    fecha              TEXT
);

CREATE TABLE stg.raw_polizas_seguros (
    id_fila         SERIAL PRIMARY KEY,
    archivo_origen  TEXT NOT NULL,
    cedula          TEXT,
    empresa         TEXT,
    titular         TEXT,
    tipo_poliza     TEXT,
    hospitalizacion TEXT,
    cirugia         TEXT,
    maternidad      TEXT,
    radiografias    TEXT,
    examenes        TEXT,
    ambulancia      TEXT,
    cobertura       TEXT,
    aprobada        TEXT
);

CREATE TABLE stg.raw_epidemiologia (
    id_fila        SERIAL PRIMARY KEY,
    archivo_origen TEXT NOT NULL,
    fecha_corte    DATE NOT NULL,
    linea_cruda    TEXT NOT NULL
);

-- -----------------------------------------------------------------------------
-- 2. Staging limpio de archivos externos
-- -----------------------------------------------------------------------------

CREATE TABLE stg.limpio_historias_medicas (
    ci_pac             BIGINT NOT NULL,
    nro_historia       INTEGER NOT NULL,
    fecha_registro     DATE,
    fecha_imputada     BOOLEAN NOT NULL DEFAULT FALSE,
    edad_registrada    INTEGER,
    peso_actual        NUMERIC(8, 2),
    peso_ideal         NUMERIC(8, 2),
    diferencia_peso    NUMERIC(8, 2),
    tension_texto      VARCHAR(50),
    tension_sistolica  INTEGER,
    tension_diastolica INTEGER,
    categoria_tension  VARCHAR(30),
    tipo_sangre_csv    VARCHAR(20),
    fumador            VARCHAR(20) NOT NULL,
    hipertenso         VARCHAR(20) NOT NULL,
    artritis           VARCHAR(20) NOT NULL,
    osteoporosis       VARCHAR(20) NOT NULL,
    diabetes           VARCHAR(20) NOT NULL,
    prob_respiratorios VARCHAR(20) NOT NULL,
    fecha_ini_vigencia DATE NOT NULL,
    fecha_fin_vigencia DATE NOT NULL,
    vigente            BOOLEAN NOT NULL DEFAULT TRUE,
    archivo_origen     TEXT NOT NULL
);

CREATE TABLE stg.limpio_polizas_seguros (
    ci_pac          BIGINT NOT NULL,
    empresa_codigo  VARCHAR(50) NOT NULL,
    empresa_nombre  VARCHAR(200) NOT NULL,
    tipo_poliza     VARCHAR(20) NOT NULL,
    es_titular      VARCHAR(20) NOT NULL,
    hospitalizacion VARCHAR(20) NOT NULL,
    cirugia         VARCHAR(20) NOT NULL,
    maternidad      VARCHAR(20) NOT NULL,
    radiografias    VARCHAR(20) NOT NULL,
    examenes        VARCHAR(20) NOT NULL,
    ambulancia      VARCHAR(20) NOT NULL,
    monto_cobertura NUMERIC(14, 2) NOT NULL,
    aprobada        VARCHAR(20) NOT NULL,
    origen          VARCHAR(20) NOT NULL,
    archivo_origen  TEXT
);

CREATE TABLE stg.limpio_epidemiologia (
    id_estado            INTEGER NOT NULL,
    nombre_estado        VARCHAR(120) NOT NULL,
    poblacion            INTEGER NOT NULL,
    poblacion_sospechosa BOOLEAN NOT NULL DEFAULT FALSE,
    nombre_enfermedad    VARCHAR(120) NOT NULL,
    cant_casos           INTEGER NOT NULL,
    situacion            VARCHAR(30) NOT NULL,
    nivel_severidad      INTEGER NOT NULL,
    fecha_corte          DATE NOT NULL,
    archivo_origen       TEXT NOT NULL
);

-- -----------------------------------------------------------------------------
-- 3. Staging limpio de dimensiones (desde OLTP + archivos integrados)
-- -----------------------------------------------------------------------------

CREATE TABLE stg.limpio_estado (
    id_estado            INTEGER PRIMARY KEY,
    nombre_estado        VARCHAR(120) NOT NULL,
    region               VARCHAR(80) NOT NULL,
    pais                 VARCHAR(80) NOT NULL,
    capital              VARCHAR(120) NOT NULL,
    latitud              NUMERIC(9, 6) NOT NULL,
    longitud             NUMERIC(9, 6) NOT NULL,
    poblacion            INTEGER,
    poblacion_sospechosa BOOLEAN NOT NULL DEFAULT FALSE,
    fuente_poblacion     VARCHAR(100)
);

CREATE TABLE stg.limpio_paciente (
    ci_pac            BIGINT PRIMARY KEY,
    cedula_formateada VARCHAR(30) NOT NULL,
    nombre            VARCHAR(200) NOT NULL,
    apellido          VARCHAR(200) NOT NULL,
    nombre_completo   VARCHAR(420) NOT NULL,
    sexo              VARCHAR(50) NOT NULL,
    estado_civil      VARCHAR(50) NOT NULL,
    nacionalidad      VARCHAR(100) NOT NULL,
    f_nacimiento      DATE NOT NULL,
    banda_etaria      VARCHAR(30) NOT NULL,
    tipo_sangre       VARCHAR(20) NOT NULL,
    ciudad            VARCHAR(200) NOT NULL,
    estado            VARCHAR(120) NOT NULL,
    region            VARCHAR(80) NOT NULL,
    hipertenso        VARCHAR(20) NOT NULL,
    artritis          VARCHAR(20) NOT NULL,
    osteoporosis      VARCHAR(20) NOT NULL,
    diabetes          VARCHAR(20) NOT NULL,
    tiene_historia    BOOLEAN NOT NULL,
    tiene_poliza      BOOLEAN NOT NULL
);

CREATE TABLE stg.limpio_medico (
    ci_medico              BIGINT PRIMARY KEY,
    cod_colegio_medico     INTEGER NOT NULL,
    nombre                 VARCHAR(200) NOT NULL,
    apellido               VARCHAR(200) NOT NULL,
    nombre_completo        VARCHAR(420) NOT NULL,
    sexo                   VARCHAR(50) NOT NULL,
    estado_civil           VARCHAR(50) NOT NULL,
    f_nacimiento           DATE NOT NULL,
    f_contratacion         DATE NOT NULL,
    especialidad_principal VARCHAR(200) NOT NULL,
    ciudad                 VARCHAR(200) NOT NULL,
    estado                 VARCHAR(120) NOT NULL,
    region                 VARCHAR(80) NOT NULL
);

CREATE TABLE stg.limpio_area (
    id_area             INTEGER PRIMARY KEY,
    nombre_area         VARCHAR(250) NOT NULL,
    especialidad_area   VARCHAR(200) NOT NULL,
    piso                INTEGER NOT NULL,
    pasillo             INTEGER NOT NULL,
    ci_medico_encargado BIGINT NOT NULL,
    medico_encargado    VARCHAR(420) NOT NULL
);

CREATE TABLE stg.limpio_personal_sanitario (
    ci_personal       BIGINT PRIMARY KEY,
    nombre_completo   VARCHAR(420) NOT NULL,
    funcion           VARCHAR(200) NOT NULL,
    especialidad_area VARCHAR(200) NOT NULL,
    piso              INTEGER NOT NULL,
    pasillo           INTEGER NOT NULL
);

CREATE TABLE stg.limpio_diagnostico (
    id_diagn    INTEGER PRIMARY KEY,
    tipo        VARCHAR(200) NOT NULL,
    nombre      VARCHAR(250) NOT NULL,
    descripcion VARCHAR(500) NOT NULL
);

CREATE TABLE stg.limpio_tratamiento (
    id_tratamiento INTEGER PRIMARY KEY,
    descripcion    VARCHAR(500) NOT NULL,
    n_medicinas    INTEGER NOT NULL
);

CREATE TABLE stg.limpio_medicina (
    id_medicina                  INTEGER PRIMARY KEY,
    nombre                       VARCHAR(300) NOT NULL,
    presentacion                 VARCHAR(300) NOT NULL,
    posologia                    VARCHAR(300) NOT NULL,
    efectos_secundarios_catalogo VARCHAR(500),
    proveedor_nombre             VARCHAR(300) NOT NULL,
    proveedor_rif                VARCHAR(100) NOT NULL,
    tipo_proveedor               VARCHAR(200) NOT NULL,
    proveedor_ciudad             VARCHAR(200) NOT NULL,
    proveedor_estado             VARCHAR(120) NOT NULL
);

CREATE TABLE stg.limpio_efecto_secundario (
    id_efecto   INTEGER PRIMARY KEY,
    descripcion VARCHAR(300) NOT NULL,
    gravedad    VARCHAR(30) NOT NULL
);

CREATE TABLE stg.limpio_intervencion (
    id_intervencion INTEGER PRIMARY KEY,
    tipo            VARCHAR(200) NOT NULL,
    descripcion     VARCHAR(500) NOT NULL
);

CREATE TABLE stg.limpio_cliente (
    codigo         VARCHAR(60) PRIMARY KEY,
    tipo_cliente   VARCHAR(30) NOT NULL,
    nombre_cliente VARCHAR(420) NOT NULL
);

CREATE TABLE stg.limpio_poliza (
    cedula          BIGINT NOT NULL,
    empresa_codigo  VARCHAR(50) NOT NULL,
    empresa_nombre  VARCHAR(200) NOT NULL,
    tipo_poliza     VARCHAR(20) NOT NULL,
    es_titular      VARCHAR(20) NOT NULL,
    hospitalizacion VARCHAR(20) NOT NULL,
    cirugia         VARCHAR(20) NOT NULL,
    maternidad      VARCHAR(20) NOT NULL,
    radiografias    VARCHAR(20) NOT NULL,
    examenes        VARCHAR(20) NOT NULL,
    ambulancia      VARCHAR(20) NOT NULL,
    monto_cobertura NUMERIC(14, 2) NOT NULL,
    aprobada        VARCHAR(20) NOT NULL,
    origen          VARCHAR(20) NOT NULL,
    PRIMARY KEY (cedula, empresa_codigo, tipo_poliza)
);

-- -----------------------------------------------------------------------------
-- 4. Staging limpio de puentes y hechos
-- -----------------------------------------------------------------------------

CREATE TABLE stg.limpio_bridge_tratamiento_medicina (
    id_tratamiento           INTEGER NOT NULL,
    id_medicina              INTEGER NOT NULL,
    dosis_diaria             NUMERIC(10, 2) NOT NULL,
    cant_dias_protocolo      INTEGER NOT NULL,
    costo_protocolo_medicina NUMERIC(14, 2) NOT NULL,
    factor_ponderacion       NUMERIC(9, 6) NOT NULL,
    PRIMARY KEY (id_tratamiento, id_medicina)
);

CREATE TABLE stg.limpio_bridge_medico_especialidad (
    ci_medico         BIGINT NOT NULL,
    especialidad      VARCHAR(200) NOT NULL,
    anios_experiencia INTEGER NOT NULL,
    PRIMARY KEY (ci_medico, especialidad)
);

CREATE TABLE stg.limpio_hecho_diagnostico (
    nk_origen         TEXT PRIMARY KEY,
    ci_pac            BIGINT NOT NULL,
    ci_medico         BIGINT NOT NULL,
    id_area           INTEGER,
    id_estado_pac     INTEGER,
    id_diagn          INTEGER NOT NULL,
    f_elaboracion     DATE NOT NULL,
    nro_ingreso       INTEGER NOT NULL,
    costo_diagnostico NUMERIC(14, 2) NOT NULL,
    cantidad          INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE stg.limpio_hecho_tratamiento (
    nk_origen         TEXT PRIMARY KEY,
    ci_pac            BIGINT NOT NULL,
    ci_medico         BIGINT NOT NULL,
    id_area           INTEGER,
    id_tratamiento    INTEGER NOT NULL,
    f_elaboracion     DATE NOT NULL,
    f_inicio          DATE NOT NULL,
    f_fin             DATE NOT NULL,
    nro_ingreso       INTEGER NOT NULL,
    costo_tratamiento NUMERIC(14, 2) NOT NULL,
    cant_dias         INTEGER NOT NULL,
    cantidad          INTEGER NOT NULL DEFAULT 1,
    efectos_clave     TEXT NOT NULL
);

CREATE TABLE stg.limpio_hecho_intervencion (
    nk_origen           TEXT PRIMARY KEY,
    ci_pac              BIGINT NOT NULL,
    ci_medico_resp      BIGINT NOT NULL,
    id_area             INTEGER,
    id_intervencion     INTEGER NOT NULL,
    f_intervencion      DATE NOT NULL,
    nro_ingreso         INTEGER NOT NULL,
    nivel_riesgo        VARCHAR(30) NOT NULL,
    costo               NUMERIC(14, 2) NOT NULL,
    gasto_equipos       NUMERIC(14, 2) NOT NULL,
    honorario_equipo    NUMERIC(14, 2) NOT NULL,
    duracion_horas      NUMERIC(8, 2) NOT NULL,
    cantidad            INTEGER NOT NULL DEFAULT 1,
    equipo_medicos_json JSONB NOT NULL,
    equipo_pers_json    JSONB NOT NULL
);

CREATE TABLE stg.limpio_hecho_facturacion_linea (
    nk_origen         TEXT PRIMARY KEY,
    nro_factura       INTEGER NOT NULL,
    nro_linea         INTEGER NOT NULL,
    nro_ingreso       INTEGER NOT NULL,
    nro_cama          INTEGER,
    ci_pac            BIGINT NOT NULL,
    ci_medico         BIGINT NOT NULL,
    id_area           INTEGER,
    codigo_cliente    VARCHAR(60) NOT NULL,
    tipo_servicio     VARCHAR(100) NOT NULL,
    f_emision         DATE NOT NULL,
    f_servicio        DATE NOT NULL,
    cantidad          NUMERIC(10, 2) NOT NULL,
    monto_linea       NUMERIC(14, 2) NOT NULL,
    monto_egreso      NUMERIC(14, 2) NOT NULL,
    margen            NUMERIC(14, 2) NOT NULL
);

CREATE TABLE stg.limpio_hecho_factura_ciclo (
    nk_origen             TEXT PRIMARY KEY,
    nro_factura           INTEGER NOT NULL,
    nro_ingreso           INTEGER NOT NULL,
    ci_pac                BIGINT NOT NULL,
    codigo_cliente        VARCHAR(60) NOT NULL,
    tipo_cliente          VARCHAR(20) NOT NULL,
    estado_factura        VARCHAR(50) NOT NULL,
    f_emision             DATE NOT NULL,
    f_vencimiento         DATE NOT NULL,
    f_envio               DATE,
    f_aprobacion          DATE,
    f_pago                DATE,
    monto_total           NUMERIC(14, 2) NOT NULL,
    monto_pagado          NUMERIC(14, 2) NOT NULL,
    saldo_pendiente       NUMERIC(14, 2) NOT NULL,
    cant_lineas           INTEGER NOT NULL,
    dias_emision_envio    INTEGER,
    dias_envio_aprobacion INTEGER,
    dias_aprobacion_pago  INTEGER,
    dias_emision_pago     INTEGER,
    indicador_pagada      INTEGER NOT NULL
);
