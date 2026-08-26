# -*- coding: utf-8 -*-
"""Creacion de indices.

Implementa la Recomendacion 1 del Avance 2: definir indices sobre los campos de
consulta mas frecuentes para sostener los tiempos de respuesta (RNF-02) a medida
que crece el volumen de datos.

Criterios aplicados:

* Indice UNICO sobre pacientes.identificacion: la cedula identifica a la persona
  y el servidor debe garantizar que no se duplique, aunque la aplicacion tambien
  lo valide con el disparador trg_identificacion_unica.
* Indices COMPUESTOS que respetan la regla de igualdad-orden-rango: primero el
  campo por el que se filtra por igualdad (pacienteId) y luego el campo por el
  que se ordena o se filtra por rango (fecha, en descendente porque los listados
  muestran lo mas reciente primero).
* Indice TTL sobre bitacora: MongoDB elimina solo los registros de auditoria mas
  antiguos que el plazo definido, evitando que la coleccion crezca sin control.

Ejecucion:  python -m db.indices
"""

from pymongo import ASCENDING, DESCENDING, TEXT
from pymongo.errors import OperationFailure

import config
from db.connection import obtener_bd

#: Dias que se conservan los registros de la bitacora antes de expirar.
DIAS_RETENCION_BITACORA = 365 * 2

DEFINICIONES = [
    # (coleccion, claves, opciones, justificacion)
    (
        config.COL_PACIENTES,
        [("identificacion", ASCENDING)],
        {"name": "ix_paciente_identificacion", "unique": True},
        "Busqueda por cedula y garantia de unicidad.",
    ),
    (
        config.COL_PACIENTES,
        [("nombre", TEXT)],
        {"name": "ix_paciente_nombre_texto", "default_language": "spanish"},
        "Busqueda por nombre dentro de la interfaz grafica.",
    ),
    (
        config.COL_PACIENTES,
        [("centroSaludId", ASCENDING), ("nombre", ASCENDING)],
        {"name": "ix_paciente_centro_nombre"},
        "Listado de pacientes por centro de salud ordenado alfabeticamente.",
    ),
    (
        config.COL_CONSULTAS,
        [("pacienteId", ASCENDING), ("fecha", DESCENDING)],
        {"name": "ix_consulta_paciente_fecha"},
        "Historial clinico: filtra por paciente y ordena por fecha descendente.",
    ),
    (
        config.COL_CONSULTAS,
        [("fecha", DESCENDING)],
        {"name": "ix_consulta_fecha"},
        "Reporte de consultas recientes y consultas por mes.",
    ),
    (
        config.COL_CONSULTAS,
        [("centroSaludId", ASCENDING), ("fecha", DESCENDING)],
        {"name": "ix_consulta_centro_fecha"},
        "Productividad por centro de salud en un rango de fechas.",
    ),
    (
        config.COL_CONSULTAS,
        [("diagnostico", ASCENDING)],
        {"name": "ix_consulta_diagnostico"},
        "Reporte de diagnosticos mas frecuentes.",
    ),
    (
        config.COL_ESTUDIOS,
        [("pacienteId", ASCENDING), ("fecha", DESCENDING)],
        {"name": "ix_estudio_paciente_fecha"},
        "Estudios de imagen de un paciente en orden cronologico inverso.",
    ),
    (
        config.COL_ESTUDIOS,
        [("tipo", ASCENDING)],
        {"name": "ix_estudio_tipo"},
        "Reporte de estudios agrupados por tipo.",
    ),
    (
        config.COL_LABORATORIO,
        [("pacienteId", ASCENDING), ("fecha", DESCENDING)],
        {"name": "ix_laboratorio_paciente_fecha"},
        "Resultados de laboratorio de un paciente.",
    ),
    (
        config.COL_LABORATORIO,
        [("consultaId", ASCENDING)],
        {"name": "ix_laboratorio_consulta"},
        "Resultados asociados a una consulta concreta.",
    ),
    (
        config.COL_CENTROS,
        [("codigo", ASCENDING)],
        {"name": "ix_centro_codigo", "unique": True},
        "Codigo institucional unico del centro de salud.",
    ),
    (
        config.COL_USUARIOS,
        [("usuario", ASCENDING)],
        {"name": "ix_usuario_nombre", "unique": True},
        "Autenticacion por nombre de usuario, que no puede repetirse.",
    ),
    (
        config.COL_ALERTAS,
        [("atendida", ASCENDING), ("fecha", DESCENDING)],
        {"name": "ix_alerta_pendiente"},
        "Panel de alertas clinicas pendientes de atender.",
    ),
    (
        config.COL_BITACORA,
        [("fecha", DESCENDING)],
        {"name": "ix_bitacora_fecha"},
        "Consulta cronologica de la auditoria.",
    ),
    (
        config.COL_BITACORA,
        [("coleccion", ASCENDING), ("usuario", ASCENDING), ("fecha", DESCENDING)],
        {"name": "ix_bitacora_filtros"},
        "Filtrado de la bitacora por coleccion y por usuario.",
    ),
    (
        config.COL_BITACORA,
        [("fecha", ASCENDING)],
        {
            "name": "ix_bitacora_ttl",
            "expireAfterSeconds": DIAS_RETENCION_BITACORA * 24 * 3600,
        },
        "Indice TTL: depura automaticamente la auditoria antigua.",
    ),
]


def crear_indices(verboso: bool = True) -> list:
    """Crea todos los indices definidos. Es idempotente."""
    bd = obtener_bd()
    resultados = []
    for nombre_coleccion, claves, opciones, justificacion in DEFINICIONES:
        etiqueta = f"{nombre_coleccion}.{opciones['name']}"
        try:
            bd[nombre_coleccion].create_index(claves, **opciones)
            resultados.append((etiqueta, "OK", justificacion))
            if verboso:
                print(f"[OK]    {etiqueta:<45} {justificacion}")
        except OperationFailure as e:
            # Causa habitual: ya existen datos que violan un indice unico.
            resultados.append((etiqueta, f"OMITIDO: {e.details.get('errmsg', e)}", justificacion))
            if verboso:
                print(f"[AVISO] {etiqueta:<45} {e.details.get('errmsg', e)}")
    return resultados


def listar_indices() -> dict:
    """Devuelve los indices existentes por coleccion, para mostrarlos en la interfaz."""
    bd = obtener_bd()
    salida = {}
    for nombre_coleccion in config.COLECCIONES_PRINCIPALES + [
        config.COL_BITACORA,
        config.COL_ALERTAS,
    ]:
        try:
            salida[nombre_coleccion] = [
                {
                    "nombre": indice.get("name"),
                    "claves": ", ".join(f"{k}:{v}" for k, v in indice.get("key", {}).items()),
                    "unico": bool(indice.get("unique", False)),
                }
                for indice in bd[nombre_coleccion].list_indexes()
            ]
        except OperationFailure:
            salida[nombre_coleccion] = []
    return salida


def eliminar_indices(verboso: bool = True) -> None:
    """Elimina los indices creados por este modulo, salvo el de _id."""
    bd = obtener_bd()
    for nombre_coleccion, _, opciones, _ in DEFINICIONES:
        try:
            bd[nombre_coleccion].drop_index(opciones["name"])
            if verboso:
                print(f"[OK] Eliminado {nombre_coleccion}.{opciones['name']}")
        except OperationFailure:
            pass


if __name__ == "__main__":
    print("Creando indices en la base de datos...\n")
    resultados = crear_indices()
    correctos = sum(1 for _, estado, _ in resultados if estado == "OK")
    print(f"\n[RESUMEN] {correctos} de {len(resultados)} indices creados o ya existentes.")
