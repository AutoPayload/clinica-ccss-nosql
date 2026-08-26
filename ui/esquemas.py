# -*- coding: utf-8 -*-
"""Definicion declarativa de los formularios de cada coleccion.

En lugar de programar seis pantallas de mantenimiento casi identicas, se
describe cada coleccion como una lista de campos y la pestana generica
(ui/pestana_crud.py) construye a partir de ella el formulario, la tabla y las
validaciones. Anadir un campo al sistema es anadir una linea en este archivo.

Tipos de campo admitidos:

    texto        entrada de una linea
    texto_largo  area de varias lineas
    entero       entrada numerica sin decimales
    decimal      entrada numerica con decimales
    fecha        entrada con formato dd/mm/aaaa
    lista        desplegable con valores fijos
    referencia   desplegable alimentado por otra coleccion
    booleano     casilla de verificacion
    json         area de texto para arreglos y subdocumentos
    password     entrada oculta (solo escritura)

Las claves admiten notacion de punto ('demografia.provincia'); el repositorio
las convierte en subdocumentos reales al guardar.
"""

import config
from crud import centros, consultas, estudios, laboratorio, pacientes, usuarios


def campo(clave, etiqueta, tipo="texto", **extra):
    """Crea la definicion de un campo con sus valores por defecto."""
    definicion = {
        "clave": clave,
        "etiqueta": etiqueta,
        "tipo": tipo,
        "requerido": False,
        "en_tabla": False,
        "ancho": 140,
        "opciones": None,
        "referencia": None,
        "etiqueta_referencia": "nombre",
        "ayuda": "",
    }
    definicion.update(extra)
    return definicion


# --------------------------------------------------------------------------
# pacientes
# --------------------------------------------------------------------------
ESQUEMA_PACIENTES = {
    "repositorio": pacientes,
    "coleccion": config.COL_PACIENTES,
    "titulo": "Pacientes",
    "descripcion": (
        "Informacion demografica e identificacion de cada paciente (RF-01). "
        "La cedula es unica: el disparador trg_identificacion_unica impide duplicados."
    ),
    "campos": [
        campo("identificacion", "Identificacion (cedula)", "texto",
              requerido=True, en_tabla=True, ancho=110,
              ayuda="Solo numeros y guiones, entre 6 y 20 caracteres."),
        campo("nombre", "Nombre completo", "texto",
              requerido=True, en_tabla=True, ancho=230),
        campo("fechaNacimiento", "Fecha de nacimiento", "fecha",
              requerido=True, en_tabla=True, ancho=120),
        campo("sexo", "Sexo", "lista", requerido=True, en_tabla=True, ancho=90,
              opciones=list(pacientes.SEXOS)),
        campo("centroSaludId", "Centro de salud", "referencia",
              referencia=config.COL_CENTROS, en_tabla=False),
        campo("demografia.provincia", "Provincia", "texto", en_tabla=True, ancho=110),
        campo("demografia.canton", "Canton", "texto", en_tabla=True, ancho=120),
        campo("demografia.distrito", "Distrito", "texto"),
        campo("demografia.telefono", "Telefono", "texto", en_tabla=True, ancho=100),
        campo("demografia.correo", "Correo electronico", "texto"),
    ],
}

# --------------------------------------------------------------------------
# consultas
# --------------------------------------------------------------------------
ESQUEMA_CONSULTAS = {
    "repositorio": consultas,
    "coleccion": config.COL_CONSULTAS,
    "titulo": "Consultas medicas",
    "descripcion": (
        "Atenciones con diagnostico, signos vitales y prescripciones (RF-02). "
        "Al guardar, trg_alerta_signos_vitales genera una alerta si la presion es elevada."
    ),
    "campos": [
        campo("pacienteId", "Paciente", "referencia", requerido=True,
              referencia=config.COL_PACIENTES, en_tabla=False),
        campo("centroSaludId", "Centro de salud", "referencia",
              referencia=config.COL_CENTROS),
        campo("fecha", "Fecha de la consulta", "fecha", en_tabla=True, ancho=110),
        campo("motivo", "Motivo de consulta", "texto", requerido=True,
              en_tabla=True, ancho=190),
        campo("diagnostico", "Diagnostico", "texto", en_tabla=True, ancho=200),
        campo("medico.nombre", "Medico responsable", "texto", en_tabla=True, ancho=170),
        campo("medico.especialidad", "Especialidad", "texto", en_tabla=True, ancho=150),
        campo("signosVitales.presion", "Presion arterial", "texto",
              en_tabla=True, ancho=100, ayuda="Formato sistolica/diastolica, por ejemplo 130/85."),
        campo("signosVitales.frecuenciaCardiaca", "Frecuencia cardiaca (lpm)", "entero"),
        campo("signosVitales.temperatura", "Temperatura (C)", "decimal"),
        campo("signosVitales.peso", "Peso (kg)", "decimal"),
        campo("signosVitales.talla", "Talla (m)", "decimal"),
        campo("prescripciones", "Prescripciones", "json",
              ayuda='Lista JSON: [{"medicamento": "Losartan 50mg", "dosis": "1 diaria", '
                    '"duracion": "30 dias"}]'),
        campo("notasMedico", "Notas del medico", "texto_largo"),
    ],
}

