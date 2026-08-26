# -*- coding: utf-8 -*-
"""Carga de datos de demostración.

Genera un conjunto de datos coherente y suficiente para que los reportes de la
interfaz gráfica muestren resultados interesantes durante la presentación oral:
centros de salud, pacientes de distintas edades y provincias, consultas
repartidas a lo largo del año, estudios de imagen y resultados de laboratorio
(algunos deliberadamente fuera de rango para que se disparen las alertas).

Los usuarios se crean con contraseña cifrada mediante el disparador
trg_hash_password.

Ejecución:
    python -m db.seed            agrega los datos que falten
    python -m db.seed --reiniciar  borra las colecciones y las vuelve a crear
"""

import random
import sys
from datetime import datetime, timedelta, timezone

import config
from core.reglas import registrar_disparadores
from core.seguridad import hashear_password
from db.connection import obtener_bd

# Semilla fija: cada ejecución genera exactamente el mismo conjunto de datos,
# de modo que las capturas de pantalla del documento sean reproducibles.
random.seed(2026)

AHORA = datetime.now(timezone.utc)


# --------------------------------------------------------------------------
# Catálogos
# --------------------------------------------------------------------------
CENTROS = [
    {
        "codigo": "HSJD-001",
        "nombre": "Hospital San Juan de Dios",
        "tipo": "Hospital",
        "ubicacion": {"provincia": "San José", "canton": "San José"},
        "capacidad": 650,
    },
    {
        "codigo": "HCG-002",
        "nombre": "Hospital Calderón Guardia",
        "tipo": "Hospital",
        "ubicacion": {"provincia": "San José", "canton": "San José"},
        "capacidad": 540,
    },
    {
        "codigo": "HMX-003",
        "nombre": "Hospital México",
        "tipo": "Hospital",
        "ubicacion": {"provincia": "San José", "canton": "Uruca"},
        "capacidad": 600,
    },
    {
        "codigo": "CLM-004",
        "nombre": "Clínica Marcial Fallas",
        "tipo": "Clinica",
        "ubicacion": {"provincia": "San José", "canton": "Desamparados"},
        "capacidad": 120,
    },
    {
        "codigo": "EBS-005",
        "nombre": "EBAIS La Unión",
        "tipo": "EBAIS",
        "ubicacion": {"provincia": "Cartago", "canton": "La Unión"},
        "capacidad": 40,
    },
]

NOMBRES = [
    ("María Fernanda Solís Mora", "Femenino", 1985, "San José", "Curridabat"),
    ("Ana Lucía Jiménez Castro", "Femenino", 1990, "Cartago", "La Unión"),
    ("Carlos Andrés Rojas Vega", "Masculino", 1972, "San José", "Desamparados"),
    ("José Pablo Fernández Ureña", "Masculino", 1958, "Alajuela", "Alajuela"),
    ("Laura Patricia Chaves Mena", "Femenino", 2001, "Heredia", "Belén"),
    ("Roberto Antonio Salas Picado", "Masculino", 1946, "San José", "Escazú"),
    ("Gabriela Vargas Céspedes", "Femenino", 1994, "Cartago", "Paraíso"),
    ("Luis Diego Herrera Blanco", "Masculino", 1980, "Puntarenas", "Esparza"),
    ("Marta Elena Quirós Ramírez", "Femenino", 1963, "Guanacaste", "Liberia"),
    ("Andrés Felipe Mora Zúñiga", "Masculino", 2010, "San José", "Moravia"),
    ("Silvia Rodríguez Alfaro", "Femenino", 1951, "Limón", "Limón"),
    ("Jorge Luis Camacho Núñez", "Masculino", 1988, "Heredia", "Santo Domingo"),
]

MEDICOS = [
    {"nombre": "Dr. Luis Ángel Vargas", "especialidad": "Medicina General"},
    {"nombre": "Dra. Carolina Méndez", "especialidad": "Cardiología"},
    {"nombre": "Dr. Fernando Araya", "especialidad": "Medicina Interna"},
    {"nombre": "Dra. Paola Sandí", "especialidad": "Pediatría"},
    {"nombre": "Dr. Esteban Villalobos", "especialidad": "Endocrinología"},
]

DIAGNOSTICOS = [
    ("Hipertensión arterial", "Control de presión"),
    ("Diabetes mellitus tipo 2", "Control metabólico"),
    ("Infección respiratoria aguda", "Tos y fiebre"),
    ("Gastritis crónica", "Dolor abdominal"),
    ("Lumbalgia mecánica", "Dolor de espalda"),
    ("Dislipidemia", "Control de colesterol"),
    ("Control rutinario", "Chequeo anual"),
    ("Migraña", "Cefalea recurrente"),
]

MEDICAMENTOS = [
    {"medicamento": "Losartán 50mg", "dosis": "1 tableta diaria", "duracion": "30 días"},
    {"medicamento": "Metformina 850mg", "dosis": "1 tableta con cada comida", "duracion": "60 días"},
    {"medicamento": "Amoxicilina 500mg", "dosis": "1 cápsula cada 8 horas", "duracion": "7 días"},
    {"medicamento": "Omeprazol 20mg", "dosis": "1 cápsula en ayunas", "duracion": "30 días"},
    {"medicamento": "Atorvastatina 20mg", "dosis": "1 tableta en la noche", "duracion": "90 días"},
]

