# -*- coding: utf-8 -*-
"""Operaciones CRUD sobre las seis colecciones del modelo documental.

Cada coleccion expone una instancia lista para usar que hereda el CRUD generico
de crud/repositorio.py:

    from crud import pacientes
    pacientes.crear({...})
    pacientes.listar()
"""

from crud.centros import centros
from crud.consultas import consultas
from crud.estudios import estudios
from crud.laboratorio import laboratorio
from crud.pacientes import pacientes
from crud.usuarios import usuarios

#: Mapa nombre de coleccion -> repositorio. Lo usa la interfaz grafica para
#: construir una pestana de CRUD por cada coleccion.
REPOSITORIOS = {
    repositorio.nombre_coleccion: repositorio
    for repositorio in (pacientes, consultas, estudios, laboratorio, centros, usuarios)
}

__all__ = [
    "pacientes",
    "consultas",
    "estudios",
    "laboratorio",
    "centros",
    "usuarios",
    "REPOSITORIOS",
]
