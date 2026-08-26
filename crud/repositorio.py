# -*- coding: utf-8 -*-
"""Repositorio generico: el CRUD compartido por las seis colecciones.

En lugar de repetir seis veces las mismas cuatro operaciones, se define una
clase base que resuelve lo comun (conversion de tipos, filtros de busqueda,
paginacion, disparo de los triggers y control de permisos) y cada coleccion
solo declara sus particularidades. Los modulos de crud/ heredan de aqui.

Responsabilidades:

* Traducir entre la representacion de la base de datos (ObjectId, datetime) y
  la de la interfaz grafica (texto).
* Ejecutar los disparadores 'antes_*' y 'despues_*' de cada escritura.
* Verificar el permiso del rol en sesion antes de modificar datos.
"""

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

import config
from core import disparadores as dsp
from core import funciones as fn
from core.errores import (
    ErrorDuplicado,
    ErrorNoEncontrado,
    ErrorValidacion,
)
from core.seguridad import Sesion, usuario_actual
from db.connection import coleccion as obtener_coleccion


# --------------------------------------------------------------------------
# Utilidades de conversion
# --------------------------------------------------------------------------
def a_objectid(valor):
    """Convierte a ObjectId. Devuelve None si el valor esta vacio."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, ObjectId):
        return valor
    try:
        return ObjectId(str(valor))
    except (InvalidId, TypeError) as e:
        raise ErrorValidacion(f"El identificador '{valor}' no es valido.") from e


def serializar(documento):
    """Convierte ObjectId a texto de forma recursiva, para mostrar en pantalla."""
    if isinstance(documento, ObjectId):
        return str(documento)
    if isinstance(documento, dict):
        return {k: serializar(v) for k, v in documento.items()}
    if isinstance(documento, list):
        return [serializar(v) for v in documento]
    return documento


def obtener_anidado(documento, clave, por_defecto=None):
    """Lee una clave con puntos, por ejemplo 'demografia.provincia'."""
    actual = documento
    for parte in clave.split("."):
        if not isinstance(actual, dict) or parte not in actual:
            return por_defecto
        actual = actual[parte]
    return actual


def fijar_anidado(documento, clave, valor):
    """Escribe una clave con puntos creando los subdocumentos necesarios."""
    partes = clave.split(".")
    actual = documento
    for parte in partes[:-1]:
        if not isinstance(actual.get(parte), dict):
            actual[parte] = {}
        actual = actual[parte]
    actual[partes[-1]] = valor


def expandir_claves(plano: dict) -> dict:
    """Convierte {'demografia.provincia': 'Cartago'} en subdocumentos reales.

    La interfaz grafica identifica los campos anidados con notacion de punto.
    Al insertar hay que expandirlos, porque MongoDB guardaria un campo llamado
    literalmente 'demografia.provincia' en lugar del subdocumento esperado.
    """
    resultado = {}
    for clave, valor in (plano or {}).items():
        if "." in clave:
            fijar_anidado(resultado, clave, valor)
        else:
            resultado[clave] = valor
    return resultado


def aplanar_para_set(documento: dict, prefijo: str = "") -> dict:
    """Convierte subdocumentos en rutas con punto aptas para el operador $set.

    Es la operacion inversa de expandir_claves y resulta imprescindible al
    actualizar: {'$set': {'demografia': {...}}} reemplaza el subdocumento
    completo y borra los campos que no se enviaron, mientras que
    {'$set': {'demografia.provincia': ...}} modifica solo lo indicado.
    """
    plano = {}
    for clave, valor in (documento or {}).items():
        ruta = f"{prefijo}{clave}"
        if isinstance(valor, dict) and valor:
            plano.update(aplanar_para_set(valor, prefijo=f"{ruta}."))
        else:
            plano[ruta] = valor
    return plano


# --------------------------------------------------------------------------
# Repositorio base
# --------------------------------------------------------------------------
class BaseRepositorio:
    """CRUD generico sobre una coleccion de MongoDB."""

    #: Nombre de la coleccion en MongoDB.
    nombre_coleccion = None
    #: Recurso usado para consultar los permisos del rol (config.PERMISOS).
    recurso = None
    #: Etiqueta legible que se muestra en la interfaz.
    etiqueta = ""
    #: Campos de texto sobre los que actua la busqueda rapida.
    campos_busqueda = ()
    #: Campos que deben almacenarse como ObjectId.
    campos_objectid = ()
    #: Campos que deben almacenarse como datetime.
    campos_fecha = ()
    #: Campos numericos: (clave, tipo) donde tipo es int o float.
    campos_numericos = ()
    #: Orden por defecto de los listados.
    orden = (("_id", -1),)

    # -- acceso -----------------------------------------------------------
    def col(self):
        return obtener_coleccion(self.nombre_coleccion)

    @property
    def clave_permiso(self):
        return self.recurso or self.nombre_coleccion

    # -- normalizacion ----------------------------------------------------
    def normalizar(self, datos: dict) -> dict:
        """Convierte los valores recibidos de la interfaz a los tipos de Mongo.

        Los campos vacios se descartan para no ensuciar los documentos con
        cadenas en blanco, y las claves con punto se expanden a subdocumentos
        para que los disparadores vean siempre la estructura real del documento.
        """
        limpio = {}
        for clave, valor in (datos or {}).items():
            if clave == "_id":
                continue
            if isinstance(valor, str):
                valor = valor.strip()
            if valor is None or valor == "":
                continue

            if clave in self.campos_objectid:
                valor = a_objectid(valor)
            elif clave in self.campos_fecha:
                convertida = fn.parsear_fecha(valor)
                if convertida is None:
                    raise ErrorValidacion(
                        f"La fecha de '{clave}' no es valida. Use el formato dd/mm/aaaa."
                    )
                valor = convertida
            else:
                for campo, tipo in self.campos_numericos:
                    if campo == clave:
                        valor = self._convertir_numero(clave, valor, tipo)
                        break

            limpio[clave] = valor
        return expandir_claves(limpio)

    @staticmethod
    def _convertir_numero(clave, valor, tipo):
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return tipo(valor)
        try:
            return tipo(str(valor).replace(",", "."))
        except (TypeError, ValueError) as e:
            esperado = "un numero entero" if tipo is int else "un numero"
            raise ErrorValidacion(f"El campo '{clave}' debe ser {esperado}.") from e

    def validar(self, datos: dict, es_nuevo: bool = True) -> None:
        """Gancho para las validaciones propias de cada coleccion."""

    # -- permisos ---------------------------------------------------------
    def _exigir_escritura(self):
        if Sesion.actual is not None:
            Sesion.actual.exigir_escritura(self.clave_permiso)

    # ------------------------------------------------------------------
    # CREATE
    # ------------------------------------------------------------------
    def crear(self, datos: dict) -> str:
        """Inserta un documento y devuelve su _id como texto."""
        self._exigir_escritura()
        documento = self.normalizar(datos)
        self.validar(documento, es_nuevo=True)

        contexto = dsp.Contexto(
            coleccion=self.nombre_coleccion,
            evento=dsp.ANTES_CREAR,
            documento=documento,
            usuario=usuario_actual(),
        )
        dsp.disparar(contexto)

        try:
            resultado = self.col().insert_one(contexto.documento)
        except DuplicateKeyError as e:
            raise ErrorDuplicado(
                "Ya existe un registro con ese valor unico. "
                f"Detalle: {e.details.get('keyValue', '')}"
            ) from e

        contexto.evento = dsp.DESPUES_CREAR
        contexto.documento_id = resultado.inserted_id
        contexto.resultado = resultado
        dsp.disparar(contexto)

        return str(resultado.inserted_id)

    # ------------------------------------------------------------------
    # READ
    # ------------------------------------------------------------------
    def obtener(self, documento_id, serializado: bool = True):
        """Devuelve un documento por su _id. Lanza ErrorNoEncontrado si no existe."""
        documento = self.col().find_one({"_id": a_objectid(documento_id)})
        if documento is None:
            raise ErrorNoEncontrado(
                f"No se encontro el registro solicitado en '{self.nombre_coleccion}'."
            )
        return serializar(documento) if serializado else documento

    def listar(self, filtro=None, limite=None, orden=None, serializado: bool = True):
        """Devuelve una lista de documentos ordenada y limitada."""
        limite = limite if limite is not None else config.LIMITE_FILAS_TABLA
        cursor = self.col().find(filtro or {}).sort(list(orden or self.orden)).limit(limite)
        return [serializar(d) if serializado else d for d in cursor]

    def buscar(self, texto: str, limite=None, serializado: bool = True):
        """Busqueda rapida por coincidencia parcial sobre campos_busqueda."""
        texto = (texto or "").strip()
        if not texto:
            return self.listar(limite=limite, serializado=serializado)

        patron = fn.escapar_regex(texto)
        condiciones = [
            {campo: {"$regex": patron, "$options": "i"}} for campo in self.campos_busqueda
        ]
        if not condiciones:
            return self.listar(limite=limite, serializado=serializado)
        return self.listar({"$or": condiciones}, limite=limite, serializado=serializado)

    def contar(self, filtro=None) -> int:
        return self.col().count_documents(filtro or {})

    # ------------------------------------------------------------------
    # UPDATE
    # ------------------------------------------------------------------
    def actualizar(self, documento_id, campos: dict) -> int:
        """Modifica un documento. Devuelve la cantidad de documentos alterados."""
        self._exigir_escritura()
        oid = a_objectid(documento_id)

        previo = self.col().find_one({"_id": oid})
        if previo is None:
            raise ErrorNoEncontrado(
                f"No se encontro el registro que intenta modificar en "
                f"'{self.nombre_coleccion}'."
            )

        cambios = self.normalizar(campos)
        self.validar(cambios, es_nuevo=False)

        contexto = dsp.Contexto(
            coleccion=self.nombre_coleccion,
            evento=dsp.ANTES_ACTUALIZAR,
            documento=cambios,
            documento_id=oid,
            documento_previo=previo,
            usuario=usuario_actual(),
        )
        dsp.disparar(contexto)

        # Se aplanan los subdocumentos para modificar solo los campos enviados
        # y no reemplazar el subdocumento completo.
        cambios_planos = aplanar_para_set(contexto.documento)
        operacion = {"$set": cambios_planos}

        # Los campos que la interfaz envio vacios y que existian antes se
        # eliminan del documento.
        borrables = [
            clave
            for clave, valor in (campos or {}).items()
            if clave != "_id"
            and (valor is None or (isinstance(valor, str) and not valor.strip()))
            and clave not in cambios_planos
            and obtener_anidado(previo, clave) is not None
        ]
        if borrables:
            operacion["$unset"] = {clave: "" for clave in borrables}

        if not cambios_planos and "$unset" not in operacion:
            raise ErrorValidacion("No se indico ningun cambio que guardar.")

        try:
            resultado = self.col().update_one({"_id": oid}, operacion)
        except DuplicateKeyError as e:
            raise ErrorDuplicado(
                f"El cambio genera un duplicado: {e.details.get('keyValue', '')}"
            ) from e

        contexto.evento = dsp.DESPUES_ACTUALIZAR
        contexto.resultado = resultado
        dsp.disparar(contexto)

        return resultado.modified_count

    # ------------------------------------------------------------------
    # DELETE
    # ------------------------------------------------------------------
    def eliminar(self, documento_id) -> int:
        """Elimina un documento. Devuelve la cantidad de documentos borrados."""
        self._exigir_escritura()
        oid = a_objectid(documento_id)

        previo = self.col().find_one({"_id": oid})
        if previo is None:
            raise ErrorNoEncontrado(
                f"No se encontro el registro que intenta eliminar en "
                f"'{self.nombre_coleccion}'."
            )

        contexto = dsp.Contexto(
            coleccion=self.nombre_coleccion,
            evento=dsp.ANTES_ELIMINAR,
            documento=previo,
            documento_id=oid,
            documento_previo=previo,
            usuario=usuario_actual(),
        )
        dsp.disparar(contexto)

        resultado = self.col().delete_one({"_id": oid})

        contexto.evento = dsp.DESPUES_ELIMINAR
        contexto.resultado = resultado
        dsp.disparar(contexto)

        return resultado.deleted_count

    # ------------------------------------------------------------------
    # Apoyo a la interfaz
    # ------------------------------------------------------------------
    def opciones_referencia(self, campo_etiqueta="nombre", limite=200):
        """Devuelve pares (_id, etiqueta) para llenar listas desplegables."""
        proyeccion = {campo_etiqueta: 1}
        return [
            (str(d["_id"]), d.get(campo_etiqueta, str(d["_id"])))
            for d in self.col().find({}, proyeccion).limit(limite)
        ]
