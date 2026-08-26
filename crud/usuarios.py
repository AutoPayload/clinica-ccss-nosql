# -*- coding: utf-8 -*-
"""CRUD de la coleccion 'usuarios'.

El cifrado de la contrasena no se hace aqui: lo aplica el disparador
trg_hash_password (core/reglas.py) antes de cada escritura. De esta manera es
imposible guardar una clave en texto plano, venga de donde venga.
"""

import config
from core.errores import ErrorDuplicado, ErrorValidacion
from core.seguridad import validar_nombre_usuario, validar_rol
from crud.repositorio import BaseRepositorio, serializar


class RepositorioUsuarios(BaseRepositorio):
    nombre_coleccion = config.COL_USUARIOS
    recurso = config.COL_USUARIOS
    etiqueta = "Usuarios del sistema"
    campos_busqueda = ("usuario", "rol", "nombreCompleto")
    campos_objectid = ("centroSaludId",)
    orden = (("usuario", 1),)

    def normalizar(self, datos):
        datos = dict(datos or {})
        if datos.get("activo") is not None and not isinstance(datos["activo"], bool):
            datos["activo"] = str(datos["activo"]).strip().lower() in (
                "true", "si", "sí", "1", "activo", "verdadero",
            )
        return super().normalizar(datos)

    def validar(self, datos, es_nuevo=True):
        if datos.get("usuario"):
            datos["usuario"] = validar_nombre_usuario(datos["usuario"])
        elif es_nuevo:
            raise ErrorValidacion("El nombre de usuario es obligatorio.")

        if datos.get("rol"):
            validar_rol(datos["rol"])
        elif es_nuevo:
            raise ErrorValidacion("Debe asignar un rol al usuario.")

        if es_nuevo and not (datos.get("password") or datos.get("passwordHash")):
            raise ErrorValidacion("Debe asignar una contrasena al usuario.")

        if es_nuevo and datos.get("usuario"):
            if self.col().find_one({"usuario": datos["usuario"]}, {"_id": 1}):
                raise ErrorDuplicado(
                    f"El nombre de usuario '{datos['usuario']}' ya esta en uso."
                )

    # -- lectura sin exponer el hash --------------------------------------
    def listar(self, filtro=None, limite=None, orden=None, serializado=True):
        """Lista usuarios ocultando el hash de la contrasena."""
        limite = limite if limite is not None else config.LIMITE_FILAS_TABLA
        cursor = (
            self.col()
            .find(filtro or {}, {"passwordHash": 0})
            .sort(list(orden or self.orden))
            .limit(limite)
        )
        return [serializar(d) if serializado else d for d in cursor]

    def obtener(self, documento_id, serializado=True):
        documento = super().obtener(documento_id, serializado=serializado)
        if isinstance(documento, dict):
            documento.pop("passwordHash", None)
        return documento

    def cambiar_password(self, usuario_id, password_nueva):
        """Cambia la contrasena; el disparador se encarga de cifrarla."""
        return self.actualizar(usuario_id, {"password": password_nueva})

    def activar(self, usuario_id, activo=True):
        return self.actualizar(usuario_id, {"activo": activo})


usuarios = RepositorioUsuarios()
