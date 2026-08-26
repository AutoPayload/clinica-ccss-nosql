# -*- coding: utf-8 -*-
"""Pestana de reporteria.

Presenta el catalogo de reportes definido en reports/reportes.py. Al elegir uno,
la pestana genera automaticamente los campos de captura que ese reporte declara,
ejecuta la agregacion, muestra el resultado en una tabla y dibuja el grafico
correspondiente. El resultado puede exportarse a CSV.
"""

import os
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from reports import reportes
from ui import tema
from ui.componentes import GraficoBarras, TablaDatos


class PestanaReportes(ttk.Frame):
    """Generador interactivo de reportes."""

    def __init__(self, maestro):
        super().__init__(maestro, padding=14)
        self.parametros = {}       # clave -> variable de Tk
        self.resultado = None
        self.var_titulo = tk.StringVar(value="Seleccione un reporte")
        self.var_resumen = tk.StringVar(value="")
        self.var_descripcion = tk.StringVar(value="")

        self._construir()
        self.lista.selection_set(0)
        self._al_elegir()

    # ------------------------------------------------------------------
    def _construir(self):
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        encabezado = ttk.Frame(self)
        encabezado.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(encabezado, text="Reportes y consultas analiticas",
                  style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            encabezado,
            text=(
                "Cada reporte ejecuta un pipeline de agregacion de MongoDB con los "
                "parametros que usted indique (RF-05)."
            ),
            style="Ayuda.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        divisor = ttk.PanedWindow(self, orient="horizontal")
        divisor.grid(row=1, column=0, sticky="nsew")

        # -- panel izquierdo: catalogo y parametros -----------------------
        izquierda = ttk.Frame(divisor, padding=(0, 0, 12, 0))
        izquierda.rowconfigure(1, weight=1)
        izquierda.columnconfigure(0, weight=1)

        ttk.Label(izquierda, text="Catalogo de reportes",
                  style="Subtitulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.lista = tk.Listbox(
            izquierda, height=11, font=tema.F_NORMAL, activestyle="none",
            relief="solid", borderwidth=1, background=tema.BLANCO,
            selectbackground=tema.AZUL, selectforeground=tema.BLANCO,
            highlightthickness=0, exportselection=False,
        )
        for reporte in reportes.REPORTES:
            self.lista.insert("end", reporte["nombre"])
        self.lista.grid(row=1, column=0, sticky="nsew")
        self.lista.bind("<<ListboxSelect>>", lambda e: self._al_elegir())

        ttk.Label(izquierda, textvariable=self.var_descripcion, style="Ayuda.TLabel",
                  wraplength=300, justify="left").grid(row=2, column=0, sticky="w", pady=(8, 8))

        self.marco_parametros = ttk.LabelFrame(izquierda, text="Parametros", padding=10)
        self.marco_parametros.grid(row=3, column=0, sticky="ew")
        self.marco_parametros.columnconfigure(0, weight=1)

        acciones = ttk.Frame(izquierda)
        acciones.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(acciones, text="Generar reporte", style="Primario.TButton",
                   command=self.generar).pack(side="left")
        ttk.Button(acciones, text="Exportar CSV", command=self.exportar).pack(side="left", padx=6)

        divisor.add(izquierda, weight=1)

        # -- panel derecho: resultado --------------------------------------
        derecha = ttk.Frame(divisor)
        derecha.rowconfigure(1, weight=3)
        derecha.rowconfigure(3, weight=2)
        derecha.columnconfigure(0, weight=1)

        ttk.Label(derecha, textvariable=self.var_titulo, style="Subtitulo.TLabel",
                  wraplength=900, justify="left").grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.tabla = TablaDatos(derecha, [("mensaje", "Resultado", 400)], alto=12)
        self.tabla.grid(row=1, column=0, sticky="nsew")

        ttk.Label(derecha, textvariable=self.var_resumen, style="Ayuda.TLabel",
                  wraplength=900, justify="left").grid(row=2, column=0, sticky="w", pady=(6, 8))

        self.grafico = GraficoBarras(derecha, alto=240)
        self.grafico.grid(row=3, column=0, sticky="nsew")

        divisor.add(derecha, weight=3)

    # ------------------------------------------------------------------
    def _reporte_actual(self):
        seleccion = self.lista.curselection()
        indice = seleccion[0] if seleccion else 0
        return reportes.REPORTES[indice]

    def _al_elegir(self):
        """Reconstruye los campos de parametros del reporte seleccionado."""
        reporte = self._reporte_actual()
        self.var_descripcion.set(reporte["descripcion"])

        for hijo in self.marco_parametros.winfo_children():
            hijo.destroy()
        self.parametros.clear()

        if not reporte["parametros"]:
            ttk.Label(self.marco_parametros, text="Este reporte no requiere parametros.",
                      style="Ayuda.TLabel").grid(row=0, column=0, sticky="w")
            return

        for fila, definicion in enumerate(reporte["parametros"]):
            ttk.Label(self.marco_parametros, text=definicion["etiqueta"],
                      font=(tema.FUENTE, 9, "bold")).grid(
                row=fila * 2, column=0, sticky="w", pady=(4 if fila else 0, 0))

            if definicion["tipo"] == "booleano":
                variable = tk.BooleanVar(value=str(definicion["valor"]).lower() in ("si", "true", "1"))
                ttk.Checkbutton(self.marco_parametros, variable=variable, text="Si").grid(
                    row=fila * 2 + 1, column=0, sticky="w")
            else:
                variable = tk.StringVar(value=definicion["valor"])
                ttk.Entry(self.marco_parametros, textvariable=variable, width=26).grid(
                    row=fila * 2 + 1, column=0, sticky="ew", pady=(2, 0))

            self.parametros[definicion["clave"]] = variable

    # ------------------------------------------------------------------
    def generar(self):
        reporte = self._reporte_actual()
        valores = {clave: variable.get() for clave, variable in self.parametros.items()}

        try:
            self.resultado = reportes.ejecutar(reporte["clave"], valores)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(
                "No se pudo generar el reporte",
                f"Ocurrio un error al ejecutar la agregacion:\n\n{e}",
                parent=self,
            )
            return

        self.var_titulo.set(self.resultado["titulo"])
        self.var_resumen.set(self.resultado.get("resumen", ""))
        self.tabla.reconfigurar(self.resultado["columnas"])
        self.tabla.cargar(self.resultado["filas"], resaltar=self._resaltar)
        self.grafico.mostrar(self.resultado.get("grafico"))

    @staticmethod
    def _resaltar(fila):
        """Colorea en rojo las filas que representan un hallazgo clinico."""
        if fila.get("estado") in ("Alto", "Bajo") or fila.get("riesgo") == "Alto":
            return "alerta"
        if fila.get("severidad") == "alta" or fila.get("riesgo") == "Moderado":
            return "aviso"
        return None

    def exportar(self):
        if not self.resultado:
            messagebox.showinfo("Genere primero el reporte",
                                "Debe generar un reporte antes de exportarlo.", parent=self)
            return

        propuesto = (
            f"{self._reporte_actual()['clave']}_"
            f"{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
        )
        ruta = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar reporte como CSV",
            defaultextension=".csv",
            initialfile=propuesto,
            filetypes=[("Archivo CSV", "*.csv"), ("Todos los archivos", "*.*")],
        )
        if not ruta:
            return

        try:
            reportes.exportar_csv(self.resultado, ruta)
        except OSError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self)
            return

        messagebox.showinfo(
            "Reporte exportado",
            f"El reporte se guardo en:\n\n{os.path.abspath(ruta)}",
            parent=self,
        )
