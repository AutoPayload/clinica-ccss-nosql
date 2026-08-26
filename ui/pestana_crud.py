# -*- coding: utf-8 -*-
"""Pestana generica de mantenimiento (CRUD).

Una sola clase atiende las seis colecciones del sistema: construye el
formulario, la tabla y los botones a partir de la descripcion declarativa de
ui/esquemas.py. Asi el comportamiento es identico en todas las pantallas y
agregar una coleccion nueva no exige programar otra interfaz.

Disposicion: la tabla ocupa la parte izquierda y el formulario la derecha,
separados por un divisor que la persona usuaria puede desplazar.
"""

import json
import tkinter as tk
from tkinter import messagebox, ttk

from core import funciones as fn
from core.errores import ErrorDominio
from core.seguridad import Sesion
from crud.repositorio import obtener_anidado
from ui import esquemas as esq
from ui import tema
from ui.componentes import MarcoDesplazable, TablaDatos


class PestanaCRUD(ttk.Frame):
    """Mantenimiento completo de una coleccion."""

    def __init__(self, maestro, esquema, al_cambiar=None):
        super().__init__(maestro, padding=14)
        self.esquema = esquema
        self.repositorio = esquema["repositorio"]
        self.al_cambiar = al_cambiar

        self.widgets = {}          # clave -> widget de captura
        self.variables = {}        # clave -> variable de Tk
        self.referencias = {}      # clave -> {etiqueta: id}
        self.seleccionado = None   # _id del documento en edicion

        self.var_busqueda = tk.StringVar()
        self.var_estado = tk.StringVar(value="Listo.")
        self.var_conteo = tk.StringVar(value="")
        self.var_modo = tk.StringVar(value="Nuevo registro")

        self._construir()
        self.refrescar()

    # ------------------------------------------------------------------
    # Construccion de la interfaz
    # ------------------------------------------------------------------
    def _construir(self):
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)

        # -- encabezado ---------------------------------------------------
        encabezado = ttk.Frame(self)
        encabezado.grid(row=0, column=0, sticky="ew")
        ttk.Label(encabezado, text=self.esquema["titulo"], style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(encabezado, text=self.esquema["descripcion"], style="Ayuda.TLabel",
                  wraplength=1000, justify="left").pack(anchor="w", pady=(2, 0))

        # -- barra de busqueda --------------------------------------------
        barra = ttk.Frame(self)
        barra.grid(row=1, column=0, sticky="ew", pady=(12, 8))

        ttk.Label(barra, text="Buscar:").pack(side="left")
        entrada = ttk.Entry(barra, textvariable=self.var_busqueda, width=34)
        entrada.pack(side="left", padx=(6, 6))
        entrada.bind("<Return>", lambda e: self.buscar())

        ttk.Button(barra, text="Buscar", style="Primario.TButton",
                   command=self.buscar).pack(side="left", padx=2)
        ttk.Button(barra, text="Ver todos", command=self.refrescar).pack(side="left", padx=2)
        ttk.Label(barra, textvariable=self.var_conteo, style="Ayuda.TLabel").pack(side="left", padx=14)

        campos_busqueda = ", ".join(self.repositorio.campos_busqueda)
        if campos_busqueda:
            ttk.Label(barra, text=f"Campos: {campos_busqueda}",
                      style="Ayuda.TLabel").pack(side="right")

        # -- cuerpo: tabla + formulario -----------------------------------
        divisor = ttk.PanedWindow(self, orient="horizontal")
        divisor.grid(row=2, column=0, sticky="nsew")

        izquierda = ttk.Frame(divisor)
        self.tabla = TablaDatos(
            izquierda,
            esq.columnas_tabla(self.esquema),
            alto=18,
            al_seleccionar=self._cargar_en_formulario,
        )
        self.tabla.pack(fill="both", expand=True)
        divisor.add(izquierda, weight=3)

        derecha = ttk.Frame(divisor)
        self._construir_formulario(derecha)
        divisor.add(derecha, weight=2)

        # -- barra de estado ----------------------------------------------
        pie = ttk.Frame(self)
        pie.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        self.etiqueta_estado = ttk.Label(pie, textvariable=self.var_estado, style="Ayuda.TLabel")
        self.etiqueta_estado.pack(side="left")

    def _construir_formulario(self, maestro):
        maestro.rowconfigure(1, weight=1)
        maestro.columnconfigure(0, weight=1)

        titulo = ttk.Frame(maestro)
        titulo.grid(row=0, column=0, sticky="ew", padx=(14, 0), pady=(0, 8))
        ttk.Label(titulo, textvariable=self.var_modo, style="Subtitulo.TLabel").pack(anchor="w")

        desplazable = MarcoDesplazable(maestro)
        desplazable.grid(row=1, column=0, sticky="nsew", padx=(14, 0))
        contenedor = desplazable.interior
        contenedor.columnconfigure(0, weight=1)

        for fila, definicion in enumerate(self.esquema["campos"]):
            self._crear_campo(contenedor, fila, definicion)

        # -- botones -------------------------------------------------------
        botones = ttk.Frame(maestro)
        botones.grid(row=2, column=0, sticky="ew", padx=(14, 0), pady=(10, 0))

        self.boton_nuevo = ttk.Button(botones, text="Nuevo", command=self.nuevo)
        self.boton_nuevo.pack(side="left", padx=(0, 6))

        self.boton_guardar = ttk.Button(botones, text="Guardar", style="Primario.TButton",
                                        command=self.guardar)
        self.boton_guardar.pack(side="left", padx=6)

        self.boton_eliminar = ttk.Button(botones, text="Eliminar", style="Peligro.TButton",
                                         command=self.eliminar)
        self.boton_eliminar.pack(side="left", padx=6)

        self._aplicar_permisos()

    def _crear_campo(self, maestro, fila, definicion):
        clave = definicion["clave"]
        tipo = definicion["tipo"]

        marco = ttk.Frame(maestro)
        marco.grid(row=fila, column=0, sticky="ew", pady=(0, 8), padx=(0, 12))
        marco.columnconfigure(0, weight=1)

        etiqueta = definicion["etiqueta"] + (" *" if definicion["requerido"] else "")
        ttk.Label(marco, text=etiqueta, font=(tema.FUENTE, 9, "bold")).grid(
            row=0, column=0, sticky="w"
        )

        if tipo == "booleano":
            variable = tk.BooleanVar(value=True)
            widget = ttk.Checkbutton(marco, variable=variable, text="Si")
            widget.grid(row=1, column=0, sticky="w", pady=(2, 0))

        elif tipo in ("lista", "referencia"):
            variable = tk.StringVar()
            valores = list(definicion["opciones"] or [])
            widget = ttk.Combobox(marco, textvariable=variable, values=valores,
                                  state="readonly", width=32)
            widget.grid(row=1, column=0, sticky="ew", pady=(2, 0))
            if tipo == "referencia":
                self._cargar_referencia(definicion, widget)

        elif tipo in ("texto_largo", "json"):
            variable = None
            widget = tk.Text(marco, height=4 if tipo == "texto_largo" else 5, wrap="word",
                             font=tema.F_MONO if tipo == "json" else tema.F_NORMAL,
                             relief="solid", borderwidth=1, background=tema.BLANCO)
            widget.grid(row=1, column=0, sticky="ew", pady=(2, 0))

        else:  # texto, entero, decimal, fecha, password
            variable = tk.StringVar()
            widget = ttk.Entry(marco, textvariable=variable, width=34,
                               show="*" if tipo == "password" else "")
            widget.grid(row=1, column=0, sticky="ew", pady=(2, 0))

        if definicion["ayuda"]:
            ttk.Label(marco, text=definicion["ayuda"], style="Ayuda.TLabel",
                      wraplength=330, justify="left").grid(row=2, column=0, sticky="w", pady=(2, 0))

        self.widgets[clave] = widget
        self.variables[clave] = variable

    def _cargar_referencia(self, definicion, combo):
        """Llena un desplegable con los documentos de otra coleccion."""
        from crud import REPOSITORIOS

        repositorio = REPOSITORIOS.get(definicion["referencia"])
        if repositorio is None:
            return

        campo_etiqueta = definicion["etiqueta_referencia"]
        mapa = {"(sin asignar)": ""}
        try:
            for documento in repositorio.listar(limite=300):
                texto = documento.get(campo_etiqueta) or documento.get("nombre") or documento["_id"]
                if definicion["referencia"] == "consultas":
                    texto = f"{fn.formatear_fecha(documento.get('fecha'))} - {texto}"
                # Se agrega el final del _id para distinguir homonimos.
                etiqueta = f"{texto}  [{documento['_id'][-6:]}]"
                mapa[etiqueta] = documento["_id"]
        except ErrorDominio:
            pass

        self.referencias[definicion["clave"]] = mapa
        combo.configure(values=list(mapa.keys()))

    def _aplicar_permisos(self):
        """Deshabilita los botones de escritura cuando el rol no lo permite."""
        puede = True
        if Sesion.actual is not None:
            puede = Sesion.actual.puede_escribir(self.repositorio.clave_permiso)

        estado = "normal" if puede else "disabled"
        for boton in (self.boton_nuevo, self.boton_guardar, self.boton_eliminar):
            boton.configure(state=estado)

        if not puede:
            self.var_estado.set(
                f"Su rol '{Sesion.actual.rol}' tiene acceso de solo lectura sobre esta coleccion."
            )

    # ------------------------------------------------------------------
    # Lectura de datos
    # ------------------------------------------------------------------
    def refrescar(self):
        self.var_busqueda.set("")
        self._cargar_tabla(self.repositorio.listar())

    def buscar(self):
        texto = self.var_busqueda.get().strip()
        try:
            filas = self.repositorio.buscar(texto) if texto else self.repositorio.listar()
        except ErrorDominio as e:
            self._error(str(e))
            return
        self._cargar_tabla(filas)
        if texto:
            self._estado(f"Se encontraron {len(filas)} registros que coinciden con '{texto}'.")

    def _cargar_tabla(self, filas):
        self.tabla.cargar(filas)
        total = self.repositorio.contar()
        self.var_conteo.set(f"Mostrando {len(filas)} de {total} registros")
        self.nuevo(limpiar_estado=False)

    # ------------------------------------------------------------------
    # Formulario
    # ------------------------------------------------------------------
    def nuevo(self, limpiar_estado=True):
        """Vacia el formulario para capturar un registro nuevo."""
        self.seleccionado = None
        self.var_modo.set("Nuevo registro")
        for definicion in self.esquema["campos"]:
            self._fijar_valor(definicion, None)
        if limpiar_estado:
            self._estado("Formulario limpio. Complete los campos y presione Guardar.")

    def _cargar_en_formulario(self, documento):
        """Vuelca el documento seleccionado en la tabla dentro del formulario."""
        self.seleccionado = documento.get("_id")
        etiqueta = (
            documento.get("nombre")
            or documento.get("usuario")
            or documento.get("motivo")
            or documento.get("tipoPrueba")
            or documento.get("tipo")
            or self.seleccionado
        )
        self.var_modo.set(f"Editando: {fn.truncar(str(etiqueta), 32)}")

        for definicion in self.esquema["campos"]:
            self._fijar_valor(definicion, obtener_anidado(documento, definicion["clave"]))

        self._estado("Registro cargado. Modifique los campos y presione Guardar.")

    def _fijar_valor(self, definicion, valor):
        clave, tipo = definicion["clave"], definicion["tipo"]
        widget = self.widgets[clave]
        variable = self.variables[clave]

        if tipo == "booleano":
            variable.set(True if valor is None else bool(valor))

        elif tipo == "referencia":
            mapa = self.referencias.get(clave, {})
            texto = "(sin asignar)"
            if valor:
                for etiqueta, identificador in mapa.items():
                    if identificador == str(valor):
                        texto = etiqueta
                        break
            variable.set(texto)

        elif tipo == "lista":
            variable.set(str(valor) if valor else "")

        elif tipo in ("texto_largo", "json"):
            widget.delete("1.0", "end")
            if valor is not None:
                if tipo == "json":
                    widget.insert("1.0", json.dumps(valor, ensure_ascii=False, indent=2))
                else:
                    widget.insert("1.0", str(valor))

        elif tipo == "fecha":
            variable.set(fn.formatear_fecha(valor))

        elif tipo == "password":
            variable.set("")

        else:
            variable.set("" if valor is None else str(valor))

    def _leer_formulario(self):
        """Recoge los valores capturados y los devuelve como diccionario."""
        datos = {}
        for definicion in self.esquema["campos"]:
            clave, tipo = definicion["clave"], definicion["tipo"]
            widget = self.widgets[clave]

            if tipo == "booleano":
                datos[clave] = self.variables[clave].get()

            elif tipo == "referencia":
                etiqueta = self.variables[clave].get()
                datos[clave] = self.referencias.get(clave, {}).get(etiqueta, "")

            elif tipo in ("texto_largo", "json"):
                texto = widget.get("1.0", "end").strip()
                if tipo == "json" and texto:
                    try:
                        datos[clave] = json.loads(texto)
                    except json.JSONDecodeError as e:
                        raise ErrorDominio(
                            f"El campo '{definicion['etiqueta']}' no contiene un JSON "
                            f"valido.\n\nDetalle: {e}"
                        ) from e
                else:
                    datos[clave] = texto

            else:
                datos[clave] = self.variables[clave].get().strip()

        # La contrasena vacia significa "no cambiar".
        if not datos.get("password"):
            datos.pop("password", None)

        return datos

    # ------------------------------------------------------------------
    # Escritura
    # ------------------------------------------------------------------
    def guardar(self):
        try:
            datos = self._leer_formulario()

            if self.seleccionado:
                modificados = self.repositorio.actualizar(self.seleccionado, datos)
                mensaje = (
                    "Registro actualizado correctamente."
                    if modificados
                    else "No hubo cambios que guardar."
                )
            else:
                nuevo_id = self.repositorio.crear(datos)
                mensaje = f"Registro creado correctamente (_id: {nuevo_id})."

            self.refrescar()
            self._exito(mensaje)
            self._notificar()

        except ErrorDominio as e:
            self._error(str(e))
            messagebox.showwarning("No se pudo guardar", str(e), parent=self)
        except Exception as e:  # noqa: BLE001
            self._error(f"Error inesperado: {e}")
            messagebox.showerror("Error", f"Ocurrio un error inesperado:\n\n{e}", parent=self)

    def eliminar(self):
        if not self.seleccionado:
            messagebox.showinfo(
                "Seleccione un registro",
                "Debe seleccionar en la tabla el registro que desea eliminar.",
                parent=self,
            )
            return

        if not messagebox.askyesno(
            "Confirmar eliminacion",
            "Esta accion no se puede deshacer.\n\n"
            "La eliminacion queda registrada en la bitacora de auditoria.\n\n"
            "Desea eliminar el registro seleccionado?",
            icon="warning",
            parent=self,
        ):
            return

        try:
            eliminados = self.repositorio.eliminar(self.seleccionado)
            self.refrescar()
            self._exito(f"Se elimino {eliminados} registro.")
            self._notificar()
        except ErrorDominio as e:
            self._error(str(e))
            messagebox.showwarning("No se pudo eliminar", str(e), parent=self)

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def _notificar(self):
        if self.al_cambiar:
            self.al_cambiar()

    def _estado(self, mensaje):
        self.var_estado.set(mensaje)
        self.etiqueta_estado.configure(style="Ayuda.TLabel")

    def _exito(self, mensaje):
        self.var_estado.set(mensaje)
        self.etiqueta_estado.configure(style="Exito.TLabel")

    def _error(self, mensaje):
        self.var_estado.set(fn.truncar(mensaje.replace("\n", " "), 150))
        self.etiqueta_estado.configure(style="Error.TLabel")
