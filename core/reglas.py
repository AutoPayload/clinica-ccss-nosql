# -*- coding: utf-8 -*-
"""Disparadores de procesos del negocio.

Cada funcion de este modulo es un disparador que el motor (core/disparadores.py)
ejecuta automaticamente antes o despues de una escritura. La documentacion
detallada de cada uno esta en docs/DISPARADORES.md.

Resumen:

  trg_timestamps               antes de crear/actualizar (todas)  -> fecha de auditoria
  trg_identificacion_unica     antes de crear/actualizar paciente -> cedula unica
  trg_hash_password            antes de crear/actualizar usuario  -> cifra la clave
  trg_integridad_referencial   antes de eliminar                  -> protege referencias
  trg_alerta_signos_vitales    despues de crear consulta          -> alerta clinica
  trg_alerta_lab_fuera_rango   despues de crear resultado lab     -> alerta clinica
  trg_auditoria                despues de toda escritura          -> bitacora

Los disparadores 'antes_*' pueden cancelar la operacion lanzando una excepcion;
los 'despues_*' solo producen efectos secundarios.
"""

from datetime import datetime, timezone

import config
from core import disparadores as dsp
from core import funciones as fn
from core.errores import ErrorDuplicado, ErrorIntegridad
from core.seguridad import es_hash_valido, hashear_password


# --------------------------------------------------------------------------
# 1. Marcas de tiempo automaticas
# --------------------------------------------------------------------------
def trg_timestamps(ctx: dsp.Contexto) -> None:
    """Mantiene createdAt y updatedAt sin que la aplicacion deba recordarlo."""
    ahora = datetime.now(timezone.utc)
    if ctx.evento == dsp.ANTES_CREAR:
        ctx.documento.setdefault("createdAt", ahora)
        ctx.documento["updatedAt"] = ahora
    elif ctx.evento == dsp.ANTES_ACTUALIZAR:
        ctx.documento["updatedAt"] = ahora


# --------------------------------------------------------------------------
# 2. Unicidad de la identificacion del paciente
# --------------------------------------------------------------------------
def trg_identificacion_unica(ctx: dsp.Contexto) -> None:
    """Impide registrar dos pacientes con la misma cedula.

    Complementa al indice unico definido en db/indices.py: el indice garantiza
    la regla en el servidor, y este disparador la traduce a un mensaje
    comprensible para la persona usuaria antes de llegar al servidor.
    """
    from db.connection import col_pacientes

    identificacion = ctx.documento.get("identificacion")
    if not identificacion:
        return

    filtro = {"identificacion": identificacion}
    if ctx.documento_id is not None:
        filtro["_id"] = {"$ne": ctx.documento_id}

    if col_pacientes().find_one(filtro, {"_id": 1}):
        raise ErrorDuplicado(
            f"Ya existe un paciente registrado con la identificacion {identificacion}."
        )


# --------------------------------------------------------------------------
# 3. Cifrado automatico de contrasenas
# --------------------------------------------------------------------------
def trg_hash_password(ctx: dsp.Contexto) -> None:
    """Convierte la clave en texto plano a un hash antes de guardarla.

    Gracias a este disparador ninguna capa superior (ni la interfaz grafica ni
    los procedimientos) puede escribir por descuido una contrasena legible en
    la base de datos.
    """
    documento = ctx.documento

    if documento.get("password"):
        documento["passwordHash"] = hashear_password(documento.pop("password"))
    elif documento.get("passwordHash") and not es_hash_valido(documento["passwordHash"]):
        # Llego un valor en texto plano por el campo del hash: se cifra igual.
        documento["passwordHash"] = hashear_password(documento["passwordHash"])
    else:
        documento.pop("password", None)


