-- =============================================================================
-- Hospital SanaSalud — Fase 2 BI
-- 01_ddl_oltp.sql: Esquema transaccional (oltp) con correcciones K1–K5 y
-- extensiones E1–E10 (incluye CDC por triggers en oltp.log_cambios).
-- =============================================================================

SET client_encoding = 'UTF8';

DROP SCHEMA IF EXISTS oltp CASCADE;
CREATE SCHEMA oltp;

SET search_path TO oltp, public;

-- -----------------------------------------------------------------------------
-- 1. Catálogos geográficos y básicos (K1: DESC -> descripcion; K2: tipos exactos)
-- Nota E5 (ajustada): la población NO se guarda en oltp.estado; llega al DW
-- desde EPIDEMIOLOGIA.txt a través del ETL.
-- -----------------------------------------------------------------------------

CREATE TABLE oltp.estado (
    id_estado INTEGER NOT NULL,
    nombre    VARCHAR(500) NOT NULL,
    CONSTRAINT estado_pk PRIMARY KEY (id_estado),
    CONSTRAINT estado_nombre_uq UNIQUE (nombre)
);

CREATE TABLE oltp.ciudad (
    id_ciudad INTEGER NOT NULL,
    nombre    VARCHAR(500) NOT NULL,
    id_estado INTEGER NOT NULL,
    CONSTRAINT ciudad_pk PRIMARY KEY (id_ciudad),
    CONSTRAINT ciudad_estado_fk FOREIGN KEY (id_estado) REFERENCES oltp.estado (id_estado)
);

CREATE TABLE oltp.tipo_provee (
    id_tipo     INTEGER NOT NULL,
    descripcion VARCHAR(500) NOT NULL,
    CONSTRAINT tipo_provee_pk PRIMARY KEY (id_tipo)
);

CREATE TABLE oltp.provee (
    id_provee INTEGER NOT NULL,
    nombre    VARCHAR(500) NOT NULL,
    rif       VARCHAR(500) NOT NULL,
    telefono  VARCHAR(500),
    fax       VARCHAR(500),
    id_tipo   INTEGER NOT NULL,
    id_ciudad INTEGER NOT NULL,
    direccion VARCHAR(500),
    CONSTRAINT provee_pk PRIMARY KEY (id_provee),
    CONSTRAINT provee_tipo_fk FOREIGN KEY (id_tipo) REFERENCES oltp.tipo_provee (id_tipo),
    CONSTRAINT provee_ciudad_fk FOREIGN KEY (id_ciudad) REFERENCES oltp.ciudad (id_ciudad)
);

CREATE TABLE oltp.especialidad (
    id_especialidad INTEGER NOT NULL,
    descripcion     VARCHAR(500) NOT NULL,
    CONSTRAINT especialidad_pk PRIMARY KEY (id_especialidad),
    CONSTRAINT especialidad_desc_uq UNIQUE (descripcion)
);

CREATE TABLE oltp.sx (
    id_sx       INTEGER NOT NULL,
    descripcion VARCHAR(500) NOT NULL,
    CONSTRAINT sx_pk PRIMARY KEY (id_sx)
);

CREATE TABLE oltp.estado_civil (
    id_estado_civil INTEGER NOT NULL,
    descripcion     VARCHAR(500) NOT NULL,
    CONSTRAINT estado_civil_pk PRIMARY KEY (id_estado_civil)
);

-- -----------------------------------------------------------------------------
-- 2. Personal médico, áreas, camas y personal sanitario
-- -----------------------------------------------------------------------------

