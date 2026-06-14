# Sistema de Gestión de Pacientes — CCSS

Sistema de gestión de pacientes basado en una base de datos NoSQL documental (MongoDB), diseñado para administrar el Big Data clínico generado en los centros de salud de la Caja Costarricense de Seguro Social (CCSS).

## Descripción del proyecto

Los centros de salud de la CCSS generan a diario un volumen creciente de información clínica que combina datos estructurados y no estructurados: resultados de laboratorio, prescripciones, historiales médicos, registros de consultas e imágenes médicas (rayos X, ecografías y electrocardiogramas).

Este proyecto propone una solución que almacene esta información de manera eficiente y segura, permita consultas rápidas con disponibilidad 24/7 y habilite análisis avanzados para identificar patrones y apoyar la toma de decisiones clínicas.

> Proyecto académico — Universidad Fidélitas
> Curso: Bases de Datos Avanzadas

## Objetivos

**Objetivo general**
Diseñar un modelo de base de datos no relacional para un sistema de gestión de pacientes de la CCSS que permita almacenar, consultar y analizar eficientemente el Big Data clínico generado en los centros de salud del país.

**Objetivos específicos**
- Identificar los requerimientos funcionales y no funcionales del sistema a partir del análisis del caso de estudio.
- Estructurar un modelo documental de colecciones aplicando buenas prácticas de diseño NoSQL.
- Configurar un repositorio en GitHub para el versionado y la gestión colaborativa del código fuente.

## Modelo de datos (NoSQL documental)

La base de datos se compone de seis colecciones principales:

| Colección | Descripción |
|---|---|
| `pacientes` | Información demográfica e identificación de cada paciente. |
| `consultas` | Atenciones médicas con diagnóstico, signos vitales y prescripciones. |
| `estudios` | Referencias a imágenes médicas (rayos X, ecografías, ECG) en almacenamiento de objetos. |
| `resultadosLaboratorio` | Valores y rangos de referencia de las pruebas de laboratorio. |
| `centrosSalud` | Catálogo de las sedes de la CCSS. |
| `usuarios` | Credenciales y roles para el control de acceso (médico, administrador, laboratorio). |

El diseño aplica referenciación para relaciones uno-a-muchos de alta cardinalidad e incrustación (embedding) para datos de baja cardinalidad que se consultan en conjunto.

## Tecnologías

- **Base de datos:** MongoDB (NoSQL orientada a documentos)
- **Almacenamiento de objetos:** para imágenes y estudios médicos
- **Control de versiones:** Git / GitHub

## Estructura del repositorio
