"""Generador determinista (SEED=2026) de datos de prueba para el esquema OLTP.

Lee los archivos fuente originales (copiados en 03_etl/fuentes/), construye los
catálogos clínicos y administrativos, genera transacciones coherentes para el
período 2025-12-01 a 2026-11-30, inyecta 7 anomalías controladas documentadas en
anomalias_inyectadas.csv, verifica todos los volúmenes mínimos con `assert` y
produce `01_oltp/02_datos_prueba.sql` en UTF-8.
"""

from __future__ import annotations

import csv
import datetime as dt
import random
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from faker import Faker

# Permitir importar etl.config al ejecutar como script independiente
FASE2_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FASE2_DIR / "03_etl"))

from etl import config  # noqa: E402

SEED = config.SEED
PERIODO_INICIO = dt.date(2025, 12, 1)
PERIODO_FIN = dt.date(2026, 11, 30)
FECHA_REF_SIN_FECHA_HISTORIA = dt.date(2014, 10, 13)

CATALOGOS_DIR = Path(__file__).resolve().parent / "catalogos"
ANOMALIAS_CSV = Path(__file__).resolve().parent / "anomalias_inyectadas.csv"
SALIDA_SQL = FASE2_DIR / "01_oltp" / "02_datos_prueba.sql"


def d2(val: float | int | Decimal) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sql_val(v: object) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, float):
        return f"{v:.2f}"
    if isinstance(v, dt.date):
        return f"'{v.isoformat()}'"
    s = str(v).replace("'", "''")
    return f"'{s}'"


def format_insert(table: str, cols: list[str], rows: list[tuple]) -> list[str]:
    lines = [f"-- {table} ({len(rows)} registros)"]
    cols_sql = ", ".join(cols)
    for row in rows:
        vals_sql = ", ".join(sql_val(v) for v in row)
        lines.append(f"INSERT INTO oltp.{table} ({cols_sql}) VALUES ({vals_sql});")
    lines.append("")
    return lines


def write_catalog_csv(filename: str, fieldnames: list[str], rows: list[dict]) -> None:
    CATALOGOS_DIR.mkdir(parents=True, exist_ok=True)
    path = CATALOGOS_DIR / filename
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def leer_historias_csv() -> dict[int, dict[str, str]]:
    path = config.FUENTES_DIR / "HISTORIAS_MEDICAS.csv"
    historias: dict[int, dict[str, str]] = {}
    with path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            ced = int(row["CEDULA"].strip())
            historias[ced] = {k.strip(): (v.strip() if v is not None else "") for k, v in row.items()}
    return historias


def leer_polizas_csv() -> dict[int, list[dict[str, object]]]:
    path = config.FUENTES_DIR / "POLIZAS_DE_SEGUROS.csv"
    por_pac: dict[int, list[dict[str, object]]] = {}
    with path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            ced_txt = (row.get("CEDULA") or "").strip()
            if not ced_txt:
                continue
            ced = int(ced_txt)
            emp = (row["EMPRESA"] or "").strip().upper()
            por_pac.setdefault(ced, []).append(
                {
                    "ci_pac": ced,
                    "empresa_codigo": emp,
                    "id_aseguradora": config.ASEGURADORAS_CATALOGO[emp]["id"],
                    "tipo_poliza": (row["TIPO_POLIZA"] or "").strip().upper(),
                    "hospitalizacion": (row["HOSPITALIZACION"] or "").strip().upper(),
                    "cirugia": (row["CIRUGIA"] or "").strip().upper(),
                    "examenes": (row["EXAMENES"] or "").strip().upper(),
                    "aprobada": (row["APROBADA"] or "").strip().upper(),
                }
            )
    return por_pac