CREATE TABLE oltp.medico (
    ci_medico          BIGINT NOT NULL,
    cod_colegio_medico INTEGER NOT NULL,
    nombre             VARCHAR(500) NOT NULL,
    apellido           VARCHAR(500) NOT NULL,
    f_nacimiento       DATE NOT NULL,
    f_contratacion     DATE NOT NULL,
    id_sx              INTEGER NOT NULL,
    id_estado_civil    INTEGER NOT NULL,
    id_especialidad    INTEGER NOT NULL,
    id_ciudad          INTEGER NOT NULL,
    CONSTRAINT medico_pk PRIMARY KEY (ci_medico),
    CONSTRAINT medico_sx_fk FOREIGN KEY (id_sx) REFERENCES oltp.sx (id_sx),
    CONSTRAINT medico_ec_fk FOREIGN KEY (id_estado_civil) REFERENCES oltp.estado_civil (id_estado_civil),
    CONSTRAINT medico_esp_fk FOREIGN KEY (id_especialidad) REFERENCES oltp.especialidad (id_especialidad),
    CONSTRAINT medico_ciudad_fk FOREIGN KEY (id_ciudad) REFERENCES oltp.ciudad (id_ciudad)
);

CREATE TABLE oltp.tiene (
    ci_medico        BIGINT NOT NULL,
    id_especialidad  INTEGER NOT NULL,
    anos_experiencia INTEGER NOT NULL CHECK (anos_experiencia >= 0),
    CONSTRAINT tiene_pk PRIMARY KEY (ci_medico, id_especialidad),
    CONSTRAINT tiene_medico_fk FOREIGN KEY (ci_medico) REFERENCES oltp.medico (ci_medico),
    CONSTRAINT tiene_esp_fk FOREIGN KEY (id_especialidad) REFERENCES oltp.especialidad (id_especialidad)
);

-- E8: costo_operativo_diario_cama para calcular egreso real de hospitalización
CREATE TABLE oltp.area (
    id_area                     INTEGER NOT NULL,
    id_especialidad             INTEGER NOT NULL,
    ci_medico_encargado         BIGINT NOT NULL,
    piso                        INTEGER NOT NULL CHECK (piso > 0),
    pasillo                     INTEGER NOT NULL CHECK (pasillo > 0),
    costo_operativo_diario_cama NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (costo_operativo_diario_cama >= 0),
    CONSTRAINT area_pk PRIMARY KEY (id_area),
    CONSTRAINT area_esp_fk FOREIGN KEY (id_especialidad) REFERENCES oltp.especialidad (id_especialidad),
    CONSTRAINT area_medico_fk FOREIGN KEY (ci_medico_encargado) REFERENCES oltp.medico (ci_medico)
);

-- K4: clave primaria compuesta (id_medico, id_area, f)
CREATE TABLE oltp.trabaja (
    id_medico BIGINT NOT NULL,
    id_area   INTEGER NOT NULL,
    f         DATE NOT NULL,
    CONSTRAINT trabaja_pk PRIMARY KEY (id_medico, id_area, f),
    CONSTRAINT trabaja_medico_fk FOREIGN KEY (id_medico) REFERENCES oltp.medico (ci_medico),
    CONSTRAINT trabaja_area_fk FOREIGN KEY (id_area) REFERENCES oltp.area (id_area)
);

CREATE TABLE oltp.personal_sanitario (
    ci_personal BIGINT NOT NULL,
    nombre      VARCHAR(500) NOT NULL,
    apellido    VARCHAR(500) NOT NULL,
    funcion     VARCHAR(500) NOT NULL,
    id_area     INTEGER NOT NULL,
    CONSTRAINT personal_sanitario_pk PRIMARY KEY (ci_personal),
    CONSTRAINT personal_area_fk FOREIGN KEY (id_area) REFERENCES oltp.area (id_area)
);

CREATE TABLE oltp.cama (
    id_number_cama   INTEGER NOT NULL,
    id_area_hospital INTEGER NOT NULL,
    CONSTRAINT cama_pk PRIMARY KEY (id_number_cama),
    CONSTRAINT cama_area_fk FOREIGN KEY (id_area_hospital) REFERENCES oltp.area (id_area)
);

-- -----------------------------------------------------------------------------
-- 3. Catálogos clínicos (medicinas, diagnósticos, tratamientos, intervenciones)
-- -----------------------------------------------------------------------------

