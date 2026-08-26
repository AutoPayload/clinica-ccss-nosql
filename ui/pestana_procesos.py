# -*- coding: utf-8 -*-
"""Pestana de procesos: procedimientos, cursores, vistas y disparadores.

Reune en una sola pantalla los objetos de base de datos que no forman parte del
mantenimiento diario pero que el proyecto debe demostrar: los procedimientos
almacenados, los cursores de procesamiento masivo, las vistas de MongoDB y la
administracion de los disparadores.
"""

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from core import cursores
from core import disparadores as dsp
from core.errores import ErrorDominio
from procedures import mantenimiento_proc
from procedures.consultas_proc import registrar_atencion_completa
from procedures.pacientes_proc import expediente_completo
from ui import tema
from ui.componentes import Consola, MarcoDesplazable, TablaDatos
from views import vistas


class PestanaProcesos(ttk.Frame):
    """Ejecucion de procedimientos, cursores y administracion de vistas."""

    def __init__(self, maestro, al_cambiar=None):
        super().__init__(maestro, padding=14)
        self.al_cambiar = al_cambiar
        self.var_cedula = tk.StringVar()
        self.var_dias = tk.StringVar(value="365")
        self.var_edad = tk.StringVar(value="60")

        self._construir()
        self.refrescar_disparadores()

    # ------------------------------------------------------------------
    def _construir(self):
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        encabezado = ttk.Frame(self)
        encabezado.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(encabezado, text="Procesos de base de datos",
                  style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            encabezado,
            text=(
                "Procedimientos almacenados, cursores de procesamiento masivo, vistas "
                "de MongoDB y disparadores de procesos."
            ),
            style="Ayuda.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        cuerpo = ttk.PanedWindow(self, orient="horizontal")
        cuerpo.grid(row=1, column=0, sticky="nsew")

        # La columna de acciones es desplazable: reune cuatro bloques que no
        # caben juntos en pantallas de menor altura.
        izquierda = MarcoDesplazable(cuerpo, ancho=420)
        izquierda.interior.columnconfigure(0, weight=1)
        self._construir_acciones(izquierda.interior)
        cuerpo.add(izquierda, weight=1)

        derecha = ttk.Frame(cuerpo)
        derecha.rowconfigure(1, weight=1)
        derecha.columnconfigure(0, weight=1)
        ttk.Label(derecha, text="Salida de la ejecucion",
                  style="Subtitulo.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.consola = Consola(derecha, alto=22)
        self.consola.grid(row=1, column=0, sticky="nsew")
        ttk.Button(derecha, text="Limpiar salida",
                   command=self.consola.limpiar).grid(row=2, column=0, sticky="e", pady=(6, 0))
        cuerpo.add(derecha, weight=2)

        self.consola.escribir("Sistema de Gestion de Pacientes - CCSS", "titulo")
        self.consola.escribir(
            "Seleccione un proceso del panel izquierdo para ejecutarlo.\n")

    def _construir_acciones(self, maestro):
        # -- procedimientos almacenados -----------------------------------
        procedimientos = ttk.LabelFrame(maestro, text="Procedimientos almacenados", padding=10)
        procedimientos.grid(row=0, column=0, sticky="ew")
        procedimientos.columnconfigure(1, weight=1)

        ttk.Label(procedimientos, text="Cedula:").grid(row=0, column=0, sticky="w")
        ttk.Entry(procedimientos, textvariable=self.var_cedula, width=16).grid(
            row=0, column=1, sticky="ew", padx=(6, 0))
        ttk.Button(procedimientos, text="expediente_completo()", style="Primario.TButton",
                   command=self.ejecutar_expediente).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(8, 4))
        ttk.Button(procedimientos, text="registrar_atencion_completa()  (demostracion)",
                   command=self.ejecutar_atencion).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(procedimientos, text="estadisticas_base_datos()",
                   command=self.ejecutar_estadisticas).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=2)

        # -- cursores -------------------------------------------------------
        marco_cursores = ttk.LabelFrame(maestro, text="Cursores y procesamiento masivo", padding=10)
        marco_cursores.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        marco_cursores.columnconfigure(1, weight=1)

        ttk.Label(marco_cursores, text="Edad minima:").grid(row=0, column=0, sticky="w")
        ttk.Entry(marco_cursores, textvariable=self.var_edad, width=8).grid(
            row=0, column=1, sticky="w", padx=(6, 0))
        ttk.Button(marco_cursores, text="procesar_pacientes_por_edad()",
                   command=self.ejecutar_cursor_edad).grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(8, 4))

        ttk.Label(marco_cursores, text="Dias de antiguedad:").grid(row=2, column=0, sticky="w")
        ttk.Entry(marco_cursores, textvariable=self.var_dias, width=8).grid(
            row=2, column=1, sticky="w", padx=(6, 0))
        ttk.Button(marco_cursores, text="archivar_consultas_antiguas()  (bulk_write)",
                   command=self.ejecutar_archivado).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(8, 2))
        ttk.Button(marco_cursores, text="desarchivar_consultas()",
                   command=self.ejecutar_desarchivado).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=2)
        ttk.Button(marco_cursores, text="reprocesar_alertas()",
                   command=self.ejecutar_reproceso).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=2)

        # -- vistas ---------------------------------------------------------
        marco_vistas = ttk.LabelFrame(maestro, text="Vistas de MongoDB", padding=10)
        marco_vistas.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        marco_vistas.columnconfigure(0, weight=1)

        ttk.Button(marco_vistas, text="Crear / recrear las vistas",
                   command=self.crear_vistas).grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Button(marco_vistas, text="Consultar v_pacientes_por_centro",
                   command=lambda: self.consultar_vista(vistas.VISTA_PACIENTES_CENTRO)).grid(
            row=1, column=0, sticky="ew", pady=2)
        ttk.Button(marco_vistas, text="Consultar v_consultas_detalladas",
                   command=lambda: self.consultar_vista(vistas.VISTA_CONSULTAS_DETALLE)).grid(
            row=2, column=0, sticky="ew", pady=2)
        ttk.Button(marco_vistas, text="Consultar v_alertas_pendientes",
                   command=lambda: self.consultar_vista(vistas.VISTA_ALERTAS_PENDIENTES)).grid(
            row=3, column=0, sticky="ew", pady=2)

        # -- disparadores ---------------------------------------------------
        marco_disparadores = ttk.LabelFrame(maestro, text="Disparadores de procesos", padding=10)
        marco_disparadores.grid(row=3, column=0, sticky="ew", pady=(10, 10))
        marco_disparadores.rowconfigure(0, weight=1)
        marco_disparadores.columnconfigure(0, weight=1)

        self.tabla_disparadores = TablaDatos(
            marco_disparadores,
            [
                ("nombre", "Disparador", 190),
                ("eventos", "Eventos", 150),
                ("ejecuciones", "Ejec.", 55),
                ("estado", "Estado", 70),
            ],
            alto=7,
        )
        self.tabla_disparadores.grid(row=0, column=0, sticky="nsew")

        botones = ttk.Frame(marco_disparadores)
        botones.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(botones, text="Activar / desactivar",
                   command=self.alternar_disparador).pack(side="left")
        ttk.Button(botones, text="Ver detalle",
                   command=self.detalle_disparador).pack(side="left", padx=6)
        ttk.Button(botones, text="Actualizar",
                   command=self.refrescar_disparadores).pack(side="left")

    # ------------------------------------------------------------------
    # Utilidades de ejecucion
    # ------------------------------------------------------------------
    def _titulo(self, texto):
        self.consola.escribir("")
        self.consola.escribir("=" * 62, "titulo")
        self.consola.escribir(texto, "titulo")
        self.consola.escribir("=" * 62, "titulo")

    def _ejecutar(self, titulo, funcion):
        """Ejecuta una operacion mostrando su resultado en la consola.

        Las operaciones largas corren en un hilo aparte para que la ventana no
        se congele; la escritura en la consola se reprograma en el hilo de la
        interfaz con after(), que es la unica forma segura de tocar widgets de
        Tkinter desde otro hilo.
        """
        self._titulo(titulo)

        def tarea():
            try:
                resultado = funcion()
            except ErrorDominio as e:
                self.after(0, lambda: self.consola.escribir(f"[ERROR] {e}", "error"))
                return
            except Exception as e:  # noqa: BLE001
                self.after(0, lambda: self.consola.escribir(
                    f"[ERROR] {type(e).__name__}: {e}", "error"))
                return
            self.after(0, lambda: self._mostrar_resultado(resultado))

        threading.Thread(target=tarea, daemon=True).start()

    def _mostrar_resultado(self, resultado):
        if isinstance(resultado, dict) and "mensaje" in resultado:
            self.consola.escribir(f"[OK] {resultado['mensaje']}", "ok")
            for clave, valor in resultado.items():
                if clave != "mensaje" and not isinstance(valor, (list, dict)):
                    self.consola.escribir(f"     {clave}: {valor}")
        if self.al_cambiar:
            self.al_cambiar()

    def _progreso(self, mensaje):
        self.after(0, lambda: self.consola.escribir(f"     {mensaje}"))

    # ------------------------------------------------------------------
    # Procedimientos
    # ------------------------------------------------------------------
    def ejecutar_expediente(self):
        cedula = self.var_cedula.get().strip()
        if not cedula:
            messagebox.showinfo("Indique la cedula",
                                "Escriba la cedula del paciente.", parent=self)
            return

        self._titulo(f"expediente_completo(identificacion='{cedula}')")
        try:
            from crud import pacientes

            paciente = pacientes.por_identificacion(cedula, serializado=False)
            expediente = expediente_completo(paciente["_id"])
        except ErrorDominio as e:
            self.consola.escribir(f"[ERROR] {e}", "error")
            return

        datos = expediente["paciente"]
        resumen = expediente["resumen"]

        self.consola.escribir(f"Paciente     : {datos['nombre']}", "ok")
        self.consola.escribir(f"Cedula       : {datos['identificacion']}")
        self.consola.escribir(f"Edad         : {datos['edad']} anos ({datos['rangoEtario']})")
        self.consola.escribir(f"Sexo         : {datos['sexo']}")
        self.consola.escribir(f"Centro       : {datos['centro']}")
        self.consola.escribir(
            f"Ubicacion    : {datos['demografia'].get('provincia', '-')}, "
            f"{datos['demografia'].get('canton', '-')}"
        )
        self.consola.escribir("")
        self.consola.escribir(f"Consultas    : {resumen['totalConsultas']}")
        self.consola.escribir(f"Estudios     : {resumen['totalEstudios']}")
        self.consola.escribir(f"Laboratorio  : {resumen['totalPruebas']}")
        self.consola.escribir(f"Ultimo diag. : {resumen['ultimoDiagnostico'] or 'sin registro'}")

        clasificacion = resumen["clasificacionPresion"]
        etiqueta = "error" if "Hipertension" in clasificacion or "Crisis" in clasificacion else "ok"
        self.consola.escribir(f"Presion      : {clasificacion}", etiqueta)

        self.consola.escribir("")
        self.consola.escribir("Ultimas consultas:")
        for consulta in expediente["consultas"][:8]:
            from core import funciones as fn

            self.consola.escribir(
                f"  {fn.formatear_fecha(consulta.get('fecha')):<12} "
                f"{str(consulta.get('diagnostico', '-'))[:34]:<36} "
                f"{(consulta.get('signosVitales') or {}).get('presion', '-')}"
            )

    def ejecutar_atencion(self):
        """Demuestra el procedimiento que escribe en tres colecciones a la vez."""
        from crud import pacientes

        listado = pacientes.listar(limite=1)
        if not listado:
            messagebox.showinfo("Sin datos", "No hay pacientes registrados.", parent=self)
            return

        paciente = listado[0]
        if not messagebox.askyesno(
            "Ejecutar procedimiento",
            "Se registrara una atencion de demostracion para el paciente\n"
            f"'{paciente['nombre']}', creando en una sola operacion:\n\n"
            "  - una consulta medica\n"
            "  - un estudio de imagen asociado\n"
            "  - una orden de laboratorio asociada\n\n"
            "Desea continuar?",
            parent=self,
        ):
            return

        self._titulo("registrar_atencion_completa()")

        try:
            resultado = registrar_atencion_completa(
                datos_consulta={
                    "pacienteId": paciente["_id"],
                    "motivo": "Atencion de demostracion",
                    "diagnostico": "Hipertension arterial",
                    "medico": {"nombre": "Dra. Carolina Mendez", "especialidad": "Cardiologia"},
                    "signosVitales": {
                        "presion": "158/96",
                        "frecuenciaCardiaca": 88,
                        "temperatura": 36.9,
                        "peso": 78.5,
                        "talla": 1.72,
                    },
                    "prescripciones": [
                        {"medicamento": "Losartan 50mg", "dosis": "1 diaria", "duracion": "30 dias"}
                    ],
                },
                datos_estudio={
                    "tipo": "electrocardiograma",
                    "archivoUrl": "https://storage.ccss.go.cr/estudios/demo_ecg.dcm",
                    "resultado": "Ritmo sinusal, sin alteraciones agudas",
                    "metadata": {"equipoUsado": "Philips MX16", "tecnico": "Marco Delgado"},
                },
                datos_laboratorio={
                    "tipoPrueba": "Hemograma completo",
                    "valores": [
                        {"parametro": "Hemoglobina", "valor": 10.2, "unidad": "g/dL"},
                        {"parametro": "Leucocitos", "valor": 12800, "unidad": "cel/uL"},
                    ],
                    "rangoReferencia": {
                        "hemoglobina": "12-16 g/dL",
                        "leucocitos": "4500-11000 cel/uL",
                    },
                },
            )
        except ErrorDominio as e:
            self.consola.escribir(f"[ERROR] {e}", "error")
            return

        self.consola.escribir(f"[OK] {resultado['mensaje']}", "ok")
        for nombre, identificador in resultado["documentos"].items():
            self.consola.escribir(f"     {nombre:<12}: {identificador or 'no generado'}")
        self.consola.escribir(
            f"     Clasificacion de presion: {resultado['clasificacionPresion']}", "aviso")
        self.consola.escribir("")
        self.consola.escribir(
            "Los disparadores generaron alertas por la presion elevada y por los "
            "valores de laboratorio fuera de rango. Revise la pestana Bitacora.", "aviso")

        if self.al_cambiar:
            self.al_cambiar()

    def ejecutar_estadisticas(self):
        self._titulo("estadisticas_base_datos()")
        estadisticas = mantenimiento_proc.estadisticas_base_datos()
        self.consola.escribir(f"Base de datos : {estadisticas['baseDatos']}", "ok")
        self.consola.escribir(f"Documentos    : {estadisticas['totalDocumentos']}")
        self.consola.escribir(f"Datos         : {estadisticas['tamanoDatosMB']} MB")
        self.consola.escribir(f"Indices       : {estadisticas['tamanoIndicesMB']} MB")
        self.consola.escribir("")
        self.consola.escribir(f"{'Coleccion':<26}{'Docs':>8}{'MB':>10}{'Indices':>9}")
        self.consola.escribir("-" * 55)
        for detalle in estadisticas["colecciones"]:
            self.consola.escribir(
                f"{detalle['coleccion']:<26}{detalle['documentos']:>8}"
                f"{detalle['tamanoMB']:>10}{detalle['indices']:>9}"
            )

    # ------------------------------------------------------------------
    # Cursores
    # ------------------------------------------------------------------
    def ejecutar_cursor_edad(self):
        try:
            edad = int(self.var_edad.get())
        except ValueError:
            messagebox.showwarning("Dato invalido", "La edad debe ser un numero.", parent=self)
            return

        self._titulo(f"procesar_pacientes_por_edad(edad_minima={edad})")
        resultado = cursores.procesar_pacientes_por_edad(edad, progreso=self._progreso)
        self.consola.escribir(
            f"[OK] Se recorrieron {resultado['revisados']} documentos con batch_size(100).", "ok")
        self.consola.escribir(
            f"     {resultado['seleccionados']} pacientes tienen {edad} anos o mas.")
        self.consola.escribir("")
        for paciente in resultado["pacientes"]:
            self.consola.escribir(
                f"  {paciente['identificacion']:<12} {paciente['nombre'][:36]:<38} "
                f"{paciente['edad']:>3} anos"
            )

    def ejecutar_archivado(self):
        try:
            dias = int(self.var_dias.get())
        except ValueError:
            messagebox.showwarning("Dato invalido", "Los dias deben ser un numero.", parent=self)
            return
        self._ejecutar(
            f"archivar_consultas_antiguas(dias={dias})",
            lambda: cursores.archivar_consultas_antiguas(dias, progreso=self._progreso),
        )

    def ejecutar_desarchivado(self):
        self._ejecutar(
            "desarchivar_consultas()",
            lambda: cursores.desarchivar_consultas(progreso=self._progreso),
        )

    def ejecutar_reproceso(self):
        self._ejecutar(
            "reprocesar_alertas()",
            lambda: mantenimiento_proc.reprocesar_alertas(progreso=self._progreso),
        )

    # ------------------------------------------------------------------
    # Vistas
    # ------------------------------------------------------------------
    def crear_vistas(self):
        self._titulo("Creacion de vistas en MongoDB")
        for nombre, estado in vistas.crear_vistas(verboso=False):
            etiqueta = "ok" if estado in ("CREADA", "YA EXISTE") else "error"
            self.consola.escribir(f"[{estado}] {nombre}", etiqueta)
            self.consola.escribir(f"     {vistas.DEFINICIONES[nombre]['descripcion']}")

    def consultar_vista(self, nombre_vista):
        self._titulo(f"db.{nombre_vista}.find().limit(15)")
        try:
            documentos = vistas.consultar(nombre_vista, limite=15)
        except Exception as e:  # noqa: BLE001
            self.consola.escribir(
                f"[ERROR] {e}\n\nEjecute primero 'Crear / recrear las vistas'.", "error")
            return

        if not documentos:
            self.consola.escribir("La vista no devolvio documentos.", "aviso")
            return

        self.consola.escribir(f"[OK] {len(documentos)} documentos devueltos por la vista.", "ok")
        self.consola.escribir("")
        for documento in documentos:
            partes = [
                f"{clave}={valor}"
                for clave, valor in documento.items()
                if clave != "_id"
            ]
            self.consola.escribir("  " + " | ".join(str(p)[:44] for p in partes[:5]))

    # ------------------------------------------------------------------
    # Disparadores
    # ------------------------------------------------------------------
    def refrescar_disparadores(self):
        self.tabla_disparadores.cargar(
            [
                {
                    "nombre": d.nombre,
                    "eventos": ", ".join(e.replace("_", " ") for e in d.eventos),
                    "ejecuciones": d.ejecuciones,
                    "estado": "Activo" if d.activo else "Inactivo",
                    "_disparador": d.nombre,
                }
                for d in dsp.listar()
            ]
        )

    def alternar_disparador(self):
        fila = self.tabla_disparadores.fila_seleccionada()
        if not fila:
            messagebox.showinfo("Seleccione un disparador",
                                "Elija un disparador de la tabla.", parent=self)
            return

        disparador = dsp.obtener(fila["nombre"])
        dsp.activar(disparador.nombre, not disparador.activo)
        estado = "activado" if disparador.activo else "desactivado"
        self.consola.escribir(
            f"[OK] Disparador '{disparador.nombre}' {estado}.",
            "ok" if disparador.activo else "aviso",
        )
        self.refrescar_disparadores()

    def detalle_disparador(self):
        fila = self.tabla_disparadores.fila_seleccionada()
        if not fila:
            messagebox.showinfo("Seleccione un disparador",
                                "Elija un disparador de la tabla.", parent=self)
            return

        disparador = dsp.obtener(fila["nombre"])
        alcance = "todas las colecciones" if disparador.coleccion == dsp.TODAS else disparador.coleccion

        self._titulo(f"Disparador: {disparador.nombre}")
        self.consola.escribir(f"Coleccion   : {alcance}")
        self.consola.escribir(f"Eventos     : {', '.join(disparador.eventos)}")
        self.consola.escribir(f"Estado      : {'Activo' if disparador.activo else 'Inactivo'}")
        self.consola.escribir(f"Ejecuciones : {disparador.ejecuciones} en esta sesion")
        self.consola.escribir("")
        self.consola.escribir(disparador.descripcion, "aviso")
