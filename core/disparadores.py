# -*- coding: utf-8 -*-
"""Motor de disparadores de procesos (triggers).

MongoDB no ofrece disparadores declarativos como los de un motor relacional
(CREATE TRIGGER). Las alternativas reales son dos:

1. **Change Streams**: el servidor publica un flujo de cambios que la aplicacion
   escucha para reaccionar *despues* del hecho. Requiere que el despliegue sea
   un replica set o un cluster fragmentado, por lo que no funciona sobre una
   instancia independiente (standalone). Se documenta en docs/DISPARADORES.md y
   se implementa de forma opcional en escuchar_cambios().

2. **Disparadores en la capa de acceso a datos**: la propia aplicacion define
   ganchos que se ejecutan antes y despues de cada escritura. Esta es la
   estrategia principal del sistema porque funciona en cualquier despliegue,
   permite *cancelar* la operacion (algo que un change stream no puede hacer,
   pues llega tarde) y deja la logica documentada y probada en un solo lugar.

Este modulo implementa el motor: registro, activacion y disparo. Los
disparadores concretos del negocio viven en core/reglas.py.
"""

from collections import OrderedDict

# --------------------------------------------------------------------------
# Eventos soportados
# --------------------------------------------------------------------------
ANTES_CREAR = "antes_crear"
DESPUES_CREAR = "despues_crear"
ANTES_ACTUALIZAR = "antes_actualizar"
DESPUES_ACTUALIZAR = "despues_actualizar"
ANTES_ELIMINAR = "antes_eliminar"
DESPUES_ELIMINAR = "despues_eliminar"

EVENTOS = (
    ANTES_CREAR,
    DESPUES_CREAR,
    ANTES_ACTUALIZAR,
    DESPUES_ACTUALIZAR,
    ANTES_ELIMINAR,
    DESPUES_ELIMINAR,
)

#: Comodin: el disparador aplica a todas las colecciones.
TODAS = "*"


class Contexto:
    """Informacion que recibe un disparador sobre la operacion en curso.

    Atributos:
        coleccion: nombre de la coleccion afectada.
        evento: uno de los eventos declarados arriba.
        documento: datos que se van a escribir. Los disparadores 'antes_*'
            pueden modificarlo y sus cambios se persisten.
        documento_id: _id del documento (disponible salvo en antes_crear).
        documento_previo: estado del documento antes de la operacion, usado por
            la auditoria y por las validaciones de integridad.
        resultado: valor devuelto por la operacion (solo en eventos 'despues_*').
        usuario: nombre del usuario que ejecuta la operacion.
    """

    __slots__ = (
        "coleccion",
        "evento",
        "documento",
        "documento_id",
        "documento_previo",
        "resultado",
        "usuario",
    )

    def __init__(
        self,
        coleccion,
        evento,
        documento=None,
        documento_id=None,
        documento_previo=None,
        resultado=None,
        usuario="sistema",
    ):
        self.coleccion = coleccion
        self.evento = evento
        self.documento = documento if documento is not None else {}
        self.documento_id = documento_id
        self.documento_previo = documento_previo
        self.resultado = resultado
        self.usuario = usuario

    def __repr__(self):
        return f"<Contexto {self.coleccion}.{self.evento} id={self.documento_id}>"


class Disparador:
    """Definicion de un disparador registrado en el motor."""

    def __init__(self, nombre, coleccion, eventos, funcion, descripcion=""):
        self.nombre = nombre
        self.coleccion = coleccion
        self.eventos = tuple(eventos)
        self.funcion = funcion
        self.descripcion = descripcion
        self.activo = True
        self.ejecuciones = 0

    def aplica(self, coleccion, evento) -> bool:
        if evento not in self.eventos:
            return False
        return self.coleccion == TODAS or self.coleccion == coleccion

    def __repr__(self):
        estado = "activo" if self.activo else "inactivo"
        return f"<Disparador {self.nombre} [{estado}]>"


# Registro ordenado: el orden de inscripcion define el orden de ejecucion, lo
# que importa porque unos disparadores preparan datos para otros (por ejemplo,
# trg_timestamps se ejecuta antes que trg_auditoria).
_registro = OrderedDict()


def registrar(nombre, coleccion, eventos, funcion, descripcion=""):
    """Inscribe un disparador en el motor."""
    for evento in eventos:
        if evento not in EVENTOS:
            raise ValueError(f"Evento desconocido: {evento}")
    _registro[nombre] = Disparador(nombre, coleccion, eventos, funcion, descripcion)
    return _registro[nombre]


def disparar(contexto: Contexto) -> Contexto:
    """Ejecuta todos los disparadores activos que apliquen al contexto.

    Los disparadores 'antes_*' que lancen una excepcion cancelan la operacion:
    el repositorio no captura el error y este llega hasta la interfaz, donde se
    muestra al usuario. Los disparadores 'despues_*' son efectos secundarios
    (auditoria, alertas) y sus fallos no deben tumbar una operacion que ya se
    escribio correctamente, por lo que se registran y se continua.
    """
    es_previo = contexto.evento.startswith("antes_")
    for disparador in _registro.values():
        if not disparador.activo:
            continue
        if not disparador.aplica(contexto.coleccion, contexto.evento):
            continue
        if es_previo:
            disparador.funcion(contexto)
            disparador.ejecuciones += 1
        else:
            try:
                disparador.funcion(contexto)
                disparador.ejecuciones += 1
            except Exception as e:  # noqa: BLE001
                print(f"[AVISO] Disparador '{disparador.nombre}' fallo: {e}")
    return contexto


# --------------------------------------------------------------------------
# Administracion (la usa la pestana "Procesos" de la interfaz grafica)
# --------------------------------------------------------------------------
def listar():
    """Devuelve la lista de disparadores registrados con su estado."""
    return list(_registro.values())


def obtener(nombre):
    return _registro.get(nombre)


def activar(nombre, activo=True):
    disparador = _registro.get(nombre)
    if disparador:
        disparador.activo = activo
    return disparador


def reiniciar_contadores():
    for disparador in _registro.values():
        disparador.ejecuciones = 0


def limpiar_registro():
    """Vacia el registro. Uso exclusivo de las pruebas."""
    _registro.clear()


# --------------------------------------------------------------------------
# Disparadores nativos de MongoDB mediante Change Streams (opcional)
# --------------------------------------------------------------------------
def soporta_change_streams() -> bool:
    """Indica si el despliegue actual admite change streams.

    Solo estan disponibles sobre replica sets o clusters fragmentados, nunca
    sobre una instancia independiente.
    """
    from db.connection import obtener_cliente

    try:
        estado = obtener_cliente().admin.command("hello")
        return "setName" in estado or estado.get("msg") == "isdbgrid"
    except Exception:  # noqa: BLE001
        return False


def escuchar_cambios(coleccion, callback, detener=None):
    """Escucha en tiempo real los cambios de una coleccion.

    Pensado para ejecutarse en un hilo aparte. 'detener' es un threading.Event
    que permite finalizar la escucha de forma ordenada al cerrar la aplicacion.
    """
    from db.connection import coleccion as obtener_coleccion

    with obtener_coleccion(coleccion).watch(full_document="updateLookup") as flujo:
        for cambio in flujo:
            if detener is not None and detener.is_set():
                break
            callback(cambio)
