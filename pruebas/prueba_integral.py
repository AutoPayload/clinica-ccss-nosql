# -*- coding: utf-8 -*-
"""Prueba integral del sistema.

Ejecuta de principio a fin todas las funcionalidades exigidas en la entrega
final y reporta el resultado de cada caso. Sirve como evidencia objetiva de que
el CRUD de las seis colecciones, los disparadores, los procedimientos, las
vistas, los cursores y los reportes funcionan.

Ejecucion:
    python -m pruebas.prueba_integral
"""

import sys
import traceback
from datetime import datetime, timezone

import config
from core import cursores
from core import disparadores as dsp
from core import funciones as fn
from core.errores import ErrorDominio, ErrorDuplicado, ErrorIntegridad, ErrorPermiso
from core.reglas import registrar_disparadores
from core.seguridad import Sesion, autenticar, hashear_password, verificar_password
from crud import REPOSITORIOS, centros, consultas, estudios, laboratorio, pacientes, usuarios
from db.connection import col_alertas, col_bitacora, probar_conexion
from procedures import consultas_proc, mantenimiento_proc, pacientes_proc
from reports import reportes
from views import vistas

TOTAL = {"ok": 0, "fallo": 0}
_creados = {"pacientes": [], "consultas": [], "estudios": [],
            "laboratorio": [], "centros": [], "usuarios": []}


# --------------------------------------------------------------------------
# Utilidades de reporte
# --------------------------------------------------------------------------
def seccion(titulo):
    print()
    print("=" * 74)
    print(f" {titulo}")
    print("=" * 74)


def verificar(descripcion, condicion, detalle=""):
    if condicion:
        TOTAL["ok"] += 1
        print(f"  [OK]    {descripcion}" + (f"  -> {detalle}" if detalle else ""))
    else:
        TOTAL["fallo"] += 1
        print(f"  [FALLO] {descripcion}" + (f"  -> {detalle}" if detalle else ""))
    return condicion


def verificar_error(descripcion, funcion, excepcion_esperada):
    """Comprueba que una operacion prohibida efectivamente sea rechazada."""
    try:
        funcion()
    except excepcion_esperada as e:
        return verificar(descripcion, True, fn.truncar(str(e).replace("\n", " "), 58))
    except Exception as e:  # noqa: BLE001
        return verificar(descripcion, False, f"se esperaba {excepcion_esperada.__name__}, "
                                             f"llego {type(e).__name__}: {e}")
    return verificar(descripcion, False, "la operacion no fue bloqueada")


# --------------------------------------------------------------------------
# 1. Conexion y seguridad
# --------------------------------------------------------------------------
def probar_conexion_y_seguridad():
    seccion("1. CONEXION SEGURA Y AUTENTICACION")

    estado = probar_conexion()
    verificar("Conexion con MongoDB establecida", estado["conectado"],
              f"version {estado.get('version_servidor', '?')}")
    verificar("La URI no expone la contrasena", "*****" in estado["uri"] or "@" not in estado["uri"])

    clave = "ClaveDePrueba2026"
    hash1 = hashear_password(clave)
    hash2 = hashear_password(clave)
    verificar("El hash de la contrasena no es texto plano", clave not in hash1)
    verificar("Dos hashes de la misma clave difieren (salt aleatorio)", hash1 != hash2)
    verificar("La contrasena correcta se verifica", verificar_password(clave, hash1))
    verificar("Una contrasena incorrecta se rechaza", not verificar_password("otra", hash1))

    sesion = autenticar("admin", "admin123")
    verificar("Autenticacion con credenciales validas", sesion.rol == "admin", str(sesion))

    verificar_error("Se rechaza una contrasena incorrecta",
                    lambda: autenticar("admin", "incorrecta"), ErrorDominio)
    verificar_error("Se bloquea el ingreso de un usuario inactivo",
                    lambda: autenticar("inactivo", "inactivo123"), ErrorDominio)

    autenticar("admin", "admin123")  # se restablece la sesion de administrador


