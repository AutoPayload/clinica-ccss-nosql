# Sistema de Gestión de Pacientes — CCSS

Sistema de gestión de pacientes para los hospitales de la **Caja Costarricense de Seguro Social**, construido sobre una base de datos **NoSQL documental (MongoDB)** con interfaz gráfica de escritorio en Python.

> Proyecto final del curso **Bases de Datos NoSQL** — Universidad Fidélitas
> Estudiante: José Andrés Guillén Agüero · Profesora: Milenia Páez Sánchez

---

## Tabla de contenido

- [Qué resuelve el sistema](#qué-resuelve-el-sistema)
- [Requisitos](#requisitos)
- [Instalación y puesta en marcha](#instalación-y-puesta-en-marcha)
- [Usuarios de prueba](#usuarios-de-prueba)
- [Arquitectura](#arquitectura)
- [Modelo de datos](#modelo-de-datos)
- [Funcionalidades](#funcionalidades)
- [Seguridad](#seguridad)
- [Pruebas](#pruebas)
- [Documentación adicional](#documentación-adicional)

---

## Qué resuelve el sistema

Los centros médicos de la CCSS generan a diario un volumen creciente de información heterogénea: historiales clínicos, consultas, prescripciones, resultados de laboratorio y referencias a imágenes médicas (rayos X, ecografías, electrocardiogramas). Esa mezcla de datos estructurados y semiestructurados encaja mal en un esquema relacional rígido.

Este proyecto implementa un **modelo documental** en el que cada registro es un documento JSON flexible, más una aplicación completa que permite:

| Requerimiento | Implementación |
|---|---|
| RF-01 Registrar y actualizar pacientes | Pestaña *Pacientes* (CRUD completo) |
| RF-02 Registrar consultas con diagnóstico, signos vitales y prescripciones | Pestaña *Consultas médicas* |
| RF-03 Almacenar y consultar referencias a estudios e imágenes | Pestaña *Estudios e imágenes* |
| RF-04 Gestionar resultados de laboratorio | Pestaña *Resultados de laboratorio* |
| RF-05 Generar consultas y reportes de patrones de salud | Pestaña *Reportes* (10 reportes de agregación) |
| RF-06 Controlar el acceso según el rol | Inicio de sesión + permisos por rol |

---

## Requisitos

| Componente | Versión mínima | Notas |
|---|---|---|
| Python | 3.9 | Probado en 3.14.3 |
| MongoDB | 5.0 | Probado en 8.3.4 |
| PyMongo | 4.0 | Única dependencia externa |
| Tkinter | incluido | Viene con la instalación estándar de Python |

La interfaz gráfica y los gráficos de reportería se dibujan con la biblioteca estándar: **no se requiere Flask, Django, matplotlib ni ningún framework adicional.**

---

## Instalación y puesta en marcha

```bash
# 1. Clonar el repositorio
git clone https://github.com/AutoPayload/clinica-ccss-nosql.git
cd clinica-ccss-nosql

# 2. Instalar la dependencia
pip install -r requirements.txt

# 3. Verificar que MongoDB responde
python -m db.connection

# 4. Crear los índices
python -m db.indices

# 5. Cargar los datos de demostración
python -m db.seed --reiniciar

# 6. Crear las vistas
python -m views.vistas

# 7. Iniciar la aplicación
python main.py
```

### Configuración

Toda la configuración sensible se lee desde **variables de entorno**; el código fuente publicado nunca contiene credenciales. Copie `.env.example` como referencia:

```bash
set MONGO_URI=mongodb://usuario:clave@servidor:27017/?authSource=admin
set DB_NAME=ccss_pacientes
```

Si no se definen, se usa `mongodb://localhost:27017/` y la base `ccss_pacientes`.

---

## Usuarios de prueba

| Usuario | Contraseña | Rol | Acceso |
|---|---|---|---|
| `admin` | `admin123` | admin | Total sobre las seis colecciones |
| `jguillen` | `medico123` | medico | Pacientes, consultas y estudios; laboratorio y centros en solo lectura |
| `mlab` | `lab123` | laboratorio | Estudios y laboratorio; el resto en solo lectura; sin acceso a usuarios |
| `inactivo` | `inactivo123` | medico | Cuenta desactivada — sirve para demostrar el bloqueo de acceso |

---

## Arquitectura

El proyecto sigue una separación estricta por capas: la interfaz nunca habla directamente con MongoDB, siempre pasa por los repositorios, y estos disparan los *triggers* antes y después de cada escritura.

```
┌──────────────────────────────────────────────────────────┐
│  ui/         Interfaz gráfica (Tkinter)                   │
│              login · CRUD genérico · reportes · procesos  │
└───────────────────────────┬──────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────┐
│  procedures/  Procedimientos almacenados                  │
│  reports/     Reportería (pipelines de agregación)        │
│  views/       Vistas nativas de MongoDB                   │
└───────────────────────────┬──────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────┐
│  crud/        Repositorios (CRUD genérico + validaciones) │
│               ──► dispara los triggers antes/después      │
└───────────────────────────┬──────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────┐
│  core/        Disparadores · seguridad · funciones        │
│               cursores · errores de dominio               │
└───────────────────────────┬──────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────┐
│  db/          Conexión · índices · datos de demostración  │
└───────────────────────────┬──────────────────────────────┘
                            │
                     ┌──────▼──────┐
                     │   MongoDB   │
                     └─────────────┘
```

### Estructura de carpetas

| Ruta | Contenido |
|---|---|
| `main.py` | Punto de entrada: registra disparadores, valida conexión y abre el login |
| `config.py` | Configuración por variables de entorno, nombres de colecciones y permisos por rol |
| `db/connection.py` | Cliente único de MongoDB con tiempos de espera y verificación por `ping` |
| `db/indices.py` | 17 índices (únicos, compuestos, de texto y TTL) con su justificación |
| `db/seed.py` | Datos de demostración reproducibles (semilla fija) |
| `core/seguridad.py` | PBKDF2-SHA256, autenticación, sesión y permisos |
| `core/disparadores.py` | Motor de *triggers*: registro, activación y disparo |
| `core/reglas.py` | Los 7 disparadores del negocio |
| `core/funciones.py` | Funciones de dominio: edad, presión arterial, IMC, rangos de laboratorio |
| `core/cursores.py` | Procesamiento masivo con `batch_size` y `bulk_write` |
| `crud/repositorio.py` | CRUD genérico reutilizado por las seis colecciones |
| `crud/*.py` | Validaciones y consultas propias de cada colección |
| `procedures/` | Procedimientos almacenados |
| `views/vistas.py` | Tres vistas nativas de MongoDB |
| `reports/reportes.py` | Catálogo de 10 reportes parametrizados + exportación a CSV |
| `ui/esquemas.py` | Definición declarativa de los formularios de cada colección |
| `ui/pestana_crud.py` | Pestaña de mantenimiento genérica (se instancia 6 veces) |
| `pruebas/prueba_integral.py` | Prueba integral de todo el sistema (104 casos) |
| `docs/` | Documentación de disparadores, procedimientos y manual de usuario |

---

## Modelo de datos

Seis colecciones principales más dos generadas automáticamente por los disparadores.

```
centrosSalud ──┬──< pacientes ──┬──< consultas ──┬──< estudios
               │                │                └──< resultadosLaboratorio
               └──< usuarios    ├──< estudios
                                └──< resultadosLaboratorio
```

| Colección | Documentos | Rol en el modelo |
|---|---|---|
| `pacientes` | Datos demográficos e identificación | Entidad central |
| `consultas` | Atención médica con `signosVitales` y `prescripciones[]` embebidos | Alta cardinalidad, referenciada |
| `estudios` | Referencias a imágenes médicas y su `metadata` | Referencia a paciente y consulta |
| `resultadosLaboratorio` | `valores[]` y `rangoReferencia` de cada prueba | Referencia a paciente y consulta |
| `centrosSalud` | Catálogo de sedes | Baja cardinalidad |
| `usuarios` | Credenciales y roles | Aislada por seguridad |
| `bitacora` | Auditoría de toda escritura | Generada por `trg_auditoria` |
| `alertas` | Alertas clínicas automáticas | Generada por los disparadores clínicos |

### Buenas prácticas aplicadas

- **Embebido** para datos de baja cardinalidad que se consultan junto al documento padre (`demografia`, `signosVitales`, `prescripciones`, `metadata`).
- **Referenciación** para relaciones uno-a-muchos de alta cardinalidad (`pacienteId`, `centroSaludId`, `consultaId`).
- **Índices compuestos** siguiendo la regla *igualdad → orden → rango*: `{pacienteId: 1, fecha: -1}` sirve tanto para filtrar por paciente como para ordenar por fecha descendente.
- **Índice TTL** sobre `bitacora` para que la auditoría se depure sola.
- **Aislamiento de datos sensibles**: las credenciales viven en su propia colección y nunca se copian a la bitácora.

---

## Funcionalidades

### CRUD completo sobre las seis colecciones

Cada colección tiene su pestaña con búsqueda, listado, alta, edición y borrado. Las seis pestañas las genera **una sola clase** (`ui/pestana_crud.py`) a partir de la descripción declarativa de `ui/esquemas.py`.

### Disparadores de procesos

Siete disparadores se ejecutan automáticamente antes y después de cada escritura. Ver [`docs/DISPARADORES.md`](docs/DISPARADORES.md).

| Disparador | Momento | Qué hace |
|---|---|---|
| `trg_timestamps` | antes de crear/actualizar | Asigna `createdAt` y `updatedAt` |
| `trg_identificacion_unica` | antes de crear/actualizar paciente | Impide cédulas duplicadas |
| `trg_hash_password` | antes de crear/actualizar usuario | Cifra la contraseña |
| `trg_integridad_referencial` | antes de eliminar | Bloquea el borrado de documentos referenciados |
| `trg_alerta_signos_vitales` | después de crear consulta | Genera alerta si la presión es elevada |
| `trg_alerta_lab_fuera_rango` | después de crear resultado | Genera alerta por cada valor anómalo |
| `trg_auditoria` | después de toda escritura | Registra quién, cuándo y qué cambió |

### Procedimientos almacenados

Ver [`docs/PROCEDIMIENTOS.md`](docs/PROCEDIMIENTOS.md).

- `registrar_paciente()` — alta con validación de campos obligatorios
- `trasladar_paciente()` — cambia de centro y deja historial del traslado
- `expediente_completo()` — reúne consultas, estudios y laboratorio de un paciente
- `registrar_consulta()` — alta validando que el paciente exista
- `registrar_atencion_completa()` — escribe consulta + estudio + laboratorio con compensación ante fallo
- `cerrar_consulta()` — asigna el diagnóstico definitivo
- `archivar_historico()`, `depurar_bitacora()`, `atender_alertas()`, `reprocesar_alertas()`, `estadisticas_base_datos()`

### Vistas de MongoDB

Definidas en el servidor con `create` + `viewOn`, consultables desde la aplicación, Compass o `mongosh`:

- `v_pacientes_por_centro` — pacientes agrupados por centro con `$lookup`
- `v_consultas_detalladas` — consultas con nombre de paciente y centro ya resueltos
- `v_alertas_pendientes` — alertas clínicas sin atender

### Cursores y procesamiento masivo

- `procesar_pacientes_por_edad()` — recorre el cursor con `batch_size(100)`
- `archivar_consultas_antiguas()` — acumula operaciones y las envía con `bulk_write` en lotes de 500
- `normalizar_clasificacion_presion()` — enriquece documentos históricos
- `exportar_por_lotes()` — generador que entrega bloques sin cargar todo en memoria

### Reportería

Diez reportes de agregación con parámetros que introduce la persona usuaria; el resultado se muestra en tabla, se grafica y se exporta a CSV.

1. Pacientes por centro de salud
2. Distribución etaria (amplitud del rango configurable, con `$dateDiff`)
3. Diagnósticos más frecuentes (top N y rango de fechas)
4. Consultas atendidas por mes de un año
5. Historial clínico de un paciente por cédula (`$lookup` triple)
6. Pacientes con presión arterial elevada (umbral configurable)
7. Productividad por profesional y especialidad
8. Estudios de imagen por tipo
9. Resultados de laboratorio fuera de rango
10. Alertas generadas por los disparadores

---

## Seguridad

| Medida | Implementación |
|---|---|
| Credenciales fuera del código | `MONGO_URI` se lee de variable de entorno |
| Contraseñas cifradas | PBKDF2-HMAC-SHA256, *salt* aleatorio por usuario, 200 000 iteraciones |
| Comparación segura | `hmac.compare_digest` (tiempo constante) |
| Mensajes de error genéricos | El login no revela si el usuario existe |
| Control de acceso por rol | Mapa `config.PERMISOS`; las pestañas sin permiso ni se crean |
| Tiempos de espera | La interfaz no se congela si el servidor no responde |
| Trazabilidad | `trg_auditoria` registra toda escritura, omitiendo los campos sensibles |
| Integridad referencial | `trg_integridad_referencial` impide borrados que dejen documentos huérfanos |

---

## Pruebas

```bash
python -m pruebas.prueba_integral
```

Ejecuta **104 casos** que cubren conexión y seguridad, CRUD de las seis colecciones, los siete disparadores (incluidos los casos que *deben* ser rechazados), los procedimientos, las vistas, los cursores, los diez reportes y el control de acceso por rol. Deja la base tal como la encontró.

```
  Casos ejecutados : 104
  Correctos        : 104
  Fallidos         : 0
  RESULTADO: TODAS LAS PRUEBAS PASARON
```

---

## Documentación adicional

| Documento | Contenido |
|---|---|
| [`docs/DISPARADORES.md`](docs/DISPARADORES.md) | Cada disparador: evento, colección, código, ejemplo y cómo probarlo |
| [`docs/PROCEDIMIENTOS.md`](docs/PROCEDIMIENTOS.md) | Firma, parámetros, validaciones, retorno y errores de cada procedimiento |
| [`docs/MANUAL_USUARIO.md`](docs/MANUAL_USUARIO.md) | Recorrido de la interfaz pantalla por pantalla |

---

## Licencia

Trabajo académico de uso educativo. Los datos incluidos son ficticios y generados por `db/seed.py`; no corresponden a personas reales.
