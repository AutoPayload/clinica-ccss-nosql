# -*- coding: utf-8 -*-
"""Seguridad: cifrado de contrasenas, autenticacion y control de acceso por rol.

Implementa el requerimiento funcional RF-06 (controlar el acceso de los usuarios
segun su rol) y el requerimiento no funcional RNF-04 (confidencialidad e
integridad mediante cifrado y controles de acceso).

Las contrasenas nunca se almacenan en texto plano. Se deriva un hash con
PBKDF2-HMAC-SHA256 usando un 'salt' aleatorio distinto para cada usuario y
200 000 iteraciones. El formato almacenado es autodescriptivo:

    pbkdf2_sha256$<iteraciones>$<salt_hex>$<hash_hex>

Se emplea hashlib de la biblioteca estandar para no depender de paquetes
externos, y hmac.compare_digest para comparar en tiempo constante y evitar
ataques de temporizacion.
"""

import hashlib
import hmac
import os
import re
from datetime import datetime, timezone

import config
from core.errores import ErrorAutenticacion, ErrorPermiso, ErrorValidacion

ALGORITMO = "pbkdf2_sha256"


# --------------------------------------------------------------------------
# Cifrado de contrasenas
# --------------------------------------------------------------------------
def hashear_password(password: str) -> str:
    """Deriva el hash seguro de una contrasena en texto plano."""
    if not password or len(password) < 4:
        raise ErrorValidacion("La contrasena debe tener al menos 4 caracteres.")
    salt = os.urandom(config.LONGITUD_SALT)
    derivado = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, config.PBKDF2_ITERACIONES
    )
    return f"{ALGORITMO}${config.PBKDF2_ITERACIONES}${salt.hex()}${derivado.hex()}"


def verificar_password(password: str, almacenado: str) -> bool:
    """Compara una contrasena en texto plano contra el hash almacenado."""
    if not password or not almacenado:
        return False
    try:
        algoritmo, iteraciones, salt_hex, hash_hex = almacenado.split("$")
    except ValueError:
        # Hash con formato desconocido (por ejemplo, datos de ejemplo antiguos).
        return False
    if algoritmo != ALGORITMO:
        return False
    derivado = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iteraciones)
    )
    return hmac.compare_digest(derivado.hex(), hash_hex)


def es_hash_valido(valor: str) -> bool:
    """Indica si una cadena ya tiene el formato de hash de este modulo."""
    return isinstance(valor, str) and valor.startswith(ALGORITMO + "$")


# --------------------------------------------------------------------------
# Sesion de usuario
# --------------------------------------------------------------------------
class Sesion:
    """Representa al usuario autenticado durante la ejecucion del programa."""

    #: Sesion activa. La capa de datos la consulta para registrar la bitacora.
    actual = None

    def __init__(self, usuario: str, rol: str, centro_salud_id=None, usuario_id=None):
        self.usuario = usuario
        self.rol = rol
        self.centro_salud_id = centro_salud_id
        self.usuario_id = usuario_id
        self.inicio = datetime.now(timezone.utc)

    # -- permisos ---------------------------------------------------------
    def permiso(self, recurso: str) -> str:
        """Devuelve el nivel de permiso del rol sobre un recurso.

        Valores posibles: 'crud', 'ejecutar', 'ver', 'lectura', 'ninguno'.
        """
        return config.PERMISOS.get(self.rol, {}).get(recurso, "ninguno")

    def puede_leer(self, recurso: str) -> bool:
        return self.permiso(recurso) in ("crud", "lectura", "ver", "ejecutar")

    def puede_escribir(self, recurso: str) -> bool:
        return self.permiso(recurso) == "crud"

    def exigir_escritura(self, recurso: str) -> None:
        """Lanza ErrorPermiso si el rol no puede escribir sobre el recurso."""
        if not self.puede_escribir(recurso):
            raise ErrorPermiso(
                f"El rol '{self.rol}' no tiene permiso para modificar '{recurso}'."
            )

    def __str__(self) -> str:
        return f"{self.usuario} ({self.rol})"


def usuario_actual() -> str:
    """Nombre del usuario en sesion, para la bitacora de auditoria."""
    return Sesion.actual.usuario if Sesion.actual else "sistema"


# --------------------------------------------------------------------------
# Autenticacion
# --------------------------------------------------------------------------
def autenticar(usuario: str, password: str) -> Sesion:
    """Valida las credenciales contra la coleccion 'usuarios'.

    Devuelve una Sesion y la deja como sesion activa. Lanza ErrorAutenticacion
    si el usuario no existe, esta inactivo o la contrasena no coincide.
    """
    from db.connection import col_usuarios  # import diferido: evita ciclo

    usuario = (usuario or "").strip()
    if not usuario or not password:
        raise ErrorAutenticacion("Debe indicar usuario y contrasena.")

    documento = col_usuarios().find_one({"usuario": usuario})

    # Mensaje deliberadamente generico: no revela si el usuario existe o no.
    if not documento or not verificar_password(password, documento.get("passwordHash", "")):
        raise ErrorAutenticacion("Usuario o contrasena incorrectos.")

    if not documento.get("activo", True):
        raise ErrorAutenticacion("El usuario se encuentra inactivo. Contacte al administrador.")

    sesion = Sesion(
        usuario=documento["usuario"],
        rol=documento.get("rol", "medico"),
        centro_salud_id=documento.get("centroSaludId"),
        usuario_id=documento.get("_id"),
    )
    Sesion.actual = sesion

    col_usuarios().update_one(
        {"_id": documento["_id"]},
        {"$set": {"ultimoAcceso": datetime.now(timezone.utc)}},
    )
    return sesion


def cerrar_sesion() -> None:
    Sesion.actual = None


# --------------------------------------------------------------------------
# Utilidades de validacion
# --------------------------------------------------------------------------
def validar_nombre_usuario(nombre: str) -> str:
    """Normaliza y valida el nombre de usuario."""
    nombre = (nombre or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", nombre):
        raise ErrorValidacion(
            "El nombre de usuario debe tener entre 3 y 30 caracteres y solo "
            "puede contener letras, numeros, punto, guion y guion bajo."
        )
    return nombre


def validar_rol(rol: str) -> str:
    if rol not in config.ROLES_VALIDOS:
        raise ErrorValidacion(
            f"Rol invalido '{rol}'. Valores permitidos: {', '.join(config.ROLES_VALIDOS)}."
        )
    return rol