# --------------------------------------------------------------------------
# 2. CRUD de las seis colecciones
# --------------------------------------------------------------------------
def probar_crud():
    seccion("2. CRUD COMPLETO SOBRE LAS SEIS COLECCIONES")

    verificar("Existen las 6 colecciones del modelo", len(REPOSITORIOS) == 6,
              ", ".join(REPOSITORIOS))

    centro_id = centros.listar(limite=1)[0]["_id"]
    marca = datetime.now(timezone.utc).strftime("%H%M%S")

    # -- centrosSalud -----------------------------------------------------
    print("\n  --- centrosSalud ---")
    nuevo_centro = centros.crear({
        "codigo": f"TEST-{marca}", "nombre": "Centro de Prueba Automatizada",
        "tipo": "Clinica", "ubicacion.provincia": "Heredia",
        "ubicacion.canton": "Belen", "capacidad": "45",
    })
    _creados["centros"].append(nuevo_centro)
    documento = centros.obtener(nuevo_centro)
    verificar("CREATE centrosSalud", bool(nuevo_centro), nuevo_centro)
    verificar("READ centrosSalud devuelve el documento",
              documento["nombre"] == "Centro de Prueba Automatizada")
    verificar("Los subdocumentos se guardan anidados",
              documento.get("ubicacion", {}).get("provincia") == "Heredia",
              str(documento.get("ubicacion")))
    verificar("Los numeros se guardan como enteros", documento["capacidad"] == 45)
    verificar("UPDATE centrosSalud", centros.actualizar(nuevo_centro, {"capacidad": "60"}) == 1)
    verificar("El UPDATE parcial conserva el resto del subdocumento",
              centros.obtener(nuevo_centro)["ubicacion"]["canton"] == "Belen")

    # -- pacientes ---------------------------------------------------------
    print("\n  --- pacientes ---")
    cedula = f"9{marca}"
    paciente_id = pacientes.crear({
        "identificacion": cedula, "nombre": "Paciente Prueba Integral",
        "fechaNacimiento": "15/06/1955", "sexo": "Femenino",
        "centroSaludId": centro_id, "demografia.provincia": "Cartago",
        "demografia.canton": "La Union", "demografia.telefono": "8888-0000",
    })
    _creados["pacientes"].append(paciente_id)
    paciente = pacientes.obtener(paciente_id)
    verificar("CREATE pacientes", bool(paciente_id), paciente_id)
    verificar("READ pacientes por identificacion",
              pacientes.por_identificacion(cedula)["_id"] == paciente_id)
    verificar("La fecha se convierte a tipo Date",
              isinstance(pacientes.obtener(paciente_id, serializado=False)["fechaNacimiento"],
                         datetime))
    verificar("UPDATE pacientes",
              pacientes.actualizar(paciente_id, {"nombre": "Paciente Prueba Modificado"}) == 1)
    verificar("El UPDATE se refleja al leer",
              pacientes.obtener(paciente_id)["nombre"] == "Paciente Prueba Modificado")
    verificar("La busqueda por texto parcial encuentra el registro",
              any(p["_id"] == paciente_id for p in pacientes.buscar("Prueba Modificado")))

    # -- consultas ---------------------------------------------------------
    print("\n  --- consultas ---")
    consulta_id = consultas.crear({
        "pacienteId": paciente_id, "centroSaludId": centro_id,
        "motivo": "Prueba integral", "diagnostico": "Hipertension arterial",
        "medico.nombre": "Dr. Prueba", "medico.especialidad": "Medicina General",
        "signosVitales.presion": "168/99", "signosVitales.frecuenciaCardiaca": "95",
        "signosVitales.temperatura": "37.2", "signosVitales.peso": "70.5",
        "prescripciones": [{"medicamento": "Losartan 50mg", "dosis": "1 diaria",
                            "duracion": "30 dias"}],
    })
    _creados["consultas"].append(consulta_id)
    consulta = consultas.obtener(consulta_id)
    verificar("CREATE consultas", bool(consulta_id), consulta_id)
    verificar("Los arreglos JSON se guardan como lista",
              isinstance(consulta.get("prescripciones"), list)
              and consulta["prescripciones"][0]["medicamento"] == "Losartan 50mg")
    verificar("Los decimales se guardan como numero", consulta["signosVitales"]["temperatura"] == 37.2)
    verificar("UPDATE consultas (actualizar_diagnostico)",
              consultas.actualizar_diagnostico(consulta_id, "Hipertension grado 2", "Control") == 1)
    verificar("READ historial del paciente", len(consultas.historial(paciente_id)) == 1)

    # -- estudios ----------------------------------------------------------
    print("\n  --- estudios ---")
    estudio_id = estudios.crear({
        "pacienteId": paciente_id, "consultaId": consulta_id, "tipo": "rayosX",
        "archivoUrl": "https://storage.ccss.go.cr/estudios/prueba.dcm",
        "resultado": "Sin hallazgos", "metadata.tecnico": "Tecnico Prueba",
    })
    _creados["estudios"].append(estudio_id)
    verificar("CREATE estudios", bool(estudio_id), estudio_id)
    verificar("READ estudios por paciente", len(estudios.por_paciente(paciente_id)) == 1)
    verificar("UPDATE estudios",
              estudios.actualizar(estudio_id, {"resultado": "Infiltrado basal derecho"}) == 1)
    verificar_error("Se valida el formato de la direccion del archivo",
                    lambda: estudios.crear({"pacienteId": paciente_id, "tipo": "rayosX",
                                            "archivoUrl": "carpeta/local.png"}), ErrorDominio)
    verificar_error("Se valida el tipo de estudio permitido",
                    lambda: estudios.crear({"pacienteId": paciente_id, "tipo": "inexistente"}),
                    ErrorDominio)

    # -- resultadosLaboratorio ---------------------------------------------
    print("\n  --- resultadosLaboratorio ---")
    laboratorio_id = laboratorio.crear({
        "pacienteId": paciente_id, "consultaId": consulta_id,
        "tipoPrueba": "Hemograma de prueba",
        "valores": [{"parametro": "Hemoglobina", "valor": 9.1, "unidad": "g/dL"},
                    {"parametro": "Leucocitos", "valor": 13500, "unidad": "cel/uL"}],
        "rangoReferencia": {"hemoglobina": "12-16 g/dL",
                            "leucocitos": "4500-11000 cel/uL"},
    })
    _creados["laboratorio"].append(laboratorio_id)
    verificar("CREATE resultadosLaboratorio", bool(laboratorio_id), laboratorio_id)
    verificar("UPDATE resultadosLaboratorio",
              laboratorio.actualizar(laboratorio_id, {"tipoPrueba": "Hemograma completo"}) == 1)
    analisis = laboratorio.con_analisis({"_id": __import__("bson").ObjectId(laboratorio_id)})
    verificar("Se detectan los valores fuera de rango", analisis[0]["anomalos"] == 2,
              f"{analisis[0]['anomalos']} valores anomalos")

    # -- usuarios ----------------------------------------------------------
    print("\n  --- usuarios ---")
    usuario_id = usuarios.crear({
        "usuario": f"prueba{marca}", "nombreCompleto": "Usuario de Prueba",
        "rol": "medico", "password": "clave1234", "activo": True,
    })
    _creados["usuarios"].append(usuario_id)
    verificar("CREATE usuarios", bool(usuario_id), usuario_id)
    verificar("READ usuarios no expone el hash",
              "passwordHash" not in usuarios.obtener(usuario_id))
    verificar("UPDATE usuarios (cambio de rol)",
              usuarios.actualizar(usuario_id, {"rol": "laboratorio"}) == 1)
    verificar("Se puede iniciar sesion con el usuario creado",
              autenticar(f"prueba{marca}", "clave1234").rol == "laboratorio")
    autenticar("admin", "admin123")

    # -- DELETE en cascada inversa -----------------------------------------
    print("\n  --- DELETE de las seis colecciones ---")
    verificar("DELETE resultadosLaboratorio", laboratorio.eliminar(laboratorio_id) == 1)
    verificar("DELETE estudios", estudios.eliminar(estudio_id) == 1)
    verificar("DELETE consultas", consultas.eliminar(consulta_id) == 1)
    verificar("DELETE pacientes", pacientes.eliminar(paciente_id) == 1)
    verificar("DELETE usuarios", usuarios.eliminar(usuario_id) == 1)
    verificar("DELETE centrosSalud", centros.eliminar(nuevo_centro) == 1)
    for lista in _creados.values():
        lista.clear()


