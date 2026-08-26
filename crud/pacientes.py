# -*- coding: utf-8 -*-
"""CRUD de la coleccion 'pacientes'."""

import re

import config
from core import funciones as fn
from core.errores import ErrorNoEncontrado, ErrorValidacion
from crud.repositorio import BaseRepositorio, a_objectid, serializar


class RepositorioPacientes(BaseRepositorio):
    nombre_coleccion = config.COL_PACIENTES
    recurso = config.COL_PACIENTES
    etiqueta = "Pacientes"
    campos_busqueda = ("identificacion", "nombre", "demografia.provincia", "demografia.canton")
    campos_objectid = ("centroSaludId",)
    campos_fecha = ("fechaNacimiento",)
    orden = (("nombre", 1),)

    SEXOS = ("Femenino", "Masculino", "Otro")

    def validar(self, datos, es_nuevo=True):
        if es_nuevo:
            for campo, etiqueta in (
                ("identificacion", "Identificacion"),
                ("nombre", "Nombre"),
                ("fechaNacimiento", "Fecha de nacimiento"),
                ("sexo", "Sexo"),
            ):
                if not datos.get(campo):
                    raise ErrorValidacion(f"El campo '{etiqueta}' es obligatorio.")

        identificacion = datos.get("identificacion")
        if identificacion and not re.fullmatch(r"[0-9\-]{6,20}", str(identificacion)):
            raise ErrorValidacion(
                "La identificacion solo admite numeros y guiones (entre 6 y 20 caracteres)."
            )

        nombre = datos.get("nombre")
        if nombre and len(nombre) < 3:
            raise ErrorValidacion("El nombre debe tener al menos 3 caracteres.")

        sexo = datos.get("sexo")
        if sexo and sexo not in self.SEXOS:
            raise ErrorValidacion(f"Sexo invalido. Valores permitidos: {', '.join(self.SEXOS)}.")

        nacimiento = datos.get("fechaNacimiento")
        if nacimiento is not None:
            edad = fn.calcular_edad(nacimiento)
            if edad < 0 or edad > 130:
                raise ErrorValidacion("La fecha de nacimiento no es coherente.")

    # -- consultas propias ------------------------------------------------
    def por_identificacion(self, identificacion, serializado=True):
        """Localiza un paciente por su numero de cedula."""
        documento = self.col().find_one({"identificacion": str(identificacion).strip()})
        if documento is None:
            raise ErrorNoEncontrado(
                f"No existe un paciente con la identificacion {identificacion}."
            )
        return serializar(documento) if serializado else documento

    def por_centro(self, centro_id, limite=None):
        return self.listar({"centroSaludId": a_objectid(centro_id)}, limite=limite)

    def con_edad(self, filtro=None, limite=None):
        """Lista pacientes agregando la edad calculada y su rango etario."""
        pacientes = self.listar(filtro, limite=limite, serializado=False)
        resultado = []
        for paciente in pacientes:
            edad = fn.calcular_edad(paciente.get("fechaNacimiento"))
            documento = serializar(paciente)
            documento["edad"] = edad
            documento["rangoEtario"] = fn.rango_etario(edad)
            resultado.append(documento)
        return resultado


pacientes = RepositorioPacientes()
