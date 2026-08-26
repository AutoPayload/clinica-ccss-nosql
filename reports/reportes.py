# -*- coding: utf-8 -*-
"""Reporteria: consultas de agregacion parametrizadas por la persona usuaria.

Cada reporte es una funcion que recibe los parametros capturados en la interfaz
grafica, ejecuta un pipeline de agregacion sobre MongoDB y devuelve siempre la
misma estructura, de modo que la pestana de reportes pueda dibujar cualquiera
de ellos sin conocer sus detalles:

    {
        'titulo':    texto del encabezado,
        'columnas':  [(clave, 'Etiqueta', ancho), ...],
        'filas':     [ {clave: valor}, ... ],
        'grafico':   {'titulo', 'etiquetas', 'valores'} o None,
        'resumen':   linea de totales que se muestra bajo la tabla,
    }

El catalogo REPORTES describe cada reporte y sus parametros; la interfaz genera
los campos de captura leyendo esa descripcion.
"""

import csv
from datetime import datetime, timedelta, timezone

import config
from core import funciones as fn
from crud.repositorio import a_objectid
from db.connection import (
    col_alertas,
    col_consultas,
    col_estudios,
    col_laboratorio,
    col_pacientes,
)

MESES = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Setiembre", "Octubre", "Noviembre", "Diciembre",
]


def _rango_fechas(desde=None, hasta=None):
    """Construye la condicion de fecha a partir de dos textos opcionales."""
    condicion = {}
    inicio = fn.parsear_fecha(desde) if desde else None
    fin = fn.parsear_fecha(hasta) if hasta else None
    if inicio:
        condicion["$gte"] = inicio
    if fin:
        condicion["$lte"] = fin.replace(hour=23, minute=59, second=59)
    return condicion


# --------------------------------------------------------------------------
# 1. Pacientes por centro de salud
# --------------------------------------------------------------------------
def pacientes_por_centro(**_):
    pipeline = [
        {"$group": {"_id": "$centroSaludId", "total": {"$sum": 1}}},
        {
            "$lookup": {
                "from": config.COL_CENTROS,
                "localField": "_id",
                "foreignField": "_id",
                "as": "centro",
            }
        },
        {"$unwind": {"path": "$centro", "preserveNullAndEmptyArrays": True}},
        {
            "$project": {
                "_id": 0,
                "centro": {"$ifNull": ["$centro.nombre", "Sin centro asignado"]},
                "tipo": {"$ifNull": ["$centro.tipo", "-"]},
                "provincia": {"$ifNull": ["$centro.ubicacion.provincia", "-"]},
                "capacidad": {"$ifNull": ["$centro.capacidad", 0]},
                "total": 1,
            }
        },
        {"$sort": {"total": -1}},
    ]
    filas = list(col_pacientes().aggregate(pipeline))
    total_general = sum(f["total"] for f in filas) or 1

    for fila in filas:
        fila["porcentaje"] = f"{fila['total'] * 100 / total_general:.1f} %"
        capacidad = fila.get("capacidad") or 0
        fila["ocupacion"] = f"{fila['total'] * 100 / capacidad:.1f} %" if capacidad else "-"

    return {
        "titulo": "Pacientes registrados por centro de salud",
        "columnas": [
            ("centro", "Centro de salud", 260),
            ("tipo", "Tipo", 90),
            ("provincia", "Provincia", 110),
            ("total", "Pacientes", 80),
            ("porcentaje", "% del total", 90),
            ("capacidad", "Capacidad", 80),
            ("ocupacion", "Uso", 70),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Pacientes por centro",
            "etiquetas": [f["centro"] for f in filas],
            "valores": [f["total"] for f in filas],
        },
        "resumen": f"{total_general} pacientes distribuidos en {len(filas)} centros de salud.",
    }


