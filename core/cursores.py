# -*- coding: utf-8 -*-
"""Cursores para procesamiento masivo.

Un cursor permite recorrer un conjunto de resultados grande sin cargarlo entero
en memoria: el servidor entrega los documentos por lotes conforme se consumen.
Es la tecnica indicada cuando el sistema debe procesar el historico completo de
la CCSS, donde un find() convertido a lista agotaria la memoria del proceso.

Tres patrones aplicados en este modulo:

* batch_size(n): fija el tamano del lote que viaja del servidor al cliente.
* bulk_write(): acumula las modificaciones y las envia en bloques, reduciendo
  drasticamente el numero de viajes de red frente a un update_one por documento.
* no_cursor_timeout: se evita a proposito; en su lugar los procesos se dividen
  en lotes acotados para que ningun cursor permanezca abierto demasiado tiempo.

Todas las funciones aceptan un parametro 'progreso': una funcion que recibe el
avance y permite a la interfaz grafica actualizar la barra sin bloquearse.
"""

from datetime import datetime, timedelta, timezone

from pymongo import UpdateOne

import config
from core import funciones as fn
from db.connection import col_consultas, col_pacientes, coleccion

#: Cantidad de documentos que se acumulan antes de enviar un bloque de escrituras.
TAMANO_LOTE = 500


# --------------------------------------------------------------------------
# 1. Recorrido por lotes con calculo en el cliente
# --------------------------------------------------------------------------
def procesar_pacientes_por_edad(edad_minima: int = 60, progreso=None) -> dict:
    """Recorre todos los pacientes y selecciona los que superan una edad.

    La edad no se almacena (cambiaria cada ano); se calcula al vuelo a partir de
    la fecha de nacimiento, por lo que el filtro debe hacerse recorriendo el
    cursor en el cliente.
    """
    cursor = (
        col_pacientes()
        .find({}, {"nombre": 1, "identificacion": 1, "fechaNacimiento": 1})
        .batch_size(100)
    )

    revisados, seleccionados = 0, []
    for paciente in cursor:
        revisados += 1
        edad = fn.calcular_edad(paciente.get("fechaNacimiento"))
        if edad >= edad_minima:
            seleccionados.append(
                {
                    "_id": str(paciente["_id"]),
                    "identificacion": paciente.get("identificacion", ""),
                    "nombre": paciente.get("nombre", ""),
                    "edad": edad,
                }
            )
        if progreso and revisados % 50 == 0:
            progreso(f"Revisados {revisados} pacientes...")

    seleccionados.sort(key=lambda p: p["edad"], reverse=True)
    return {
        "revisados": revisados,
        "seleccionados": len(seleccionados),
        "edadMinima": edad_minima,
        "pacientes": seleccionados,
    }


# --------------------------------------------------------------------------
# 2. Actualizacion masiva con bulk_write
# --------------------------------------------------------------------------
def archivar_consultas_antiguas(dias: int = None, progreso=None) -> dict:
    """Marca como archivadas las consultas anteriores al plazo indicado.

    Demuestra el patron cursor + bulk_write: se recorre el cursor acumulando
    operaciones UpdateOne y se envian al servidor cada TAMANO_LOTE documentos.
    """
    dias = dias if dias is not None else config.DIAS_ARCHIVO_CONSULTAS
    fecha_corte = datetime.now(timezone.utc) - timedelta(days=dias)

    cursor = (
        col_consultas()
        .find(
            {"fecha": {"$lt": fecha_corte}, "archivada": {"$exists": False}},
            {"_id": 1},
        )
        .batch_size(TAMANO_LOTE)
    )

    operaciones, archivadas, lotes = [], 0, 0
    ahora = datetime.now(timezone.utc)

    for consulta in cursor:
        operaciones.append(
            UpdateOne(
                {"_id": consulta["_id"]},
                {"$set": {"archivada": True, "fechaArchivado": ahora}},
            )
        )
        if len(operaciones) >= TAMANO_LOTE:
            resultado = col_consultas().bulk_write(operaciones, ordered=False)
            archivadas += resultado.modified_count
            lotes += 1
            operaciones = []
            if progreso:
                progreso(f"Lote {lotes}: {archivadas} consultas archivadas...")

    if operaciones:
        resultado = col_consultas().bulk_write(operaciones, ordered=False)
        archivadas += resultado.modified_count
        lotes += 1

    return {
        "archivadas": archivadas,
        "lotes": lotes,
        "dias": dias,
        "fechaCorte": fecha_corte,
        "mensaje": (
            f"Se archivaron {archivadas} consultas con mas de {dias} dias "
            f"de antiguedad, en {lotes} lote(s)."
        ),
    }


def desarchivar_consultas(progreso=None) -> dict:
    """Revierte el archivado. Util para repetir la demostracion."""
    resultado = col_consultas().update_many(
        {"archivada": True}, {"$unset": {"archivada": "", "fechaArchivado": ""}}
    )
    if progreso:
        progreso(f"{resultado.modified_count} consultas desarchivadas.")
    return {
        "desarchivadas": resultado.modified_count,
        "mensaje": f"Se desarchivaron {resultado.modified_count} consultas.",
    }


# --------------------------------------------------------------------------
# 3. Normalizacion de datos historicos
# --------------------------------------------------------------------------
def normalizar_clasificacion_presion(progreso=None) -> dict:
    """Recalcula y guarda la clasificacion de presion de cada consulta.

    Ejemplo de proceso batch que enriquece documentos historicos: la
    clasificacion se precalcula una vez para que los reportes no tengan que
    interpretar la cadena '130/85' en cada ejecucion.
    """
    cursor = (
        col_consultas()
        .find({"signosVitales.presion": {"$exists": True}}, {"signosVitales.presion": 1})
        .batch_size(TAMANO_LOTE)
    )

    operaciones, actualizadas, revisadas = [], 0, 0
    for consulta in cursor:
        revisadas += 1
        presion = (consulta.get("signosVitales") or {}).get("presion")
        sistolica, _ = fn.parsear_presion(presion)
        operaciones.append(
            UpdateOne(
                {"_id": consulta["_id"]},
                {
                    "$set": {
                        "clasificacionPresion": fn.clasificar_presion(presion),
                        "presionSistolica": sistolica,
                    }
                },
            )
        )
        if len(operaciones) >= TAMANO_LOTE:
            actualizadas += col_consultas().bulk_write(operaciones, ordered=False).modified_count
            operaciones = []
            if progreso:
                progreso(f"Revisadas {revisadas} consultas...")

    if operaciones:
        actualizadas += col_consultas().bulk_write(operaciones, ordered=False).modified_count

    return {
        "revisadas": revisadas,
        "actualizadas": actualizadas,
        "mensaje": (
            f"Se recalculo la clasificacion de presion en {actualizadas} de "
            f"{revisadas} consultas."
        ),
    }


# --------------------------------------------------------------------------
# 4. Exportacion por lotes
# --------------------------------------------------------------------------
def exportar_por_lotes(nombre_coleccion, filtro=None, tamano=TAMANO_LOTE):
    """Generador que entrega los documentos de una coleccion en bloques.

    Permite exportar colecciones enormes sin materializarlas en memoria:

        for lote in exportar_por_lotes('consultas'):
            escribir_csv(lote)
    """
    cursor = coleccion(nombre_coleccion).find(filtro or {}).batch_size(tamano)
    lote = []
    for documento in cursor:
        lote.append(documento)
        if len(lote) >= tamano:
            yield lote
            lote = []
    if lote:
        yield lote
