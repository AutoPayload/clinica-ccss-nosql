# -*- coding: utf-8 -*-
"""Capa de conexion a MongoDB.

Responsabilidad unica: crear y mantener un unico cliente de MongoDB para toda
la aplicacion y exponer las colecciones del modelo documental.

Aspectos de seguridad aplicados (criterio 1 de la rubrica):

1. La cadena de conexion nunca se escribe en el codigo fuente: se lee desde la
   variable de entorno MONGO_URI (ver config.py).
2. Se definen tiempos de espera explicitos para que un servidor caido no deje
   la interfaz grafica bloqueada indefinidamente.
3. La conexion se valida con el comando 'ping' antes de darla por buena, de modo
   que el error se detecta al arrancar y no a mitad de una operacion.
4. Se reutiliza un unico MongoClient (patron singleton). MongoClient ya maneja
   internamente un pool de conexiones y crear uno por operacion es un error
   frecuente que agota los descriptores del servidor.
"""

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

import config
from core.errores import ErrorConexion

# Cliente compartido por toda la aplicacion.
_cliente = None
_base_datos = None


def obtener_cliente() -> MongoClient:
    """Devuelve el MongoClient compartido, creandolo la primera vez."""
    global _cliente
    if _cliente is None:
        _cliente = MongoClient(
            config.MONGO_URI,
            serverSelectionTimeoutMS=config.TIMEOUT_SELECCION_SERVIDOR,
            connectTimeoutMS=config.TIMEOUT_CONEXION,
            socketTimeoutMS=config.TIMEOUT_SOCKET,
            maxPoolSize=config.TAMANO_POOL,
            appname=config.APP_NOMBRE,
            retryWrites=True,
        )
    return _cliente


def obtener_bd():
    """Devuelve la base de datos verificando previamente la conexion."""
    global _base_datos
    if _base_datos is None:
        cliente = obtener_cliente()
        try:
            cliente.admin.command("ping")
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            raise ErrorConexion(
                "No fue posible conectarse a MongoDB en "
                f"{_uri_segura()}.\n\nDetalle: {e}"
            ) from e
        _base_datos = cliente[config.DB_NAME]
    return _base_datos


def probar_conexion() -> dict:
    """Comprueba la conexion y devuelve un resumen del estado del servidor.

    Lo utiliza la pantalla de inicio para mostrar el estado en tiempo real.
    """
    cliente = obtener_cliente()
    try:
        cliente.admin.command("ping")
        info = cliente.server_info()
        bd = cliente[config.DB_NAME]
        return {
            "conectado": True,
            "uri": _uri_segura(),
            "base_datos": config.DB_NAME,
            "version_servidor": info.get("version", "desconocida"),
            "colecciones": sorted(bd.list_collection_names()),
        }
    except Exception as e:  # noqa: BLE001 - se reporta cualquier fallo al usuario
        return {
            "conectado": False,
            "uri": _uri_segura(),
            "base_datos": config.DB_NAME,
            "error": str(e),
            "colecciones": [],
        }


def cerrar_conexion() -> None:
    """Cierra el cliente. Se invoca al salir de la aplicacion."""
    global _cliente, _base_datos
    if _cliente is not None:
        _cliente.close()
    _cliente = None
    _base_datos = None


def _uri_segura() -> str:
    """Devuelve la URI ocultando la contrasena, apta para mostrar en pantalla."""
    uri = config.MONGO_URI
    if "@" in uri and "//" in uri:
        esquema, resto = uri.split("//", 1)
        credenciales, servidor = resto.split("@", 1)
        usuario = credenciales.split(":", 1)[0]
        return f"{esquema}//{usuario}:*****@{servidor}"
    return uri


# --------------------------------------------------------------------------
# Acceso directo a las colecciones del modelo documental
# --------------------------------------------------------------------------
def coleccion(nombre: str):
    """Devuelve una coleccion por su nombre."""
    return obtener_bd()[nombre]


def col_pacientes():
    return coleccion(config.COL_PACIENTES)


def col_consultas():
    return coleccion(config.COL_CONSULTAS)


def col_estudios():
    return coleccion(config.COL_ESTUDIOS)


def col_laboratorio():
    return coleccion(config.COL_LABORATORIO)


def col_centros():
    return coleccion(config.COL_CENTROS)


def col_usuarios():
    return coleccion(config.COL_USUARIOS)


def col_bitacora():
    return coleccion(config.COL_BITACORA)


def col_alertas():
    return coleccion(config.COL_ALERTAS)


if __name__ == "__main__":
    estado = probar_conexion()
    if estado["conectado"]:
        print(f"[OK] Conectado a MongoDB {estado['version_servidor']}")
        print(f"[OK] Base de datos: {estado['base_datos']}")
        print(f"[OK] Colecciones disponibles: {estado['colecciones']}")
    else:
        print(f"[ERROR] {estado['error']}")