TIPOS_ESTUDIO = ["rayosX", "ecografia", "electrocardiograma", "tomografia", "resonancia"]

TECNICOS = ["Ana Quirós", "Marco Delgado", "Rebeca Solano", "Iván Portuguez"]

USUARIOS = [
    {
        "usuario": "admin",
        "password": "admin123",
        "rol": "admin",
        "nombreCompleto": "José Andrés Guillén Agüero",
        "activo": True,
    },
    {
        "usuario": "jguillen",
        "password": "medico123",
        "rol": "medico",
        "nombreCompleto": "Dr. José Guillén",
        "activo": True,
    },
    {
        "usuario": "mlab",
        "password": "lab123",
        "rol": "laboratorio",
        "nombreCompleto": "María Laboratorio Chacón",
        "activo": True,
    },
    {
        "usuario": "inactivo",
        "password": "inactivo123",
        "rol": "medico",
        "nombreCompleto": "Usuario Desactivado (demostración)",
        "activo": False,
    },
]


# --------------------------------------------------------------------------
# Generadores
# --------------------------------------------------------------------------
def _presion(edad, indice):
    """Genera una presión arterial verosímil; algunas quedan elevadas a propósito."""
    if indice % 5 == 0:
        return f"{random.randint(145, 175)}/{random.randint(92, 105)}"
    if edad > 60 and indice % 3 == 0:
        return f"{random.randint(138, 150)}/{random.randint(85, 95)}"
    return f"{random.randint(105, 128)}/{random.randint(65, 82)}"


def _hemograma(indice):
    """Valores de laboratorio; uno de cada tres queda fuera del rango."""
    if indice % 3 == 0:
        hemoglobina = round(random.uniform(8.5, 11.4), 1)   # bajo
        leucocitos = random.randint(11500, 15000)           # alto
    else:
        hemoglobina = round(random.uniform(12.5, 15.5), 1)
        leucocitos = random.randint(5000, 9500)
    return {
        "valores": [
            {"parametro": "Hemoglobina", "valor": hemoglobina, "unidad": "g/dL"},
            {"parametro": "Leucocitos", "valor": leucocitos, "unidad": "cel/uL"},
            {"parametro": "Glucosa", "valor": random.randint(78, 165), "unidad": "mg/dL"},
        ],
        "rangoReferencia": {
            "hemoglobina": "12-16 g/dL",
            "leucocitos": "4500-11000 cel/uL",
            "glucosa": "70-100 mg/dL",
        },
    }


