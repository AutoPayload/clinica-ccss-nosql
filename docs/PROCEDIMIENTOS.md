# Procedimientos almacenados

Documentación de los procedimientos del sistema, exigida por la entrega final.

---

## 1. Equivalencia en MongoDB

MongoDB **no ejecuta procedimientos dentro del servidor** como lo hace un motor relacional con PL/SQL o T-SQL. El equivalente funcional es una rutina de la capa de acceso a datos que:

1. agrupa varias operaciones bajo una sola llamada,
2. incorpora sus propias validaciones de negocio,
3. devuelve un único resultado estructurado,
4. y deja los efectos secundarios (auditoría, alertas) en manos de los disparadores.

> Existió `db.system.js` para almacenar funciones JavaScript en el servidor, pero está **obsoleto desde MongoDB 4.4 y eliminado en la 8.0**, y nunca ofreció transaccionalidad ni control de errores adecuado. Por eso la práctica recomendada actual es implementarlos en la capa de aplicación, que es lo que hace este proyecto.

**Nota sobre transacciones.** Las transacciones multi-documento de MongoDB requieren un *replica set*. Como el despliegue es una instancia independiente, `registrar_atencion_completa()` implementa **compensación manual**: si falla un documento derivado, deshace lo ya insertado en esa llamada.

---

## 2. Procedimientos de pacientes

Módulo `procedures/pacientes_proc.py`.

### `registrar_paciente(datos) -> dict`

Alta de paciente con validación de campos obligatorios.

| Parámetro | Tipo | Obligatorio | Descripción |
|---|---|:---:|---|
| `datos.identificacion` | str | Sí | Cédula. Solo números y guiones, 6–20 caracteres |
| `datos.nombre` | str | Sí | Nombre completo, mínimo 3 caracteres |
| `datos.fechaNacimiento` | str \| datetime | Sí | `dd/mm/aaaa` o `datetime` |
| `datos.sexo` | str | Sí | `Femenino`, `Masculino` u `Otro` |
| `datos.centroSaludId` | str | No | `_id` del centro asignado |
| `datos.demografia` | dict | No | `provincia`, `canton`, `distrito`, `telefono` |

**Retorno**

```python
{"_id": "6a8da...", "mensaje": "Paciente 'X' registrado exitosamente.", "edad": 46}
```

**Errores**

| Excepción | Causa |
|---|---|
| `ErrorValidacion` | Falta un campo obligatorio o el formato es incorrecto |
| `ErrorDuplicado` | La cédula ya existe (`trg_identificacion_unica`) |

**Ejemplo**

```python
resultado = registrar_paciente({
    "identificacion": "304512678",
    "nombre": "Ana Lucía Jiménez Castro",
    "fechaNacimiento": "15/06/1990",
    "sexo": "Femenino",
    "demografia": {"provincia": "Cartago", "canton": "La Unión"},
})
```

---

### `trasladar_paciente(paciente_id, centro_destino_id, motivo="") -> dict`

Traslada un paciente a otro centro de salud. Es un procedimiento porque involucra tres pasos que deben ocurrir juntos: verificar que el centro destino exista, actualizar el paciente y dejar constancia en su historial.

**Retorno**

```python
{"_id": "...", "mensaje": "Paciente 'X' trasladado a 'Hospital México'.",
 "centroDestino": "Hospital México", "traslados": 1}
```

**Errores**

| Excepción | Causa |
|---|---|
| `ErrorValidacion` | El paciente ya pertenece a ese centro |
| `ErrorNoEncontrado` | El paciente o el centro de destino no existen |

Cada traslado se acumula en el arreglo `historialTraslados` del documento del paciente, con centro anterior, centro nuevo, motivo y fecha.

---

### `expediente_completo(paciente_id) -> dict`

Reúne en una sola estructura los datos demográficos, las consultas, los estudios y los resultados de laboratorio de un paciente. Alimenta el reporte *Historial clínico* y el botón homónimo de la pestaña *Procesos*.

**Retorno**

```python
{
  "paciente":  {"_id", "identificacion", "nombre", "sexo", "edad",
                "rangoEtario", "fechaNacimiento", "demografia", "centro"},
  "resumen":   {"totalConsultas", "totalEstudios", "totalPruebas",
                "ultimaConsulta", "ultimoDiagnostico", "clasificacionPresion"},
  "consultas":   [...],
  "estudios":    [...],
  "laboratorio": [...],
}
```

---

## 3. Procedimientos de atención médica

Módulo `procedures/consultas_proc.py`.

### `registrar_consulta(datos) -> dict`

Registra una consulta verificando que el paciente exista. Si no se indican, toma por defecto la fecha actual y el centro de salud del paciente.

**Retorno**

```python
{"_id": "...",
 "mensaje": "Consulta registrada para 'Ana Lucía Jiménez Castro'.",
 "resumenSignos": "PA: 158/96 mmHg | FC: 88 lpm | Temp: 36.9 C | Peso: 78.5 kg",
 "clasificacionPresion": "Hipertension grado 2",
 "imc": 26.53}
```

La clasificación de la presión y el IMC se devuelven de inmediato para que la interfaz los muestre al personal médico sin una segunda consulta.

---

### `registrar_atencion_completa(datos_consulta, datos_estudio=None, datos_laboratorio=None) -> dict`

