# -*- coding: utf-8 -*-
"""Configuracion central del sistema.

Toda la configuracion sensible (cadena de conexion, nombre de la base de datos,
parametros de seguridad) se lee desde variables de entorno. De esta forma el
codigo fuente que se publica en GitHub nunca contiene credenciales.

Uso:
    set MONGO_URI=mongodb://usuario:clave@servidor:27017/?authSource=admin
    set DB_NAME=ccss_pacientes
"""

import os

# --------------------------------------------------------------------------
# Conexion a la base de datos
# --------------------------------------------------------------------------
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = os.getenv("DB_NAME", "ccss_pacientes")

# Tiempos de espera (milisegundos). Evitan que la interfaz se congele cuando el
# servidor no responde.
TIMEOUT_SELECCION_SERVIDOR = int(os.getenv("MONGO_TIMEOUT_MS", "5000"))
TIMEOUT_CONEXION = int(os.getenv("MONGO_CONNECT_TIMEOUT_MS", "5000"))
TIMEOUT_SOCKET = int(os.getenv("MONGO_SOCKET_TIMEOUT_MS", "20000"))
TAMANO_POOL = int(os.getenv("MONGO_MAX_POOL", "20"))

# --------------------------------------------------------------------------
# Nombres de las colecciones
# --------------------------------------------------------------------------
COL_PACIENTES = "pacientes"
COL_CONSULTAS = "consultas"
COL_ESTUDIOS = "estudios"
COL_LABORATORIO = "resultadosLaboratorio"
COL_CENTROS = "centrosSalud"
COL_USUARIOS = "usuarios"

# Colecciones de soporte generadas por los disparadores de procesos.
COL_BITACORA = "bitacora"
COL_ALERTAS = "alertas"

COLECCIONES_PRINCIPALES = [
    COL_PACIENTES,
    COL_CONSULTAS,
    COL_ESTUDIOS,
    COL_LABORATORIO,
    COL_CENTROS,
    COL_USUARIOS,
]

# --------------------------------------------------------------------------
# Seguridad
# --------------------------------------------------------------------------
# Numero de iteraciones del algoritmo PBKDF2-SHA256 utilizado para derivar el
# hash de las contrasenas. Un valor alto encarece los ataques de fuerza bruta.
PBKDF2_ITERACIONES = int(os.getenv("PBKDF2_ITERACIONES", "200000"))
LONGITUD_SALT = 16

ROLES_VALIDOS = ("admin", "medico", "laboratorio")

# Permisos por rol. La interfaz grafica consulta este mapa para habilitar o
# deshabilitar los botones de escritura y para mostrar u ocultar pestanas.
PERMISOS = {
    "admin": {
        "pacientes": "crud",
        "consultas": "crud",
        "estudios": "crud",
        "resultadosLaboratorio": "crud",
        "centrosSalud": "crud",
        "usuarios": "crud",
        "reportes": "ver",
        "procesos": "ejecutar",
        "bitacora": "ver",
    },
    "medico": {
        "pacientes": "crud",
        "consultas": "crud",
        "estudios": "crud",
        "resultadosLaboratorio": "lectura",
        "centrosSalud": "lectura",
        "usuarios": "ninguno",
        "reportes": "ver",
        "procesos": "ejecutar",
        "bitacora": "ver",
    },
    "laboratorio": {
        "pacientes": "lectura",
        "consultas": "lectura",
        "estudios": "crud",
        "resultadosLaboratorio": "crud",
        "centrosSalud": "lectura",
        "usuarios": "ninguno",
        "reportes": "ver",
        "procesos": "ninguno",
        "bitacora": "ninguno",
    },
}

# --------------------------------------------------------------------------
# Reglas de negocio configurables (usadas por los disparadores)
# --------------------------------------------------------------------------
# Presion sistolica a partir de la cual se genera una alerta clinica.
UMBRAL_PRESION_SISTOLICA = int(os.getenv("UMBRAL_PRESION_SISTOLICA", "140"))
# Dias de antiguedad a partir de los cuales una consulta se considera archivable.
DIAS_ARCHIVO_CONSULTAS = int(os.getenv("DIAS_ARCHIVO_CONSULTAS", "365"))

# --------------------------------------------------------------------------
# Interfaz
# --------------------------------------------------------------------------
APP_NOMBRE = "Sistema de Gestion de Pacientes - CCSS"
APP_VERSION = "3.0 (Entrega Final)"
LIMITE_FILAS_TABLA = 500
