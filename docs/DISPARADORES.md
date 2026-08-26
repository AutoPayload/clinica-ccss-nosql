# Disparadores de procesos

Documentación de los *triggers* del sistema, exigida por la entrega final.

---

## 1. Por qué no hay `CREATE TRIGGER`

En un motor relacional un disparador se declara dentro de la base de datos y el servidor lo ejecuta. **MongoDB no ofrece disparadores declarativos.** Existen dos alternativas reales, y este proyecto usa la segunda como estrategia principal:

### Opción A — Change Streams (nativa del servidor)

MongoDB publica un flujo de cambios al que la aplicación se suscribe:

```python
with db.consultas.watch(full_document="updateLookup") as flujo:
    for cambio in flujo:
        procesar(cambio)
```

**Limitaciones que la descartan como mecanismo único:**

| Limitación | Consecuencia |
|---|---|
| Requiere *replica set* o clúster fragmentado | No funciona sobre una instancia independiente como la de este despliegue |
| Notifica **después** de que el cambio ya se escribió | No puede cancelar una operación inválida |
| Exige un proceso escuchando de forma permanente | Si el proceso se cae, los eventos de ese lapso se pierden |

El sistema **detecta** si el despliegue las admite (`core.disparadores.soporta_change_streams()`) y trae implementada `escuchar_cambios()` para el caso en que se migre a replica set.

### Opción B — Disparadores en la capa de acceso a datos ← **la que usa el sistema**

`crud/repositorio.py` invoca al motor de disparadores antes y después de cada escritura. Ventajas:

- **Puede cancelar la operación**: un disparador `antes_*` que lanza una excepción impide la escritura. Un change stream llegaría tarde.
- **Funciona en cualquier despliegue**, sin exigir replica set.
- **Es verificable**: `pruebas/prueba_integral.py` comprueba cada disparador, incluidos los casos que deben ser rechazados.

---

## 2. El motor

Definido en `core/disparadores.py`.

### Eventos

| Evento | Momento | ¿Puede cancelar? |
|---|---|---|
| `antes_crear` | Antes de `insert_one` | Sí |
| `despues_crear` | Después de `insert_one` | No |
| `antes_actualizar` | Antes de `update_one` | Sí |
| `despues_actualizar` | Después de `update_one` | No |
| `antes_eliminar` | Antes de `delete_one` | Sí |
| `despues_eliminar` | Después de `delete_one` | No |

### El contexto

Cada disparador recibe un objeto `Contexto`:

| Atributo | Contenido |
|---|---|
| `coleccion` | Nombre de la colección afectada |
| `evento` | Uno de los seis eventos |
| `documento` | Datos que se van a escribir. Los `antes_*` **pueden modificarlo** y el cambio se persiste |
| `documento_id` | `_id` del documento (disponible salvo en `antes_crear`) |
| `documento_previo` | Estado anterior, usado por la auditoría y las validaciones |
| `resultado` | Valor devuelto por la operación (solo en `despues_*`) |
| `usuario` | Usuario en sesión que ejecuta la operación |

### Registro y disparo

```python
dsp.registrar(
    "trg_identificacion_unica",       # nombre
    config.COL_PACIENTES,             # colección (o dsp.TODAS)
    [dsp.ANTES_CREAR, dsp.ANTES_ACTUALIZAR],
    trg_identificacion_unica,         # función
    "Impide dos pacientes con la misma cédula.",
)
```

El registro es **ordenado**: se ejecutan en el orden en que se inscribieron, lo cual importa porque unos preparan datos para otros (`trg_timestamps` y `trg_hash_password` deben correr antes de que `trg_auditoria` fotografíe el documento).

**Manejo de errores:** un fallo en un disparador `antes_*` cancela la operación y el mensaje llega a la interfaz. Un fallo en un `despues_*` se registra por consola pero **no** revierte una escritura ya realizada, porque son efectos secundarios (auditoría, alertas) y no deben tumbar una operación correcta.

---

## 3. Los siete disparadores

### 3.1 `trg_timestamps`

| | |
|---|---|
| **Colección** | Todas (`*`) |
| **Eventos** | `antes_crear`, `antes_actualizar` |
| **Propósito** | Mantener las marcas de tiempo sin que la aplicación deba recordarlo |