-- E8: precio_unitario para costo y factor de ponderación por medicina (C5, C6)
CREATE TABLE oltp.medicina (
    id_medicina         INTEGER NOT NULL,
    nombre              VARCHAR(500) NOT NULL,
    presentacion        VARCHAR(500) NOT NULL,
    posologia           VARCHAR(500) NOT NULL,
    efectos_secundarios VARCHAR(500),
    id_provee           INTEGER NOT NULL,
    precio_unitario     NUMERIC(14, 2) NOT NULL CHECK (precio_unitario >= 0),
    CONSTRAINT medicina_pk PRIMARY KEY (id_medicina),
    CONSTRAINT medicina_provee_fk FOREIGN KEY (id_provee) REFERENCES oltp.provee (id_provee)
);

-- E8: costo_operativo para egreso real de diagnóstico (C5)
CREATE TABLE oltp.diagn (
    id_diagn        INTEGER NOT NULL,
    tipo            VARCHAR(500) NOT NULL,
    nombre          VARCHAR(500) NOT NULL,
    descripcion     VARCHAR(500) NOT NULL,
    costo           NUMERIC(14, 2) NOT NULL CHECK (costo >= 0),
    costo_operativo NUMERIC(14, 2) NOT NULL CHECK (costo_operativo >= 0),
    CONSTRAINT diagn_pk PRIMARY KEY (id_diagn)
);

CREATE TABLE oltp.tratamiento (
    id_tratamiento INTEGER NOT NULL,
    descripcion    VARCHAR(500) NOT NULL,
    costo          NUMERIC(14, 2) NOT NULL CHECK (costo >= 0),
    CONSTRAINT tratamiento_pk PRIMARY KEY (id_tratamiento)
);

-- E8: dosis_diaria en protocolo APLICA (C2, C5, C6)
CREATE TABLE oltp.aplica (
    id_medicina    INTEGER NOT NULL,
    id_tratamiento INTEGER NOT NULL,
    cant_dias      INTEGER NOT NULL CHECK (cant_dias > 0),
    f_inicio       DATE,
    f_fin          DATE,
    dosis_diaria   NUMERIC(10, 2) NOT NULL CHECK (dosis_diaria > 0),
    CONSTRAINT aplica_pk PRIMARY KEY (id_medicina, id_tratamiento),
    CONSTRAINT aplica_medicina_fk FOREIGN KEY (id_medicina) REFERENCES oltp.medicina (id_medicina),
    CONSTRAINT aplica_tratamiento_fk FOREIGN KEY (id_tratamiento) REFERENCES oltp.tratamiento (id_tratamiento)
);

CREATE TABLE oltp.intervencion (
    id_intervencion INTEGER NOT NULL,
    descripcion     VARCHAR(500) NOT NULL,
    tipo            VARCHAR(500) NOT NULL,
    CONSTRAINT intervencion_pk PRIMARY KEY (id_intervencion)
);

-- -----------------------------------------------------------------------------
-- 4. Pacientes, aseguradoras y pólizas (E2, E3)
-- -----------------------------------------------------------------------------

CREATE TABLE oltp.pac (
    ci_pac          BIGINT NOT NULL,
    nombre          VARCHAR(500) NOT NULL,
    apellido        VARCHAR(500) NOT NULL,
    f_nacimiento    DATE NOT NULL,
    tipo_sangre     VARCHAR(50) NOT NULL,
    nacionalidad    VARCHAR(100) NOT NULL,
    id_estado_civil INTEGER NOT NULL,
    id_sx           INTEGER NOT NULL,
    id_ciudad       INTEGER NOT NULL,
    CONSTRAINT pac_pk PRIMARY KEY (ci_pac),
    CONSTRAINT pac_ec_fk FOREIGN KEY (id_estado_civil) REFERENCES oltp.estado_civil (id_estado_civil),
    CONSTRAINT pac_sx_fk FOREIGN KEY (id_sx) REFERENCES oltp.sx (id_sx),
    CONSTRAINT pac_ciudad_fk FOREIGN KEY (id_ciudad) REFERENCES oltp.ciudad (id_ciudad)
);