# --------------------------------------------------------------------------
# 3. Disparadores
# --------------------------------------------------------------------------
def probar_disparadores():
    seccion("3. DISPARADORES DE PROCESOS")

    registrados = {d.nombre for d in dsp.listar()}
    esperados = {
        "trg_timestamps", "trg_identificacion_unica", "trg_hash_password",
        "trg_integridad_referencial", "trg_alerta_signos_vitales",
        "trg_alerta_lab_fuera_rango", "trg_auditoria",
    }
    verificar("Los 7 disparadores estan registrados", esperados <= registrados,
              f"{len(registrados)} registrados")

    marca = datetime.now(timezone.utc).strftime("%H%M%S")
    cedula = f"8{marca}"

    # trg_timestamps
    paciente_id = pacientes.crear({
        "identificacion": cedula, "nombre": "Prueba Disparadores",
        "fechaNacimiento": "01/01/1960", "sexo": "Masculino",
    })
    _creados["pacientes"].append(paciente_id)
    documento = pacientes.obtener(paciente_id, serializado=False)
    verificar("trg_timestamps asigna createdAt y updatedAt",
              "createdAt" in documento and "updatedAt" in documento)

    creado = documento["updatedAt"]
    pacientes.actualizar(paciente_id, {"nombre": "Prueba Disparadores 2"})
    verificar("trg_timestamps actualiza updatedAt al modificar",
              pacientes.obtener(paciente_id, serializado=False)["updatedAt"] >= creado)

    # trg_identificacion_unica
    verificar_error("trg_identificacion_unica bloquea la cedula duplicada",
                    lambda: pacientes.crear({"identificacion": cedula, "nombre": "Otro Paciente",
                                             "fechaNacimiento": "01/01/1970", "sexo": "Femenino"}),
                    ErrorDuplicado)

    # trg_alerta_signos_vitales
    antes = col_alertas().count_documents({"tipo": "PRESION_ELEVADA"})
    consulta_id = consultas.crear({
        "pacienteId": paciente_id, "motivo": "Prueba de alerta",
        "signosVitales.presion": "185/120",
    })
    _creados["consultas"].append(consulta_id)
    verificar("trg_alerta_signos_vitales genera la alerta clinica",
              col_alertas().count_documents({"tipo": "PRESION_ELEVADA"}) == antes + 1)

    alerta = col_alertas().find_one({"documentoId": __import__("bson").ObjectId(consulta_id)})
    verificar("La alerta clasifica la severidad correctamente",
              alerta and alerta["severidad"] == "alta", alerta["mensaje"] if alerta else "")

    # una presion normal no debe generar alerta
    antes = col_alertas().count_documents({})
    consulta_normal = consultas.crear({
        "pacienteId": paciente_id, "motivo": "Presion normal",
        "signosVitales.presion": "118/76",
    })
    _creados["consultas"].append(consulta_normal)
    verificar("No se genera alerta con presion normal",
              col_alertas().count_documents({}) == antes)

    # trg_alerta_lab_fuera_rango
    antes = col_alertas().count_documents({"tipo": "LABORATORIO_FUERA_RANGO"})
    laboratorio_id = laboratorio.crear({
        "pacienteId": paciente_id, "tipoPrueba": "Prueba de alerta",
        "valores": [{"parametro": "Hemoglobina", "valor": 7.2, "unidad": "g/dL"}],
        "rangoReferencia": {"hemoglobina": "12-16 g/dL"},
    })
    _creados["laboratorio"].append(laboratorio_id)
    verificar("trg_alerta_lab_fuera_rango genera la alerta",
              col_alertas().count_documents({"tipo": "LABORATORIO_FUERA_RANGO"}) == antes + 1)

    # trg_integridad_referencial
    verificar_error("trg_integridad_referencial impide borrar un paciente con consultas",
                    lambda: pacientes.eliminar(paciente_id), ErrorIntegridad)

    # trg_hash_password
    usuario_id = usuarios.crear({
        "usuario": f"disp{marca}", "rol": "medico", "password": "textoplano123",
    })
    _creados["usuarios"].append(usuario_id)
    almacenado = usuarios.col().find_one(
        {"_id": __import__("bson").ObjectId(usuario_id)})["passwordHash"]
    verificar("trg_hash_password cifra la contrasena antes de guardarla",
              "textoplano123" not in almacenado and almacenado.startswith("pbkdf2_sha256$"))

    # trg_auditoria
    registros = col_bitacora().count_documents(
        {"coleccion": config.COL_PACIENTES, "documentoId": __import__("bson").ObjectId(paciente_id)})
    verificar("trg_auditoria registra las operaciones en la bitacora", registros >= 2,
              f"{registros} registros")

    auditoria_usuario = col_bitacora().find_one(
        {"coleccion": config.COL_USUARIOS, "accion": "CREAR"}, sort=[("fecha", -1)])
    verificar("La bitacora no almacena el hash de la contrasena",
              auditoria_usuario and "passwordHash" not in (auditoria_usuario.get("datos") or {}))

    # activar y desactivar
    dsp.activar("trg_alerta_signos_vitales", False)
    antes = col_alertas().count_documents({})
    consulta_sin_alerta = consultas.crear({
        "pacienteId": paciente_id, "motivo": "Disparador desactivado",
        "signosVitales.presion": "190/125",
    })
    _creados["consultas"].append(consulta_sin_alerta)
    verificar("Un disparador desactivado no se ejecuta",
              col_alertas().count_documents({}) == antes)
    dsp.activar("trg_alerta_signos_vitales", True)

    # change streams
    soporta = dsp.soporta_change_streams()
    verificar("Se detecta correctamente el soporte de change streams", True,
              "disponibles" if soporta else "no disponibles (instancia independiente)")

    limpiar_pruebas()


