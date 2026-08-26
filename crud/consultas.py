# -*- coding: utf-8 -*-
"""CRUD de la coleccion 'consultas'."""

import config
from core.errores import ErrorValidacion
from crud.repositorio import BaseRepositorio, a_objectid


class RepositorioConsultas(BaseRepositorio):
    nombre_coleccion = config.COL_CONSULTAS
    recurso = config.COL_CONSULTAS
    etiqueta = "Consultas medicas"
    campos_busqueda = ("motivo", "diagnostico", "medico.nombre", "medico.especialidad")
    campos_objectid = ("pacienteId", "centroSaludId")
    campos_fecha = ("fecha",)
    campos_numericos = (
        ("signosVitales.frecuenciaCardiaca", int),
        ("signosVitales.temperatura", float),
        ("signosVitales.peso", float),
        ("signosVitales.talla", float),
    )
    orden = (("fecha", -1),)

    def validar(self, datos, es_nuevo=True):
        if es_nuevo:
            if not datos.get("pacienteId"):
                raise ErrorValidacion("Debe seleccionar el paciente de la consulta.")
            if not datos.get("motivo"):
                raise ErrorValidacion("El motivo de la consulta es obligatorio.")

        signos = datos.get("signosVitales") or {}
        temperatura = signos.get("temperatura")
        if temperatura is not None and not (30 <= float(temperatura) <= 45):
            raise ErrorValidacion("La temperatura debe estar entre 30 y 45 grados Celsius.")

        frecuencia = signos.get("frecuenciaCardiaca")
        if frecuencia is not None and not (20 <= int(frecuencia) <= 250):
            raise ErrorValidacion("La frecuencia cardiaca debe estar entre 20 y 250 lpm.")

        prescripciones = datos.get("prescripciones")
        if prescripciones is not None and not isinstance(prescripciones, list):
            raise ErrorValidacion(
                "Las prescripciones deben escribirse como una lista JSON, por ejemplo:\n"
                '[{"medicamento": "Losartan 50mg", "dosis": "1 tableta diaria", '
                '"duracion": "30 dias"}]'
            )

    # -- consultas propias ------------------------------------------------
    def historial(self, paciente_id, limite=None):
        """Historial clinico de un paciente, de la consulta mas reciente a la mas antigua."""
        return self.listar({"pacienteId": a_objectid(paciente_id)}, limite=limite)

    def por_centro(self, centro_id, limite=None):
        return self.listar({"centroSaludId": a_objectid(centro_id)}, limite=limite)

    def actualizar_diagnostico(self, consulta_id, diagnostico, notas=""):
        """Operacion frecuente: cerrar la consulta con su diagnostico."""
        return self.actualizar(
            consulta_id, {"diagnostico": diagnostico, "notasMedico": notas}
        )


consultas = RepositorioConsultas()
