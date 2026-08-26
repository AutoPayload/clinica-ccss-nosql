# -*- coding: utf-8 -*-
"""CRUD de la coleccion 'estudios' (imagenes medicas)."""

import config
from core.errores import ErrorValidacion
from crud.repositorio import BaseRepositorio, a_objectid


class RepositorioEstudios(BaseRepositorio):
    nombre_coleccion = config.COL_ESTUDIOS
    recurso = config.COL_ESTUDIOS
    etiqueta = "Estudios e imagenes"
    campos_busqueda = ("tipo", "resultado", "metadata.tecnico", "metadata.equipoUsado")
    campos_objectid = ("pacienteId", "consultaId")
    campos_fecha = ("fecha",)
    orden = (("fecha", -1),)

    TIPOS = ("rayosX", "ecografia", "electrocardiograma", "tomografia", "resonancia")

    def validar(self, datos, es_nuevo=True):
        if es_nuevo:
            if not datos.get("pacienteId"):
                raise ErrorValidacion("Debe seleccionar el paciente del estudio.")
            if not datos.get("tipo"):
                raise ErrorValidacion("El tipo de estudio es obligatorio.")

        tipo = datos.get("tipo")
        if tipo and tipo not in self.TIPOS:
            raise ErrorValidacion(
                f"Tipo de estudio invalido. Valores permitidos: {', '.join(self.TIPOS)}."
            )

        url = datos.get("archivoUrl")
        if url and not str(url).lower().startswith(("http://", "https://")):
            raise ErrorValidacion(
                "La referencia al archivo debe ser una direccion http:// o https://. "
                "El modelo almacena la referencia a la imagen, no la imagen misma."
            )

    def por_paciente(self, paciente_id, limite=None):
        return self.listar({"pacienteId": a_objectid(paciente_id)}, limite=limite)


estudios = RepositorioEstudios()
