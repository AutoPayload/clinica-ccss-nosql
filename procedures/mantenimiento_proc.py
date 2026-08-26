# -*- coding: utf-8 -*-
"""Procedimientos de mantenimiento de la base de datos.

Son rutinas administrativas que la persona con rol 'admin' ejecuta desde la
pestana Procesos de la interfaz grafica.
"""

from datetime import datetime, timedelta, timezone

from core import cursores
from db.connection import col_alertas, col_bitacora, obtener_bd


def depurar_bitacora(dias: int = 365) -> dict:
    """Elimina los registros de auditoria mas antiguos que el plazo indicado.

    Complementa al indice TTL definido en db/indices.py, que hace lo mismo de
    forma automatica pero solo con el plazo fijado al crearlo. Este
    procedimiento permite una depuracion inmediata y con otro plazo.
    """
    corte = datetime.now(timezone.utc) - timedelta(days=dias)
    resultado = col_bitacora().delete_many({"fecha": {"$lt": corte}})
    return {
        "eliminados": resultado.deleted_count,
        "fechaCorte": corte,
        "mensaje": (
            f"Se eliminaron {resultado.deleted_count} registros de bitacora "
            f"anteriores a {corte.strftime('%d/%m/%Y')}."
        ),
    }


def atender_alertas(tipo: str = None) -> dict:
    """Marca como atendidas las alertas clinicas pendientes."""
    filtro = {"atendida": False}
    if tipo:
        filtro["tipo"] = tipo
    resultado = col_alertas().update_many(
        filtro,
        {"$set": {"atendida": True, "fechaAtencion": datetime.now(timezone.utc)}},
    )
    return {
        "atendidas": resultado.modified_count,
        "mensaje": f"Se marcaron {resultado.modified_count} alertas como atendidas.",
    }


def archivar_historico(dias: int = None, progreso=None) -> dict:
    """Ejecuta el archivado masivo de consultas usando el cursor por lotes."""
    return cursores.archivar_consultas_antiguas(dias=dias, progreso=progreso)


def estadisticas_base_datos() -> dict:
    """Devuelve metricas de tamano y uso de la base de datos.

    Alimenta el panel de inicio y sirve para justificar en la presentacion las
    decisiones de indexado y de particionamiento.
    """
    bd = obtener_bd()
    estadisticas = bd.command("dbStats")

    colecciones = []
    for nombre in sorted(bd.list_collection_names()):
        try:
            detalle = bd.command("collStats", nombre)
        except Exception:  # noqa: BLE001 - una vista no admite collStats
            continue
        colecciones.append(
            {
                "coleccion": nombre,
                "documentos": detalle.get("count", 0),
                "tamanoMB": round(detalle.get("size", 0) / (1024 * 1024), 3),
                "indices": detalle.get("nindexes", 0),
                "tamanoIndicesMB": round(
                    detalle.get("totalIndexSize", 0) / (1024 * 1024), 3
                ),
            }
        )

    return {
        "baseDatos": estadisticas.get("db"),
        "colecciones": colecciones,
        "totalColecciones": estadisticas.get("collections", 0),
        "totalDocumentos": sum(c["documentos"] for c in colecciones),
        "tamanoDatosMB": round(estadisticas.get("dataSize", 0) / (1024 * 1024), 3),
        "tamanoIndicesMB": round(estadisticas.get("indexSize", 0) / (1024 * 1024), 3),
    }


def reprocesar_alertas(progreso=None) -> dict:
    """Aplica los disparadores de alerta sobre los documentos ya existentes.

    Los disparadores solo actuan sobre las escrituras que pasan por la capa de
    repositorios. Cuando la informacion entra por una carga masiva (una
    migracion, o el script de datos de demostracion) esas alertas nunca se
    generaron. Este procedimiento recorre el historico y las produce de forma
    retroactiva, evitando duplicar las que ya existen.
    """
    from core import disparadores as dsp
    from core.reglas import trg_alerta_lab_fuera_rango, trg_alerta_signos_vitales
    from db.connection import col_consultas, col_laboratorio

    ya_alertados = {
        documento["documentoId"]
        for documento in col_alertas().find({}, {"documentoId": 1})
        if documento.get("documentoId") is not None
    }

    generadas_antes = col_alertas().count_documents({})
    revisadas = 0

    for consulta in col_consultas().find({}).batch_size(200):
        revisadas += 1
        if consulta["_id"] in ya_alertados:
            continue
        trg_alerta_signos_vitales(
            dsp.Contexto(
                coleccion="consultas",
                evento=dsp.DESPUES_CREAR,
                documento=consulta,
                documento_id=consulta["_id"],
                usuario="reproceso",
            )
        )
        if progreso and revisadas % 100 == 0:
            progreso(f"Revisadas {revisadas} consultas...")

    for prueba in col_laboratorio().find({}).batch_size(200):
        revisadas += 1
        if prueba["_id"] in ya_alertados:
            continue
        trg_alerta_lab_fuera_rango(
            dsp.Contexto(
                coleccion="resultadosLaboratorio",
                evento=dsp.DESPUES_CREAR,
                documento=prueba,
                documento_id=prueba["_id"],
                usuario="reproceso",
            )
        )

    nuevas = col_alertas().count_documents({}) - generadas_antes
    return {
        "revisados": revisadas,
        "nuevasAlertas": nuevas,
        "mensaje": (
            f"Se revisaron {revisadas} documentos y se generaron {nuevas} "
            "alertas retroactivas."
        ),
    }