```python
def trg_timestamps(ctx):
    ahora = datetime.now(timezone.utc)
    if ctx.evento == dsp.ANTES_CREAR:
        ctx.documento.setdefault("createdAt", ahora)
        ctx.documento["updatedAt"] = ahora
    elif ctx.evento == dsp.ANTES_ACTUALIZAR:
        ctx.documento["updatedAt"] = ahora
```

**Cómo comprobarlo:** cree un paciente desde la pestaña *Pacientes* sin llenar ninguna fecha de auditoría y consúltelo en MongoDB Compass: tendrá `createdAt` y `updatedAt`.

---

### 3.2 `trg_identificacion_unica`

| | |
|---|---|
| **Colección** | `pacientes` |
| **Eventos** | `antes_crear`, `antes_actualizar` |
| **Propósito** | Impedir dos pacientes con la misma cédula |
| **Excepción** | `ErrorDuplicado` |

```python
def trg_identificacion_unica(ctx):
    identificacion = ctx.documento.get("identificacion")
    if not identificacion:
        return
    filtro = {"identificacion": identificacion}
    if ctx.documento_id is not None:          # al actualizar se excluye a sí mismo
        filtro["_id"] = {"$ne": ctx.documento_id}
    if col_pacientes().find_one(filtro, {"_id": 1}):
        raise ErrorDuplicado(
            f"Ya existe un paciente registrado con la identificacion {identificacion}."
        )
```

**Relación con el índice único.** `db/indices.py` crea además `ix_paciente_identificacion` con `unique: True`. Son complementarios: el índice garantiza la regla **en el servidor** (aunque alguien escriba desde `mongosh`), y el disparador la traduce a un **mensaje comprensible** antes de llegar al servidor.

**Cómo comprobarlo:** intente registrar un paciente con una cédula que ya exista. Aparece el mensaje y no se guarda nada.

---

### 3.3 `trg_hash_password`

| | |
|---|---|
| **Colección** | `usuarios` |
| **Eventos** | `antes_crear`, `antes_actualizar` |
| **Propósito** | Cifrar la contraseña antes de almacenarla |

```python
def trg_hash_password(ctx):
    documento = ctx.documento
    if documento.get("password"):
        documento["passwordHash"] = hashear_password(documento.pop("password"))
    elif documento.get("passwordHash") and not es_hash_valido(documento["passwordHash"]):
        documento["passwordHash"] = hashear_password(documento["passwordHash"])
    else:
        documento.pop("password", None)
```

Gracias a este disparador **ninguna capa superior** —ni la interfaz, ni los procedimientos, ni el script de datos— puede escribir por descuido una contraseña legible. El campo `password` en texto plano nunca llega a MongoDB: se convierte en `passwordHash` y se elimina.

Formato almacenado:

```
pbkdf2_sha256$200000$<salt_hex>$<hash_hex>
```

**Cómo comprobarlo:** cree un usuario en la pestaña *Usuarios del sistema* con la contraseña `prueba123` y revise el documento en Compass. Verá el hash, nunca el texto.

---

### 3.4 `trg_integridad_referencial`

| | |
|---|---|
| **Colección** | Todas (`*`) |
| **Evento** | `antes_eliminar` |
| **Propósito** | Impedir borrados que dejen documentos huérfanos |
| **Excepción** | `ErrorIntegridad` |

En un modelo documental no existen claves foráneas: la coherencia entre colecciones referenciadas debe garantizarla la aplicación.

```python
DEPENDENCIAS = {
    "pacientes": [
        ("consultas",             "pacienteId",   "consultas medicas"),
        ("estudios",              "pacienteId",   "estudios de imagen"),
        ("resultadosLaboratorio", "pacienteId",   "resultados de laboratorio"),
    ],
    "centrosSalud": [
        ("pacientes", "centroSaludId", "pacientes"),
        ("consultas", "centroSaludId", "consultas"),
        ("usuarios",  "centroSaludId", "usuarios"),
    ],
    "consultas": [
        ("estudios",              "consultaId", "estudios de imagen"),
        ("resultadosLaboratorio", "consultaId", "resultados de laboratorio"),
    ],
}
```

**Cómo comprobarlo:** seleccione un paciente que tenga consultas y presione *Eliminar*. El sistema responde:

