# -*- coding: utf-8 -*-
"""Vistas de MongoDB.

Una vista es una coleccion de solo lectura definida por un pipeline de
agregacion que el servidor evalua en cada consulta. Se crean con el comando
'create' indicando 'viewOn' (coleccion origen) y 'pipeline'.

Ventajas frente a repetir la agregacion en el codigo:

* La definicion vive en la base de datos, de modo que cualquier cliente
  (la aplicacion, MongoDB Compass o mongosh) consulta exactamente lo mismo.
* Se consultan con find(), como una coleccion normal.
* No ocupan espacio: no almacenan datos, solo la definicion.

Limitaciones que conviene conocer: son de solo lectura, no admiten indices
propios (usan los de la coleccion origen) y no se puede usar $out ni $merge.
"""

from pymongo.errors import OperationFailure

import config
from db.connection import obtener_bd

# --------------------------------------------------------------------------
# Definicion de las vistas
# --------------------------------------------------------------------------
VISTA_PACIENTES_CENTRO = "v_pacientes_por_centro"
VISTA_CONSULTAS_DETALLE = "v_consultas_detalladas"
VISTA_ALERTAS_PENDIENTES = "v_alertas_pendientes"

DEFINICIONES = {
    VISTA_PACIENTES_CENTRO: {
        "descripcion": "Cantidad de pacientes registrados en cada centro de salud.",
        "origen": config.COL_PACIENTES,
        "pipeline": [
            {"$group": {"_id": "$centroSaludId", "totalPacientes": {"$sum": 1}}},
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
                    "centroSaludId": "$_id",
                    "nombreCentro": {"$ifNull": ["$centro.nombre", "Sin centro asignado"]},
                    "tipo": "$centro.tipo",
                    "provincia": "$centro.ubicacion.provincia",
                    "capacidad": "$centro.capacidad",
                    "totalPacientes": 1,
                }
            },
            {"$sort": {"totalPacientes": -1}},
        ],
    },
    VISTA_CONSULTAS_DETALLE: {
        "descripcion": (
            "Consultas medicas con el nombre del paciente y del centro ya resueltos."
        ),
        "origen": config.COL_CONSULTAS,
        "pipeline": [
            {
                "$lookup": {
                    "from": config.COL_PACIENTES,
                    "localField": "pacienteId",
                    "foreignField": "_id",
                    "as": "paciente",
                }
            },
            {"$unwind": {"path": "$paciente", "preserveNullAndEmptyArrays": True}},
            {
                "$lookup": {
                    "from": config.COL_CENTROS,
                    "localField": "centroSaludId",
                    "foreignField": "_id",
                    "as": "centro",
                }
            },
            {"$unwind": {"path": "$centro", "preserveNullAndEmptyArrays": True}},
            {
                "$project": {
                    "fecha": 1,
                    "motivo": 1,
                    "diagnostico": 1,
                    "medico": "$medico.nombre",
                    "especialidad": "$medico.especialidad",
                    "presion": "$signosVitales.presion",
                    "nombrePaciente": "$paciente.nombre",
                    "identificacion": "$paciente.identificacion",
                    "sexo": "$paciente.sexo",
                    "nombreCentro": "$centro.nombre",
                    "totalPrescripciones": {
                        "$size": {"$ifNull": ["$prescripciones", []]}
                    },
                }
            },
            {"$sort": {"fecha": -1}},
        ],
    },
    VISTA_ALERTAS_PENDIENTES: {
        "descripcion": "Alertas clinicas generadas por los disparadores y aun sin atender.",
        "origen": config.COL_ALERTAS,
        "pipeline": [
            {"$match": {"atendida": False}},
            {
                "$lookup": {
                    "from": config.COL_PACIENTES,
                    "localField": "pacienteId",
                    "foreignField": "_id",
                    "as": "paciente",
                }
            },
            {"$unwind": {"path": "$paciente", "preserveNullAndEmptyArrays": True}},
            {
                "$project": {
                    "fecha": 1,
                    "tipo": 1,
                    "severidad": 1,
                    "mensaje": 1,
                    "disparador": 1,
                    "nombrePaciente": {"$ifNull": ["$paciente.nombre", "No asociado"]},
                    "identificacion": "$paciente.identificacion",
                }
            },
            {"$sort": {"severidad": 1, "fecha": -1}},
        ],
    },
}


# --------------------------------------------------------------------------
# Administracion de las vistas
# --------------------------------------------------------------------------
def crear_vistas(recrear: bool = True, verboso: bool = True) -> list:
    """Crea las vistas en la base de datos. Es idempotente."""
    bd = obtener_bd()
    existentes = set(bd.list_collection_names(filter={"type": "view"}))
    resultados = []

    for nombre, definicion in DEFINICIONES.items():
        if nombre in existentes:
            if not recrear:
                resultados.append((nombre, "YA EXISTE"))
                if verboso:
                    print(f"[OK]    {nombre:<28} ya existia")
                continue
            bd.command("drop", nombre)

        try:
            bd.command(
                {
                    "create": nombre,
                    "viewOn": definicion["origen"],
                    "pipeline": definicion["pipeline"],
                }
            )
            resultados.append((nombre, "CREADA"))
            if verboso:
                print(f"[OK]    {nombre:<28} {definicion['descripcion']}")
        except OperationFailure as e:
            resultados.append((nombre, f"ERROR: {e}"))
            if verboso:
                print(f"[ERROR] {nombre:<28} {e}")

    return resultados


def eliminar_vistas(verboso: bool = True) -> None:
    bd = obtener_bd()
    for nombre in DEFINICIONES:
        try:
            bd.command("drop", nombre)
            if verboso:
                print(f"[OK] Vista {nombre} eliminada")
        except OperationFailure:
            pass


def vistas_existentes() -> list:
    """Nombres de las vistas presentes en la base de datos."""
    return sorted(obtener_bd().list_collection_names(filter={"type": "view"}))


def consultar(nombre_vista, filtro=None, limite=200) -> list:
    """Consulta una vista como si fuera una coleccion normal."""
    if nombre_vista not in DEFINICIONES:
        raise ValueError(f"Vista desconocida: {nombre_vista}")
    return list(obtener_bd()[nombre_vista].find(filtro or {}).limit(limite))


# Accesos directos usados por la interfaz grafica ---------------------------
def pacientes_por_centro(limite=200):
    return consultar(VISTA_PACIENTES_CENTRO, limite=limite)


def consultas_detalladas(dias=None, limite=200):
    """Consultas resueltas, opcionalmente limitadas a los ultimos N dias."""
    filtro = None
    if dias:
        from datetime import datetime, timedelta, timezone

        filtro = {"fecha": {"$gte": datetime.now(timezone.utc) - timedelta(days=dias)}}
    return consultar(VISTA_CONSULTAS_DETALLE, filtro=filtro, limite=limite)


def alertas_pendientes(limite=200):
    return consultar(VISTA_ALERTAS_PENDIENTES, limite=limite)


if __name__ == "__main__":
    print("Creando vistas en la base de datos...\n")
    crear_vistas()
    print(f"\nVistas existentes: {vistas_existentes()}")