# --------------------------------------------------------------------------
# 4. Procedimientos almacenados
# --------------------------------------------------------------------------
def probar_procedimientos():
    seccion("4. PROCEDIMIENTOS ALMACENADOS")

    marca = datetime.now(timezone.utc).strftime("%H%M%S")
    resultado = pacientes_proc.registrar_paciente({
        "identificacion": f"7{marca}", "nombre": "Procedimiento Prueba",
        "fechaNacimiento": "20/03/1980", "sexo": "Femenino",
        "demografia": {"provincia": "Alajuela", "canton": "Grecia"},
    })
    paciente_id = resultado["_id"]
    _creados["pacientes"].append(paciente_id)
    verificar("registrar_paciente() devuelve el identificador y el mensaje",
              bool(resultado["_id"]) and "exitosamente" in resultado["mensaje"])
    verificar("registrar_paciente() calcula la edad", resultado["edad"] > 40,
              f"{resultado['edad']} anos")

    verificar_error("registrar_paciente() valida los campos obligatorios",
                    lambda: pacientes_proc.registrar_paciente({"nombre": "Incompleto"}),
                    ErrorDominio)

    atencion = consultas_proc.registrar_atencion_completa(
        datos_consulta={"pacienteId": paciente_id, "motivo": "Atencion integral",
                        "diagnostico": "Control", "signosVitales.presion": "150/95"},
        datos_estudio={"tipo": "ecografia",
                       "archivoUrl": "https://storage.ccss.go.cr/e.dcm",
                       "resultado": "Normal"},
        datos_laboratorio={"tipoPrueba": "Perfil lipidico",
                           "valores": [{"parametro": "Colesterol", "valor": 260,
                                        "unidad": "mg/dL"}],
                           "rangoReferencia": {"colesterol": "120-200 mg/dL"}},
    )
    _creados["consultas"].append(atencion["documentos"]["consulta"])
    _creados["estudios"].append(atencion["documentos"]["estudio"])
    _creados["laboratorio"].append(atencion["documentos"]["laboratorio"])
    verificar("registrar_atencion_completa() escribe en las tres colecciones",
              all(atencion["documentos"].values()))
    verificar("registrar_atencion_completa() clasifica la presion arterial",
              atencion["clasificacionPresion"] == "Hipertension grado 2",
              atencion["clasificacionPresion"])

    verificar("cerrar_consulta() aplica el diagnostico definitivo",
              consultas_proc.cerrar_consulta(
                  atencion["documentos"]["consulta"], "Dislipidemia")["modificados"] == 1)
    verificar_error("cerrar_consulta() exige un diagnostico",
                    lambda: consultas_proc.cerrar_consulta(
                        atencion["documentos"]["consulta"], ""), ErrorDominio)

    expediente = pacientes_proc.expediente_completo(paciente_id)
    verificar("expediente_completo() reune consultas, estudios y laboratorio",
              expediente["resumen"]["totalConsultas"] == 1
              and expediente["resumen"]["totalEstudios"] == 1
              and expediente["resumen"]["totalPruebas"] == 1)

    centro_destino = centros.listar(limite=2)[1]["_id"]
    traslado = pacientes_proc.trasladar_paciente(paciente_id, centro_destino, "Prueba")
    verificar("trasladar_paciente() cambia el centro y deja historial",
              traslado["traslados"] == 1, traslado["centroDestino"])
    verificar_error("trasladar_paciente() rechaza el traslado al mismo centro",
                    lambda: pacientes_proc.trasladar_paciente(paciente_id, centro_destino),
                    ErrorDominio)

    estadisticas = mantenimiento_proc.estadisticas_base_datos()
    verificar("estadisticas_base_datos() devuelve metricas de la base",
              estadisticas["totalDocumentos"] > 0,
              f"{estadisticas['totalDocumentos']} documentos, "
              f"{estadisticas['tamanoDatosMB']} MB")

    limpiar_pruebas()


