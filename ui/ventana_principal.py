# -*- coding: utf-8 -*-
"""Ventana principal de la aplicacion.

Organiza el sistema en pestanas: el panel de inicio, una pestana de
mantenimiento por cada una de las seis colecciones, la reporteria, los procesos
de base de datos y la bitacora de auditoria.

Las pestanas que el rol en sesion no puede ni siquiera consultar no se crean,
de modo que el control de acceso se aplica tambien a nivel de navegacion.
"""

import tkinter as tk
from tkinter import messagebox, ttk

import config
from core.seguridad import Sesion, cerrar_sesion
from db.connection import cerrar_conexion
from ui import esquemas as esq
from ui import tema
from ui.componentes import centrar
from ui.pestana_bitacora import PestanaBitacora
from ui.pestana_crud import PestanaCRUD
from ui.pestana_inicio import PestanaInicio
from ui.pestana_procesos import PestanaProcesos
from ui.pestana_reportes import PestanaReportes


class VentanaPrincipal(tk.Tk):
    """Ventana contenedora del sistema."""

    def __init__(self, sesion):
        super().__init__()
        self.sesion = sesion
        self.reiniciar_sesion = False

        self.title(f"{config.APP_NOMBRE}  -  v{config.APP_VERSION}")
        tema.aplicar(self)
        self.minsize(1180, 700)
        centrar(self, 1420, 820)

        self._construir()
        self.protocol("WM_DELETE_WINDOW", self.salir)

    # ------------------------------------------------------------------
    def _construir(self):
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        self._barra_superior()

        self.libreta = ttk.Notebook(self)
        self.libreta.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

        # -- inicio --------------------------------------------------------
        self.inicio = PestanaInicio(self.libreta, self.sesion)
        self.libreta.add(self.inicio, text="  Inicio  ")

        # -- una pestana de CRUD por coleccion -----------------------------
        self.pestanas_crud = {}
        for esquema in esq.ESQUEMAS:
            if not self.sesion.puede_leer(esquema["coleccion"]):
                continue
            pestana = PestanaCRUD(self.libreta, esquema, al_cambiar=self.actualizar_paneles)
            self.libreta.add(pestana, text=f"  {esquema['titulo']}  ")
            self.pestanas_crud[esquema["coleccion"]] = pestana

        # -- reportes ------------------------------------------------------
        if self.sesion.puede_leer("reportes"):
            self.reportes = PestanaReportes(self.libreta)
            self.libreta.add(self.reportes, text="  Reportes  ")

        # -- procesos ------------------------------------------------------
        self.procesos = None
        if self.sesion.puede_leer("procesos"):
            self.procesos = PestanaProcesos(self.libreta, al_cambiar=self.actualizar_paneles)
            self.libreta.add(self.procesos, text="  Procesos  ")

        # -- bitacora ------------------------------------------------------
        self.bitacora = None
        if self.sesion.puede_leer("bitacora"):
            self.bitacora = PestanaBitacora(self.libreta)
            self.libreta.add(self.bitacora, text="  Bitacora  ")

        self._barra_estado()

    def _barra_superior(self):
        barra = ttk.Frame(self, style="Barra.TFrame", padding=(16, 10))
        barra.grid(row=0, column=0, sticky="ew")
        barra.columnconfigure(1, weight=1)

        titulo = ttk.Frame(barra, style="Barra.TFrame")
        titulo.grid(row=0, column=0, sticky="w")
        ttk.Label(titulo, text="CCSS  |  Sistema de Gestion de Pacientes",
                  style="BarraTitulo.TLabel").pack(anchor="w")
        ttk.Label(titulo, text="Base de datos NoSQL documental sobre MongoDB",
                  style="Barra.TLabel", font=tema.F_PEQUENA).pack(anchor="w")

        derecha = ttk.Frame(barra, style="Barra.TFrame")
        derecha.grid(row=0, column=2, sticky="e")

        ttk.Label(
            derecha,
            text=f"{self.sesion.usuario}   |   rol: {self.sesion.rol}",
            style="Barra.TLabel",
        ).pack(side="left", padx=(0, 14))

        ttk.Button(derecha, text="Cambiar de usuario", command=self.cambiar_usuario).pack(side="left")
        ttk.Button(derecha, text="Salir", command=self.salir).pack(side="left", padx=(6, 0))

    def _barra_estado(self):
        pie = ttk.Frame(self, padding=(16, 6))
        pie.grid(row=2, column=0, sticky="ew")

        permisos = ", ".join(
            f"{recurso}: {nivel}"
            for recurso, nivel in config.PERMISOS.get(self.sesion.rol, {}).items()
            if nivel != "ninguno"
        )
        ttk.Label(pie, text=f"Permisos del rol '{self.sesion.rol}'  ->  {permisos}",
                  style="Ayuda.TLabel").pack(side="left")
        ttk.Label(pie, text=f"MongoDB: {config.DB_NAME}", style="Ayuda.TLabel").pack(side="right")

    # ------------------------------------------------------------------
    def actualizar_paneles(self):
        """Refresca inicio y bitacora tras una escritura, para ver el efecto."""
        try:
            self.inicio.refrescar()
            if self.bitacora is not None:
                self.bitacora.refrescar()
            if self.procesos is not None:
                self.procesos.refrescar_disparadores()
        except Exception:  # noqa: BLE001 - un fallo al refrescar no debe cerrar la app
            pass

    def cambiar_usuario(self):
        if messagebox.askyesno("Cambiar de usuario",
                               "Se cerrara la sesion actual. Desea continuar?", parent=self):
            self.reiniciar_sesion = True
            cerrar_sesion()
            self.destroy()

    def salir(self):
        if messagebox.askyesno("Salir", "Desea cerrar el sistema?", parent=self):
            cerrar_sesion()
            cerrar_conexion()
            self.destroy()


def abrir(sesion) -> bool:
    """Abre la ventana principal. Devuelve True si se pidio cambiar de usuario."""
    ventana = VentanaPrincipal(sesion)
    ventana.mainloop()
    return ventana.reiniciar_sesion
