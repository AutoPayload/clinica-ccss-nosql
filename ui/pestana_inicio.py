# -*- coding: utf-8 -*-
"""Pestana de inicio: estado de la conexion e indicadores generales."""

import tkinter as tk
from tkinter import ttk

import config
from core import disparadores as dsp
from db.connection import probar_conexion
from procedures.mantenimiento_proc import estadisticas_base_datos
from ui import tema
from ui.componentes import TablaDatos, TarjetaKPI


ETIQUETAS = {
    config.COL_PACIENTES: "Pacientes",
    config.COL_CONSULTAS: "Consultas",
    config.COL_ESTUDIOS: "Estudios",
    config.COL_LABORATORIO: "Laboratorio",
    config.COL_CENTROS: "Centros",
    config.COL_USUARIOS: "Usuarios",
}


class PestanaInicio(ttk.Frame):
    """Panel principal con el estado del sistema."""

    def __init__(self, maestro, sesion):
        super().__init__(maestro, padding=14)
        self.sesion = sesion
        self.tarjetas = {}
        self.var_conexion = tk.StringVar(value="Verificando conexion...")
        self.var_detalle = tk.StringVar(value="")

        self._construir()
        self.refrescar()

    def _construir(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # -- encabezado ---------------------------------------------------
        encabezado = ttk.Frame(self)
        encabezado.grid(row=0, column=0, sticky="ew")
        ttk.Label(encabezado, text="Panel general", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            encabezado,
            text=(
                "Estado de la conexion con MongoDB, volumen de informacion almacenada "
                "y disparadores activos."
            ),
            style="Ayuda.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # -- estado de la conexion ----------------------------------------
        estado = ttk.Frame(self, style="Tarjeta.TFrame", padding=(16, 12))
        estado.grid(row=1, column=0, sticky="ew", pady=(12, 12))

        self.punto = tk.Canvas(estado, width=14, height=14, highlightthickness=0,
                               background=tema.BLANCO)
        self.punto.grid(row=0, column=0, rowspan=2, padx=(0, 12))

        ttk.Label(estado, textvariable=self.var_conexion,
                  style="Blanco.TLabel", font=(tema.FUENTE, 11, "bold")).grid(
            row=0, column=1, sticky="w")
        ttk.Label(estado, textvariable=self.var_detalle,
                  style="AyudaBlanco.TLabel").grid(row=1, column=1, sticky="w")

        ttk.Button(estado, text="Verificar conexion", command=self.refrescar).grid(
            row=0, column=2, rowspan=2, padx=(20, 0))
        estado.columnconfigure(1, weight=1)

        # -- indicadores ---------------------------------------------------
        indicadores = ttk.Frame(self)
        indicadores.grid(row=2, column=0, sticky="ew")
        for columna, (coleccion, etiqueta) in enumerate(ETIQUETAS.items()):
            tarjeta = TarjetaKPI(indicadores, etiqueta, "0", "documentos")
            tarjeta.grid(row=0, column=columna, sticky="ew", padx=(0 if columna == 0 else 8, 0))
            indicadores.columnconfigure(columna, weight=1)
            self.tarjetas[coleccion] = tarjeta

        # -- detalle inferior ----------------------------------------------
        inferior = ttk.Frame(self)
        inferior.grid(row=3, column=0, sticky="nsew", pady=(14, 0))
        inferior.columnconfigure(0, weight=3)
        inferior.columnconfigure(1, weight=2)
        inferior.rowconfigure(1, weight=1)

        ttk.Label(inferior, text="Colecciones e indices",
                  style="Subtitulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.tabla_colecciones = TablaDatos(
            inferior,
            [
                ("coleccion", "Coleccion", 210),
                ("documentos", "Documentos", 100),
                ("tamanoMB", "Datos (MB)", 100),
                ("indices", "Indices", 80),
                ("tamanoIndicesMB", "Indices (MB)", 110),
            ],
            alto=11,
        )
        self.tabla_colecciones.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        ttk.Label(inferior, text="Disparadores registrados",
                  style="Subtitulo.TLabel").grid(row=0, column=1, sticky="w", pady=(0, 6))
        self.tabla_disparadores = TablaDatos(
            inferior,
            [
                ("nombre", "Disparador", 220),
                ("coleccion", "Coleccion", 140),
                ("estado", "Estado", 80),
            ],
            alto=11,
        )
        self.tabla_disparadores.grid(row=1, column=1, sticky="nsew")

    # ------------------------------------------------------------------
    def refrescar(self):
        """Actualiza el estado de conexion, los contadores y las tablas."""
        estado = probar_conexion()

        if estado["conectado"]:
            self.punto.delete("all")
            self.punto.create_oval(2, 2, 12, 12, fill=tema.VERDE, outline="")
            self.var_conexion.set(
                f"Conectado a MongoDB {estado['version_servidor']} - "
                f"base de datos '{estado['base_datos']}'"
            )
            self.var_detalle.set(
                f"Servidor: {estado['uri']}   |   "
                f"{len(estado['colecciones'])} colecciones y vistas disponibles   |   "
                f"Sesion: {self.sesion}"
            )
        else:
            self.punto.delete("all")
            self.punto.create_oval(2, 2, 12, 12, fill=tema.ROJO, outline="")
            self.var_conexion.set("Sin conexion con MongoDB")
            self.var_detalle.set(estado.get("error", ""))
            return

        try:
            estadisticas = estadisticas_base_datos()
        except Exception as e:  # noqa: BLE001
            self.var_detalle.set(f"No se pudieron leer las estadisticas: {e}")
            return

        por_coleccion = {c["coleccion"]: c for c in estadisticas["colecciones"]}
        for coleccion, tarjeta in self.tarjetas.items():
            detalle = por_coleccion.get(coleccion, {})
            tarjeta.actualizar(
                detalle.get("documentos", 0),
                f"{detalle.get('indices', 0)} indices",
            )

        self.tabla_colecciones.cargar(estadisticas["colecciones"])

        self.tabla_disparadores.cargar(
            [
                {
                    "nombre": disparador.nombre,
                    "coleccion": (
                        "todas" if disparador.coleccion == dsp.TODAS else disparador.coleccion
                    ),
                    "estado": "Activo" if disparador.activo else "Inactivo",
                }
                for disparador in dsp.listar()
            ]
        )