# --------------------------------------------------------------------------
# 4. Integridad referencial
# --------------------------------------------------------------------------
#: Dependencias que se verifican antes de eliminar. Para cada coleccion se
#: indica que colecciones la referencian y mediante que campo.
DEPENDENCIAS = {
    config.COL_PACIENTES: [
        (config.COL_CONSULTAS, "pacienteId", "consultas medicas"),
        (config.COL_ESTUDIOS, "pacienteId", "estudios de imagen"),
        (config.COL_LABORATORIO, "pacienteId", "resultados de laboratorio"),
    ],
    config.COL_CENTROS: [
        (config.COL_PACIENTES, "centroSaludId", "pacientes"),
        (config.COL_CONSULTAS, "centroSaludId", "consultas"),
        (config.COL_USUARIOS, "centroSaludId", "usuarios"),
    ],
    config.COL_CONSULTAS: [
        (config.COL_ESTUDIOS, "consultaId", "estudios de imagen"),
        (config.COL_LABORATORIO, "consultaId", "resultados de laboratorio"),
    ],
}


def trg_integridad_referencial(ctx: dsp.Contexto) -> None:
    """Bloquea el borrado de un documento del que dependen otros.

    En un modelo documental no existen claves foraneas, por lo que la coherencia
    entre colecciones referenciadas debe garantizarla la aplicacion. Este
    disparador cumple esa funcion.
    """
    from db.connection import coleccion

    dependientes = DEPENDENCIAS.get(ctx.coleccion)
    if not dependientes or ctx.documento_id is None:
        return

    bloqueos = []
    for nombre_coleccion, campo, etiqueta in dependientes:
        total = coleccion(nombre_coleccion).count_documents(
            {campo: ctx.documento_id}, limit=1000
        )
        if total:
            bloqueos.append(f"{total} {etiqueta}")

    if bloqueos:
        raise ErrorIntegridad(
            "No se puede eliminar el registro porque existen documentos "
            "asociados: " + ", ".join(bloqueos) + ".\n\n"
            "Elimine primero esos documentos o marque el registro como inactivo."
        )


# --------------------------------------------------------------------------
# 5. Alerta por signos vitales alterados
# --------------------------------------------------------------------------
def trg_alerta_signos_vitales(ctx: dsp.Contexto) -> None:
    """Genera una alerta clinica cuando la presion arterial es elevada."""
    from db.connection import col_alertas

    signos = (ctx.documento or {}).get("signosVitales") or {}
    sistolica, diastolica = fn.parsear_presion(signos.get("presion"))
    if sistolica is None:
        return
    if sistolica < config.UMBRAL_PRESION_SISTOLICA:
        return

    col_alertas().insert_one(
        {
            "tipo": "PRESION_ELEVADA",
            "severidad": "alta" if sistolica >= 180 else "media",
            "coleccion": ctx.coleccion,
            "documentoId": ctx.documento_id,
            "pacienteId": ctx.documento.get("pacienteId"),
            "mensaje": (
                f"Presion arterial {sistolica}/{diastolica} mmHg: "
                f"{fn.clasificar_presion(signos.get('presion'))}."
            ),
            "disparador": "trg_alerta_signos_vitales",
            "atendida": False,
            "fecha": datetime.now(timezone.utc),
        }
    )


# --------------------------------------------------------------------------
# 6. Alerta por resultados de laboratorio fuera de rango
# --------------------------------------------------------------------------
def trg_alerta_lab_fuera_rango(ctx: dsp.Contexto) -> None:
    """Genera una alerta por cada valor de laboratorio fuera de referencia."""
    from db.connection import col_alertas

    anomalos = [r for r in fn.analizar_resultados(ctx.documento or {}) if r["fuera_de_rango"]]
    if not anomalos:
        return

    col_alertas().insert_many(
        [
            {
                "tipo": "LABORATORIO_FUERA_RANGO",
                "severidad": "media",
                "coleccion": ctx.coleccion,
                "documentoId": ctx.documento_id,
                "pacienteId": ctx.documento.get("pacienteId"),
                "mensaje": (
                    f"{r['parametro']}: {r['valor']} {r.get('unidad', '')} "
                    f"({r['estado']}). Rango de referencia: {r['rango']}."
                ),
                "disparador": "trg_alerta_lab_fuera_rango",
                "atendida": False,
                "fecha": datetime.now(timezone.utc),
            }
            for r in anomalos
        ]
    )