CREATE TABLE oltp.aseguradora (
    id_aseguradora INTEGER NOT NULL,
    codigo         VARCHAR(50) NOT NULL,
    nombre         VARCHAR(200) NOT NULL,
    rif            VARCHAR(50) NOT NULL,
    CONSTRAINT aseguradora_pk PRIMARY KEY (id_aseguradora),
    CONSTRAINT aseguradora_codigo_uq UNIQUE (codigo)
);

CREATE TABLE oltp.tipo_servicio (
    id_tipo_servicio INTEGER NOT NULL,
    descripcion      VARCHAR(100) NOT NULL,
    CONSTRAINT tipo_servicio_pk PRIMARY KEY (id_tipo_servicio),
    CONSTRAINT tipo_servicio_desc_uq UNIQUE (descripcion)
);

-- E3: pólizas registradas directamente en el sistema del hospital (adicionales al CSV histórico)
CREATE TABLE oltp.poliza (
    id_poliza       INTEGER NOT NULL,
    ci_pac          BIGINT NOT NULL,
    id_aseguradora  INTEGER NOT NULL,
    tipo_poliza     VARCHAR(20) NOT NULL CHECK (tipo_poliza IN ('PRINCIPAL', 'SECUNDARIA')),
    es_titular      VARCHAR(10) NOT NULL CHECK (es_titular IN ('SI', 'NO')),
    hospitalizacion VARCHAR(10) NOT NULL CHECK (hospitalizacion IN ('SI', 'NO')),
    cirugia         VARCHAR(10) NOT NULL CHECK (cirugia IN ('SI', 'NO')),
    maternidad      VARCHAR(10) NOT NULL CHECK (maternidad IN ('SI', 'NO')),
    radiografias    VARCHAR(10) NOT NULL CHECK (radiografias IN ('SI', 'NO')),
    examenes        VARCHAR(10) NOT NULL CHECK (examenes IN ('SI', 'NO')),
    ambulancia      VARCHAR(10) NOT NULL CHECK (ambulancia IN ('SI', 'NO')),
    monto_cobertura NUMERIC(14, 2) NOT NULL CHECK (monto_cobertura >= 0),
    aprobada        VARCHAR(10) NOT NULL CHECK (aprobada IN ('SI', 'NO')),
    CONSTRAINT poliza_pk PRIMARY KEY (id_poliza),
    CONSTRAINT poliza_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT poliza_aseg_fk FOREIGN KEY (id_aseguradora) REFERENCES oltp.aseguradora (id_aseguradora),
    CONSTRAINT poliza_nk_uq UNIQUE (ci_pac, id_aseguradora, tipo_poliza)
);

-- -----------------------------------------------------------------------------
-- 5. Tablas transaccionales clínicas (K3, K5, E1, E4, E7, E9)
-- -----------------------------------------------------------------------------

-- K3: f_elaboracion en la PK
CREATE TABLE oltp.realiza (
    ci_medico      BIGINT NOT NULL,
    ci_pac         BIGINT NOT NULL,
    id_diagn       INTEGER NOT NULL,
    number_ingreso INTEGER NOT NULL,
    f_elaboracion  DATE NOT NULL,
    CONSTRAINT realiza_pk PRIMARY KEY (ci_medico, ci_pac, id_diagn, f_elaboracion),
    CONSTRAINT realiza_medico_fk FOREIGN KEY (ci_medico) REFERENCES oltp.medico (ci_medico),
    CONSTRAINT realiza_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT realiza_diagn_fk FOREIGN KEY (id_diagn) REFERENCES oltp.diagn (id_diagn)
);

