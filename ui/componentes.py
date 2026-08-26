# -*- coding: utf-8 -*-
"""Componentes reutilizables de la interfaz grafica.

Agrupa los widgets que aparecen en varias pantallas para no repetir codigo:
tablas con barras de desplazamiento, tarjetas de indicadores, un grafico de
barras dibujado sobre un lienzo y una consola de salida de texto.
"""

import tkinter as tk
from tkinter import ttk

from ui import tema


# --------------------------------------------------------------------------
# Tabla de datos
# --------------------------------------------------------------------------
class TablaDatos(ttk.Frame):
    """Treeview con barras de desplazamiento vertical y horizontal.

    'columnas' es una lista de tuplas (clave, etiqueta, ancho).
    """

    def __init__(self, maestro, columnas, alto=14, al_seleccionar=None, al_doble_clic=None):
        super().__init__(maestro)
        self.columnas = list(columnas)
        self.al_seleccionar = al_seleccionar
        self._filas = {}

        claves = [clave for clave, _, _ in self.columnas]
        self.arbol = ttk.Treeview(self, columns=claves, show="headings", height=alto)

        for clave, etiqueta, ancho in self.columnas:
            self.arbol.heading(clave, text=etiqueta, anchor="w")
            self.arbol.column(clave, width=self._ancho(etiqueta, ancho), minwidth=50,
                              anchor="w", stretch=False)

        vertical = ttk.Scrollbar(self, orient="vertical", command=self.arbol.yview)
        horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.arbol.xview)
        self.arbol.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)

        self.arbol.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        # Filas alternas para facilitar la lectura.
        self.arbol.tag_configure("par", background=tema.BLANCO)
        self.arbol.tag_configure("impar", background="#f7fafc")
        self.arbol.tag_configure("alerta", foreground=tema.ROJO)
        self.arbol.tag_configure("aviso", foreground=tema.AMBAR)

        if al_seleccionar:
            self.arbol.bind("<<TreeviewSelect>>", lambda e: self._seleccion())
        if al_doble_clic:
            self.arbol.bind("<Double-1>", lambda e: al_doble_clic())

    # -- datos ------------------------------------------------------------
    def cargar(self, filas, resaltar=None):
        """Sustituye el contenido de la tabla.

        'resaltar' es una funcion opcional que recibe la fila y devuelve
        'alerta', 'aviso' o None para colorear el texto.
        """
        self.limpiar()
        for indice, fila in enumerate(filas):
            valores = [self._formatear(self._valor(fila, clave)) for clave, _, _ in self.columnas]
            etiquetas = ["par" if indice % 2 == 0 else "impar"]
            if resaltar:
                marca = resaltar(fila)
                if marca:
                    etiquetas.append(marca)
            iid = self.arbol.insert("", "end", values=valores, tags=tuple(etiquetas))
            self._filas[iid] = fila

    def limpiar(self):
        self.arbol.delete(*self.arbol.get_children())
        self._filas.clear()

    @staticmethod
    def _ancho(etiqueta, solicitado):
        """Garantiza que la columna sea al menos tan ancha como su encabezado.

        Evita que titulos como 'Identificacion (cedula)' aparezcan recortados
        cuando el ancho declarado en el esquema resulta insuficiente.
        """
        return max(solicitado, len(etiqueta) * 8 + 24)

    @staticmethod
    def _valor(fila, clave):
        """Lee una clave que puede venir en notacion de punto."""
        actual = fila
        for parte in clave.split("."):
            if not isinstance(actual, dict):
                return ""
            actual = actual.get(parte)
            if actual is None:
                return ""
        return actual

    @staticmethod
    def _formatear(valor):
        from datetime import date, datetime

        if valor is None:
            return ""
        if isinstance(valor, bool):
            return "Si" if valor else "No"
        if isinstance(valor, datetime):
            return valor.strftime("%d/%m/%Y")
        if isinstance(valor, date):
            return valor.strftime("%d/%m/%Y")
        if isinstance(valor, (list, dict)):
            return f"({len(valor)} elemento{'s' if len(valor) != 1 else ''})"
        return str(valor)

    # -- seleccion --------------------------------------------------------
    def _seleccion(self):
        fila = self.fila_seleccionada()
        if fila is not None and self.al_seleccionar:
            self.al_seleccionar(fila)

    def fila_seleccionada(self):
        seleccion = self.arbol.selection()
        return self._filas.get(seleccion[0]) if seleccion else None

    def total(self):
        return len(self._filas)

    def reconfigurar(self, columnas):
        """Cambia las columnas en caliente (lo usa la pestana de reportes)."""
        self.limpiar()
        self.columnas = list(columnas)
        claves = [clave for clave, _, _ in self.columnas]
        self.arbol.configure(columns=claves)
        for clave, etiqueta, ancho in self.columnas:
            self.arbol.heading(clave, text=etiqueta, anchor="w")
            self.arbol.column(clave, width=self._ancho(etiqueta, ancho), minwidth=50,
                              anchor="w", stretch=False)


