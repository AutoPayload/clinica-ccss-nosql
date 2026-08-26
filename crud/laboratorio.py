# -*- coding: utf-8 -*-
"""CRUD de la coleccion 'resultadosLaboratorio'."""

import config
from core import funciones as fn
from core.errores import ErrorValidacion
from crud.repositorio import BaseRepositorio, a_objectid


class RepositorioLaboratorio(BaseRepositorio):
    nombre_coleccion = config.COL_LABORATORIO
    recurso = config.COL_LABORATORIO
    etiqueta = "Resultados de laboratorio"
    campos_busqueda = ("tipoPrueba",)
    campos_objectid = ("pacienteId", "consultaId")
    campos_fecha = ("fecha",)
    orden = (("fecha", -1),)

    def validar(self, datos, es_nuevo=True):
        if es_nuevo:
            if not datos.get("pacienteId"):
                raise ErrorValidacion("Debe seleccionar el paciente de la prueba.")
            if not datos.get("tipoPrueba"):
                raise ErrorValidacion("El tipo de prueba es obligatorio.")

        valores = datos.get("valores")
        if valores is not None:
            if not isinstance(valores, list):
                raise ErrorValidacion(
                    "Los valores deben escribirse como una lista JSON, por ejemplo:\n"
                    '[{"parametro": "Hemoglobina", "valor": 13.5, "unidad": "g/dL"}]'
                )
            for entrada in valores:
                if not isinstance(entrada, dict) or "parametro" not in entrada:
                    raise ErrorValidacion(
                        "Cada valor debe ser un objeto con al menos la clave 'parametro'."
                    )

        rango = datos.get("rangoReferencia")
        if rango is not None and not isinstance(rango, dict):
            raise ErrorValidacion(
                "El rango de referencia debe ser un objeto JSON, por ejemplo:\n"
                '{"hemoglobina": "12-16 g/dL"}'
            )

    # -- consultas propias ------------------------------------------------
    def por_paciente(self, paciente_id, limite=None):
        return self.listar({"pacienteId": a_objectid(paciente_id)}, limite=limite)

    def con_analisis(self, filtro=None, limite=None):
        """Lista los resultados evaluando cada valor contra su rango."""
        documentos = self.listar(filtro, limite=limite, serializado=False)
        salida = []
        for documento in documentos:
            analisis = fn.analizar_resultados(documento)
            salida.append(
                {
                    "_id": str(documento["_id"]),
                    "tipoPrueba": documento.get("tipoPrueba"),
                    "fecha": documento.get("fecha"),
                    "pacienteId": str(documento.get("pacienteId", "")),
                    "analisis": analisis,
                    "anomalos": sum(1 for a in analisis if a["fuera_de_rango"]),
                }
            )
        return salida


laboratorio = RepositorioLaboratorio()