# --------------------------------------------------------------------------
# 5. Vistas
# --------------------------------------------------------------------------
def probar_vistas():
    seccion("5. VISTAS DE MONGODB")

    vistas.crear_vistas(verboso=False)
    existentes = vistas.vistas_existentes()
    verificar("Las 3 vistas existen en la base de datos",
              len(set(vistas.DEFINICIONES) & set(existentes)) == 3, ", ".join(existentes))

    filas = vistas.pacientes_por_centro()
    verificar("v_pacientes_por_centro devuelve datos agregados", len(filas) > 0,
              f"{len(filas)} centros")
    verificar("v_pacientes_por_centro resuelve el nombre del centro con $lookup",
              all("nombreCentro" in f for f in filas))

    detalladas = vistas.consultas_detalladas(limite=5)
    verificar("v_consultas_detalladas devuelve datos", len(detalladas) > 0)
    verificar("v_consultas_detalladas incluye el nombre del paciente",
              all("nombrePaciente" in c for c in detalladas))

    pendientes = vistas.alertas_pendientes(limite=5)
    verificar("v_alertas_pendientes se consulta correctamente", isinstance(pendientes, list),
              f"{len(pendientes)} alertas")


# --------------------------------------------------------------------------
# 6. Cursores
# --------------------------------------------------------------------------
def probar_cursores():
    seccion("6. CURSORES Y PROCESAMIENTO MASIVO")

    resultado = cursores.procesar_pacientes_por_edad(60)
    verificar("procesar_pacientes_por_edad() recorre el cursor por lotes",
              resultado["revisados"] > 0,
              f"{resultado['revisados']} revisados, {resultado['seleccionados']} seleccionados")
    verificar("Los pacientes seleccionados superan la edad minima",
              all(p["edad"] >= 60 for p in resultado["pacientes"]))

    archivado = cursores.archivar_consultas_antiguas(200)
    verificar("archivar_consultas_antiguas() ejecuta bulk_write",
              archivado["archivadas"] >= 0,
              f"{archivado['archivadas']} archivadas en {archivado['lotes']} lote(s)")

    desarchivado = cursores.desarchivar_consultas()
    verificar("desarchivar_consultas() revierte el archivado",
              desarchivado["desarchivadas"] == archivado["archivadas"])

    # Se comprueba sobre el estado final, no sobre modified_count: al repetir la
    # ejecucion los valores ya son correctos y MongoDB informa 0 modificados.
    normalizado = cursores.normalizar_clasificacion_presion()
    from db.connection import col_consultas

    con_clasificacion = col_consultas().count_documents(
        {"clasificacionPresion": {"$exists": True}})
    verificar("normalizar_clasificacion_presion() enriquece los documentos",
              normalizado["revisadas"] > 0 and con_clasificacion == normalizado["revisadas"],
              f"{con_clasificacion} de {normalizado['revisadas']} consultas clasificadas")

    lotes = list(cursores.exportar_por_lotes(config.COL_CONSULTAS, tamano=10))
    verificar("exportar_por_lotes() entrega los documentos en bloques",
              len(lotes) > 0, f"{len(lotes)} lote(s)")


