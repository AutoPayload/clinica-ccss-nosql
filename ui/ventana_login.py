# -*- coding: utf-8 -*-
"""Ventana de inicio de sesion.

Primera pantalla del sistema. Verifica la conexion con MongoDB y autentica al
usuario contra la coleccion 'usuarios', donde las contrasenas estan cifradas con
PBKDF2-SHA256. Ninguna otra pantalla se abre sin una sesion valida.
"""

import tkinter as tk
from tkinter import ttk

import config
from core.errores import ErrorAutenticacion, ErrorConexion
from core.seguridad import autenticar
from db.connection import probar_conexion
from ui import tema
from ui.componentes import centrar


class VentanaLogin(tk.Tk):
    """Dialogo de autenticacion. Devuelve la sesion en el atributo 'sesion'."""

    def __init__(self):
        super().__init__()
        self.sesion = None

        self.title(f"{config.APP_NOMBRE} - Inicio de sesion")
        self.resizable(False, False)
        tema.aplicar(self)

        self.var_usuario = tk.StringVar()
        self.var_password = tk.StringVar()
        self.var_mensaje = tk.StringVar()
        self.var_conexion = tk.StringVar(value="Verificando conexion...")

        self._construir()
        centrar(self, 460, 500)
        self.after(120, self._verificar_conexion)
        self.protocol("WM_DELETE_WINDOW", self._cancelar)

    # ------------------------------------------------------------------
    def _construir(self):
        # -- franja superior ----------------------------------------------
        cabecera = tk.Frame(self, background=tema.AZUL_OSCURO, height=118)
        cabecera.pack(fill="x")
        cabecera.pack_propagate(False)

        tk.Label(
            cabecera, text="CCSS", background=tema.AZUL_OSCURO, foreground=tema.BLANCO,
            font=(tema.FUENTE, 26, "bold"),
        ).pack(pady=(22, 0))
        tk.Label(
            cabecera, text="Sistema de Gestion de Pacientes",
            background=tema.AZUL_OSCURO, foreground="#b9d4ea", font=(tema.FUENTE, 11),
        ).pack()

        # -- formulario ----------------------------------------------------
        cuerpo = ttk.Frame(self, padding=(34, 24, 34, 10))
        cuerpo.pack(fill="both", expand=True)
        cuerpo.columnconfigure(0, weight=1)

        ttk.Label(cuerpo, text="Iniciar sesion", style="Subtitulo.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 14))

        ttk.Label(cuerpo, text="Usuario", font=(tema.FUENTE, 9, "bold")).grid(
            row=1, column=0, sticky="w")
        entrada_usuario = ttk.Entry(cuerpo, textvariable=self.var_usuario, font=tema.F_MEDIA)
        entrada_usuario.grid(row=2, column=0, sticky="ew", pady=(3, 12), ipady=3)

        ttk.Label(cuerpo, text="Contrasena", font=(tema.FUENTE, 9, "bold")).grid(
            row=3, column=0, sticky="w")
        entrada_password = ttk.Entry(cuerpo, textvariable=self.var_password, show="*",
                                     font=tema.F_MEDIA)
        entrada_password.grid(row=4, column=0, sticky="ew", pady=(3, 6), ipady=3)

        self.etiqueta_mensaje = ttk.Label(cuerpo, textvariable=self.var_mensaje,
                                          style="Error.TLabel", wraplength=380, justify="left")
        self.etiqueta_mensaje.grid(row=5, column=0, sticky="w", pady=(2, 8))

        self.boton = ttk.Button(cuerpo, text="Ingresar", style="Primario.TButton",
                                command=self.ingresar)
        self.boton.grid(row=6, column=0, sticky="ew", ipady=4)

        # -- ayuda para la demostracion ------------------------------------
        ayuda = ttk.Frame(cuerpo, style="Tarjeta.TFrame", padding=10)
        ayuda.grid(row=7, column=0, sticky="ew", pady=(16, 0))
        ttk.Label(ayuda, text="USUARIOS DE PRUEBA", style="KPITexto.TLabel").pack(anchor="w")
        for usuario, clave, rol in (
            ("admin", "admin123", "acceso total"),
            ("jguillen", "medico123", "rol medico"),
            ("mlab", "lab123", "rol laboratorio"),
        ):
            ttk.Label(ayuda, text=f"{usuario} / {clave}  -  {rol}",
                      style="AyudaBlanco.TLabel").pack(anchor="w")

        # -- pie -----------------------------------------------------------
        pie = ttk.Frame(self, padding=(34, 0, 34, 14))
        pie.pack(fill="x")
        self.etiqueta_conexion = ttk.Label(pie, textvariable=self.var_conexion, style="Ayuda.TLabel")
        self.etiqueta_conexion.pack(anchor="w")

        entrada_usuario.focus_set()
        self.bind("<Return>", lambda e: self.ingresar())
        self.bind("<Escape>", lambda e: self._cancelar())

    # ------------------------------------------------------------------
    def _verificar_conexion(self):
        estado = probar_conexion()
        if estado["conectado"]:
            self.var_conexion.set(
                f"Conectado a MongoDB {estado['version_servidor']} - {estado['base_datos']}"
            )
            self.etiqueta_conexion.configure(style="Exito.TLabel")
        else:
            self.var_conexion.set(f"Sin conexion: {estado.get('error', '')[:110]}")
            self.etiqueta_conexion.configure(style="Error.TLabel")
            self.var_mensaje.set(
                "No hay conexion con la base de datos. Verifique que el servicio "
                "de MongoDB este iniciado."
            )
            self.boton.configure(state="disabled")

    def ingresar(self):
        self.var_mensaje.set("")
        try:
            self.sesion = autenticar(self.var_usuario.get(), self.var_password.get())
        except (ErrorAutenticacion, ErrorConexion) as e:
            self.var_mensaje.set(str(e))
            self.var_password.set("")
            return
        self.destroy()

    def _cancelar(self):
        self.sesion = None
        self.destroy()


def solicitar_sesion():
    """Muestra el login y devuelve la sesion, o None si se cancelo."""
    ventana = VentanaLogin()
    ventana.mainloop()
    return ventana.sesion