-- K3: f_elaboracion en la PK; E7: f_inicio, f_fin y cant_dias por paciente (C2).
-- K5: NO se agrega CHECK (f_fin >= f_inicio) para permitir inyectar anomalías controladas (§8.4).
CREATE TABLE oltp.prescribe (
    ci_medico      BIGINT NOT NULL,
    ci_pac         BIGINT NOT NULL,
    id_tratamiento INTEGER NOT NULL,
    number_ingreso INTEGER NOT NULL,
    f_elaboracion  DATE NOT NULL,
    f_inicio       DATE NOT NULL,
    f_fin          DATE NOT NULL,
    cant_dias      INTEGER NOT NULL,
    CONSTRAINT prescribe_pk PRIMARY KEY (ci_medico, ci_pac, id_tratamiento, f_elaboracion),
    CONSTRAINT prescribe_medico_fk FOREIGN KEY (ci_medico) REFERENCES oltp.medico (ci_medico),
    CONSTRAINT prescribe_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT prescribe_tratamiento_fk FOREIGN KEY (id_tratamiento) REFERENCES oltp.tratamiento (id_tratamiento)
);

-- E4: catálogo y registro de efectos secundarios por prescripción
CREATE TABLE oltp.efecto_secundario (
    id_efecto   INTEGER NOT NULL,
    descripcion VARCHAR(300) NOT NULL,
    gravedad    VARCHAR(30) NOT NULL CHECK (gravedad IN ('LEVE', 'MODERADO', 'GRAVE')),
    CONSTRAINT efecto_secundario_pk PRIMARY KEY (id_efecto),
    CONSTRAINT efecto_secundario_desc_uq UNIQUE (descripcion)
);

CREATE TABLE oltp.efecto_tratamiento_paciente (
    ci_medico      BIGINT NOT NULL,
    ci_pac         BIGINT NOT NULL,
    id_tratamiento INTEGER NOT NULL,
    f_elaboracion  DATE NOT NULL,
    id_efecto      INTEGER NOT NULL,
    f_registro     DATE NOT NULL,
    CONSTRAINT efecto_trat_pac_pk PRIMARY KEY (ci_medico, ci_pac, id_tratamiento, f_elaboracion, id_efecto),
    CONSTRAINT efecto_trat_pac_presc_fk FOREIGN KEY (ci_medico, ci_pac, id_tratamiento, f_elaboracion)
        REFERENCES oltp.prescribe (ci_medico, ci_pac, id_tratamiento, f_elaboracion),
    CONSTRAINT efecto_trat_pac_efecto_fk FOREIGN KEY (id_efecto)
        REFERENCES oltp.efecto_secundario (id_efecto)
);

-- K3: f en la PK; E1: number_ingreso; E9: es_responsable.
-- riesgo permite NULL para validar tratamiento de anomalía controlada (§8.4).
CREATE TABLE oltp.practica (
    ci_medico             BIGINT NOT NULL,
    ci_pac                BIGINT NOT NULL,
    id_intervencion       INTEGER NOT NULL,
    ci_personal_sanitario BIGINT NOT NULL,
    f                     DATE NOT NULL,
    number_ingreso        INTEGER NOT NULL,
    riesgo                VARCHAR(50),
    duracion              NUMERIC(8, 2) NOT NULL CHECK (duracion >= 0),
    gasto_equipos         NUMERIC(14, 2) NOT NULL CHECK (gasto_equipos >= 0),
    costo                 NUMERIC(14, 2) NOT NULL CHECK (costo >= 0),
    honorario_equipo      NUMERIC(14, 2) NOT NULL CHECK (honorario_equipo >= 0),
    es_responsable        BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT practica_pk PRIMARY KEY (ci_medico, ci_pac, id_intervencion, ci_personal_sanitario, f),
    CONSTRAINT practica_medico_fk FOREIGN KEY (ci_medico) REFERENCES oltp.medico (ci_medico),
    CONSTRAINT practica_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT practica_interv_fk FOREIGN KEY (id_intervencion) REFERENCES oltp.intervencion (id_intervencion),
    CONSTRAINT practica_pers_fk FOREIGN KEY (ci_personal_sanitario) REFERENCES oltp.personal_sanitario (ci_personal)
);

