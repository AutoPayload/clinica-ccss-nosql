# -*- coding: utf-8 -*-
"""Tema visual de la aplicacion.

Centraliza la paleta de colores y los estilos ttk para que todas las pantallas
tengan una apariencia uniforme. La paleta se inspira en la identidad
institucional de la CCSS (azul y blanco).
"""

from tkinter import ttk

# --------------------------------------------------------------------------
# Paleta
# --------------------------------------------------------------------------
AZUL_OSCURO = "#0b3d70"
AZUL = "#1565a8"
AZUL_CLARO = "#e8f1f9"
GRIS_FONDO = "#f4f6f8"
GRIS_BORDE = "#d3d9e0"
GRIS_TEXTO = "#5a6672"
BLANCO = "#ffffff"
NEGRO = "#1f2933"

VERDE = "#1e8e5a"
AMBAR = "#c07a00"
ROJO = "#c0392b"

# Fuentes
FUENTE = "Segoe UI"
F_NORMAL = (FUENTE, 10)
F_PEQUENA = (FUENTE, 9)
F_MEDIA = (FUENTE, 11)
F_TITULO = (FUENTE, 16, "bold")
F_SUBTITULO = (FUENTE, 12, "bold")
F_KPI = (FUENTE, 22, "bold")
F_MONO = ("Consolas", 9)


def aplicar(raiz):
    """Configura los estilos ttk de toda la aplicacion."""
    estilo = ttk.Style(raiz)
    try:
        estilo.theme_use("clam")
    except Exception:  # noqa: BLE001 - el tema clam existe en todas las plataformas
        pass

    raiz.configure(background=GRIS_FONDO)

    # -- contenedores -----------------------------------------------------
    estilo.configure("TFrame", background=GRIS_FONDO)
    estilo.configure("Blanco.TFrame", background=BLANCO)
    estilo.configure("Tarjeta.TFrame", background=BLANCO, relief="solid", borderwidth=1)
    estilo.configure("Barra.TFrame", background=AZUL_OSCURO)

    # -- etiquetas --------------------------------------------------------
    estilo.configure("TLabel", background=GRIS_FONDO, foreground=NEGRO, font=F_NORMAL)
    estilo.configure("Blanco.TLabel", background=BLANCO, foreground=NEGRO, font=F_NORMAL)
    estilo.configure("Titulo.TLabel", background=GRIS_FONDO, foreground=AZUL_OSCURO, font=F_TITULO)
    estilo.configure("Subtitulo.TLabel", background=GRIS_FONDO, foreground=AZUL_OSCURO, font=F_SUBTITULO)
    estilo.configure("Ayuda.TLabel", background=GRIS_FONDO, foreground=GRIS_TEXTO, font=F_PEQUENA)
    estilo.configure("AyudaBlanco.TLabel", background=BLANCO, foreground=GRIS_TEXTO, font=F_PEQUENA)
    estilo.configure("Barra.TLabel", background=AZUL_OSCURO, foreground=BLANCO, font=F_NORMAL)
    estilo.configure("BarraTitulo.TLabel", background=AZUL_OSCURO, foreground=BLANCO, font=F_SUBTITULO)
    estilo.configure("KPI.TLabel", background=BLANCO, foreground=AZUL_OSCURO, font=F_KPI)
    estilo.configure("KPITexto.TLabel", background=BLANCO, foreground=GRIS_TEXTO, font=F_PEQUENA)
    estilo.configure("Exito.TLabel", background=GRIS_FONDO, foreground=VERDE, font=F_NORMAL)
    estilo.configure("Error.TLabel", background=GRIS_FONDO, foreground=ROJO, font=F_NORMAL)
    estilo.configure("Aviso.TLabel", background=GRIS_FONDO, foreground=AMBAR, font=F_NORMAL)

    # -- botones ----------------------------------------------------------
    estilo.configure(
        "TButton", font=F_NORMAL, padding=(12, 6), background=AZUL_CLARO, foreground=NEGRO,
        borderwidth=1, relief="solid",
    )
    estilo.map("TButton", background=[("active", "#d3e4f2"), ("disabled", "#eceff2")],
               foreground=[("disabled", "#a0a8b0")])

    estilo.configure(
        "Primario.TButton", font=(FUENTE, 10, "bold"), padding=(14, 7),
        background=AZUL, foreground=BLANCO, borderwidth=0, relief="flat",
    )
    estilo.map("Primario.TButton",
               background=[("active", AZUL_OSCURO), ("disabled", "#9db6cc")],
               foreground=[("disabled", "#e4ebf1")])

    estilo.configure(
        "Peligro.TButton", font=(FUENTE, 10, "bold"), padding=(14, 7),
        background=ROJO, foreground=BLANCO, borderwidth=0, relief="flat",
    )
    estilo.map("Peligro.TButton",
               background=[("active", "#962d21"), ("disabled", "#d9a49e")],
               foreground=[("disabled", "#f2e2e0")])

    # -- entradas ---------------------------------------------------------
    estilo.configure("TEntry", fieldbackground=BLANCO, borderwidth=1, relief="solid", padding=4)
    estilo.configure("TCombobox", fieldbackground=BLANCO, borderwidth=1, relief="solid", padding=4)
    estilo.configure("TCheckbutton", background=GRIS_FONDO, font=F_NORMAL)
    estilo.configure("Blanco.TCheckbutton", background=BLANCO, font=F_NORMAL)

    # -- pestanas ---------------------------------------------------------
    estilo.configure("TNotebook", background=GRIS_FONDO, borderwidth=0, tabmargins=(4, 4, 4, 0))
    estilo.configure(
        "TNotebook.Tab", font=F_NORMAL, padding=(16, 8),
        background="#dbe4ec", foreground=GRIS_TEXTO, borderwidth=0,
    )
    estilo.map("TNotebook.Tab",
               background=[("selected", BLANCO)],
               foreground=[("selected", AZUL_OSCURO)],
               font=[("selected", (FUENTE, 10, "bold"))])

    # -- tablas -----------------------------------------------------------
    estilo.configure(
        "Treeview", background=BLANCO, fieldbackground=BLANCO, foreground=NEGRO,
        rowheight=26, font=F_NORMAL, borderwidth=1, relief="solid",
    )
    estilo.configure(
        "Treeview.Heading", background=AZUL_CLARO, foreground=AZUL_OSCURO,
        font=(FUENTE, 10, "bold"), padding=(6, 6), relief="flat",
    )
    estilo.map("Treeview", background=[("selected", AZUL)], foreground=[("selected", BLANCO)])
    estilo.map("Treeview.Heading", background=[("active", "#d3e4f2")])

    # -- otros ------------------------------------------------------------
    estilo.configure("TLabelframe", background=GRIS_FONDO, borderwidth=1, relief="solid")
    estilo.configure("TLabelframe.Label", background=GRIS_FONDO, foreground=AZUL_OSCURO,
                     font=(FUENTE, 10, "bold"))
    estilo.configure("TSeparator", background=GRIS_BORDE)
    estilo.configure("TProgressbar", background=AZUL, troughcolor=AZUL_CLARO, borderwidth=0)

    return estilo
