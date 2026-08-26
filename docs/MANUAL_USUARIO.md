# Manual de usuario

Recorrido de la interfaz gráfica, pantalla por pantalla.

---

## 1. Antes de empezar

Verifique que MongoDB esté corriendo y que la base tenga datos:

```bash
python -m db.connection      # debe imprimir [OK] Conectado a MongoDB
python -m db.indices         # crea los índices
python -m db.seed            # carga datos de demostración
python -m views.vistas       # crea las vistas
python main.py               # inicia el sistema
```

---

## 2. Inicio de sesión

Al arrancar, el sistema verifica la conexión y muestra el estado al pie de la ventana. Si no hay conexión, el botón *Ingresar* queda deshabilitado y se explica el motivo.

| Usuario | Contraseña | Qué puede hacer |
|---|---|---|
| `admin` | `admin123` | Todo |
| `jguillen` | `medico123` | Pacientes, consultas y estudios; laboratorio y centros en solo lectura |
| `mlab` | `lab123` | Estudios y laboratorio; sin acceso a usuarios |
| `inactivo` | `inactivo123` | Nada: la cuenta está desactivada |

Las contraseñas viajan a la función de verificación y se comparan contra un hash PBKDF2-SHA256; **nunca se almacenan legibles**. Si escribe mal el usuario o la contraseña, el mensaje es genérico a propósito: no revela si la cuenta existe.

---

## 3. Pestaña *Inicio*

Panel general del sistema:

- **Estado de la conexión**: punto verde o rojo, versión del servidor, base de datos y sesión activa. El botón *Verificar conexión* repite la comprobación en vivo.
- **Seis tarjetas** con el conteo de documentos e índices de cada colección.
- **Colecciones e índices**: tamaño en disco de datos e índices por colección.
- **Disparadores registrados**: los siete disparadores y su estado.

---

## 4. Pestañas de mantenimiento (CRUD)

Hay una por colección: *Pacientes*, *Consultas médicas*, *Estudios e imágenes*, *Resultados de laboratorio*, *Centros de salud* y *Usuarios del sistema*. Todas funcionan igual.

### Disposición

- **Izquierda**: tabla con los registros. Se puede ensanchar arrastrando el divisor central.
- **Derecha**: formulario. Los campos obligatorios llevan asterisco `*`.
- **Arriba**: buscador. A la derecha se indica sobre qué campos busca.
- **Abajo**: barra de estado con el resultado de la última operación (verde si tuvo éxito, rojo si falló).

### Operaciones

| Acción | Cómo |
|---|---|
| **Consultar** | Escriba en *Buscar* y presione Enter, o el botón *Buscar*. *Ver todos* limpia el filtro |
| **Crear** | Presione *Nuevo*, complete el formulario y *Guardar* |
| **Editar** | Haga clic en una fila de la tabla, modifique el formulario y *Guardar* |
| **Eliminar** | Seleccione la fila y presione *Eliminar*. Pide confirmación |

La búsqueda es por coincidencia parcial y no distingue mayúsculas.

### Tipos de campo

| Tipo | Cómo se captura |
|---|---|
| Texto | Entrada normal |
| Fecha | Formato `dd/mm/aaaa` |
| Lista | Desplegable con valores fijos (sexo, tipo de estudio, rol) |
| Referencia | Desplegable alimentado por otra colección (paciente, centro, consulta) |
| Numérico | Se valida que sea número; acepta coma o punto decimal |
| Casilla | Sí / No |
| **JSON** | Arreglos y subdocumentos, con el formato de ejemplo bajo el campo |

**Campos JSON.** `prescripciones`, `valores` y `rangoReferencia` se editan como JSON porque son estructuras variables — precisamente la ventaja del modelo documental:

```json
[{"medicamento": "Losartán 50mg", "dosis": "1 tableta diaria", "duracion": "30 días"}]
```

```json
[{"parametro": "Hemoglobina", "valor": 13.5, "unidad": "g/dL"}]
```

```json
{"hemoglobina": "12-16 g/dL", "leucocitos": "4500-11000 cel/uL"}
```

Si el JSON está mal escrito, el sistema lo indica y no guarda nada.

### Contraseñas

En *Usuarios del sistema*, el campo *Contraseña* aparece siempre vacío al editar. **Déjelo vacío para conservar la contraseña actual**; escriba algo solo si desea cambiarla.

### Permisos

Si su rol no tiene permiso de escritura sobre la colección, los botones *Nuevo*, *Guardar* y *Eliminar* aparecen deshabilitados y la barra de estado lo explica. Las colecciones que su rol no puede ni consultar **no aparecen como pestaña**.

---

## 5. Pestaña *Reportes*