def generar() -> dict[str, int]:
    rng = random.Random(SEED)
    faker = Faker("es_ES")
    Faker.seed(SEED)

    historias_csv = leer_historias_csv()
    polizas_csv = leer_polizas_csv()
    cedulas_csv = sorted(historias_csv.keys())
    assert len(cedulas_csv) == 26, f"Se esperaban 26 cédulas en CSV, encontradas {len(cedulas_csv)}"

    # 1. Estados (24 oficiales) y Ciudades (30 ciudades, cubriendo los 24 estados)
    estados_rows = [(e["id_estado"], e["nombre"]) for e in config.ESTADOS_VENEZUELA]
    write_catalog_csv(
        "estados.csv",
        ["id_estado", "nombre", "region", "capital", "lat", "lon"],
        config.ESTADOS_VENEZUELA,
    )

    ciudades_extra = [
        (25, "Puerto La Cruz", 3),
        (26, "Chacao", 16),
        (27, "Cabimas", 24),
        (28, "Puerto Ordaz", 7),
        (29, "Catia La Mar", 13),
        (30, "Carúpano", 20),
    ]
    ciudades_rows: list[tuple[int, str, int]] = [
        (int(e["id_estado"]), str(e["capital"]), int(e["id_estado"])) for e in config.ESTADOS_VENEZUELA
    ] + ciudades_extra

    # 2. Catálogos simples
    tipo_provee_rows = [
        (1, "Laboratorio Farmacéutico Nacional"),
        (2, "Importadora de Insumos Médicos"),
        (3, "Distribuidora Hospitalaria Integral"),
    ]
    provee_rows = [
        (1, "Laboratorios Vargas S.A.", "J-00021980-1", "0212-5551001", "0212-5551002", 1, 1, "Av. Principal de Los Cortijos, Caracas"),
        (2, "FarmaSalud Venezuela C.A.", "J-30112233-4", "0241-8223344", "0241-8223345", 1, 8, "Zona Industrial Norte, Valencia"),
        (3, "BioMed Importaciones C.A.", "J-30998877-5", "0212-2654411", "0212-2654412", 2, 26, "Av. Francisco de Miranda, Chacao"),
        (4, "MediGlobal Distribuidora", "J-40123456-7", "0261-7912233", "0261-7912234", 3, 24, "Av. Bella Vista, Maracaibo"),
        (5, "Insumos Clínicos Andinos", "J-31234567-8", "0274-2631122", "0274-2631123", 3, 15, "Av. Las Américas, Mérida"),
        (6, "Farmacéutica del Oriente", "J-30876543-9", "0281-2667788", "0281-2667789", 1, 25, "Av. Municipal, Puerto La Cruz"),
    ]

    # 8 especialidades -> 8 áreas
    especialidades_data = [
        (1, "Cardiología", 180.00),
        (2, "Cirugía General", 160.00),
        (3, "Medicina Interna", 120.00),
        (4, "Traumatología", 195.00),
        (5, "Neumonología", 140.00),
        (6, "Pediatría", 110.00),
        (7, "Ginecología y Obstetricia", 155.00),
        (8, "Neurología", 210.00),
    ]
    especialidad_rows = [(e[0], e[1]) for e in especialidades_data]
    write_catalog_csv(
        "especialidades.csv",
        ["id_especialidad", "descripcion", "costo_operativo_diario_cama"],
        [{"id_especialidad": e[0], "descripcion": e[1], "costo_operativo_diario_cama": e[2]} for e in especialidades_data],
    )

    sx_rows = [(1, "Masculino"), (2, "Femenino")]
    ec_rows = [(1, "Soltero"), (2, "Casado"), (3, "Divorciado"), (4, "Viudo")]

    # 3. Aseguradoras y tipos de servicio
    aseguradora_rows = [
        (int(info["id"]), cod, str(info["nombre"]), str(info["rif"]))
        for cod, info in config.ASEGURADORAS_CATALOGO.items()
    ]
    tipo_servicio_rows = [
        (1, "Diagnóstico"),
        (2, "Tratamiento"),
        (3, "Intervención"),
        (4, "Hospitalización"),
    ]

    # 4. 10 Médicos (cédulas 12500001..12500010), cubriendo las 8 especialidades
    medicos_base = [
        (12500001, 10451, "Alejandro", "Mendoza", dt.date(1975, 3, 14), dt.date(2010, 2, 1), 1, 2, 1, 1),
        (12500002, 10452, "Beatriz", "Salazar", dt.date(1978, 7, 22), dt.date(2012, 5, 15), 2, 2, 2, 16),
        # Anomalía controlada #2: espacios sobrantes y minúsculas en médico 12500003
        (12500003, 10453, "  maria   elena ", "  rodriguez  ", dt.date(1980, 11, 5), dt.date(2014, 1, 10), 2, 1, 3, 8),
        (12500004, 10454, "Carlos", "Villalobos", dt.date(1973, 6, 30), dt.date(2009, 8, 1), 1, 2, 4, 24),
        (12500005, 10455, "Daniela", "Fuentes", dt.date(1982, 9, 18), dt.date(2015, 3, 1), 2, 2, 5, 3),
        (12500006, 10456, "Eduardo", "Castillo", dt.date(1979, 1, 25), dt.date(2013, 6, 1), 1, 3, 6, 14),
        (12500007, 10457, "Fernanda", "Ríos", dt.date(1981, 4, 12), dt.date(2016, 4, 1), 2, 2, 7, 1),
        (12500008, 10458, "Gabriel", "Paredes", dt.date(1974, 12, 3), dt.date(2011, 9, 1), 1, 2, 8, 15),
        (12500009, 10459, "Héctor", "Navarro", dt.date(1984, 5, 20), dt.date(2018, 2, 1), 1, 1, 1, 5),
        (12500010, 10460, "Isabel", "Quintero", dt.date(1983, 8, 9), dt.date(2017, 7, 1), 2, 2, 2, 20),
    ]
    medico_esp_map = {m[0]: m[8] for m in medicos_base}

    # TIENE (especialidad principal + algunas secundarias)
    tiene_rows = []
    for m in medicos_base:
        ci_m, esp_p = m[0], m[8]
        exp_p = max(5, 2026 - m[5].year)
        tiene_rows.append((ci_m, esp_p, exp_p))
    # Especialidades adicionales
    tiene_extra = [
        (12500001, 3, 8),
        (12500002, 4, 6),
        (12500004, 2, 9),
        (12500005, 3, 5),
        (12500008, 3, 7),
        (12500009, 5, 4),
        (12500010, 7, 5),
    ]
    tiene_rows.extend(tiene_extra)

    # 8 Áreas (una por especialidad)
    area_rows = [
        (1, 1, 12500001, 2, 1, d2(180.00)),
        (2, 2, 12500002, 3, 1, d2(160.00)),
        (3, 3, 12500003, 1, 2, d2(120.00)),
        (4, 4, 12500004, 3, 2, d2(195.00)),
        (5, 5, 12500005, 2, 2, d2(140.00)),
        (6, 6, 12500006, 1, 1, d2(110.00)),
        (7, 7, 12500007, 4, 1, d2(155.00)),
        (8, 8, 12500008, 4, 2, d2(210.00)),
    ]
    area_costo_cama = {a[0]: a[5] for a in area_rows}

    # TRABAJA: historial inicial + cambios de área dentro del período para 3 médicos
    trabaja_rows = [
        (12500001, 1, dt.date(2010, 2, 1)),
        (12500002, 2, dt.date(2012, 5, 15)),
        (12500003, 3, dt.date(2014, 1, 10)),
        (12500004, 4, dt.date(2009, 8, 1)),
        (12500005, 5, dt.date(2015, 3, 1)),
        (12500006, 6, dt.date(2013, 6, 1)),
        (12500007, 7, dt.date(2016, 4, 1)),
        (12500008, 8, dt.date(2011, 9, 1)),
        (12500009, 1, dt.date(2018, 2, 1)),
        (12500010, 2, dt.date(2017, 7, 1)),
        # Cambios de área dentro del período (2025-12 a 2026-11) para validar vigencia en dim_area
        (12500009, 5, dt.date(2026, 5, 1)),
        (12500010, 7, dt.date(2026, 6, 15)),
        (12500005, 3, dt.date(2026, 8, 1)),
    ]

    # 10 miembros de Personal Sanitario
    personal_rows = [
        (18100001, "Rosa", "Martínez", "Enfermera Instrumentista", 2),
        (18100002, "Luis", "Hernández", "Anestesiólogo Auxiliar", 2),
        (18100003, "Carmen", "Díaz", "Enfermera Circulante", 1),
        (18100004, "Jorge", "Ramírez", "Técnico de Quirófano", 4),
        (18100005, "Patricia", "Gómez", "Enfermera Especialista", 3),
        (18100006, "Miguel", "Torres", "Instrumentista Quirúrgico", 4),
        (18100007, "Andrea", "Morales", "Enfermera de UCI", 5),
        (18100008, "Ricardo", "Sánchez", "Técnico Biomédico", 8),
        (18100009, "Sofía", "Vargas", "Enfermera Obstétrica", 7),
        (18100010, "Diego", "Cordero", "Auxiliar de Quirófano", 6),
    ]

    # 24 Camas (3 por área)
    cama_rows = []
    cama_area_map: dict[int, int] = {}
    cama_id = 101
    for area in area_rows:
        for _ in range(3):
            cama_rows.append((cama_id, area[0]))
            cama_area_map[cama_id] = area[0]
            cama_id += 1

    # 5. Medicinas (16 medicinas con precios variados)
    medicinas_data = [
        (1, "Losartán Potásico 50 mg", "Tabletas x 30", "1 tableta cada 24 horas", "Mareo leve, fatiga", 1, d2(18.50)),
        (2, "Amlodipino 5 mg", "Tabletas x 30", "1 tableta diaria", "Edema en tobillos, cefalea", 1, d2(14.00)),
        (3, "Metformina 850 mg", "Comprimidos x 30", "1 comprimido cada 12 horas", "Náuseas, malestar gástrico", 2, d2(12.75)),
        (4, "Atorvastatina 20 mg", "Tabletas x 30", "1 tableta en la noche", "Dolor muscular leve", 2, d2(24.00)),
        (5, "Amoxicilina + Ác. Clavulánico 875 mg", "Comprimidos x 14", "1 comprimido cada 12 horas", "Diarrea, erupción cutánea", 3, d2(32.50)),
        (6, "Azitromicina 500 mg", "Tabletas x 6", "1 tableta diaria por 5 días", "Malestar abdominal", 3, d2(28.00)),
        (7, "Salbutamol Inhalador 100 mcg", "Aerosol 200 dosis", "2 inhalaciones cada 8 horas", "Temblor leve, taquicardia", 4, d2(35.00)),
        (8, "Budesonida 200 mcg", "Inhalador nasal", "1 aplicación cada 12 horas", "Irritación faríngea", 4, d2(42.00)),
        (9, "Ibuprofeno 600 mg", "Comprimidos x 20", "1 comprimido cada 8 horas", "Acidez estomacal", 5, d2(9.50)),
        (10, "Omeprazol 20 mg", "Cápsulas x 28", "1 cápsula en ayunas", "Cefalea ocasional", 5, d2(11.20)),
        (11, "Ceftriaxona 1 g", "Ampolla inyectable", "1 ampolla cada 24 horas IV", "Dolor local, alergia cutánea", 3, d2(55.00)),
        (12, "Levetiracetam 500 mg", "Tabletas x 30", "1 tableta cada 12 horas", "Somnolencia, vértigo", 4, d2(68.00)),
        (13, "Clopidogrel 75 mg", "Tabletas x 28", "1 tableta diaria", "Hematomas leves", 1, d2(45.00)),
        (14, "Dexametasona 4 mg", "Ampolla inyectable", "1 ampolla cada 12 horas", "Insomnio, hiperglucemia", 6, d2(19.00)),
        (15, "Ácido Fólico 5 mg", "Tabletas x 30", "1 tableta diaria", "Rara reacción alérgica", 6, d2(7.50)),
        (16, "Acetaminofén Pediátrico 120 mg/5ml", "Jarabe 120 ml", "5 ml cada 6 horas", "Hipersensibilidad rara", 6, d2(10.80)),
    ]
    medicina_precio = {m[0]: m[6] for m in medicinas_data}
    write_catalog_csv(
        "medicinas.csv",
        ["id_medicina", "nombre", "presentacion", "posologia", "efectos_secundarios", "id_provee", "precio_unitario"],
        [
            {
                "id_medicina": m[0], "nombre": m[1], "presentacion": m[2], "posologia": m[3],
                "efectos_secundarios": m[4], "id_provee": m[5], "precio_unitario": str(m[6]),
            }
            for m in medicinas_data
        ],
    )

    # 6. Diagnósticos (16 diagnósticos: 2 por especialidad, con costo y costo_operativo reales)
    # Afinamos costos para que algunas especialidades (Traumatología y Neurología) tengan relación ingreso/egreso < 1
    diagn_data = [
        (1, "Imagenología", "Ecocardiograma Doppler", "Evaluación ecocardiográfica transtorácica completa", d2(420.00), d2(210.00), 1),
        (2, "Electrofisiología", "Electrocardiograma de Esfuerzo", "Prueba ergométrica monitorizada de 12 derivaciones", d2(310.00), d2(145.00), 1),
        (3, "Imagenología", "Tomografía Abdominal Contrastada", "Estudio tomográfico preoperatorio de abdomen", d2(580.00), d2(320.00), 2),
        (4, "Laboratorio", "Perfil Preoperatorio Integral", "Hematología, coagulación y química sanguínea", d2(220.00), d2(95.00), 2),
        (5, "Laboratorio", "Panel Metabólico y Lipídico", "Evaluación de glucemia, HbA1c y perfil lipídico", d2(190.00), d2(85.00), 3),
        (6, "Clínico", "Evaluación Integral de Hipertensión", "Monitoreo ambulatorio de presión arterial 24h", d2(260.00), d2(130.00), 3),
        (7, "Imagenología", "Resonancia Magnética Articular", "Estudio de alta resolución de ligamentos y cartílago", d2(480.00), d2(560.00), 4),  # egreso > ingreso
        (8, "Imagenología", "Radiografía Digital Osteoarticular", "Proyecciones múltiples de extremidades", d2(170.00), d2(195.00), 4),  # egreso > ingreso
        (9, "Funcional", "Espirometría con Broncodilatador", "Evaluación de capacidad pulmonar y obstrucción aérea", d2(240.00), d2(115.00), 5),
        (10, "Imagenología", "Radiografía de Tórax PA y Lateral", "Evaluación parenquimatosa y pleural", d2(195.00), d2(90.00), 5),
        (11, "Laboratorio", "Panel Infeccioso Pediátrico", "Descarte viral y bacteriano en población infantil", d2(165.00), d2(75.00), 6),
        (12, "Clínico", "Evaluación de Crecimiento y Desarrollo", "Valoración antropométrica y nutricional completa", d2(140.00), d2(60.00), 6),
        (13, "Imagenología", "Ultrasonido Obstétrico Morfológico", "Evaluación ecográfica fetal de detalle", d2(330.00), d2(150.00), 7),
        (14, "Laboratorio", "Citología y Perfil Hormonal", "Tamizaje ginecológico preventivo", d2(210.00), d2(95.00), 7),
        (15, "Imagenología", "Resonancia Magnética Cerebral", "Neuroimagen estructural con contraste", d2(520.00), d2(640.00), 8),  # egreso > ingreso
        (16, "Electrofisiología", "Electroencefalograma Digital", "Registro de actividad eléctrica cerebral", d2(290.00), d2(330.00), 8),  # egreso > ingreso
    ]
    diagn_rows = [(d[0], d[1], d[2], d[3], d[4], d[5]) for d in diagn_data]
    diagn_por_esp: dict[int, list[tuple]] = {}
    for d in diagn_data:
        diagn_por_esp.setdefault(d[6], []).append(d)
    write_catalog_csv(
        "diagnosticos.csv",
        ["id_diagn", "tipo", "nombre", "descripcion", "costo", "costo_operativo"],
        [
            {"id_diagn": d[0], "tipo": d[1], "nombre": d[2], "descripcion": d[3], "costo": str(d[4]), "costo_operativo": str(d[5])}
            for d in diagn_rows
        ],
    )

    # 7. Tratamientos (10 tratamientos, cada uno con 1 a 4 medicinas en APLICA)
    tratamientos_data = [
        (1, "Control Antihipertensivo Combinado", d2(720.00), [(1, 14, Decimal("1.00")), (2, 14, Decimal("1.00")), (13, 14, Decimal("1.00"))]),
        (2, "Manejo Metabólico Integral", d2(640.00), [(3, 15, Decimal("2.00")), (4, 15, Decimal("1.00"))]),
        (3, "Terapia Antibiótica Ambulatoria", d2(580.00), [(5, 7, Decimal("2.00")), (10, 7, Decimal("1.00"))]),
        (4, "Protocolo Respiratorio Agudo", d2(890.00), [(7, 10, Decimal("2.00")), (8, 10, Decimal("2.00")), (6, 5, Decimal("1.00")), (14, 5, Decimal("1.00"))]),
        (5, "Analgesia y Protección Gástrica", d2(350.00), [(9, 7, Decimal("3.00")), (10, 7, Decimal("1.00"))]),
        (6, "Antibioticoterapia Parenteral Intensiva", d2(1150.00), [(11, 7, Decimal("1.00")), (14, 5, Decimal("2.00")), (10, 7, Decimal("1.00"))]),
        (7, "Control Neurológico Anticonvulsivo", d2(980.00), [(12, 14, Decimal("2.00"))]),  # 1 medicina
        (8, "Soporte Prenatal y Vitamínico", d2(310.00), [(15, 20, Decimal("1.00")), (10, 10, Decimal("1.00"))]),
        (9, "Manejo Febril Pediátrico", d2(290.00), [(16, 5, Decimal("4.00")), (5, 7, Decimal("1.00"))]),
        (10, "Prevención Cardiovascular Secundaria", d2(950.00), [(1, 15, Decimal("1.00")), (4, 15, Decimal("1.00")), (13, 15, Decimal("1.00")), (10, 15, Decimal("1.00"))]),
    ]
    tratamiento_rows = [(t[0], t[1], t[2]) for t in tratamientos_data]
    tratamiento_map = {t[0]: t for t in tratamientos_data}

    aplica_rows = []
    for t in tratamientos_data:
        tid = t[0]
        for mid, dias_p, dosis in t[3]:
            f_ini = dt.date(2025, 1, 1)
            f_fin = f_ini + dt.timedelta(days=dias_p)
            aplica_rows.append((mid, tid, dias_p, f_ini, f_fin, dosis))

    write_catalog_csv(
        "tratamientos.csv",
        ["id_tratamiento", "descripcion", "costo"],
        [{"id_tratamiento": t[0], "descripcion": t[1], "costo": str(t[2])} for t in tratamiento_rows],
    )

    # 8. Efectos secundarios (8 efectos)
    efectos_rows = [
        (1, "Cefalea leve", "LEVE"),
        (2, "Malestar gastrointestinal", "LEVE"),
        (3, "Somnolencia persistente", "MODERADO"),
        (4, "Erupción cutánea alérgica", "MODERADO"),
        (5, "Hipotensión ortostática", "MODERADO"),
        (6, "Taquicardia transitoria", "MODERADO"),
        (7, "Reacción anafilactoide", "GRAVE"),
        (8, "Alteración hepática leve", "GRAVE"),
    ]
    write_catalog_csv(
        "efectos_secundarios.csv",
        ["id_efecto", "descripcion", "gravedad"],
        [{"id_efecto": e[0], "descripcion": e[1], "gravedad": e[2]} for e in efectos_rows],
    )

    # 9. Intervenciones (10 intervenciones con costos base por nivel de riesgo)
    intervenciones_data = [
        (1, "Angioplastia Coronaria Percutánea", "Cardiovascular", 1),
        (2, "Colecistectomía Laparoscópica", "Cirugía Abdominal", 2),
        (3, "Apendicectomía de Urgencia", "Cirugía Abdominal", 2),
        (4, "Artroscopia de Rodilla", "Ortopédica", 4),
        (5, "Osteosíntesis de Fractura Femoral", "Ortopédica", 4),
        (6, "Toracoscopia Diagnóstica y Terapéutica", "Torácica", 5),
        (7, "Cesárea Segmentaria", "Obstétrica", 7),
        (8, "Histerectomía Laparoscópica", "Ginecológica", 7),
        (9, "Craneotomía Descompresiva", "Neurocirugía", 8),
        (10, "Herniorrafia Inguinal", "Cirugía Ambulatoria", 2),
    ]
    intervencion_rows = [(i[0], i[1], i[2]) for i in intervenciones_data]
    write_catalog_csv(
        "intervenciones.csv",
        ["id_intervencion", "descripcion", "tipo"],
        [{"id_intervencion": i[0], "descripcion": i[1], "tipo": i[2]} for i in intervencion_rows],
    )

    # 10. Pacientes: 26 del CSV + 9 nuevos = 35
    # Asegurar pacientes en los 7 estados de EPIDEMIOLOGIA.txt:
    # Amazonas(2), Anzoátegui(3), Apure(4), La Guaira(13), Sucre(20), Yaracuy(23), Zulia(24)
    ciudades_epi = [2, 3, 4, 13, 20, 23, 24]
    otras_ciudades = [1, 5, 6, 7, 8, 14, 15, 16, 17, 18, 21, 25, 26, 27, 29, 30]

    pac_rows = []
    for idx, ced in enumerate(cedulas_csv):
        h = historias_csv[ced]
        edad_csv = int(h["EDAD"])
        fecha_txt = h.get("FECHA", "")
        if fecha_txt:
            d_ref = dt.datetime.strptime(fecha_txt, "%d/%m/%Y").date()
        else:
            d_ref = FECHA_REF_SIN_FECHA_HISTORIA
        # Calcular f_nacimiento coherente con EDAD exacta en d_ref
        dias_extra = rng.randint(15, 300)
        anio_nac = d_ref.year - edad_csv
        try:
            f_base = d_ref.replace(year=anio_nac)
        except ValueError:
            f_base = dt.date(anio_nac, d_ref.month, 28)
        f_nac = f_base - dt.timedelta(days=dias_extra)
        # Verificar edad exacta en d_ref
        edad_calc = d_ref.year - f_nac.year - ((d_ref.month, d_ref.day) < (f_nac.month, f_nac.day))
        if edad_calc != edad_csv:
            f_nac = f_nac.replace(year=f_nac.year + (edad_calc - edad_csv))

        id_sx = 1 if idx % 2 == 0 else 2
        nombre = faker.first_name_male() if id_sx == 1 else faker.first_name_female()
        apellido = f"{faker.last_name()} {faker.last_name()}"
        id_ec = rng.choice([1, 2, 2, 3, 4])
        # Garantizar al menos 2 pacientes en cada uno de los 7 estados epidemiológicos
        if idx < 14:
            id_ciudad = ciudades_epi[idx % 7]
        else:
            id_ciudad = rng.choice(ciudades_epi + otras_ciudades)

        pac_rows.append(
            (ced, nombre, apellido, f_nac, h["TIPO_SANGRE"], "Venezolana", id_ec, id_sx, id_ciudad)
        )

    # 9 pacientes nuevos (25410001..25410009)
    nuevos_pac_ceds = [25410001 + i for i in range(9)]
    tipos_sangre_lista = ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"]
    for idx, ced in enumerate(nuevos_pac_ceds):
        id_sx = 1 if idx % 2 == 0 else 2
        if ced == 25410001:
            # Anomalía controlada #1: espacios sobrantes y minúsculas
            nombre = "  carlos   alberto  "
            apellido = "perez   gomez "
        else:
            nombre = faker.first_name_male() if id_sx == 1 else faker.first_name_female()
            apellido = f"{faker.last_name()} {faker.last_name()}"
        f_nac = dt.date(rng.randint(1965, 2005), rng.randint(1, 12), rng.randint(1, 28))
        ts = rng.choice(tipos_sangre_lista)
        nac = "Venezolana" if idx < 8 else "Colombiana"
        id_ec = rng.choice([1, 2, 3])
        id_ciudad = ciudades_epi[idx % 7] if idx < 7 else rng.choice(otras_ciudades)
        pac_rows.append((ced, nombre, apellido, f_nac, ts, nac, id_ec, id_sx, id_ciudad))

    todos_pacs = [p[0] for p in pac_rows]
    assert len(todos_pacs) == 35

    # 11. Pólizas OLTP (E3): para 4 de los 9 pacientes nuevos (NO duplicar las del CSV)
    poliza_oltp_rows = [
        (1, 25410001, 1, "PRINCIPAL", "SI", "SI", "SI", "NO", "SI", "SI", "SI", d2(80000), "SI"),
        (2, 25410001, 4, "SECUNDARIA", "NO", "SI", "NO", "NO", "SI", "SI", "NO", d2(40000), "SI"),
        (3, 25410002, 5, "PRINCIPAL", "SI", "SI", "SI", "SI", "SI", "SI", "SI", d2(95000), "SI"),
        (4, 25410003, 6, "PRINCIPAL", "SI", "NO", "SI", "NO", "SI", "SI", "SI", d2(60000), "SI"),
        (5, 25410004, 2, "SECUNDARIA", "NO", "SI", "NO", "NO", "NO", "SI", "NO", d2(35000), "NO"),
    ]

    # Mapa combinado de pólizas (CSV + OLTP) SOLO para gobernar la lógica de facturación (§8.2)
    polizas_por_pac: dict[int, list[dict[str, object]]] = {k: list(v) for k, v in polizas_csv.items()}
    for p in poliza_oltp_rows:
        polizas_por_pac.setdefault(p[1], []).append(
            {
                "ci_pac": p[1],
                "id_aseguradora": p[2],
                "tipo_poliza": p[3],
                "hospitalizacion": p[5],
                "cirugia": p[6],
                "examenes": p[9],
                "aprobada": p[12],
            }
        )

    def buscar_aseguradora_cobertura(ci_pac: int, campo_cobertura: str) -> int | None:
        """Retorna id_aseguradora si el paciente tiene póliza aprobada='SI' y cobertura='SI'."""
        pols = polizas_por_pac.get(ci_pac, [])
        # Priorizar PRINCIPAL sobre SECUNDARIA
        pols_ord = sorted(pols, key=lambda x: 0 if x["tipo_poliza"] == "PRINCIPAL" else 1)
        for pol in pols_ord:
            if pol["aprobada"] == "SI" and pol[campo_cobertura] == "SI":
                return int(pol["id_aseguradora"])
        return None

    # Helper para fechas aleatorias en 2025-12-01..2026-11-30
    total_dias = (PERIODO_FIN - PERIODO_INICIO).days

    def fecha_aleatoria(min_offset: int = 0, max_offset: int | None = None) -> dt.date:
        hi = total_dias if max_offset is None else min(max_offset, total_dias)
        return PERIODO_INICIO + dt.timedelta(days=rng.randint(min_offset, hi))

    # 12. Generar ingresos y servicios clínicos coherentes
    # Cada ingreso (number_ingreso) pertenece a un paciente y agrupa servicios del mismo episodio
    realiza_rows: list[tuple] = []
    realiza_keys: set[tuple] = set()
    prescribe_rows: list[tuple] = []
    prescribe_keys: set[tuple] = set()
    efecto_pac_rows: list[tuple] = []
    efecto_pac_keys: set[tuple] = set()
    practica_rows: list[tuple] = []
    practica_keys: set[tuple] = set()
    ocupa_rows: list[tuple] = []
    ocupa_keys: set[tuple] = set()

    # Líneas candidatas a facturar: agrupadas por (number_ingreso, tipo_cliente, id_aseguradora)
    lineas_por_grupo: dict[tuple[int, str, int | None], list[dict]] = {}

    def add_linea(
        ingreso: int,
        ci_pac: int,
        ci_med: int,
        tipo_srv: int,
        f_srv: dt.date,
        tipo_cliente: str,
        id_aseg: int | None,
        cantidad: Decimal,
        precio_unit: Decimal,
        monto: Decimal,
        id_diagn: int | None = None,
        id_trat: int | None = None,
        id_interv: int | None = None,
        id_cama: int | None = None,
    ) -> None:
        key = (ingreso, tipo_cliente, id_aseg)
        lineas_por_grupo.setdefault(key, []).append(
            {
                "id_tipo_servicio": tipo_srv,
                "ci_pac": ci_pac,
                "ci_medico": ci_med,
                "number_ingreso": ingreso,
                "f_servicio": f_srv,
                "id_diagn": id_diagn,
                "id_tratamiento": id_trat,
                "id_intervencion": id_interv,
                "id_number_cama": id_cama,
                "cantidad": cantidad,
                "precio_unitario": precio_unit,
                "monto": monto,
            }
        )

    medicos_por_esp: dict[int, list[int]] = {}
    for m in medicos_base:
        medicos_por_esp.setdefault(m[8], []).append(m[0])
    todos_medicos = [m[0] for m in medicos_base]
    todos_personal = [p[0] for p in personal_rows]

    ingreso_seq = 10001
    anomalias_doc: list[dict[str, str]] = [
        {
            "tabla": "pac",
            "clave": "ci_pac=25410001",
            "anomalia": "Nombre y apellido con espacios sobrantes y en minúsculas ('  carlos   alberto  ', 'perez   gomez ')",
            "tratamiento_esperado": "Corregido (TRIM, espacios colapsados, Title Case) y registrado en etl.calidad_log",
        },
        {
            "tabla": "medico",
            "clave": "ci_medico=12500003",
            "anomalia": "Nombre y apellido con espacios sobrantes y en minúsculas ('  maria   elena ', '  rodriguez  ')",
            "tratamiento_esperado": "Corregido (TRIM, espacios colapsados, Title Case) y registrado en etl.calidad_log",
        },
    ]

    # A) 180 Diagnósticos (repartidos en las 8 especialidades y los 12 meses)
    for i in range(180):
        esp = (i % 8) + 1
        ci_med = rng.choice(medicos_por_esp[esp])
        ci_pac = todos_pacs[i % len(todos_pacs)] if i < 70 else rng.choice(todos_pacs)
        diag = rng.choice(diagn_por_esp[esp])
        f_elab = fecha_aleatoria()
        while (ci_med, ci_pac, diag[0], f_elab) in realiza_keys:
            f_elab = fecha_aleatoria()
        realiza_keys.add((ci_med, ci_pac, diag[0], f_elab))

        ing = ingreso_seq
        ingreso_seq += 1
        realiza_rows.append((ci_med, ci_pac, diag[0], ing, f_elab))

        id_aseg = buscar_aseguradora_cobertura(ci_pac, "examenes")
        tipo_cli = "ASEGURADORA" if id_aseg is not None else "PERSONA"
        add_linea(
            ingreso=ing, ci_pac=ci_pac, ci_med=ci_med, tipo_srv=1, f_srv=f_elab,
            tipo_cliente=tipo_cli, id_aseg=id_aseg, cantidad=d2(1),
            precio_unit=diag[4], monto=diag[4], id_diagn=diag[0],
        )

    # B) 145 Prescripciones válidas (tratamiento SIEMPRE va a PERSONA según §8.2)
    for i in range(145):
        ci_med = todos_medicos[i % len(todos_medicos)]
        ci_pac = todos_pacs[i % len(todos_pacs)] if i < 70 else rng.choice(todos_pacs)
        tid = (i % len(tratamientos_data)) + 1
        trat = tratamiento_map[tid]
        f_elab = fecha_aleatoria()
        while (ci_med, ci_pac, tid, f_elab) in prescribe_keys:
            f_elab = fecha_aleatoria()
        prescribe_keys.add((ci_med, ci_pac, tid, f_elab))

        cant_dias = rng.choice([5, 7, 10, 14, 15, 21])
        f_ini = f_elab + dt.timedelta(days=rng.randint(0, 2))
        f_fin = f_ini + dt.timedelta(days=cant_dias)
        ing = ingreso_seq
        ingreso_seq += 1
        prescribe_rows.append((ci_med, ci_pac, tid, ing, f_elab, f_ini, f_fin, cant_dias))

        # Efectos secundarios registrados en ~38% de las prescripciones (>= 50 registros)
        if i < 55:
            n_ef = 1 if i % 3 != 0 else 2
            efs = rng.sample([e[0] for e in efectos_rows], k=n_ef)
            for ef_id in efs:
                f_reg = f_ini + dt.timedelta(days=min(cant_dias, rng.randint(1, 5)))
                ef_key = (ci_med, ci_pac, tid, f_elab, ef_id)
                if ef_key not in efecto_pac_keys:
                    efecto_pac_keys.add(ef_key)
                    efecto_pac_rows.append((ci_med, ci_pac, tid, f_elab, ef_id, f_reg))

        add_linea(
            ingreso=ing, ci_pac=ci_pac, ci_med=ci_med, tipo_srv=2, f_srv=f_elab,
            tipo_cliente="PERSONA", id_aseg=None, cantidad=d2(1),
            precio_unit=trat[2], monto=trat[2], id_trat=tid,
        )

    # Anomalías controladas #3 y #4: 2 prescripciones con f_fin < f_inicio (rechazadas por ETL)
    for idx_a, (f_e, f_i, f_f, cd) in enumerate(
        [
            (dt.date(2026, 4, 14), dt.date(2026, 4, 15), dt.date(2026, 4, 10), -5),
            (dt.date(2026, 8, 19), dt.date(2026, 8, 20), dt.date(2026, 8, 18), -2),
        ],
        start=1,
    ):
        ci_m = 12500001 + idx_a
        ci_p = 20364201 + idx_a
        tid = idx_a
        while (ci_m, ci_p, tid, f_e) in prescribe_keys:
            f_e = f_e + dt.timedelta(days=1)
        prescribe_keys.add((ci_m, ci_p, tid, f_e))
        ing = ingreso_seq
        ingreso_seq += 1
        prescribe_rows.append((ci_m, ci_p, tid, ing, f_e, f_i, f_f, cd))
        anomalias_doc.append(
            {
                "tabla": "prescribe",
                "clave": f"ci_medico={ci_m}|ci_pac={ci_p}|id_tratamiento={tid}|f_elaboracion={f_e.isoformat()}",
                "anomalia": f"Fecha fin ({f_f.isoformat()}) anterior a fecha inicio ({f_i.isoformat()})",
                "tratamiento_esperado": "Rechazado por regla f_fin >= f_inicio y registrado en etl.rechazos",
            }
        )

    # C) 68 Episodios de Intervención Quirúrgica (PRACTICA)
    # Aseguramos todos los niveles de riesgo (BAJO, MEDIO, ALTO), con costos y duraciones crecientes
    riesgos_cfg = {
        "BAJO": {"costo": (1800, 2600), "dur": (1.0, 2.2), "gasto_pct": (0.28, 0.36), "hon_pct": (0.22, 0.28)},
        "MEDIO": {"costo": (3400, 4800), "dur": (2.5, 4.0), "gasto_pct": (0.34, 0.42), "hon_pct": (0.26, 0.34)},
        "ALTO": {"costo": (6200, 8800), "dur": (4.5, 7.5), "gasto_pct": (0.40, 0.50), "hon_pct": (0.30, 0.40)},
    }
    niveles = ["BAJO", "MEDIO", "ALTO"]

    episodios_unicos: set[tuple] = set()
    for i in range(68):
        interv = intervenciones_data[i % len(intervenciones_data)]
        id_interv, esp_interv = interv[0], interv[3]
        ci_med_resp = rng.choice(medicos_por_esp[esp_interv])
        # Asegurar buena cobertura de pacientes con pólizas de todas las aseguradoras
        ci_pac = todos_pacs[i % len(todos_pacs)] if i < 35 else rng.choice(todos_pacs)
        f_int = fecha_aleatoria()
        ing = ingreso_seq
        ingreso_seq += 1
        while (ci_pac, id_interv, f_int, ing) in episodios_unicos:
            f_int = fecha_aleatoria()
        episodios_unicos.add((ci_pac, id_interv, f_int, ing))

        riesgo = niveles[i % 3]
        cfg = riesgos_cfg[riesgo]
        costo = d2(rng.uniform(*cfg["costo"]))
        duracion = d2(rng.uniform(*cfg["dur"]))

        # Para Traumatología (4) y Neurología (8), hacer egresos > ingreso para ilustrar rentabilidad < 1
        if esp_interv in (4, 8):
            gasto_eq = d2(float(costo) * rng.uniform(0.62, 0.72))
            hon_eq = d2(float(costo) * rng.uniform(0.42, 0.52))
        else:
            gasto_eq = d2(float(costo) * rng.uniform(*cfg["gasto_pct"]))
            hon_eq = d2(float(costo) * rng.uniform(*cfg["hon_pct"]))

        # Anomalía controlada #5 (episodio i==10): riesgo NULL
        riesgo_val: str | None = riesgo
        if i == 10:
            riesgo_val = None
            anomalias_doc.append(
                {
                    "tabla": "practica",
                    "clave": f"ci_pac={ci_pac}|id_intervencion={id_interv}|f={f_int.isoformat()}|ingreso={ing}",
                    "anomalia": "PRACTICA.riesgo es NULL",
                    "tratamiento_esperado": "Corregido a 'Desconocido' y registrado en etl.calidad_log",
                }
            )

        # Equipo: 1-3 médicos (1 responsable) y 1-3 personal sanitario
        n_meds = 2 if i == 20 else rng.choice([1, 2, 2, 3])
        n_pers = 2 if i == 20 else rng.choice([1, 2, 2, 3])
        otros_meds = [m for m in todos_medicos if m != ci_med_resp]
        equipo_meds = [ci_med_resp] + rng.sample(otros_meds, k=n_meds - 1)
        equipo_pers = rng.sample(todos_personal, k=n_pers)

        n_filas = max(len(equipo_meds), len(equipo_pers))
        for k in range(n_filas):
            cm = equipo_meds[k % len(equipo_meds)]
            cp = equipo_pers[k % len(equipo_pers)]
            es_resp = (k == 0)
            c_row, dur_row, g_row, h_row = costo, duracion, gasto_eq, hon_eq

            # Anomalía controlada #6 (episodio i==20, fila asistente k==1): medidas inconsistentes
            if i == 20 and k == 1:
                c_row = costo + d2(450.00)
                dur_row = duracion + d2(1.50)
                anomalias_doc.append(
                    {
                        "tabla": "practica",
                        "clave": f"ci_pac={ci_pac}|id_intervencion={id_interv}|f={f_int.isoformat()}|ingreso={ing}",
                        "anomalia": f"Fila asistente (ci_medico={cm}) con costo={c_row} y duracion={dur_row} distintos a la fila responsable ({costo}, {duracion})",
                        "tratamiento_esperado": "Corregido tomando las medidas de la fila es_responsable=TRUE y registrado en etl.calidad_log",
                    }
                )

            pk = (cm, ci_pac, id_interv, cp, f_int)
            if pk not in practica_keys:
                practica_keys.add(pk)
                practica_rows.append(
                    (cm, ci_pac, id_interv, cp, f_int, ing, riesgo_val, dur_row, g_row, c_row, h_row, es_resp)
                )

        # Facturación de la intervención (cobertura CIRUGIA)
        id_aseg = buscar_aseguradora_cobertura(ci_pac, "cirugia")
        tipo_cli = "ASEGURADORA" if id_aseg is not None else "PERSONA"
        add_linea(
            ingreso=ing, ci_pac=ci_pac, ci_med=ci_med_resp, tipo_srv=3, f_srv=f_int,
            tipo_cliente=tipo_cli, id_aseg=id_aseg, cantidad=d2(1),
            precio_unit=costo, monto=costo, id_interv=id_interv,
        )

    # D) 56 Ocupaciones de cama (OCUPA) -> Hospitalización
    for i in range(56):
        ci_pac = todos_pacs[i % len(todos_pacs)] if i < 35 else rng.choice(todos_pacs)
        id_cama = cama_rows[i % len(cama_rows)][0]
        id_area = cama_area_map[id_cama]
        # Médico asociado al área (el encargado del área)
        ci_med = next(a[2] for a in area_rows if a[0] == id_area)
        f_ini = fecha_aleatoria(max_offset=total_dias - 10)
        while (ci_pac, id_cama, f_ini) in ocupa_keys:
            f_ini = fecha_aleatoria(max_offset=total_dias - 10)
        ocupa_keys.add((ci_pac, id_cama, f_ini))

        cant_dias = rng.randint(2, 9)
        id_aseg = buscar_aseguradora_cobertura(ci_pac, "hospitalizacion")
        if id_aseg is not None:
            dias_seg = rng.randint(1, cant_dias)
        else:
            dias_seg = 0

        costo_op_cama = area_costo_cama[id_area]
        # Traumatología (4) y Neurología (8) tarifa ligeramente menor al costo operativo
        mult = Decimal("0.88") if id_area in (4, 8) else Decimal("1.65")
        costo_diario = d2(costo_op_cama * mult)
        status = "ALTA" if f_ini + dt.timedelta(days=cant_dias) <= PERIODO_FIN else "OCUPADA"
        ing = ingreso_seq
        ingreso_seq += 1

        ocupa_rows.append((ci_pac, id_cama, f_ini, ing, cant_dias, dias_seg, costo_diario, status))

        # §7.4: días cubiertos por seguro van a la aseguradora, el resto al paciente
        if dias_seg > 0 and id_aseg is not None:
            add_linea(
                ingreso=ing, ci_pac=ci_pac, ci_med=ci_med, tipo_srv=4, f_srv=f_ini,
                tipo_cliente="ASEGURADORA", id_aseg=id_aseg, cantidad=d2(dias_seg),
                precio_unit=costo_diario, monto=d2(costo_diario * dias_seg), id_cama=id_cama,
            )
        dias_pac = cant_dias - dias_seg
        if dias_pac > 0:
            add_linea(
                ingreso=ing, ci_pac=ci_pac, ci_med=ci_med, tipo_srv=4, f_srv=f_ini,
                tipo_cliente="PERSONA", id_aseg=None, cantidad=d2(dias_pac),
                precio_unit=costo_diario, monto=d2(costo_diario * dias_pac), id_cama=id_cama,
            )

    # 13. Construir FACTURA y DETALLE_FACTURA desde los grupos de líneas
    factura_rows: list[tuple] = []
    detalle_rows: list[tuple] = []
    nro_factura = 500001

    grupos_ordenados = sorted(lineas_por_grupo.items(), key=lambda x: (x[0][0], x[0][1], x[0][2] or 0))
    anomalia_neg_inyectada = False

    for idx_g, ((ing, tipo_cli, id_aseg), lineas) in enumerate(grupos_ordenados):
        ci_pac = lineas[0]["ci_pac"]
        f_emision = max(l["f_servicio"] for l in lineas)
        f_vencimiento = f_emision + dt.timedelta(days=30)

        # Inyectar anomalía controlada #7: una línea con monto negativo en una factura con monto suficiente
        if not anomalia_neg_inyectada and tipo_cli == "PERSONA" and sum(l["monto"] for l in lineas) >= d2(400):
            primera = lineas[0]
            lineas.append(
                {
                    "id_tipo_servicio": 1,
                    "ci_pac": ci_pac,
                    "ci_medico": primera["ci_medico"],
                    "number_ingreso": ing,
                    "f_servicio": primera["f_servicio"],
                    "id_diagn": 5,
                    "id_tratamiento": None,
                    "id_intervencion": None,
                    "id_number_cama": None,
                    "cantidad": d2(1),
                    "precio_unitario": d2(-150.00),
                    "monto": d2(-150.00),
                }
            )
            anomalia_neg_inyectada = True
            anomalias_doc.append(
                {
                    "tabla": "detalle_factura",
                    "clave": f"nro_factura={nro_factura}|nro_linea={len(lineas)}",
                    "anomalia": "Línea de factura con monto negativo (-150.00)",
                    "tratamiento_esperado": "Rechazada por regla monto >= 0 y registrada en etl.rechazos",
                }
            )

        monto_total = sum((l["monto"] for l in lineas), d2(0))

        # Determinar estado e hitos coherentes (~60% pagadas; pendientes > 60 días en ambos tipos)
        dias_hasta_corte = (PERIODO_FIN - f_emision).days
        r_estado = rng.random()
        f_envio: dt.date | None = None
        f_aprob: dt.date | None = None
        f_pago: dt.date | None = None

        # Forzar al menos algunas pendientes con antigüedad > 60 días en ambos tipos
        es_pendiente_vieja = dias_hasta_corte > 65 and (idx_g % 5 == 0)

        if tipo_cli == "PERSONA":
            if (not es_pendiente_vieja) and r_estado < 0.62:
                estado = "PAGADA"
                f_pago = min(PERIODO_FIN, f_emision + dt.timedelta(days=rng.randint(1, 45)))
            else:
                estado = "EMITIDA"
        else:
            # ASEGURADORA: 4 posibles estados (EMITIDA, ENVIADA, APROBADA, PAGADA)
            if (not es_pendiente_vieja) and r_estado < 0.58:
                estado = "PAGADA"
                f_envio = min(PERIODO_FIN, f_emision + dt.timedelta(days=rng.randint(1, 7)))
                f_aprob = min(PERIODO_FIN, f_envio + dt.timedelta(days=rng.randint(2, 15)))
                f_pago = min(PERIODO_FIN, f_aprob + dt.timedelta(days=rng.randint(3, 25)))
            elif r_estado < 0.74:
                estado = "APROBADA"
                f_envio = min(PERIODO_FIN, f_emision + dt.timedelta(days=rng.randint(1, 7)))
                f_aprob = min(PERIODO_FIN, f_envio + dt.timedelta(days=rng.randint(2, 15)))
            elif r_estado < 0.88:
                estado = "ENVIADA"
                f_envio = min(PERIODO_FIN, f_emision + dt.timedelta(days=rng.randint(1, 7)))
            else:
                estado = "EMITIDA"

        factura_rows.append(
            (
                nro_factura, ing, ci_pac, tipo_cli, id_aseg, f_emision, f_vencimiento,
                f_envio, f_aprob, f_pago, estado, monto_total,
            )
        )

        for n_lin, l in enumerate(lineas, start=1):
            detalle_rows.append(
                (
                    nro_factura, n_lin, l["id_tipo_servicio"], l["ci_pac"], l["ci_medico"],
                    l["number_ingreso"], l["f_servicio"], l["id_diagn"], l["id_tratamiento"],
                    l["id_intervencion"], l["id_number_cama"], l["cantidad"], l["precio_unitario"], l["monto"],
                )
            )

        nro_factura += 1

    # 14. Verificaciones obligatorias con assert (§8.1)
    assert len(pac_rows) >= 35, f"Pacientes insuficientes: {len(pac_rows)}"
    assert set(cedulas_csv).issubset({p[0] for p in pac_rows}), "Faltan cédulas de los CSV en PAC"
    assert len(medicos_base) >= 10, f"Médicos insuficientes: {len(medicos_base)}"
    assert len(area_rows) == len(especialidad_rows) == 8, "Debe haber 1 área por especialidad (8)"
    assert len(personal_rows) >= 10, f"Personal sanitario insuficiente: {len(personal_rows)}"
    assert len(cama_rows) >= 24, f"Camas insuficientes: {len(cama_rows)}"
    assert len(realiza_rows) >= 150, f"Diagnósticos insuficientes: {len(realiza_rows)}"
    assert len(prescribe_rows) >= 130, f"Prescripciones insuficientes: {len(prescribe_rows)}"
    assert len(episodios_unicos) >= 60, f"Episodios quirúrgicos insuficientes: {len(episodios_unicos)}"
    assert len(ocupa_rows) >= 50, f"Ocupaciones insuficientes: {len(ocupa_rows)}"
    assert len(efecto_pac_rows) >= 40, f"Efectos secundarios insuficientes: {len(efecto_pac_rows)}"
    assert len(factura_rows) >= 220, f"Facturas insuficientes: {len(factura_rows)}"

    pagadas = sum(1 for f in factura_rows if f[10] == "PAGADA")
    pend_p_60 = sum(1 for f in factura_rows if f[10] != "PAGADA" and f[3] == "PERSONA" and (PERIODO_FIN - f[5]).days > 60)
    pend_a_60 = sum(1 for f in factura_rows if f[10] != "PAGADA" and f[3] == "ASEGURADORA" and (PERIODO_FIN - f[5]).days > 60)
    assert pagadas > 0, "Debe haber facturas pagadas"
    assert pend_p_60 >= 5, f"Pendientes > 60 días PERSONA insuficientes: {pend_p_60}"
    assert pend_a_60 >= 5, f"Pendientes > 60 días ASEGURADORA insuficientes: {pend_a_60}"
    assert 5 <= len(anomalias_doc) <= 8, f"Anomalías fuera de rango 5-8: {len(anomalias_doc)}"

    # Guardar anomalias_inyectadas.csv
    with ANOMALIAS_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["tabla", "clave", "anomalia", "tratamiento_esperado"])
        w.writeheader()
        w.writerows(anomalias_doc)

    # 15. Escribir 01_oltp/02_datos_prueba.sql ordenado por dependencias FK
    sql_lines: list[str] = [
        "-- =============================================================================",
        "-- Hospital SanaSalud — Fase 2 BI",
        f"-- 02_datos_prueba.sql: Generado deterministamente (SEED={SEED})",
        f"-- Período de datos: {PERIODO_INICIO.isoformat()} a {PERIODO_FIN.isoformat()}",
        "-- =============================================================================",
        "",
        "SET client_encoding = 'UTF8';",
        "SET search_path TO oltp, public;",
        "",
        "BEGIN;",
        "",
    ]

    sql_lines += format_insert("estado", ["id_estado", "nombre"], estados_rows)
    sql_lines += format_insert("ciudad", ["id_ciudad", "nombre", "id_estado"], ciudades_rows)
    sql_lines += format_insert("tipo_provee", ["id_tipo", "descripcion"], tipo_provee_rows)
    sql_lines += format_insert("provee", ["id_provee", "nombre", "rif", "telefono", "fax", "id_tipo", "id_ciudad", "direccion"], provee_rows)
    sql_lines += format_insert("especialidad", ["id_especialidad", "descripcion"], especialidad_rows)
    sql_lines += format_insert("sx", ["id_sx", "descripcion"], sx_rows)
    sql_lines += format_insert("estado_civil", ["id_estado_civil", "descripcion"], ec_rows)
    sql_lines += format_insert("aseguradora", ["id_aseguradora", "codigo", "nombre", "rif"], aseguradora_rows)
    sql_lines += format_insert("tipo_servicio", ["id_tipo_servicio", "descripcion"], tipo_servicio_rows)
    sql_lines += format_insert(
        "medico",
        ["ci_medico", "cod_colegio_medico", "nombre", "apellido", "f_nacimiento", "f_contratacion", "id_sx", "id_estado_civil", "id_especialidad", "id_ciudad"],
        medicos_base,
    )
    sql_lines += format_insert("tiene", ["ci_medico", "id_especialidad", "anos_experiencia"], tiene_rows)
    sql_lines += format_insert("area", ["id_area", "id_especialidad", "ci_medico_encargado", "piso", "pasillo", "costo_operativo_diario_cama"], area_rows)
    sql_lines += format_insert("trabaja", ["id_medico", "id_area", "f"], trabaja_rows)
    sql_lines += format_insert("personal_sanitario", ["ci_personal", "nombre", "apellido", "funcion", "id_area"], personal_rows)
    sql_lines += format_insert("cama", ["id_number_cama", "id_area_hospital"], cama_rows)
    sql_lines += format_insert(
        "medicina",
        ["id_medicina", "nombre", "presentacion", "posologia", "efectos_secundarios", "id_provee", "precio_unitario"],
        medicinas_data,
    )
    sql_lines += format_insert("diagn", ["id_diagn", "tipo", "nombre", "descripcion", "costo", "costo_operativo"], diagn_rows)
    sql_lines += format_insert("tratamiento", ["id_tratamiento", "descripcion", "costo"], tratamiento_rows)
    sql_lines += format_insert("aplica", ["id_medicina", "id_tratamiento", "cant_dias", "f_inicio", "f_fin", "dosis_diaria"], aplica_rows)
    sql_lines += format_insert("efecto_secundario", ["id_efecto", "descripcion", "gravedad"], efectos_rows)
    sql_lines += format_insert("intervencion", ["id_intervencion", "descripcion", "tipo"], intervencion_rows)
    sql_lines += format_insert(
        "pac",
        ["ci_pac", "nombre", "apellido", "f_nacimiento", "tipo_sangre", "nacionalidad", "id_estado_civil", "id_sx", "id_ciudad"],
        pac_rows,
    )
    sql_lines += format_insert(
        "poliza",
        ["id_poliza", "ci_pac", "id_aseguradora", "tipo_poliza", "es_titular", "hospitalizacion", "cirugia", "maternidad", "radiografias", "examenes", "ambulancia", "monto_cobertura", "aprobada"],
        poliza_oltp_rows,
    )
    sql_lines += format_insert("realiza", ["ci_medico", "ci_pac", "id_diagn", "number_ingreso", "f_elaboracion"], realiza_rows)
    sql_lines += format_insert(
        "prescribe",
        ["ci_medico", "ci_pac", "id_tratamiento", "number_ingreso", "f_elaboracion", "f_inicio", "f_fin", "cant_dias"],
        prescribe_rows,
    )
    sql_lines += format_insert(
        "efecto_tratamiento_paciente",
        ["ci_medico", "ci_pac", "id_tratamiento", "f_elaboracion", "id_efecto", "f_registro"],
        efecto_pac_rows,
    )
    sql_lines += format_insert(
        "practica",
        ["ci_medico", "ci_pac", "id_intervencion", "ci_personal_sanitario", "f", "number_ingreso", "riesgo", "duracion", "gasto_equipos", "costo", "honorario_equipo", "es_responsable"],
        practica_rows,
    )
    sql_lines += format_insert(
        "ocupa",
        ["ci_pac", "id_number_cama", "f_inicio", "number_ingreso", "cantidad_dias", "dias_cubiertos_seguro", "costo_diario", "status"],
        ocupa_rows,
    )
    sql_lines += format_insert(
        "factura",
        ["nro_factura", "number_ingreso", "ci_pac", "tipo_cliente", "id_aseguradora", "f_emision", "f_vencimiento", "f_envio_aseguradora", "f_aprobacion", "f_pago", "estado", "monto_total"],
        factura_rows,
    )
    sql_lines += format_insert(
        "detalle_factura",
        ["nro_factura", "nro_linea", "id_tipo_servicio", "ci_pac", "ci_medico", "number_ingreso", "f_servicio", "id_diagn", "id_tratamiento", "id_intervencion", "id_number_cama", "cantidad", "precio_unitario", "monto"],
        detalle_rows,
    )

    sql_lines.append("COMMIT;")
    sql_lines.append("")

    SALIDA_SQL.write_text("\n".join(sql_lines), encoding="utf-8")

    resumen = {
        "pacientes": len(pac_rows),
        "medicos": len(medicos_base),
        "areas": len(area_rows),
        "personal_sanitario": len(personal_rows),
        "camas": len(cama_rows),
        "diagnosticos": len(realiza_rows),
        "prescripciones": len(prescribe_rows),
        "efectos_registrados": len(efecto_pac_rows),
        "episodios_intervencion": len(episodios_unicos),
        "filas_practica": len(practica_rows),
        "ocupaciones_cama": len(ocupa_rows),
        "facturas": len(factura_rows),
        "facturas_pagadas": pagadas,
        "pendientes_persona_mas_60d": pend_p_60,
        "pendientes_aseg_mas_60d": pend_a_60,
        "lineas_factura": len(detalle_rows),
        "anomalias_inyectadas": len(anomalias_doc),
    }
    return resumen


if __name__ == "__main__":
    res = generar()
    print(f"Generado: {SALIDA_SQL}")
    for k, v in res.items():
        print(f"  {k}: {v}")