# --------------------------------------------------------------------------
# Marco desplazable
# --------------------------------------------------------------------------
class MarcoDesplazable(ttk.Frame):
    """Contenedor con barra de desplazamiento vertical.

    Se usa en los paneles cuyo contenido puede superar el alto de la ventana:
    el formulario de la pestana de mantenimiento y la columna de acciones de la
    pestana de procesos.
    """

    def __init__(self, maestro, ancho=380):
        super().__init__(maestro)
        self.lienzo = tk.Canvas(self, background=tema.GRIS_FONDO,
                                highlightthickness=0, width=ancho)
        barra = ttk.Scrollbar(self, orient="vertical", command=self.lienzo.yview)
        self.interior = ttk.Frame(self.lienzo)

        self.ventana = self.lienzo.create_window((0, 0), window=self.interior, anchor="nw")
        self.lienzo.configure(yscrollcommand=barra.set)

        self.lienzo.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.interior.bind(
            "<Configure>",
            lambda e: self.lienzo.configure(scrollregion=self.lienzo.bbox("all")),
        )
        self.lienzo.bind(
            "<Configure>",
            lambda e: self.lienzo.itemconfigure(self.ventana, width=e.width),
        )
        self.lienzo.bind("<Enter>", lambda e: self._activar_rueda(True))
        self.lienzo.bind("<Leave>", lambda e: self._activar_rueda(False))

    def _activar_rueda(self, activar):
        if activar:
            self.lienzo.bind_all("<MouseWheel>", self._rueda)
        else:
            self.lienzo.unbind_all("<MouseWheel>")

    def _rueda(self, evento):
        self.lienzo.yview_scroll(int(-evento.delta / 120), "units")