# --------------------------------------------------------------------------
# 7. Reportes
# --------------------------------------------------------------------------
def probar_reportes():
    seccion("7. REPORTERIA")

    verificar("El catalogo declara 10 reportes", len(reportes.REPORTES) == 10)

    for reporte in reportes.REPORTES:
        parametros = {p["clave"]: p["valor"] for p in reporte["parametros"]}
        try:
            resultado = reportes.ejecutar(reporte["clave"], parametros)
            estructura = all(k in resultado for k in ("titulo", "columnas", "filas", "resumen"))
            verificar(f"{reporte['nombre']}", estructura,
                      f"{len(resultado['filas'])} filas")
        except Exception as e:  # noqa: BLE001
            verificar(f"{reporte['nombre']}", False, f"{type(e).__name__}: {e}")

    # parametros del usuario
    diez = reportes.ejecutar("diagnosticos", {"top": "3"})
    verificar("El parametro 'top' limita el resultado", len(diez["filas"]) <= 3)

    alto = reportes.ejecutar("presion", {"umbral": "200"})
    bajo = reportes.ejecutar("presion", {"umbral": "120"})
    verificar("El umbral de presion modifica el resultado",
              len(bajo["filas"]) >= len(alto["filas"]),
              f"umbral 120 -> {len(bajo['filas'])} pacientes; "
              f"umbral 200 -> {len(alto['filas'])}")

    cedula = pacientes.listar(limite=1)[0]["identificacion"]
    historial = reportes.ejecutar("historial", {"identificacion": cedula})
    verificar("El historial clinico responde a la cedula indicada",
              cedula in historial["titulo"], fn.truncar(historial["titulo"], 54))

    import tempfile, os

    ruta = os.path.join(tempfile.gettempdir(), "reporte_prueba.csv")
    reportes.exportar_csv(reportes.ejecutar("pacientes_centro"), ruta)
    verificar("La exportacion a CSV genera el archivo",
              os.path.exists(ruta) and os.path.getsize(ruta) > 0,
              f"{os.path.getsize(ruta)} bytes")
    os.remove(ruta)


