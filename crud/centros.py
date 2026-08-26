# -*- coding: utf-8 -*-
"""CRUD de la coleccion 'centrosSalud'."""

import config
from core.errores import ErrorDuplicado, ErrorValidacion
from crud.repositorio import BaseRepositorio


class RepositorioCentros(BaseRepositorio):
    nombre_coleccion = config.COL_CENTROS
    recurso = config.COL_CENTROS
    etiqueta = "Centros de salud"
    campos_busqueda = ("codigo", "nombre", "tipo", "ubicacion.provincia", "ubicacion.canton")
    campos_numericos = (("capacidad", int),)
    orden = (("nombre", 1),)

    TIPOS = ("Hospital", "Clinica", "EBAIS", "Area de Salud")

    def validar(self, datos, es_nuevo=True):
        if es_nuevo:
            for campo, etiqueta in (("codigo", "Codigo"), ("nombre", "Nombre")):
                if not datos.get(campo):
                    raise ErrorValidacion(f"El campo '{etiqueta}' es obligatorio.")

        tipo = datos.get("tipo")
        if tipo and tipo not in self.TIPOS:
            raise ErrorValidacion(
                f"Tipo de centro invalido. Valores permitidos: {', '.join(self.TIPOS)}."
            )

        capacidad = datos.get("capacidad")
        if capacidad is not None and capacidad < 0:
            raise ErrorValidacion("La capacidad no puede ser negativa.")

        codigo = datos.get("codigo")
        if codigo and self.col().find_one({"codigo": codigo}, {"_id": 1}) and es_nuevo:
            raise ErrorDuplicado(f"Ya existe un centro de salud con el codigo {codigo}.")

    def opciones(self):
        """Pares (_id, nombre) para las listas desplegables de la interfaz."""
        return sorted(self.opciones_referencia("nombre"), key=lambda par: par[1])


centros = RepositorioCentros()