**El procedimiento más representativo del sistema.** Una atención real genera casi siempre una consulta y, además, órdenes de estudio o de laboratorio que deben quedar enlazadas a ella. Este procedimiento las crea en una sola llamada, propagando `pacienteId` y `consultaId` a los documentos derivados.

**Compensación ante fallo.** Si falla la creación de un documento derivado se revierte la consulta ya insertada, para no dejar una atención a medias:

```python
except Exception:
    if creados["estudio"]:
        estudios.col().delete_one({"_id": a_objectid(creados["estudio"])})
    consultas.col().delete_one({"_id": a_objectid(consulta_id)})
    raise
```

**Retorno**

```python
{"documentos": {"consulta": "...", "estudio": "...", "laboratorio": "..."},
 "mensaje": "Atencion registrada: consulta, estudio de imagen, orden de laboratorio.",
 "clasificacionPresion": "Hipertension grado 2"}
```

**Efecto de los disparadores.** Al insertar la consulta con presión elevada se dispara `trg_alerta_signos_vitales`; al insertar el laboratorio con valores fuera de rango se dispara `trg_alerta_lab_fuera_rango`; y `trg_auditoria` deja tres registros en la bitácora. Es la demostración más completa del encadenamiento entre procedimientos y disparadores.

---

### `cerrar_consulta(consulta_id, diagnostico, notas="") -> dict`

Cierra una consulta asignándole su diagnóstico definitivo, marcando `estado: "cerrada"` y `fechaCierre`.

| Excepción | Causa |
|---|---|
| `ErrorValidacion` | El diagnóstico está vacío o tiene menos de 3 caracteres |
| `ErrorNoEncontrado` | La consulta no existe |

---

## 4. Procedimientos de mantenimiento

Módulo `procedures/mantenimiento_proc.py`. Los ejecuta el rol `admin` desde la pestaña *Procesos*.

### `depurar_bitacora(dias=365) -> dict`

Elimina los registros de auditoría más antiguos que el plazo indicado. Complementa al índice TTL, que hace lo mismo automáticamente pero solo con el plazo fijado al crearlo; este procedimiento permite una depuración inmediata y con otro plazo.

**Retorno:** `{"eliminados": 120, "fechaCorte": datetime, "mensaje": "..."}`

---

### `atender_alertas(tipo=None) -> dict`

Marca como atendidas las alertas clínicas pendientes, opcionalmente filtrando por tipo. Añade `fechaAtencion`.

**Retorno:** `{"atendidas": 46, "mensaje": "..."}`

---

### `reprocesar_alertas(progreso=None) -> dict`

Aplica los disparadores de alerta sobre documentos **ya existentes**. Los disparadores solo actúan sobre las escrituras que pasan por la capa de repositorios; cuando la información entra por una carga masiva (una migración, o `db/seed.py`) esas alertas nunca se generaron. Este procedimiento recorre el histórico y las produce de forma retroactiva, evitando duplicar las que ya existen.

**Retorno:** `{"revisados": 53, "nuevasAlertas": 38, "mensaje": "..."}`

---

### `archivar_historico(dias=None, progreso=None) -> dict`

Ejecuta el archivado masivo de consultas antiguas delegando en el cursor `cursores.archivar_consultas_antiguas()`, que usa `batch_size` y `bulk_write`.

**Retorno:** `{"archivadas": 20, "lotes": 1, "dias": 365, "fechaCorte": datetime, "mensaje": "..."}`

---

### `estadisticas_base_datos() -> dict`

Devuelve métricas de tamaño y uso: documentos, MB de datos y MB de índices por colección. Alimenta el panel de inicio y sirve para justificar las decisiones de indexado y de particionamiento.

**Retorno**

```python
{"baseDatos": "ccss_pacientes", "colecciones": [...], "totalColecciones": 9,
 "totalDocumentos": 175, "tamanoDatosMB": 0.071, "tamanoIndicesMB": 0.913}
```

---

## 5. Resumen

| Procedimiento | Módulo | Colecciones que toca | Devuelve |
|---|---|---|---|
| `registrar_paciente()` | pacientes_proc | pacientes | `_id`, mensaje, edad |
| `trasladar_paciente()` | pacientes_proc | pacientes, centrosSalud | mensaje, centro, nº traslados |
| `expediente_completo()` | pacientes_proc | pacientes, consultas, estudios, laboratorio, centros | expediente completo |
| `registrar_consulta()` | consultas_proc | consultas, pacientes | `_id`, signos, clasificación, IMC |
| `registrar_atencion_completa()` | consultas_proc | consultas, estudios, laboratorio | ids creados, mensaje |
| `cerrar_consulta()` | consultas_proc | consultas | modificados, mensaje |
| `depurar_bitacora()` | mantenimiento_proc | bitacora | eliminados |
| `atender_alertas()` | mantenimiento_proc | alertas | atendidas |
| `reprocesar_alertas()` | mantenimiento_proc | consultas, laboratorio, alertas | nuevas alertas |
| `archivar_historico()` | mantenimiento_proc | consultas | archivadas, lotes |
| `estadisticas_base_datos()` | mantenimiento_proc | todas | métricas |

Todos están cubiertos por `pruebas/prueba_integral.py`, incluidos sus casos de error.