# --------------------------------------------------------------------------
# 2. Distribucion etaria
# --------------------------------------------------------------------------
def distribucion_etaria(amplitud=10, **_):
    """Agrupa la poblacion por rangos de edad.

    La edad no esta almacenada, se deriva de la fecha de nacimiento con
    $dateDiff, de modo que el calculo lo hace el servidor y no el cliente.
    """
    amplitud = max(1, int(amplitud or 10))
    pipeline = [
        {"$match": {"fechaNacimiento": {"$exists": True, "$ne": None}}},
        {
            "$addFields": {
                "edad": {
                    "$dateDiff": {
                        "startDate": "$fechaNacimiento",
                        "endDate": "$$NOW",
                        "unit": "year",
                    }
                }
            }
        },
        {
            "$addFields": {
                "grupo": {
                    "$multiply": [
                        {"$floor": {"$divide": ["$edad", amplitud]}},
                        amplitud,
                    ]
                }
            }
        },
        {
            "$group": {
                "_id": {"grupo": "$grupo", "sexo": "$sexo"},
                "total": {"$sum": 1},
            }
        },
        {
            "$group": {
                "_id": "$_id.grupo",
                "total": {"$sum": "$total"},
                "detalle": {"$push": {"sexo": "$_id.sexo", "total": "$total"}},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    crudo = list(col_pacientes().aggregate(pipeline))

    filas = []
    for entrada in crudo:
        inicio = int(entrada["_id"])
        conteo = {d["sexo"]: d["total"] for d in entrada["detalle"]}
        filas.append(
            {
                "rango": f"{inicio}-{inicio + amplitud - 1} anos",
                "total": entrada["total"],
                "femenino": conteo.get("Femenino", 0),
                "masculino": conteo.get("Masculino", 0),
                "otro": conteo.get("Otro", 0),
            }
        )

    total = sum(f["total"] for f in filas)
    return {
        "titulo": f"Distribucion etaria de la poblacion (rangos de {amplitud} anos)",
        "columnas": [
            ("rango", "Rango de edad", 150),
            ("total", "Pacientes", 90),
            ("femenino", "Femenino", 90),
            ("masculino", "Masculino", 90),
            ("otro", "Otro", 70),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Pacientes por rango de edad",
            "etiquetas": [f["rango"] for f in filas],
            "valores": [f["total"] for f in filas],
        },
        "resumen": f"{total} pacientes agrupados en {len(filas)} rangos etarios.",
    }


# --------------------------------------------------------------------------
# 3. Diagnosticos mas frecuentes
# --------------------------------------------------------------------------
def diagnosticos_frecuentes(top=10, desde=None, hasta=None, **_):
    top = max(1, int(top or 10))
    condicion = {"diagnostico": {"$exists": True, "$ne": None}}
    rango = _rango_fechas(desde, hasta)
    if rango:
        condicion["fecha"] = rango

    pipeline = [
        {"$match": condicion},
        {
            "$group": {
                "_id": "$diagnostico",
                "total": {"$sum": 1},
                "pacientes": {"$addToSet": "$pacienteId"},
                "ultima": {"$max": "$fecha"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "diagnostico": "$_id",
                "total": 1,
                "pacientesDistintos": {"$size": "$pacientes"},
                "ultima": 1,
            }
        },
        {"$sort": {"total": -1}},
        {"$limit": top},
    ]
    filas = list(col_consultas().aggregate(pipeline))
    total_consultas = col_consultas().count_documents(condicion) or 1

    for fila in filas:
        fila["porcentaje"] = f"{fila['total'] * 100 / total_consultas:.1f} %"
        fila["ultima"] = fn.formatear_fecha(fila.get("ultima"))

    return {
        "titulo": f"Los {top} diagnosticos mas frecuentes",
        "columnas": [
            ("diagnostico", "Diagnostico", 280),
            ("total", "Consultas", 90),
            ("porcentaje", "% del total", 90),
            ("pacientesDistintos", "Pacientes", 90),
            ("ultima", "Ultimo registro", 120),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Diagnosticos mas frecuentes",
            "etiquetas": [fn.truncar(f["diagnostico"], 22) for f in filas],
            "valores": [f["total"] for f in filas],
        },
        "resumen": (
            f"{len(filas)} diagnosticos mostrados sobre un total de "
            f"{total_consultas} consultas analizadas."
        ),
    }


# --------------------------------------------------------------------------
# 4. Consultas por mes
# --------------------------------------------------------------------------
def consultas_por_mes(anio=None, **_):
    anio = int(anio or datetime.now(timezone.utc).year)
    inicio = datetime(anio, 1, 1, tzinfo=timezone.utc)
    fin = datetime(anio + 1, 1, 1, tzinfo=timezone.utc)

    pipeline = [
        {"$match": {"fecha": {"$gte": inicio, "$lt": fin}}},
        {
            "$group": {
                "_id": {"$month": "$fecha"},
                "total": {"$sum": 1},
                "pacientes": {"$addToSet": "$pacienteId"},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    crudo = {e["_id"]: e for e in col_consultas().aggregate(pipeline)}

    filas = []
    for mes in range(1, 13):
        entrada = crudo.get(mes)
        filas.append(
            {
                "mes": MESES[mes],
                "total": entrada["total"] if entrada else 0,
                "pacientesDistintos": len(entrada["pacientes"]) if entrada else 0,
            }
        )

    total = sum(f["total"] for f in filas)
    promedio = total / 12
    return {
        "titulo": f"Consultas medicas atendidas durante {anio}",
        "columnas": [
            ("mes", "Mes", 140),
            ("total", "Consultas", 100),
            ("pacientesDistintos", "Pacientes distintos", 150),
        ],
        "filas": filas,
        "grafico": {
            "titulo": f"Consultas por mes ({anio})",
            "etiquetas": [f["mes"][:3] for f in filas],
            "valores": [f["total"] for f in filas],
        },
        "resumen": f"{total} consultas en {anio}, con un promedio de {promedio:.1f} por mes.",
    }


# --------------------------------------------------------------------------
# 5. Historial clinico de un paciente
# --------------------------------------------------------------------------
def historial_clinico(identificacion=None, **_):
    """Expediente de un paciente identificado por su cedula.

    Es el reporte que mas interaccion exige: la persona usuaria escribe la
    cedula y el sistema reune consultas, estudios y laboratorio con $lookup.
    """
    identificacion = (identificacion or "").strip()
    if not identificacion:
        return {
            "titulo": "Historial clinico del paciente",
            "columnas": [("mensaje", "Indicacion", 500)],
            "filas": [{"mensaje": "Escriba la identificacion del paciente y presione Generar."}],
            "grafico": None,
            "resumen": "",
        }

    paciente = col_pacientes().find_one({"identificacion": identificacion})
    if paciente is None:
        return {
            "titulo": "Historial clinico del paciente",
            "columnas": [("mensaje", "Resultado", 500)],
            "filas": [{"mensaje": f"No existe ningun paciente con la cedula {identificacion}."}],
            "grafico": None,
            "resumen": "",
        }

    pipeline = [
        {"$match": {"pacienteId": paciente["_id"]}},
        {
            "$lookup": {
                "from": config.COL_ESTUDIOS,
                "localField": "_id",
                "foreignField": "consultaId",
                "as": "estudios",
            }
        },
        {
            "$lookup": {
                "from": config.COL_LABORATORIO,
                "localField": "_id",
                "foreignField": "consultaId",
                "as": "laboratorio",
            }
        },
        {
            "$project": {
                "_id": 0,
                "fecha": 1,
                "motivo": 1,
                "diagnostico": 1,
                "medico": "$medico.nombre",
                "presion": "$signosVitales.presion",
                "peso": "$signosVitales.peso",
                "estudios": {"$size": "$estudios"},
                "laboratorio": {"$size": "$laboratorio"},
                "prescripciones": {"$size": {"$ifNull": ["$prescripciones", []]}},
            }
        },
        {"$sort": {"fecha": -1}},
    ]
    filas = list(col_consultas().aggregate(pipeline))
    for fila in filas:
        fila["clasificacion"] = fn.clasificar_presion(fila.get("presion"))
        fila["fecha"] = fn.formatear_fecha(fila.get("fecha"))

    edad = fn.calcular_edad(paciente.get("fechaNacimiento"))
    demografia = paciente.get("demografia") or {}

    return {
        "titulo": (
            f"Historial clinico de {paciente['nombre']} "
            f"(cedula {identificacion}, {edad} anos, {paciente.get('sexo', '-')})"
        ),
        "columnas": [
            ("fecha", "Fecha", 100),
            ("motivo", "Motivo", 170),
            ("diagnostico", "Diagnostico", 200),
            ("medico", "Medico", 170),
            ("presion", "Presion", 80),
            ("clasificacion", "Clasificacion", 150),
            ("prescripciones", "Recetas", 70),
            ("estudios", "Estudios", 70),
            ("laboratorio", "Lab.", 60),
        ],
        "filas": filas,
        "grafico": None,
        "resumen": (
            f"{len(filas)} consultas registradas. "
            f"Provincia: {demografia.get('provincia', '-')}, "
            f"canton: {demografia.get('canton', '-')}, "
            f"telefono: {demografia.get('telefono', '-')}."
        ),
    }


# --------------------------------------------------------------------------
# 6. Pacientes con presion arterial elevada
# --------------------------------------------------------------------------
def presion_elevada(umbral=None, **_):
    """Detecta pacientes cuya presion sistolica supera el umbral indicado.

    La presion se almacena como texto ('130/85'), asi que el pipeline la parte
    con $split y convierte la parte sistolica a numero para poder compararla.
    """
    umbral = int(umbral or config.UMBRAL_PRESION_SISTOLICA)

    pipeline = [
        {"$match": {"signosVitales.presion": {"$regex": r"^\d{2,3}/\d{2,3}$"}}},
        {
            "$addFields": {
                "sistolica": {
                    "$toInt": {
                        "$arrayElemAt": [{"$split": ["$signosVitales.presion", "/"]}, 0]
                    }
                }
            }
        },
        {"$match": {"sistolica": {"$gte": umbral}}},
        {
            "$group": {
                "_id": "$pacienteId",
                "mediciones": {"$sum": 1},
                "maxima": {"$max": "$sistolica"},
                "promedio": {"$avg": "$sistolica"},
                "ultima": {"$max": "$fecha"},
            }
        },
        {
            "$lookup": {
                "from": config.COL_PACIENTES,
                "localField": "_id",
                "foreignField": "_id",
                "as": "paciente",
            }
        },
        {"$unwind": "$paciente"},
        {
            "$project": {
                "_id": 0,
                "identificacion": "$paciente.identificacion",
                "nombre": "$paciente.nombre",
                "sexo": "$paciente.sexo",
                "edad": {
                    "$dateDiff": {
                        "startDate": "$paciente.fechaNacimiento",
                        "endDate": "$$NOW",
                        "unit": "year",
                    }
                },
                "mediciones": 1,
                "maxima": 1,
                "promedio": {"$round": ["$promedio", 1]},
                "ultima": 1,
            }
        },
        {"$sort": {"maxima": -1}},
    ]
    filas = list(col_consultas().aggregate(pipeline))
    for fila in filas:
        fila["ultima"] = fn.formatear_fecha(fila.get("ultima"))
        fila["riesgo"] = "Alto" if fila["maxima"] >= 180 else "Moderado"

    return {
        "titulo": f"Pacientes con presion sistolica igual o superior a {umbral} mmHg",
        "columnas": [
            ("identificacion", "Cedula", 100),
            ("nombre", "Paciente", 230),
            ("sexo", "Sexo", 80),
            ("edad", "Edad", 60),
            ("mediciones", "Mediciones", 90),
            ("maxima", "Maxima", 80),
            ("promedio", "Promedio", 80),
            ("riesgo", "Riesgo", 80),
            ("ultima", "Ultima", 100),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Presion sistolica maxima por paciente",
            "etiquetas": [fn.truncar(f["nombre"].split()[0], 12) for f in filas],
            "valores": [f["maxima"] for f in filas],
        },
        "resumen": (
            f"{len(filas)} pacientes superan el umbral de {umbral} mmHg. "
            "Requieren seguimiento clinico prioritario."
        ),
    }


# --------------------------------------------------------------------------
# 7. Productividad por especialidad medica
# --------------------------------------------------------------------------
def productividad_medica(desde=None, hasta=None, **_):
    condicion = {}
    rango = _rango_fechas(desde, hasta)
    if rango:
        condicion["fecha"] = rango

    pipeline = [
        {"$match": condicion},
        {
            "$group": {
                "_id": {
                    "medico": "$medico.nombre",
                    "especialidad": "$medico.especialidad",
                },
                "consultas": {"$sum": 1},
                "pacientes": {"$addToSet": "$pacienteId"},
                "diagnosticos": {"$addToSet": "$diagnostico"},
                "recetas": {"$sum": {"$size": {"$ifNull": ["$prescripciones", []]}}},
            }
        },
        {
            "$project": {
                "_id": 0,
                "medico": {"$ifNull": ["$_id.medico", "No indicado"]},
                "especialidad": {"$ifNull": ["$_id.especialidad", "-"]},
                "consultas": 1,
                "pacientesDistintos": {"$size": "$pacientes"},
                "diagnosticosDistintos": {"$size": "$diagnosticos"},
                "recetas": 1,
            }
        },
        {"$sort": {"consultas": -1}},
    ]
    filas = list(col_consultas().aggregate(pipeline))
    for fila in filas:
        fila["recetasPorConsulta"] = (
            f"{fila['recetas'] / fila['consultas']:.1f}" if fila["consultas"] else "0"
        )

    total = sum(f["consultas"] for f in filas)
    return {
        "titulo": "Productividad por profesional y especialidad",
        "columnas": [
            ("medico", "Profesional", 210),
            ("especialidad", "Especialidad", 160),
            ("consultas", "Consultas", 90),
            ("pacientesDistintos", "Pacientes", 90),
            ("diagnosticosDistintos", "Diagnosticos", 110),
            ("recetas", "Recetas", 80),
            ("recetasPorConsulta", "Recetas/consulta", 130),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Consultas atendidas por profesional",
            "etiquetas": [fn.truncar(f["medico"].replace("Dr. ", "").replace("Dra. ", ""), 14) for f in filas],
            "valores": [f["consultas"] for f in filas],
        },
        "resumen": f"{total} consultas atendidas por {len(filas)} profesionales.",
    }


# --------------------------------------------------------------------------
# 8. Estudios de imagen por tipo
# --------------------------------------------------------------------------
def estudios_por_tipo(**_):
    pipeline = [
        {
            "$group": {
                "_id": "$tipo",
                "total": {"$sum": 1},
                "pacientes": {"$addToSet": "$pacienteId"},
                "ultima": {"$max": "$fecha"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "tipo": "$_id",
                "total": 1,
                "pacientesDistintos": {"$size": "$pacientes"},
                "ultima": 1,
            }
        },
        {"$sort": {"total": -1}},
    ]
    filas = list(col_estudios().aggregate(pipeline))
    total = sum(f["total"] for f in filas) or 1
    for fila in filas:
        fila["porcentaje"] = f"{fila['total'] * 100 / total:.1f} %"
        fila["ultima"] = fn.formatear_fecha(fila.get("ultima"))

    return {
        "titulo": "Estudios de imagen agrupados por tipo",
        "columnas": [
            ("tipo", "Tipo de estudio", 200),
            ("total", "Cantidad", 90),
            ("porcentaje", "% del total", 90),
            ("pacientesDistintos", "Pacientes", 90),
            ("ultima", "Ultimo registro", 120),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Estudios por tipo",
            "etiquetas": [f["tipo"] for f in filas],
            "valores": [f["total"] for f in filas],
        },
        "resumen": f"{total} estudios de imagen registrados en {len(filas)} modalidades.",
    }


# --------------------------------------------------------------------------
# 9. Resultados de laboratorio fuera de rango
# --------------------------------------------------------------------------
def laboratorio_fuera_rango(**_):
    """Evalua cada valor de laboratorio contra su rango de referencia.

    La comparacion se hace en el cliente porque el rango de referencia se
    almacena como texto ('12-16 g/dL'); la funcion de dominio
    evaluar_valor_laboratorio se encarga de interpretarlo.
    """
    documentos = list(
        col_laboratorio()
        .aggregate(
            [
                {
                    "$lookup": {
                        "from": config.COL_PACIENTES,
                        "localField": "pacienteId",
                        "foreignField": "_id",
                        "as": "paciente",
                    }
                },
                {"$unwind": {"path": "$paciente", "preserveNullAndEmptyArrays": True}},
                {"$sort": {"fecha": -1}},
            ]
        )
    )

    filas = []
    for documento in documentos:
        paciente = documento.get("paciente") or {}
        for analisis in fn.analizar_resultados(documento):
            if not analisis["fuera_de_rango"]:
                continue
            filas.append(
                {
                    "identificacion": paciente.get("identificacion", "-"),
                    "nombre": paciente.get("nombre", "No asociado"),
                    "tipoPrueba": documento.get("tipoPrueba", "-"),
                    "parametro": analisis["parametro"],
                    "valor": f"{analisis['valor']} {analisis.get('unidad', '')}".strip(),
                    "rango": analisis["rango"],
                    "estado": analisis["estado"],
                    "fecha": fn.formatear_fecha(documento.get("fecha")),
                }
            )

    conteo = {}
    for fila in filas:
        conteo[fila["parametro"]] = conteo.get(fila["parametro"], 0) + 1

    return {
        "titulo": "Resultados de laboratorio fuera del rango de referencia",
        "columnas": [
            ("identificacion", "Cedula", 100),
            ("nombre", "Paciente", 210),
            ("tipoPrueba", "Prueba", 160),
            ("parametro", "Parametro", 130),
            ("valor", "Valor", 110),
            ("rango", "Rango normal", 140),
            ("estado", "Estado", 80),
            ("fecha", "Fecha", 100),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Hallazgos por parametro",
            "etiquetas": list(conteo.keys()),
            "valores": list(conteo.values()),
        },
        "resumen": (
            f"{len(filas)} valores fuera de rango detectados en "
            f"{len(documentos)} pruebas analizadas."
        ),
    }


# --------------------------------------------------------------------------
# 10. Alertas generadas por los disparadores
# --------------------------------------------------------------------------
def alertas_clinicas(solo_pendientes=True, **_):
    """Muestra la evidencia de que los disparadores estan operando."""
    condicion = {"atendida": False} if solo_pendientes else {}
    pipeline = [
        {"$match": condicion},
        {
            "$lookup": {
                "from": config.COL_PACIENTES,
                "localField": "pacienteId",
                "foreignField": "_id",
                "as": "paciente",
            }
        },
        {"$unwind": {"path": "$paciente", "preserveNullAndEmptyArrays": True}},
        {"$sort": {"fecha": -1}},
        {"$limit": 300},
    ]
    documentos = list(col_alertas().aggregate(pipeline))

    filas = [
        {
            "fecha": fn.formatear_fecha(d.get("fecha"), con_hora=True),
            "tipo": d.get("tipo", "-"),
            "severidad": d.get("severidad", "-"),
            "nombre": (d.get("paciente") or {}).get("nombre", "No asociado"),
            "mensaje": d.get("mensaje", ""),
            "disparador": d.get("disparador", "-"),
            "estado": "Pendiente" if not d.get("atendida") else "Atendida",
        }
        for d in documentos
    ]

    conteo = {}
    for fila in filas:
        conteo[fila["tipo"]] = conteo.get(fila["tipo"], 0) + 1

    return {
        "titulo": (
            "Alertas clinicas pendientes" if solo_pendientes else "Historico de alertas clinicas"
        ),
        "columnas": [
            ("fecha", "Fecha", 130),
            ("tipo", "Tipo", 190),
            ("severidad", "Severidad", 90),
            ("nombre", "Paciente", 200),
            ("mensaje", "Detalle", 330),
            ("disparador", "Disparador", 200),
        ],
        "filas": filas,
        "grafico": {
            "titulo": "Alertas por tipo",
            "etiquetas": list(conteo.keys()),
            "valores": list(conteo.values()),
        },
        "resumen": f"{len(filas)} alertas generadas automaticamente por los disparadores.",
    }


# --------------------------------------------------------------------------
# Catalogo de reportes
# --------------------------------------------------------------------------
#: Cada entrada describe el reporte y los parametros que la interfaz debe pedir.
#: tipo de parametro: 'texto', 'entero', 'fecha', 'anio', 'booleano'.
REPORTES = [
    {
        "clave": "pacientes_centro",
        "nombre": "1. Pacientes por centro de salud",
        "descripcion": "Distribucion de la poblacion asignada a cada centro, con porcentaje de uso.",
        "funcion": pacientes_por_centro,
        "parametros": [],
    },
    {
        "clave": "distribucion_etaria",
        "nombre": "2. Distribucion etaria de la poblacion",
        "descripcion": "Agrupa a los pacientes por rangos de edad y sexo mediante $dateDiff.",
        "funcion": distribucion_etaria,
        "parametros": [
            {"clave": "amplitud", "etiqueta": "Amplitud del rango (anos)", "tipo": "entero", "valor": "10"},
        ],
    },
    {
        "clave": "diagnosticos",
        "nombre": "3. Diagnosticos mas frecuentes",
        "descripcion": "Identifica patrones de salud en un periodo determinado.",
        "funcion": diagnosticos_frecuentes,
        "parametros": [
            {"clave": "top", "etiqueta": "Cantidad a mostrar", "tipo": "entero", "valor": "10"},
            {"clave": "desde", "etiqueta": "Desde (dd/mm/aaaa)", "tipo": "fecha", "valor": ""},
            {"clave": "hasta", "etiqueta": "Hasta (dd/mm/aaaa)", "tipo": "fecha", "valor": ""},
        ],
    },
    {
        "clave": "consultas_mes",
        "nombre": "4. Consultas atendidas por mes",
        "descripcion": "Estacionalidad de la demanda de servicios durante un ano.",
        "funcion": consultas_por_mes,
        "parametros": [
            {"clave": "anio", "etiqueta": "Ano", "tipo": "anio", "valor": ""},
        ],
    },
    {
        "clave": "historial",
        "nombre": "5. Historial clinico de un paciente",
        "descripcion": "Expediente completo: consultas, estudios y laboratorio unidos con $lookup.",
        "funcion": historial_clinico,
        "parametros": [
            {"clave": "identificacion", "etiqueta": "Cedula del paciente", "tipo": "texto", "valor": ""},
        ],
    },
    {
        "clave": "presion",
        "nombre": "6. Pacientes con presion arterial elevada",
        "descripcion": "Tamizaje de riesgo cardiovascular con umbral configurable.",
        "funcion": presion_elevada,
        "parametros": [
            {
                "clave": "umbral",
                "etiqueta": "Umbral sistolico (mmHg)",
                "tipo": "entero",
                "valor": str(config.UMBRAL_PRESION_SISTOLICA),
            },
        ],
    },
    {
        "clave": "productividad",
        "nombre": "7. Productividad por profesional",
        "descripcion": "Consultas, pacientes y recetas por medico y especialidad.",
        "funcion": productividad_medica,
        "parametros": [
            {"clave": "desde", "etiqueta": "Desde (dd/mm/aaaa)", "tipo": "fecha", "valor": ""},
            {"clave": "hasta", "etiqueta": "Hasta (dd/mm/aaaa)", "tipo": "fecha", "valor": ""},
        ],
    },
    {
        "clave": "estudios",
        "nombre": "8. Estudios de imagen por tipo",
        "descripcion": "Uso de las distintas modalidades de imagen medica.",
        "funcion": estudios_por_tipo,
        "parametros": [],
    },
    {
        "clave": "laboratorio",
        "nombre": "9. Laboratorio fuera de rango",
        "descripcion": "Valores que superan o no alcanzan su rango de referencia.",
        "funcion": laboratorio_fuera_rango,
        "parametros": [],
    },
    {
        "clave": "alertas",
        "nombre": "10. Alertas generadas por los disparadores",
        "descripcion": "Evidencia de la ejecucion automatica de los disparadores de procesos.",
        "funcion": alertas_clinicas,
        "parametros": [
            {
                "clave": "solo_pendientes",
                "etiqueta": "Mostrar solo pendientes",
                "tipo": "booleano",
                "valor": "si",
            },
        ],
    },
]

CATALOGO = {reporte["clave"]: reporte for reporte in REPORTES}


def ejecutar(clave, parametros=None) -> dict:
    """Ejecuta un reporte del catalogo con los parametros indicados."""
    reporte = CATALOGO.get(clave)
    if reporte is None:
        raise ValueError(f"Reporte desconocido: {clave}")
    return reporte["funcion"](**(parametros or {}))


def exportar_csv(resultado: dict, ruta: str) -> str:
    """Escribe el resultado de un reporte en un archivo CSV."""
    columnas = resultado["columnas"]
    with open(ruta, "w", newline="", encoding="utf-8-sig") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow([resultado["titulo"]])
        escritor.writerow(
            [f"Generado el {datetime.now().strftime('%d/%m/%Y %H:%M')}"]
        )
        escritor.writerow([])
        escritor.writerow([etiqueta for _, etiqueta, _ in columnas])
        for fila in resultado["filas"]:
            escritor.writerow([fila.get(clave, "") for clave, _, _ in columnas])
        escritor.writerow([])
        escritor.writerow([resultado.get("resumen", "")])
    return ruta
