# -*- coding: utf-8 -*-
"""Funciones de dominio reutilizables.

Encapsulan logica clinica que se invoca desde los procedimientos almacenados,
los disparadores, los reportes y la interfaz grafica. Se mantienen puras (sin
acceso a la base de datos) para poder probarlas de forma aislada.
"""

import re
import unicodedata
from datetime import date, datetime, timezone

# --------------------------------------------------------------------------
# Fechas y edad
# --------------------------------------------------------------------------
FORMATOS_FECHA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d")


def calcular_edad(fecha_nacimiento) -> int:
    """Calcula la edad en anos cumplidos a partir de la fecha de nacimiento."""
    if fecha_nacimiento is None:
        return 0
    fn = fecha_nacimiento
    if isinstance(fn, str):
        fn = parsear_fecha(fn)
        if fn is None:
            return 0
    if isinstance(fn, datetime):
        fn = fn.date()
    hoy = date.today()
    return hoy.year - fn.year - ((hoy.month, hoy.day) < (fn.month, fn.day))


def rango_etario(edad: int, amplitud: int = 10) -> str:
    """Agrupa una edad en un rango legible, por ejemplo '30-39 anos'."""
    if edad < 0:
        return "No definido"
    inicio = (edad // amplitud) * amplitud
    return f"{inicio}-{inicio + amplitud - 1} anos"


def parsear_fecha(texto):
    """Convierte texto a datetime con zona UTC. Devuelve None si no es fecha."""
    if isinstance(texto, datetime):
        return texto if texto.tzinfo else texto.replace(tzinfo=timezone.utc)
    if isinstance(texto, date):
        return datetime(texto.year, texto.month, texto.day, tzinfo=timezone.utc)
    texto = (texto or "").strip()
    if not texto:
        return None
    for formato in FORMATOS_FECHA:
        try:
            return datetime.strptime(texto, formato).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        analizada = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        return analizada if analizada.tzinfo else analizada.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def formatear_fecha(valor, con_hora: bool = False) -> str:
    """Da formato dd/mm/aaaa a una fecha para mostrarla en la interfaz."""
    if valor is None:
        return ""
    if isinstance(valor, str):
        valor = parsear_fecha(valor)
        if valor is None:
            return ""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M" if con_hora else "%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


# --------------------------------------------------------------------------
# Signos vitales
# --------------------------------------------------------------------------
def parsear_presion(presion):
    """Separa una presion arterial '130/85' en (sistolica, diastolica).

    Devuelve (None, None) cuando el valor no tiene el formato esperado.
    """
    if presion is None:
        return None, None
    coincidencia = re.match(r"\s*(\d{2,3})\s*/\s*(\d{2,3})\s*$", str(presion))
    if not coincidencia:
        return None, None
    return int(coincidencia.group(1)), int(coincidencia.group(2))


def clasificar_presion(presion) -> str:
    """Clasifica la presion arterial segun los cortes clinicos habituales."""
    sistolica, diastolica = parsear_presion(presion)
    if sistolica is None:
        return "No registrada"
    if sistolica >= 180 or diastolica >= 120:
        return "Crisis hipertensiva"
    if sistolica >= 140 or diastolica >= 90:
        return "Hipertension grado 2"
    if sistolica >= 130 or diastolica >= 80:
        return "Hipertension grado 1"
    if sistolica >= 120:
        return "Elevada"
    return "Normal"


def resumir_signos_vitales(signos: dict) -> str:
    """Genera una linea legible con los signos vitales de una consulta."""
    signos = signos or {}
    presion = signos.get("presion", "N/D")
    fc = signos.get("frecuenciaCardiaca", "N/D")
    temperatura = signos.get("temperatura", "N/D")
    peso = signos.get("peso", "N/D")
    return (
        f"PA: {presion} mmHg | FC: {fc} lpm | "
        f"Temp: {temperatura} C | Peso: {peso} kg"
    )


def calcular_imc(peso, talla):
    """Indice de masa corporal. 'talla' se acepta en metros o en centimetros."""
    try:
        peso = float(peso)
        talla = float(talla)
    except (TypeError, ValueError):
        return None
    if talla <= 0 or peso <= 0:
        return None
    if talla > 3:  # se recibio en centimetros
        talla = talla / 100.0
    return round(peso / (talla * talla), 2)


def clasificar_imc(imc) -> str:
    if imc is None:
        return "No calculable"
    if imc < 18.5:
        return "Bajo peso"
    if imc < 25:
        return "Normal"
    if imc < 30:
        return "Sobrepeso"
    return "Obesidad"


# --------------------------------------------------------------------------
# Resultados de laboratorio
# --------------------------------------------------------------------------
def parsear_rango(texto):
    """Extrae (minimo, maximo) de un rango de referencia como '12-16 g/dL'."""
    if not texto:
        return None, None
    coincidencia = re.search(
        r"(\d+(?:[.,]\d+)?)\s*-\s*(\d+(?:[.,]\d+)?)", str(texto)
    )
    if not coincidencia:
        return None, None
    minimo = float(coincidencia.group(1).replace(",", "."))
    maximo = float(coincidencia.group(2).replace(",", "."))
    return minimo, maximo


def evaluar_valor_laboratorio(parametro, valor, rango_referencia: dict):
    """Compara un valor de laboratorio contra su rango de referencia.

    El rango se busca por el nombre del parametro sin distinguir mayusculas ni
    acentos, ya que en los documentos aparece como 'hemoglobina' mientras que el
    valor se registra como 'Hemoglobina'.

    Devuelve un diccionario con la clasificacion o None si no hay rango.
    """
    rango_referencia = rango_referencia or {}
    clave_normal = normalizar(parametro)
    texto_rango = None
    for clave, texto in rango_referencia.items():
        if normalizar(clave) == clave_normal:
            texto_rango = texto
            break
    if texto_rango is None:
        return None

    minimo, maximo = parsear_rango(texto_rango)
    if minimo is None:
        return None
    try:
        valor_num = float(valor)
    except (TypeError, ValueError):
        return None

    if valor_num < minimo:
        estado = "Bajo"
    elif valor_num > maximo:
        estado = "Alto"
    else:
        estado = "Normal"

    return {
        "parametro": parametro,
        "valor": valor_num,
        "minimo": minimo,
        "maximo": maximo,
        "rango": texto_rango,
        "estado": estado,
        "fuera_de_rango": estado != "Normal",
    }


def analizar_resultados(documento: dict) -> list:
    """Evalua todos los valores de un resultado de laboratorio."""
    analisis = []
    for entrada in documento.get("valores", []) or []:
        resultado = evaluar_valor_laboratorio(
            entrada.get("parametro"),
            entrada.get("valor"),
            documento.get("rangoReferencia", {}),
        )
        if resultado:
            resultado["unidad"] = entrada.get("unidad", "")
            analisis.append(resultado)
    return analisis


# --------------------------------------------------------------------------
# Texto
# --------------------------------------------------------------------------
def normalizar(texto) -> str:
    """Pasa a minusculas y elimina acentos, para busquedas y comparaciones."""
    if texto is None:
        return ""
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.strip().lower()


def escapar_regex(texto) -> str:
    """Escapa un texto para usarlo con seguridad dentro de $regex."""
    return re.escape(str(texto or ""))


def truncar(texto, largo: int = 60) -> str:
    texto = "" if texto is None else str(texto)
    return texto if len(texto) <= largo else texto[: largo - 3] + "..."
