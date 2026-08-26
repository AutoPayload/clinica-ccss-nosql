# -*- coding: utf-8 -*-
"""Procedimientos almacenados de la coleccion 'pacientes'.

MongoDB no ejecuta procedimientos dentro del servidor como lo hace un motor
relacional con PL/SQL o T-SQL. El equivalente funcional es una rutina de la capa
de acceso a datos que agrupa varias operaciones bajo una sola llamada, con sus
validaciones de negocio incorporadas y un unico valor de retorno.

La documentacion completa (parametros, validaciones y errores) esta en
docs/PROCEDIMIENTOS.md.
"""

from datetime import datetime, timezone

from core import funciones as fn
from core.errores import ErrorNoEncontrado, ErrorValidacion
from crud import centros, consultas, estudios, laboratorio, pacientes
from crud.repositorio import a_objectid


def registrar_paciente(datos: dict) -> dict:
    """Registra un paciente validando los campos obligatorios.

    Parametros:
        datos: identificacion, nombre, fechaNacimiento, sexo y, opcionalmente,
               demografia y centroSaludId.

    Devuelve:
        {'_id', 'mensaje', 'edad'}

    Errores:
        ErrorValidacion  si falta un campo obligatorio o el formato es incorrecto.
        ErrorDuplicado   si la identificacion ya existe (trg_identificacion_unica).
    """
    campos_requeridos = ("identificacion", "nombre", "fechaNacimiento", "sexo")
    faltantes = [c for c in campos_requeridos if not datos.get(c)]
    if faltantes:
        raise ErrorValidacion(
            "Faltan campos obligatorios: " + ", ".join(faltantes) + "."
        )

    nuevo_id = pacientes.crear(datos)
    documento = pacientes.obtener(nuevo_id)

    return {
        "_id": nuevo_id,
        "mensaje": f"Paciente '{documento['nombre']}' registrado exitosamente.",
        "edad": fn.calcular_edad(documento.get("fechaNacimiento")),
    }


def trasladar_paciente(paciente_id, centro_destino_id, motivo: str = "") -> dict:
    """Traslada un paciente a otro centro de salud.

    Es un procedimiento porque involucra tres pasos que deben ocurrir juntos:
    verificar que el centro destino exista, actualizar el paciente y dejar
    constancia del traslado en su historial.
    """
    paciente = pacientes.obtener(paciente_id, serializado=False)
    centro_actual = paciente.get("centroSaludId")
    destino = a_objectid(centro_destino_id)

    if centro_actual == destino:
        raise ErrorValidacion("El paciente ya pertenece a ese centro de salud.")

    centro = centros.col().find_one({"_id": destino})
    if centro is None:
        raise ErrorNoEncontrado("El centro de salud de destino no existe.")

    historial = paciente.get("historialTraslados", [])
    historial.append(
        {
            "centroAnterior": centro_actual,
            "centroNuevo": destino,
            "motivo": motivo or "No indicado",
            "fecha": datetime.now(timezone.utc),
        }
    )

    pacientes.actualizar(
        paciente_id,
        {"centroSaludId": centro_destino_id, "historialTraslados": historial},
    )

    return {
        "_id": str(paciente["_id"]),
        "mensaje": (
            f"Paciente '{paciente['nombre']}' trasladado a '{centro['nombre']}'."
        ),
        "centroDestino": centro["nombre"],
        "traslados": len(historial),
    }


def expediente_completo(paciente_id) -> dict:
    """Arma el expediente clinico completo de un paciente.

    Reune en una sola estructura los datos demograficos, las consultas, los
    estudios de imagen y los resultados de laboratorio. Es la operacion que
    alimenta el reporte 'Historial clinico' de la interfaz grafica.
    """
    paciente = pacientes.obtener(paciente_id, serializado=False)
    oid = paciente["_id"]

    centro = centros.col().find_one({"_id": paciente.get("centroSaludId")}) or {}
    historial = consultas.historial(oid, limite=1000)
    imagenes = estudios.por_paciente(oid, limite=1000)
    pruebas = laboratorio.por_paciente(oid, limite=1000)

    edad = fn.calcular_edad(paciente.get("fechaNacimiento"))
    ultima = historial[0] if historial else None

    return {
        "paciente": {
            "_id": str(oid),
            "identificacion": paciente.get("identificacion"),
            "nombre": paciente.get("nombre"),
            "sexo": paciente.get("sexo"),
            "edad": edad,
            "rangoEtario": fn.rango_etario(edad),
            "fechaNacimiento": paciente.get("fechaNacimiento"),
            "demografia": paciente.get("demografia", {}),
            "centro": centro.get("nombre", "No asignado"),
        },
        "resumen": {
            "totalConsultas": len(historial),
            "totalEstudios": len(imagenes),
            "totalPruebas": len(pruebas),
            "ultimaConsulta": ultima.get("fecha") if ultima else None,
            "ultimoDiagnostico": ultima.get("diagnostico") if ultima else None,
            "clasificacionPresion": (
                fn.clasificar_presion((ultima.get("signosVitales") or {}).get("presion"))
                if ultima
                else "Sin registro"
            ),
        },
        "consultas": historial,
        "estudios": imagenes,
        "laboratorio": pruebas,
    }
