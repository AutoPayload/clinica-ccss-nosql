# -*- coding: utf-8 -*-
"""Excepciones de dominio del sistema.

Se definen excepciones propias para poder distinguir en la interfaz grafica
entre un error de validacion de negocio (que se muestra al usuario como un
mensaje comprensible) y un error tecnico inesperado (que se registra).
"""


class ErrorDominio(Exception):
    """Clase base de todos los errores de negocio del sistema."""


class ErrorValidacion(ErrorDominio):
    """Los datos enviados no cumplen las reglas del negocio."""


class ErrorNoEncontrado(ErrorDominio):
    """El documento solicitado no existe en la base de datos."""


class ErrorDuplicado(ErrorDominio):
    """Ya existe un documento con la misma clave unica."""


class ErrorIntegridad(ErrorDominio):
    """La operacion rompe la integridad referencial entre colecciones."""


class ErrorAutenticacion(ErrorDominio):
    """Credenciales invalidas o usuario inactivo."""


class ErrorPermiso(ErrorDominio):
    """El rol del usuario no autoriza la operacion solicitada."""


class ErrorConexion(ErrorDominio):
    """No fue posible establecer comunicacion con MongoDB."""