-- K3: f_inicio en la PK; E1: number_ingreso
CREATE TABLE oltp.ocupa (
    ci_pac                BIGINT NOT NULL,
    id_number_cama        INTEGER NOT NULL,
    f_inicio              DATE NOT NULL,
    number_ingreso        INTEGER NOT NULL,
    cantidad_dias         INTEGER NOT NULL CHECK (cantidad_dias > 0),
    dias_cubiertos_seguro INTEGER NOT NULL DEFAULT 0 CHECK (dias_cubiertos_seguro >= 0),
    costo_diario          NUMERIC(14, 2) NOT NULL CHECK (costo_diario >= 0),
    status                VARCHAR(50) NOT NULL,
    CONSTRAINT ocupa_pk PRIMARY KEY (ci_pac, id_number_cama, f_inicio),
    CONSTRAINT ocupa_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT ocupa_cama_fk FOREIGN KEY (id_number_cama) REFERENCES oltp.cama (id_number_cama)
);

-- -----------------------------------------------------------------------------
-- 6. Facturación (E2)
-- -----------------------------------------------------------------------------

CREATE TABLE oltp.factura (
    nro_factura         INTEGER NOT NULL,
    number_ingreso      INTEGER NOT NULL,
    ci_pac              BIGINT NOT NULL,
    tipo_cliente        VARCHAR(20) NOT NULL CHECK (tipo_cliente IN ('PERSONA', 'ASEGURADORA')),
    id_aseguradora      INTEGER,
    f_emision           DATE NOT NULL,
    f_vencimiento       DATE NOT NULL,
    f_envio_aseguradora DATE,
    f_aprobacion        DATE,
    f_pago              DATE,
    estado              VARCHAR(20) NOT NULL CHECK (estado IN ('EMITIDA', 'ENVIADA', 'APROBADA', 'PAGADA')),
    monto_total         NUMERIC(14, 2) NOT NULL CHECK (monto_total >= 0),
    CONSTRAINT factura_pk PRIMARY KEY (nro_factura),
    CONSTRAINT factura_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT factura_aseg_fk FOREIGN KEY (id_aseguradora) REFERENCES oltp.aseguradora (id_aseguradora),
    CONSTRAINT factura_cliente_chk CHECK (
        (tipo_cliente = 'PERSONA' AND id_aseguradora IS NULL) OR
        (tipo_cliente = 'ASEGURADORA' AND id_aseguradora IS NOT NULL)
    )
);