# --------------------------------------------------------------------------
# 7. Bitacora de auditoria
# --------------------------------------------------------------------------
#: Campos que jamas se copian a la bitacora, por tratarse de datos sensibles.
CAMPOS_OMITIDOS = ("passwordHash", "password")

ACCION_POR_EVENTO = {
    dsp.DESPUES_CREAR: "CREAR",
    dsp.DESPUES_ACTUALIZAR: "ACTUALIZAR",
    dsp.DESPUES_ELIMINAR: "ELIMINAR",
}


def trg_auditoria(ctx: dsp.Contexto) -> None:
    """Registra en la coleccion 'bitacora' toda escritura sobre el sistema.

    Cubre el requerimiento de trazabilidad exigido por las regulaciones del
    manejo de informacion medica (RNF-05): quien, cuando, sobre que documento y
    con que valores.
    """
    from db.connection import col_bitacora

    accion = ACCION_POR_EVENTO.get(ctx.evento)
    if accion is None:
        return

    col_bitacora().insert_one(
        {
            "fecha": datetime.now(timezone.utc),
            "usuario": ctx.usuario,
            "accion": accion,
            "coleccion": ctx.coleccion,
            "documentoId": ctx.documento_id,
            "datos": _depurar(ctx.documento),
            "datosPrevios": _depurar(ctx.documento_previo),
            "disparador": "trg_auditoria",
        }
    )


def _depurar(documento):
    """Copia el documento sin los campos sensibles."""
    if not isinstance(documento, dict):
        return None
    return {k: v for k, v in documento.items() if k not in CAMPOS_OMITIDOS}


# --------------------------------------------------------------------------
# Inscripcion de los disparadores en el motor
# --------------------------------------------------------------------------
def registrar_disparadores() -> None:
    """Inscribe todos los disparadores. Se invoca una sola vez al arrancar.

    El orden importa: las marcas de tiempo y el cifrado deben aplicarse antes de
    que la auditoria fotografie el documento.
    """
    if dsp.listar():  # ya estaban registrados
        return

    dsp.registrar(
        "trg_timestamps",
        dsp.TODAS,
        [dsp.ANTES_CREAR, dsp.ANTES_ACTUALIZAR],
        trg_timestamps,
        "Asigna createdAt y updatedAt automaticamente en toda escritura.",
    )
    dsp.registrar(
        "trg_identificacion_unica",
        config.COL_PACIENTES,
        [dsp.ANTES_CREAR, dsp.ANTES_ACTUALIZAR],
        trg_identificacion_unica,
        "Impide dos pacientes con la misma identificacion (cedula).",
    )
    dsp.registrar(
        "trg_hash_password",
        config.COL_USUARIOS,
        [dsp.ANTES_CREAR, dsp.ANTES_ACTUALIZAR],
        trg_hash_password,
        "Cifra la contrasena con PBKDF2-SHA256 antes de almacenarla.",
    )
    dsp.registrar(
        "trg_integridad_referencial",
        dsp.TODAS,
        [dsp.ANTES_ELIMINAR],
        trg_integridad_referencial,
        "Bloquea el borrado de documentos referenciados por otras colecciones.",
    )
    dsp.registrar(
        "trg_alerta_signos_vitales",
        config.COL_CONSULTAS,
        [dsp.DESPUES_CREAR],
        trg_alerta_signos_vitales,
        f"Crea una alerta si la presion sistolica es mayor o igual a "
        f"{config.UMBRAL_PRESION_SISTOLICA} mmHg.",
    )
    dsp.registrar(
        "trg_alerta_lab_fuera_rango",
        config.COL_LABORATORIO,
        [dsp.DESPUES_CREAR],
        trg_alerta_lab_fuera_rango,
        "Crea una alerta por cada valor de laboratorio fuera del rango de referencia.",
    )
    dsp.registrar(
        "trg_auditoria",
        dsp.TODAS,
        [dsp.DESPUES_CREAR, dsp.DESPUES_ACTUALIZAR, dsp.DESPUES_ELIMINAR],
        trg_auditoria,
        "Registra en la bitacora el usuario, la accion y los datos de cada escritura.",
    )