> No se puede eliminar el registro porque existen documentos asociados: 3 consultas medicas, 1 estudios de imagen. Elimine primero esos documentos o marque el registro como inactivo.

---

### 3.5 `trg_alerta_signos_vitales`

| | |
|---|---|
| **Colección** | `consultas` |
| **Evento** | `despues_crear` |
| **Propósito** | Generar una alerta clínica cuando la presión arterial es elevada |
| **Umbral** | `config.UMBRAL_PRESION_SISTOLICA` (140 mmHg por defecto) |

La presión se almacena como texto (`"165/98"`), así que la función de dominio `parsear_presion()` la separa y `clasificar_presion()` la clasifica según los cortes clínicos habituales. Si la sistólica alcanza el umbral se inserta un documento en `alertas`, con severidad `alta` cuando supera 180.

**Cómo comprobarlo:** registre una consulta con presión `185/120`. Vaya a *Bitácora → Alertas clínicas*: aparecerá una alerta de severidad **alta**. Con `118/76` no se genera ninguna.

---

### 3.6 `trg_alerta_lab_fuera_rango`

| | |
|---|---|
| **Colección** | `resultadosLaboratorio` |
| **Evento** | `despues_crear` |
| **Propósito** | Generar una alerta por cada valor fuera del rango de referencia |

El rango se guarda como texto (`"12-16 g/dL"`). La función `evaluar_valor_laboratorio()` lo interpreta y compara. La búsqueda del rango **ignora mayúsculas y acentos**, porque en los documentos el parámetro aparece como `Hemoglobina` mientras que el rango se indexa como `hemoglobina`.

**Cómo comprobarlo:** registre un resultado con `[{"parametro": "Hemoglobina", "valor": 7.2, "unidad": "g/dL"}]` y rango `{"hemoglobina": "12-16 g/dL"}`. Se genera una alerta indicando que el valor está *Bajo*.

---

### 3.7 `trg_auditoria`

| | |
|---|---|
| **Colección** | Todas (`*`) |
| **Eventos** | `despues_crear`, `despues_actualizar`, `despues_eliminar` |
| **Propósito** | Registrar toda escritura para cumplir la trazabilidad exigida por las regulaciones del manejo de información médica (RNF-05) |

Cada registro de `bitacora` guarda: fecha, usuario, acción, colección, `_id` del documento, datos escritos y datos previos.

```python
CAMPOS_OMITIDOS = ("passwordHash", "password")
```

**Los campos sensibles nunca se copian a la bitácora.** La prueba integral lo verifica explícitamente.

La colección tiene un **índice TTL** (`ix_bitacora_ttl`) que elimina sola la auditoría con más de dos años, evitando que crezca sin control.

**Cómo comprobarlo:** haga cualquier alta, edición o borrado y abra la pestaña *Bitácora*. La operación aparece en el primer renglón; los borrados se muestran en rojo.

---

## 4. Administración desde la interfaz

En la pestaña **Procesos**, la sección *Disparadores de procesos* permite:

- Ver los siete disparadores con su alcance, eventos y número de ejecuciones de la sesión.
- **Activar o desactivar** cualquiera de ellos en caliente.
- Consultar el detalle y la descripción de cada uno.

Desactivar `trg_alerta_signos_vitales` y registrar una consulta con presión alta demuestra en vivo que sin el disparador la alerta no se genera. La prueba integral automatiza exactamente ese caso.

---

## 5. Resumen

| Disparador | Colección | Eventos | Cancela | Efecto |
|---|---|---|:---:|---|
| `trg_timestamps` | todas | antes crear/actualizar | — | Fija `createdAt` / `updatedAt` |
| `trg_identificacion_unica` | pacientes | antes crear/actualizar | Sí | Bloquea cédula duplicada |
| `trg_hash_password` | usuarios | antes crear/actualizar | — | Cifra la contraseña |
| `trg_integridad_referencial` | todas | antes eliminar | Sí | Protege documentos referenciados |
| `trg_alerta_signos_vitales` | consultas | después crear | — | Inserta alerta clínica |
| `trg_alerta_lab_fuera_rango` | resultadosLaboratorio | después crear | — | Inserta alerta por valor anómalo |
| `trg_auditoria` | todas | después crear/actualizar/eliminar | — | Escribe en `bitacora` |