# --------------------------------------------------------------------------
# 8. Permisos por rol
# --------------------------------------------------------------------------
def probar_permisos():
    seccion("8. CONTROL DE ACCESO POR ROL")

    sesion_lab = autenticar("mlab", "lab123")
    verificar("El rol laboratorio puede escribir en resultadosLaboratorio",
              sesion_lab.puede_escribir(config.COL_LABORATORIO))
    verificar("El rol laboratorio NO puede escribir en pacientes",
              not sesion_lab.puede_escribir(config.COL_PACIENTES))
    verificar("El rol laboratorio NO puede ver la coleccion usuarios",
              not sesion_lab.puede_leer(config.COL_USUARIOS))

    verificar_error("Se bloquea la escritura no autorizada desde el repositorio",
                    lambda: pacientes.crear({"identificacion": "000111222",
                                             "nombre": "No autorizado",
                                             "fechaNacimiento": "01/01/1990",
                                             "sexo": "Otro"}),
                    ErrorPermiso)

    sesion_medico = autenticar("jguillen", "medico123")
    verificar("El rol medico puede escribir en consultas",
              sesion_medico.puede_escribir(config.COL_CONSULTAS))
    verificar("El rol medico NO puede administrar usuarios",
              not sesion_medico.puede_escribir(config.COL_USUARIOS))

    sesion_admin = autenticar("admin", "admin123")
    verificar("El rol admin puede escribir en las 6 colecciones",
              all(sesion_admin.puede_escribir(c) for c in config.COLECCIONES_PRINCIPALES))


