# -*- coding: utf-8 -*-
"""Procedimientos almacenados de la atencion medica."""

from datetime import datetime, timezone

from core import funciones as fn
from core.errores import ErrorNoEncontrado, ErrorValidacion
from crud import consultas, estudios, laboratorio, pacientes
from crud.repositorio import a_objectid


def registrar_consulta(datos: dict) -> dict:
    """Registra una consulta medica verificando que el paciente exista.

    Devuelve el identificador de la consulta y la clasificacion de la presion
    arterial, que la interfaz muestra de inmediato al personal medico.
    """
    if not datos.get("pacienteId"):
        raise ErrorValidacion("Debe indicar el paciente de la consulta.")

    paciente = pacientes.col().find_one({"_id": a_objectid(datos["pacienteId"])})
    if paciente is None:
        raise ErrorNoEncontrado("El paciente indicado no existe.")

    datos.setdefault("fecha", datetime.now(timezone.utc))
    datos.setdefault("centroSaludId", paciente.get("centroSaludId"))

    nueva_id = consultas.crear(datos)
    documento = consultas.obtener(nueva_id)
    signos = documento.get("signosVitales") or {}

    return {
        "_id": nueva_id,
        "mensaje": f"Consulta registrada para '{paciente['nombre']}'.",
        "resumenSignos": fn.resumir_signos_vitales(signos),
        "clasificacionPresion": fn.clasificar_presion(signos.get("presion")),
        "imc": fn.calcular_imc(signos.get("peso"), signos.get("talla")),
    }


def registrar_atencion_completa(
    datos_consulta: dict, datos_estudio: dict = None, datos_laboratorio: dict = None
) -> dict:
    """Registra en una sola operacion la consulta y sus documentos derivados.

    Este es el procedimiento mas representativo del sistema: una atencion real
    genera casi siempre una consulta y, ademas, ordenes de estudio o de
    laboratorio que deben quedar enlazadas a ella.

    Si falla la creacion de un documento derivado se revierte la consulta ya
    insertada, para no dejar una atencion a medias en la base de datos. Es una
    compensacion manual: las transacciones nativas de MongoDB requieren un
    replica set y el despliegue de este proyecto es una instancia independiente.
    """
    resultado_consulta = registrar_consulta(datos_consulta)
    consulta_id = resultado_consulta["_id"]
    creados = {"consulta": consulta_id, "estudio": None, "laboratorio": None}

    try:
        if datos_estudio:
            datos_estudio = dict(datos_estudio)
            datos_estudio["pacienteId"] = datos_consulta["pacienteId"]
            datos_estudio["consultaId"] = consulta_id
            datos_estudio.setdefault("fecha", datetime.now(timezone.utc))
            creados["estudio"] = estudios.crear(datos_estudio)

        if datos_laboratorio:
            datos_laboratorio = dict(datos_laboratorio)
            datos_laboratorio["pacienteId"] = datos_consulta["pacienteId"]
            datos_laboratorio["consultaId"] = consulta_id
            datos_laboratorio.setdefault("fecha", datetime.now(timezone.utc))
            creados["laboratorio"] = laboratorio.crear(datos_laboratorio)

    except Exception:
        # Compensacion: se deshace lo insertado en esta llamada.
        if creados["estudio"]:
            estudios.col().delete_one({"_id": a_objectid(creados["estudio"])})
        consultas.col().delete_one({"_id": a_objectid(consulta_id)})
        raise

    partes = ["consulta"]
    if creados["estudio"]:
        partes.append("estudio de imagen")
    if creados["laboratorio"]:
        partes.append("orden de laboratorio")

    return {
        "documentos": creados,
        "mensaje": "Atencion registrada: " + ", ".join(partes) + ".",
        "clasificacionPresion": resultado_consulta["clasificacionPresion"],
    }


def cerrar_consulta(consulta_id, diagnostico: str, notas: str = "") -> dict:
    """Cierra una consulta asignandole su diagnostico definitivo."""
    if not diagnostico or len(diagnostico.strip()) < 3:
        raise ErrorValidacion("El diagnostico es obligatorio para cerrar la consulta.")

    modificados = consultas.actualizar(
        consulta_id,
        {
            "diagnostico": diagnostico.strip(),
            "notasMedico": notas,
            "estado": "cerrada",
            "fechaCierre": datetime.now(timezone.utc),
        },
    )
    return {
        "_id": str(consulta_id),
        "modificados": modificados,
        "mensaje": "Consulta cerrada correctamente.",
    }
