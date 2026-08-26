# -*- coding: utf-8 -*-
"""Pestana de bitacora y alertas.

Muestra la evidencia de que los disparadores estan operando: la bitacora de
auditoria (trg_auditoria) y las alertas clinicas generadas automaticamente
(trg_alerta_signos_vitales y trg_alerta_lab_fuera_rango).
"""

import tkinter as tk
from tkinter import messagebox, ttk

import config
from core import funciones as fn
from db.connection import col_alertas, col_bitacora, col_pacientes
from procedures import mantenimiento_proc
from ui.componentes import TablaDatos


class PestanaBitacora(ttk.Frame):
    """Auditoria del sistema y panel de alertas."""

    def __init__(self, maestro):
        super().__init__(maestro, padding=14)
        self.var_coleccion = tk.StringVar(value="(todas)")
        self.var_accion = tk.StringVar(value="(todas)")
        self.var_usuario = tk.StringVar(value="")
        self.var_resumen = tk.StringVar(value="")
        self.var_alertas = tk.StringVar(value="")
        self.var_solo_pendientes = tk.BooleanVar(value=True)

        self._construir()
        self.refrescar()

    # ------------------------------------------------------------------
    def _construir(self):
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        encabezado = ttk.Frame(self)
        encabezado.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(encabezado, text="Bitacora de auditoria y alertas",
                  style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            encabezado,
            text=(
                "Todo cambio sobre la base de datos queda registrado por el disparador "
                "trg_auditoria (RNF-05). Las alertas las generan los disparadores clinicos."
            ),
            style="Ayuda.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        libreta = ttk.Notebook(self)
        libreta.grid(row=1, column=0, sticky="nsew")
        libreta.add(self._panel_bitacora(libreta), text="  Bitacora de auditoria  ")
        libreta.add(self._panel_alertas(libreta), text="  Alertas clinicas  ")

    # -- bitacora ---------------------------------------------------------
    def _panel_bitacora(self, maestro):
        marco = ttk.Frame(maestro, padding=12)
        marco.rowconfigure(1, weight=1)
        marco.columnconfigure(0, weight=1)

        filtros = ttk.Frame(marco)
        filtros.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        ttk.Label(filtros, text="Coleccion:").pack(side="left")
        ttk.Combobox(
            filtros, textvariable=self.var_coleccion, state="readonly", width=22,
            values=["(todas)"] + config.COLECCIONES_PRINCIPALES,
        ).pack(side="left", padx=(6, 14))

        ttk.Label(filtros, text="Accion:").pack(side="left")
        ttk.Combobox(
            filtros, textvariable=self.var_accion, state="readonly", width=14,
            values=["(todas)", "CREAR", "ACTUALIZAR", "ELIMINAR"],
        ).pack(side="left", padx=(6, 14))

        ttk.Label(filtros, text="Usuario:").pack(side="left")
        ttk.Entry(filtros, textvariable=self.var_usuario, width=16).pack(side="left", padx=(6, 14))

        ttk.Button(filtros, text="Filtrar", style="Primario.TButton",
                   command=self.refrescar).pack(side="left")
        ttk.Button(filtros, text="Depurar antiguos",
                   command=self.depurar).pack(side="left", padx=6)

        self.tabla_bitacora = TablaDatos(
            marco,
            [
                ("fecha", "Fecha y hora", 140),
                ("usuario", "Usuario", 110),
                ("accion", "Accion", 100),
                ("coleccion", "Coleccion", 170),
                ("documentoId", "Documento", 210),
                ("detalle", "Detalle del cambio", 460),
            ],
            alto=16,
        )
        self.tabla_bitacora.grid(row=1, column=0, sticky="nsew")

        ttk.Label(marco, textvariable=self.var_resumen).grid(
            row=2, column=0, sticky="w", pady=(8, 0))
        return marco

    # -- alertas ----------------------------------------------------------
    def _panel_alertas(self, maestro):
        marco = ttk.Frame(maestro, padding=12)
        marco.rowconfigure(1, weight=1)
        marco.columnconfigure(0, weight=1)

        barra = ttk.Frame(marco)
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        ttk.Checkbutton(barra, text="Mostrar solo las pendientes",
                        variable=self.var_solo_pendientes,
                        command=self.refrescar).pack(side="left")
        ttk.Button(barra, text="Actualizar", command=self.refrescar).pack(side="left", padx=12)
        ttk.Button(barra, text="Marcar todas como atendidas",
                   command=self.atender).pack(side="left")

        self.tabla_alertas = TablaDatos(
            marco,
            [
                ("fecha", "Fecha y hora", 140),
                ("severidad", "Severidad", 90),
                ("tipo", "Tipo", 200),
                ("paciente", "Paciente", 220),
                ("mensaje", "Detalle", 400),
                ("disparador", "Disparador", 210),
                ("estado", "Estado", 90),
            ],
            alto=16,
        )
        self.tabla_alertas.grid(row=1, column=0, sticky="nsew")

        ttk.Label(marco, textvariable=self.var_alertas).grid(
            row=2, column=0, sticky="w", pady=(8, 0))
        return marco

    # ------------------------------------------------------------------
    def refrescar(self):
        self._cargar_bitacora()
        self._cargar_alertas()

    def _cargar_bitacora(self):
        filtro = {}
        if self.var_coleccion.get() != "(todas)":
            filtro["coleccion"] = self.var_coleccion.get()
        if self.var_accion.get() != "(todas)":
            filtro["accion"] = self.var_accion.get()
        usuario = self.var_usuario.get().strip()
        if usuario:
            filtro["usuario"] = {"$regex": fn.escapar_regex(usuario), "$options": "i"}

        documentos = list(col_bitacora().find(filtro).sort("fecha", -1).limit(400))

        filas = [
            {
                "fecha": fn.formatear_fecha(d.get("fecha"), con_hora=True),
                "usuario": d.get("usuario", "-"),
                "accion": d.get("accion", "-"),
                "coleccion": d.get("coleccion", "-"),
                "documentoId": str(d.get("documentoId", "")),
                "detalle": self._resumir(d),
            }
            for d in documentos
        ]
        self.tabla_bitacora.cargar(filas, resaltar=lambda f: "alerta" if f["accion"] == "ELIMINAR" else None)

        total = col_bitacora().count_documents({})
        self.var_resumen.set(
            f"Mostrando {len(filas)} de {total} registros de auditoria. "
            "Los registros expiran automaticamente por el indice TTL 'ix_bitacora_ttl'."
        )

    @staticmethod
    def _resumir(registro):
        """Construye una descripcion legible de lo que cambio."""
        datos = registro.get("datos") or {}
        if registro.get("accion") == "ELIMINAR":
            etiqueta = (
                datos.get("nombre") or datos.get("usuario")
                or datos.get("codigo") or datos.get("motivo") or "documento"
            )
            return f"Se elimino: {fn.truncar(str(etiqueta), 60)}"

        campos = [c for c in datos if c not in ("createdAt", "updatedAt", "_id")]
        if not campos:
            return "Solo se actualizaron las marcas de tiempo"
        detalle = ", ".join(f"{c}={fn.truncar(str(datos[c]), 24)}" for c in campos[:4])
        if len(campos) > 4:
            detalle += f" (+{len(campos) - 4} campos)"
        return detalle

    def _cargar_alertas(self):
        filtro = {"atendida": False} if self.var_solo_pendientes.get() else {}
        documentos = list(col_alertas().find(filtro).sort("fecha", -1).limit(400))

        # Se resuelven los nombres de los pacientes en un solo viaje a la base.
        identificadores = {d["pacienteId"] for d in documentos if d.get("pacienteId")}
        nombres = {
            p["_id"]: p.get("nombre", "-")
            for p in col_pacientes().find({"_id": {"$in": list(identificadores)}}, {"nombre": 1})
        }

        filas = [
            {
                "fecha": fn.formatear_fecha(d.get("fecha"), con_hora=True),
                "severidad": d.get("severidad", "-"),
                "tipo": d.get("tipo", "-"),
                "paciente": nombres.get(d.get("pacienteId"), "No asociado"),
                "mensaje": d.get("mensaje", ""),
                "disparador": d.get("disparador", "-"),
                "estado": "Pendiente" if not d.get("atendida") else "Atendida",
            }
            for d in documentos
        ]
        self.tabla_alertas.cargar(
            filas,
            resaltar=lambda f: "alerta" if f["severidad"] == "alta" else "aviso",
        )

        pendientes = col_alertas().count_documents({"atendida": False})
        self.var_alertas.set(
            f"Mostrando {len(filas)} alertas. Pendientes de atender: {pendientes}. "
            "Todas fueron creadas automaticamente por los disparadores de procesos."
        )

    # ------------------------------------------------------------------
    def atender(self):
        pendientes = col_alertas().count_documents({"atendida": False})
        if not pendientes:
            messagebox.showinfo("Sin pendientes", "No hay alertas pendientes.", parent=self)
            return
        if not messagebox.askyesno(
            "Confirmar",
            f"Se marcaran {pendientes} alertas como atendidas. Desea continuar?",
            parent=self,
        ):
            return
        resultado = mantenimiento_proc.atender_alertas()
        messagebox.showinfo("Alertas actualizadas", resultado["mensaje"], parent=self)
        self.refrescar()

    def depurar(self):
        if not messagebox.askyesno(
            "Depurar bitacora",
            "Se eliminaran los registros de auditoria con mas de 365 dias.\n\n"
            "Desea continuar?",
            icon="warning",
            parent=self,
        ):
            return
        resultado = mantenimiento_proc.depurar_bitacora(365)
        messagebox.showinfo("Bitacora depurada", resultado["mensaje"], parent=self)
        self.refrescar()