1. Elija un reporte de la lista de la izquierda. Bajo la lista se explica qué hace.
2. Complete los parámetros que el reporte solicite (cantidad, fechas, cédula, umbral…).
3. Presione **Generar reporte**.
4. El resultado aparece en la tabla, con el resumen debajo y un gráfico de barras al pie.
5. **Exportar CSV** guarda el resultado en un archivo abrible con Excel.

Las filas que representan un hallazgo clínico se colorean: **rojo** para valores fuera de rango o riesgo alto, **ámbar** para riesgo moderado.

| Reporte | Parámetros |
|---|---|
| 1. Pacientes por centro de salud | — |
| 2. Distribución etaria | Amplitud del rango en años |
| 3. Diagnósticos más frecuentes | Cantidad a mostrar, desde, hasta |
| 4. Consultas atendidas por mes | Año |
| 5. Historial clínico de un paciente | Cédula |
| 6. Pacientes con presión elevada | Umbral sistólico en mmHg |
| 7. Productividad por profesional | Desde, hasta |
| 8. Estudios de imagen por tipo | — |
| 9. Laboratorio fuera de rango | — |
| 10. Alertas generadas por los disparadores | Solo pendientes (sí/no) |

---

## 6. Pestaña *Procesos*

Columna izquierda: los procesos (desplazable con la rueda del ratón). Columna derecha: la salida de la ejecución.

### Procedimientos almacenados

- **`expediente_completo()`** — escriba una cédula y presione el botón. Muestra los datos del paciente, el resumen de su atención y sus últimas consultas.
- **`registrar_atencion_completa()`** — crea, en una sola operación, una consulta con presión elevada, un estudio y un laboratorio con valores anómalos. Sirve para demostrar el encadenamiento con los disparadores: revise después la pestaña *Bitácora*.
- **`estadisticas_base_datos()`** — tamaño y conteo de cada colección.

### Cursores y procesamiento masivo

- **`procesar_pacientes_por_edad()`** — recorre todos los pacientes con `batch_size(100)` y lista los que superan la edad indicada.
- **`archivar_consultas_antiguas()`** — marca como archivadas las consultas anteriores al plazo, usando `bulk_write` en lotes de 500.
- **`desarchivar_consultas()`** — revierte lo anterior, para poder repetir la demostración.
- **`reprocesar_alertas()`** — genera retroactivamente las alertas de los documentos cargados de forma masiva.

### Vistas de MongoDB

*Crear / recrear las vistas* las define en el servidor. Los tres botones siguientes las consultan como si fueran colecciones normales.

### Disparadores de procesos

Tabla con los siete disparadores, sus eventos y cuántas veces se ejecutaron en esta sesión.

- **Activar / desactivar** — apaga o enciende un disparador en caliente.
- **Ver detalle** — muestra alcance, eventos y descripción en la consola.

> Para demostrarlo: desactive `trg_alerta_signos_vitales`, registre una consulta con presión `190/120` y compruebe que **no** se genera alerta. Vuelva a activarlo y repita: ahora sí aparece.

---

## 7. Pestaña *Bitácora*

Dos sub-pestañas.

### Bitácora de auditoría

Toda escritura del sistema, con fecha, usuario, acción, colección, documento y detalle del cambio. Filtrable por colección, acción y usuario. **Las eliminaciones se muestran en rojo.**

*Depurar antiguos* elimina los registros con más de 365 días.

Los datos sensibles (contraseñas) **nunca** se guardan aquí.

### Alertas clínicas

Alertas generadas automáticamente por los disparadores, con severidad, paciente, detalle y disparador de origen. Las de severidad **alta** aparecen en rojo.

*Marcar todas como atendidas* cierra las pendientes.

---

## 8. Cambiar de usuario y salir

Arriba a la derecha:

- **Cambiar de usuario** — cierra la sesión y vuelve al login sin cerrar el programa. Útil para demostrar en vivo cómo cambian los permisos entre roles.
- **Salir** — cierra la conexión con MongoDB y termina.

---

## 9. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| «Sin conexión con MongoDB» al arrancar | El servicio no está corriendo. Inícielo, o levante `mongod --dbpath <ruta>` |
| «Ya existe un paciente registrado con la identificación…» | `trg_identificacion_unica` hizo su trabajo: la cédula está repetida |
| «No se puede eliminar el registro porque existen documentos asociados» | `trg_integridad_referencial`: elimine primero las consultas, estudios o laboratorios del paciente |
| «El campo … no contiene un JSON válido» | Revise comillas y corchetes; use el ejemplo que aparece bajo el campo |
| Los botones de guardar están grises | Su rol no tiene permiso de escritura en esa colección |
| Una vista no devuelve nada | Ejecute *Crear / recrear las vistas* en la pestaña *Procesos* |
| El reporte de alertas sale vacío | Ejecute `reprocesar_alertas()` en la pestaña *Procesos* |