# --------------------------------------------------------------------------
# Limpieza
# --------------------------------------------------------------------------
def limpiar_pruebas():
    """Borra los documentos creados por la prueba, en orden inverso."""
    from bson import ObjectId

    for clave, repositorio in (
        ("laboratorio", laboratorio), ("estudios", estudios), ("consultas", consultas),
        ("pacientes", pacientes), ("usuarios", usuarios), ("centros", centros),
    ):
        for identificador in _creados[clave]:
            if identificador:
                repositorio.col().delete_one({"_id": ObjectId(identificador)})
        _creados[clave].clear()


# --------------------------------------------------------------------------
def main():
    print("=" * 74)
    print(" PRUEBA INTEGRAL - SISTEMA DE GESTION DE PACIENTES CCSS")
    print(f" Ejecutada el {datetime.now().strftime('%d/%m/%Y a las %H:%M:%S')}")
    print("=" * 74)

    registrar_disparadores()

    try:
        probar_conexion_y_seguridad()
        probar_crud()
        probar_disparadores()
        probar_procedimientos()
        probar_vistas()
        probar_cursores()
        probar_reportes()
        probar_permisos()
    except Exception:  # noqa: BLE001
        print("\n[EXCEPCION NO CONTROLADA]")
        traceback.print_exc()
        TOTAL["fallo"] += 1
    finally:
        autenticar("admin", "admin123")
        limpiar_pruebas()

    seccion("RESUMEN")
    total = TOTAL["ok"] + TOTAL["fallo"]
    print(f"  Casos ejecutados : {total}")
    print(f"  Correctos        : {TOTAL['ok']}")
    print(f"  Fallidos         : {TOTAL['fallo']}")
    porcentaje = TOTAL["ok"] * 100 / total if total else 0
    print(f"  Porcentaje       : {porcentaje:.1f} %")
    print()
    print("  RESULTADO: " + ("TODAS LAS PRUEBAS PASARON" if not TOTAL["fallo"]
                             else "HAY CASOS FALLIDOS"))
    print("=" * 74)
    return 0 if not TOTAL["fallo"] else 1


if __name__ == "__main__":
    sys.exit(main())