-- Nota K5: monto y precio_unitario no restringen >= 0 para permitir inyectar
-- la anomalía controlada de línea con monto negativo que rechaza el ETL (§8.4).
CREATE TABLE oltp.detalle_factura (
    nro_factura      INTEGER NOT NULL,
    nro_linea        INTEGER NOT NULL,
    id_tipo_servicio INTEGER NOT NULL,
    ci_pac           BIGINT NOT NULL,
    ci_medico        BIGINT NOT NULL,
    number_ingreso   INTEGER NOT NULL,
    f_servicio       DATE NOT NULL,
    id_diagn         INTEGER,
    id_tratamiento   INTEGER,
    id_intervencion  INTEGER,
    id_number_cama   INTEGER,
    cantidad         NUMERIC(10, 2) NOT NULL CHECK (cantidad > 0),
    precio_unitario  NUMERIC(14, 2) NOT NULL,
    monto            NUMERIC(14, 2) NOT NULL,
    CONSTRAINT detalle_factura_pk PRIMARY KEY (nro_factura, nro_linea),
    CONSTRAINT detalle_factura_fac_fk FOREIGN KEY (nro_factura) REFERENCES oltp.factura (nro_factura),
    CONSTRAINT detalle_factura_ts_fk FOREIGN KEY (id_tipo_servicio) REFERENCES oltp.tipo_servicio (id_tipo_servicio),
    CONSTRAINT detalle_factura_pac_fk FOREIGN KEY (ci_pac) REFERENCES oltp.pac (ci_pac),
    CONSTRAINT detalle_factura_med_fk FOREIGN KEY (ci_medico) REFERENCES oltp.medico (ci_medico),
    CONSTRAINT detalle_factura_diagn_fk FOREIGN KEY (id_diagn) REFERENCES oltp.diagn (id_diagn),
    CONSTRAINT detalle_factura_trat_fk FOREIGN KEY (id_tratamiento) REFERENCES oltp.tratamiento (id_tratamiento),
    CONSTRAINT detalle_factura_interv_fk FOREIGN KEY (id_intervencion) REFERENCES oltp.intervencion (id_intervencion),
    CONSTRAINT detalle_factura_cama_fk FOREIGN KEY (id_number_cama) REFERENCES oltp.cama (id_number_cama),
    CONSTRAINT detalle_factura_servicio_chk CHECK (
        (id_tipo_servicio = 1 AND id_diagn IS NOT NULL AND id_tratamiento IS NULL AND id_intervencion IS NULL AND id_number_cama IS NULL) OR
        (id_tipo_servicio = 2 AND id_diagn IS NULL AND id_tratamiento IS NOT NULL AND id_intervencion IS NULL AND id_number_cama IS NULL) OR
        (id_tipo_servicio = 3 AND id_diagn IS NULL AND id_tratamiento IS NULL AND id_intervencion IS NOT NULL AND id_number_cama IS NULL) OR
        (id_tipo_servicio = 4 AND id_diagn IS NULL AND id_tratamiento IS NULL AND id_intervencion IS NULL AND id_number_cama IS NOT NULL)
    )
);

-- -----------------------------------------------------------------------------
-- 7. Captura de datos de cambio — CDC por triggers (E10)
-- -----------------------------------------------------------------------------

CREATE TABLE oltp.log_cambios (
    id_cambio     BIGSERIAL PRIMARY KEY,
    tabla         TEXT NOT NULL,
    operacion     CHAR(1) NOT NULL CHECK (operacion IN ('I', 'U', 'D')),
    fila_anterior JSONB,
    fila_nueva    JSONB,
    fecha_cambio  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    usuario       TEXT NOT NULL DEFAULT current_user
);

CREATE INDEX idx_log_cambios_tabla_id ON oltp.log_cambios (tabla, id_cambio);

CREATE OR REPLACE FUNCTION oltp.fn_log_cambios()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO oltp.log_cambios (tabla, operacion, fila_anterior, fila_nueva)
        VALUES (TG_TABLE_NAME, 'I', NULL, to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO oltp.log_cambios (tabla, operacion, fila_anterior, fila_nueva)
        VALUES (TG_TABLE_NAME, 'U', to_jsonb(OLD), to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO oltp.log_cambios (tabla, operacion, fila_anterior, fila_nueva)
        VALUES (TG_TABLE_NAME, 'D', to_jsonb(OLD), NULL);
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$;

-- Instalar el trigger CDC en todas las tablas del OLTP que alimentan el DW
DO $$
DECLARE
    t TEXT;
    tablas TEXT[] := ARRAY[
        'estado', 'ciudad', 'tipo_provee', 'provee', 'especialidad', 'sx',
        'estado_civil', 'medico', 'tiene', 'area', 'medicina', 'trabaja',
        'personal_sanitario', 'diagn', 'cama', 'tratamiento', 'aplica', 'pac',
        'intervencion', 'prescribe', 'practica', 'realiza', 'ocupa',
        'aseguradora', 'tipo_servicio', 'poliza', 'efecto_secundario',
        'efecto_tratamiento_paciente', 'factura', 'detalle_factura'
    ];
BEGIN
    FOREACH t IN ARRAY tablas LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_cdc_%I AFTER INSERT OR UPDATE OR DELETE ON oltp.%I FOR EACH ROW EXECUTE FUNCTION oltp.fn_log_cambios();',
            t, t
        );
    END LOOP;
END;
$$;