# --------------------------------------------------------------------------
# Tarjeta de indicador
# --------------------------------------------------------------------------
class TarjetaKPI(ttk.Frame):
    """Recuadro con un numero grande y su descripcion."""

    def __init__(self, maestro, titulo, valor="0", detalle=""):
        super().__init__(maestro, style="Tarjeta.TFrame", padding=(16, 12))
        self.var_valor = tk.StringVar(value=str(valor))
        self.var_detalle = tk.StringVar(value=detalle)

        ttk.Label(self, text=titulo.upper(), style="KPITexto.TLabel").pack(anchor="w")
        ttk.Label(self, textvariable=self.var_valor, style="KPI.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Label(self, textvariable=self.var_detalle, style="AyudaBlanco.TLabel").pack(anchor="w")

    def actualizar(self, valor, detalle=None):
        self.var_valor.set(str(valor))
        if detalle is not None:
            self.var_detalle.set(detalle)


# --------------------------------------------------------------------------
# Grafico de barras
# --------------------------------------------------------------------------
class GraficoBarras(tk.Canvas):
    """Grafico de barras verticales dibujado con primitivas de Tkinter.

    Se dibuja a mano en lugar de usar matplotlib para que el proyecto no
    dependa de bibliotecas externas: basta con Python y PyMongo.
    """

    MARGEN_IZQ = 55
    MARGEN_DER = 20
    MARGEN_SUP = 34
    MARGEN_INF = 62

    def __init__(self, maestro, alto=260):
        super().__init__(maestro, height=alto, background=tema.BLANCO,
                         highlightthickness=1, highlightbackground=tema.GRIS_BORDE)
        self.datos = None
        self.bind("<Configure>", lambda e: self._dibujar())

    def mostrar(self, datos):
        """'datos' es {'titulo', 'etiquetas', 'valores'} o None."""
        self.datos = datos
        self._dibujar()

    # -- dibujo -----------------------------------------------------------
    def _dibujar(self):
        self.delete("all")
        ancho = self.winfo_width()
        alto = self.winfo_height()
        if ancho < 60 or alto < 60:
            return

        if not self.datos or not self.datos.get("valores"):
            self.create_text(ancho / 2, alto / 2, text="Este reporte no genera grafico",
                             fill=tema.GRIS_TEXTO, font=tema.F_NORMAL)
            return

        etiquetas = list(self.datos["etiquetas"])
        valores = [float(v or 0) for v in self.datos["valores"]]
        maximo = max(valores) or 1

        self.create_text(ancho / 2, 16, text=self.datos.get("titulo", ""),
                         fill=tema.AZUL_OSCURO, font=(tema.FUENTE, 11, "bold"))

        x0, y0 = self.MARGEN_IZQ, self.MARGEN_SUP
        x1, y1 = ancho - self.MARGEN_DER, alto - self.MARGEN_INF
        if x1 <= x0 or y1 <= y0:
            return

        # Rejilla horizontal y escala.
        for paso in range(5):
            proporcion = paso / 4
            y = y1 - (y1 - y0) * proporcion
            self.create_line(x0, y, x1, y, fill="#eef2f6")
            self.create_text(x0 - 8, y, text=f"{maximo * proporcion:.0f}",
                             anchor="e", fill=tema.GRIS_TEXTO, font=tema.F_PEQUENA)

        self.create_line(x0, y0, x0, y1, fill=tema.GRIS_BORDE)
        self.create_line(x0, y1, x1, y1, fill=tema.GRIS_BORDE)

        # Barras.
        cantidad = len(valores)
        espacio = (x1 - x0) / cantidad
        grosor = max(6, min(58, espacio * 0.62))

        for indice, (etiqueta, valor) in enumerate(zip(etiquetas, valores)):
            centro = x0 + espacio * (indice + 0.5)
            altura = (y1 - y0) * (valor / maximo)
            tope = y1 - altura

            self.create_rectangle(
                centro - grosor / 2, tope, centro + grosor / 2, y1,
                fill=tema.AZUL, outline=tema.AZUL_OSCURO,
            )
            if valor:
                self.create_text(centro, tope - 9, text=f"{valor:g}",
                                 fill=tema.AZUL_OSCURO, font=(tema.FUENTE, 9, "bold"))

            self._etiqueta_rotada(centro, y1 + 8, str(etiqueta), espacio)

    def _etiqueta_rotada(self, x, y, texto, espacio):
        """Escribe la etiqueta girada cuando no cabe en horizontal."""
        if espacio < 58 and len(texto) > 5:
            self.create_text(x, y, text=texto, anchor="ne", angle=45,
                             fill=tema.GRIS_TEXTO, font=tema.F_PEQUENA)
        else:
            recortado = texto if len(texto) <= 14 else texto[:12] + ".."
            self.create_text(x, y, text=recortado, anchor="n",
                             fill=tema.GRIS_TEXTO, font=tema.F_PEQUENA)


# --------------------------------------------------------------------------
# Consola de salida
# --------------------------------------------------------------------------
class Consola(ttk.Frame):
    """Area de texto de solo lectura para mostrar la salida de los procesos."""

    def __init__(self, maestro, alto=12):
        super().__init__(maestro)
        self.texto = tk.Text(
            self, height=alto, wrap="word", font=tema.F_MONO,
            background="#101a24", foreground="#d6e4f0", insertbackground="#d6e4f0",
            relief="solid", borderwidth=1, padx=10, pady=8,
        )
        barra = ttk.Scrollbar(self, orient="vertical", command=self.texto.yview)
        self.texto.configure(yscrollcommand=barra.set, state="disabled")

        self.texto.grid(row=0, column=0, sticky="nsew")
        barra.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.texto.tag_configure("ok", foreground="#7ee2a8")
        self.texto.tag_configure("error", foreground="#ff8b7d")
        self.texto.tag_configure("aviso", foreground="#ffcf70")
        self.texto.tag_configure("titulo", foreground="#8fd0ff",
                                 font=("Consolas", 10, "bold"))

    def escribir(self, mensaje, etiqueta=None):
        self.texto.configure(state="normal")
        self.texto.insert("end", mensaje + "\n", etiqueta or "")
        self.texto.see("end")
        self.texto.configure(state="disabled")
        self.update_idletasks()

    def limpiar(self):
        self.texto.configure(state="normal")
        self.texto.delete("1.0", "end")
        self.texto.configure(state="disabled")


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def barra_titulo(maestro, titulo, descripcion=""):
    """Encabezado estandar de cada pestana."""
    marco = ttk.Frame(maestro)
    ttk.Label(marco, text=titulo, style="Titulo.TLabel").pack(anchor="w")
    if descripcion:
        ttk.Label(marco, text=descripcion, style="Ayuda.TLabel").pack(anchor="w", pady=(2, 0))
    return marco


def centrar(ventana, ancho, alto):
    """Centra una ventana en la pantalla."""
    ventana.update_idletasks()
    x = (ventana.winfo_screenwidth() - ancho) // 2
    y = max(0, (ventana.winfo_screenheight() - alto) // 2 - 30)
    ventana.geometry(f"{ancho}x{alto}+{x}+{y}")