def poblar(reiniciar: bool = False, verboso: bool = True) -> dict:
    """Inserta el conjunto de datos de demostración."""
    registrar_disparadores()
    bd = obtener_bd()

    if reiniciar:
        for nombre in config.COLECCIONES_PRINCIPALES + [
            config.COL_BITACORA,
            config.COL_ALERTAS,
        ]:
            bd[nombre].delete_many({})
        if verboso:
            print("[OK] Colecciones vaciadas.\n")

    resumen = {}

    # -- centros de salud -------------------------------------------------
    centros_ids = []
    for centro in CENTROS:
        existente = bd[config.COL_CENTROS].find_one({"codigo": centro["codigo"]}, {"_id": 1})
        if existente:
            centros_ids.append(existente["_id"])
        else:
            centros_ids.append(bd[config.COL_CENTROS].insert_one(dict(centro)).inserted_id)
    resumen["centrosSalud"] = len(centros_ids)

    # -- usuarios ---------------------------------------------------------
    creados = 0
    for usuario in USUARIOS:
        if bd[config.COL_USUARIOS].find_one({"usuario": usuario["usuario"]}, {"_id": 1}):
            continue
        documento = dict(usuario)
        documento["passwordHash"] = hashear_password(documento.pop("password"))
        documento["centroSaludId"] = random.choice(centros_ids)
        documento["createdAt"] = AHORA
        bd[config.COL_USUARIOS].insert_one(documento)
        creados += 1
    resumen["usuarios"] = creados

    # -- pacientes --------------------------------------------------------
    pacientes_ids = []
    for indice, (nombre, sexo, anio, provincia, canton) in enumerate(NOMBRES):
        identificacion = f"{random.randint(1, 7)}{random.randint(1000, 9999)}{indice:04d}"
        existente = bd[config.COL_PACIENTES].find_one({"nombre": nombre}, {"_id": 1})
        if existente:
            pacientes_ids.append(existente["_id"])
            continue
        documento = {
            "identificacion": identificacion,
            "nombre": nombre,
            "fechaNacimiento": datetime(
                anio, random.randint(1, 12), random.randint(1, 28), tzinfo=timezone.utc
            ),
            "sexo": sexo,
            "demografia": {
                "provincia": provincia,
                "canton": canton,
                "telefono": f"8{random.randint(100, 899)}-{random.randint(1000, 9999)}",
            },
            "centroSaludId": centros_ids[indice % len(centros_ids)],
            "createdAt": AHORA,
            "updatedAt": AHORA,
        }
        pacientes_ids.append(bd[config.COL_PACIENTES].insert_one(documento).inserted_id)
    resumen["pacientes"] = len(pacientes_ids)

    # -- consultas, estudios y laboratorio --------------------------------
    if bd[config.COL_CONSULTAS].count_documents({}) < 20:
        consultas, estudios, laboratorios = [], [], []
        contador = 0
        for indice, paciente_id in enumerate(pacientes_ids):
            paciente = bd[config.COL_PACIENTES].find_one({"_id": paciente_id})
            edad = AHORA.year - paciente["fechaNacimiento"].year

            for _ in range(random.randint(2, 5)):
                contador += 1
                diagnostico, motivo = random.choice(DIAGNOSTICOS)
                fecha = AHORA - timedelta(days=random.randint(1, 400))
                consulta = {
                    "pacienteId": paciente_id,
                    "centroSaludId": paciente["centroSaludId"],
                    "medico": random.choice(MEDICOS),
                    "fecha": fecha,
                    "motivo": motivo,
                    "diagnostico": diagnostico,
                    "signosVitales": {
                        "presion": _presion(edad, contador),
                        "frecuenciaCardiaca": random.randint(58, 98),
                        "temperatura": round(random.uniform(36.0, 38.4), 1),
                        "peso": round(random.uniform(48, 105), 1),
                        "talla": round(random.uniform(1.50, 1.88), 2),
                    },
                    "prescripciones": random.sample(MEDICAMENTOS, random.randint(1, 2)),
                    "notasMedico": "Paciente estable, se indica control en tres meses.",
                    "createdAt": fecha,
                    "updatedAt": fecha,
                }
                consultas.append(consulta)

        resultado = bd[config.COL_CONSULTAS].insert_many(consultas)
        consultas_ids = resultado.inserted_ids

        for posicion, consulta_id in enumerate(consultas_ids):
            consulta = consultas[posicion]
            if posicion % 3 == 0:
                estudios.append(
                    {
                        "pacienteId": consulta["pacienteId"],
                        "consultaId": consulta_id,
                        "tipo": TIPOS_ESTUDIO[posicion % len(TIPOS_ESTUDIO)],
                        "archivoUrl": f"https://storage.ccss.go.cr/estudios/est_{posicion:04d}.dcm",
                        "metadata": {
                            "equipoUsado": random.choice(
                                ["Siemens X-ray 3000", "GE Logiq P9", "Philips MX16"]
                            ),
                            "tecnico": random.choice(TECNICOS),
                        },
                        "resultado": random.choice(
                            [
                                "Sin hallazgos significativos",
                                "Se observa leve infiltrado basal derecho",
                                "Estudio dentro de límites normales",
                                "Se recomienda control en seis meses",
                            ]
                        ),
                        "fecha": consulta["fecha"],
                    }
                )
            if posicion % 2 == 0:
                hemograma = _hemograma(posicion)
                laboratorios.append(
                    {
                        "pacienteId": consulta["pacienteId"],
                        "consultaId": consulta_id,
                        "tipoPrueba": random.choice(
                            ["Hemograma completo", "Perfil lipídico", "Química sanguínea"]
                        ),
                        "valores": hemograma["valores"],
                        "rangoReferencia": hemograma["rangoReferencia"],
                        "fecha": consulta["fecha"],
                    }
                )

        if estudios:
            bd[config.COL_ESTUDIOS].insert_many(estudios)
        if laboratorios:
            bd[config.COL_LABORATORIO].insert_many(laboratorios)

        resumen["consultas"] = len(consultas)
        resumen["estudios"] = len(estudios)
        resumen["resultadosLaboratorio"] = len(laboratorios)
    else:
        resumen["consultas"] = bd[config.COL_CONSULTAS].count_documents({})
        resumen["estudios"] = bd[config.COL_ESTUDIOS].count_documents({})
        resumen["resultadosLaboratorio"] = bd[config.COL_LABORATORIO].count_documents({})

    # Las cargas masivas no pasan por la capa de repositorios, así que las
    # alertas clínicas se generan retroactivamente para que los reportes de la
    # presentación tengan contenido desde el primer momento.
    from procedures.mantenimiento_proc import reprocesar_alertas

    resumen["alertas"] = reprocesar_alertas()["nuevasAlertas"]

    if verboso:
        print("Datos de demostración cargados:\n")
        for coleccion, total in resumen.items():
            print(f"  {coleccion:<25} {total}")
        print("\nUsuarios disponibles para iniciar sesión:")
        for usuario in USUARIOS:
            estado = "" if usuario["activo"] else "  (inactivo, sirve para demostrar el bloqueo)"
            print(f"  {usuario['usuario']:<12} / {usuario['password']:<12} rol: {usuario['rol']}{estado}")

    return resumen


if __name__ == "__main__":
    poblar(reiniciar="--reiniciar" in sys.argv)