# --------------------------------------------------------------------------
# estudios
# --------------------------------------------------------------------------
ESQUEMA_ESTUDIOS = {
    "repositorio": estudios,
    "coleccion": config.COL_ESTUDIOS,
    "titulo": "Estudios e imagenes",
    "descripcion": (
        "Referencias a imagenes medicas: rayos X, ecografias y electrocardiogramas "
        "(RF-03). Se almacena la direccion del archivo, no el archivo mismo."
    ),
    "campos": [
        campo("pacienteId", "Paciente", "referencia", requerido=True,
              referencia=config.COL_PACIENTES),
        campo("consultaId", "Consulta asociada", "referencia",
              referencia=config.COL_CONSULTAS, etiqueta_referencia="motivo"),
        campo("tipo", "Tipo de estudio", "lista", requerido=True, en_tabla=True,
              ancho=150, opciones=list(estudios.TIPOS)),
        campo("fecha", "Fecha", "fecha", en_tabla=True, ancho=110),
        campo("archivoUrl", "Direccion del archivo", "texto", en_tabla=True, ancho=280,
              ayuda="Debe iniciar con http:// o https://"),
        campo("resultado", "Resultado / hallazgos", "texto_largo",
              en_tabla=True, ancho=250),
        campo("metadata.equipoUsado", "Equipo utilizado", "texto", en_tabla=True, ancho=160),
        campo("metadata.tecnico", "Tecnico responsable", "texto", en_tabla=True, ancho=150),
    ],
}

# --------------------------------------------------------------------------
# resultadosLaboratorio
# --------------------------------------------------------------------------
ESQUEMA_LABORATORIO = {
    "repositorio": laboratorio,
    "coleccion": config.COL_LABORATORIO,
    "titulo": "Resultados de laboratorio",
    "descripcion": (
        "Valores de las pruebas y sus rangos de referencia (RF-04). "
        "trg_alerta_lab_fuera_rango crea una alerta por cada valor anomalo."
    ),
    "campos": [
        campo("pacienteId", "Paciente", "referencia", requerido=True,
              referencia=config.COL_PACIENTES),
        campo("consultaId", "Consulta asociada", "referencia",
              referencia=config.COL_CONSULTAS, etiqueta_referencia="motivo"),
        campo("tipoPrueba", "Tipo de prueba", "texto", requerido=True,
              en_tabla=True, ancho=200),
        campo("fecha", "Fecha", "fecha", en_tabla=True, ancho=110),
        campo("valores", "Valores obtenidos", "json", en_tabla=True, ancho=130,
              ayuda='Lista JSON: [{"parametro": "Hemoglobina", "valor": 13.5, '
                    '"unidad": "g/dL"}]'),
        campo("rangoReferencia", "Rangos de referencia", "json", en_tabla=True, ancho=130,
              ayuda='Objeto JSON: {"hemoglobina": "12-16 g/dL"}'),
    ],
}

# --------------------------------------------------------------------------
# centrosSalud
# --------------------------------------------------------------------------
ESQUEMA_CENTROS = {
    "repositorio": centros,
    "coleccion": config.COL_CENTROS,
    "titulo": "Centros de salud",
    "descripcion": (
        "Catalogo de las sedes de la CCSS. No se puede eliminar un centro con "
        "pacientes, consultas o usuarios asociados (trg_integridad_referencial)."
    ),
    "campos": [
        campo("codigo", "Codigo institucional", "texto", requerido=True,
              en_tabla=True, ancho=120),
        campo("nombre", "Nombre del centro", "texto", requerido=True,
              en_tabla=True, ancho=270),
        campo("tipo", "Tipo", "lista", en_tabla=True, ancho=110,
              opciones=list(centros.TIPOS)),
        campo("ubicacion.provincia", "Provincia", "texto", en_tabla=True, ancho=120),
        campo("ubicacion.canton", "Canton", "texto", en_tabla=True, ancho=130),
        campo("ubicacion.distrito", "Distrito", "texto"),
        campo("capacidad", "Capacidad (camas)", "entero", en_tabla=True, ancho=110),
        campo("telefono", "Telefono", "texto"),
    ],
}

# --------------------------------------------------------------------------
# usuarios
# --------------------------------------------------------------------------
ESQUEMA_USUARIOS = {
    "repositorio": usuarios,
    "coleccion": config.COL_USUARIOS,
    "titulo": "Usuarios del sistema",
    "descripcion": (
        "Credenciales y roles para el control de acceso (RF-06). La contrasena "
        "se cifra con PBKDF2-SHA256 mediante el disparador trg_hash_password."
    ),
    "campos": [
        campo("usuario", "Nombre de usuario", "texto", requerido=True,
              en_tabla=True, ancho=140,
              ayuda="Entre 3 y 30 caracteres: letras, numeros, punto, guion y guion bajo."),
        campo("nombreCompleto", "Nombre completo", "texto", en_tabla=True, ancho=230),
        campo("rol", "Rol", "lista", requerido=True, en_tabla=True, ancho=120,
              opciones=list(config.ROLES_VALIDOS)),
        campo("centroSaludId", "Centro de salud", "referencia",
              referencia=config.COL_CENTROS),
        campo("activo", "Usuario activo", "booleano", en_tabla=True, ancho=80),
        campo("password", "Contrasena", "password",
              ayuda="Al modificar, dejela vacia para conservar la contrasena actual."),
    ],
}


#: Orden en que aparecen las pestanas de mantenimiento en la ventana principal.
ESQUEMAS = [
    ESQUEMA_PACIENTES,
    ESQUEMA_CONSULTAS,
    ESQUEMA_ESTUDIOS,
    ESQUEMA_LABORATORIO,
    ESQUEMA_CENTROS,
    ESQUEMA_USUARIOS,
]

POR_COLECCION = {esquema["coleccion"]: esquema for esquema in ESQUEMAS}


def columnas_tabla(esquema):
    """Columnas del Treeview a partir de los campos marcados con en_tabla."""
    return [
        (c["clave"], c["etiqueta"], c["ancho"])
        for c in esquema["campos"]
        if c["en_tabla"]
    ]
