# -*- coding: utf-8 -*-
"""Punto de entrada del Sistema de Gestion de Pacientes de la CCSS.

Uso:
    python main.py

Secuencia de arranque:
    1. Se inscriben los disparadores de procesos en el motor.
    2. Se verifica la conexion con MongoDB.
    3. Se solicita el inicio de sesion.
    4. Se abre la ventana principal.

El paso 1 es indispensable: si los disparadores no estan registrados, las
validaciones de unicidad, el cifrado de contrasenas, la integridad referencial
y la bitacora de auditoria no se ejecutarian.

Autor: Jose Andres Guillen Aguero
Curso: Bases de Datos NoSQL - Universidad Fidelitas
"""

import sys
import tkinter as tk
from tkinter import messagebox

import config
from core.errores import ErrorConexion
from core.reglas import registrar_disparadores
from db.connection import cerrar_conexion, probar_conexion


def verificar_requisitos() -> bool:
    """Comprueba la conexion antes de mostrar cualquier ventana."""
    estado = probar_conexion()
    if estado["conectado"]:
        print(f"[OK] Conectado a MongoDB {estado['version_servidor']}")
        print(f"[OK] Base de datos: {estado['base_datos']}")
        print(f"[OK] Colecciones: {len(estado['colecciones'])}")
        return True

    mensaje = (
        "No fue posible conectarse a la base de datos.\n\n"
        f"Servidor : {estado['uri']}\n"
        f"Detalle  : {estado.get('error', 'desconocido')}\n\n"
        "Verifique que el servicio de MongoDB este iniciado y que la variable "
        "de entorno MONGO_URI sea correcta."
    )
    print(f"[ERROR] {mensaje}")

    raiz = tk.Tk()
    raiz.withdraw()
    messagebox.showerror("Sin conexion con MongoDB", mensaje)
    raiz.destroy()
    return False


def main() -> int:
    print("=" * 62)
    print(f" {config.APP_NOMBRE}")
    print(f" Version {config.APP_VERSION}")
    print("=" * 62)

    registrar_disparadores()
    print("[OK] Disparadores de procesos registrados")

    if not verificar_requisitos():
        return 1

    # Se importa aqui para que un fallo de conexion no cargue toda la interfaz.
    from ui.ventana_login import solicitar_sesion
    from ui.ventana_principal import abrir

    try:
        while True:
            sesion = solicitar_sesion()
            if sesion is None:
                print("[INFO] Inicio de sesion cancelado.")
                return 0

            print(f"[OK] Sesion iniciada: {sesion}")
            if not abrir(sesion):
                break

        print("[INFO] Sistema cerrado correctamente.")
        return 0

    except ErrorConexion as e:
        print(f"[ERROR] {e}")
        return 1
    finally:
        cerrar_conexion()


if __name__ == "__main__":
    sys.exit(main())
