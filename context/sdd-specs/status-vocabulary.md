# Vocabulario de estados SDD (lista cerrada)

Documento canonico de los valores de `status` permitidos en las especificaciones SDD.
Los schemas (`*.schema.yaml`), el validador (`scripts/validate-specs.sh`), la skill
`spec-reviewer` y los agentes `product` y `architect` se remiten a este documento.

> **Regla de oro:** cualquier otro valor es invalido. No inventes estados ni cambies el
> casing. Un valor fuera de esta lista no se "aproxima" al mas parecido: se corrige al
> valor permitido que corresponda o se consulta con quien pide la spec.

## Por que existe

El registry de la plataforma sdd-flow-ai sincroniza las specs y rechaza los valores que no
conoce. Tasks con `status: DONE`, `PLANNED` o `BLOCKED` (cuando la plataforma aun no lo
aceptaba) y un `task` de 51 caracteres abortaron la sincronizacion completa. Para evitarlo
los estados son una lista cerrada, verificada por maquina antes de publicar.

## Dos vocabularios, a proposito

Los tres niveles comparten el **concepto** de ciclo de vida (nace pendiente, se ejecuta, se
cierra), pero **no comparten los valores ni el casing**. Se mantienen ambos vocabularios y
no se unifican:

- `task`: MAYUSCULAS con guion bajo (`IN_PROGRESS`).
- `feature` y `change`: minuscula con guion medio (`in-progress`).

## Tabla por tipo de spec

| Spec | Campo | Valores permitidos | Casing | Valor inicial | Obligatorio |
|------|-------|--------------------|--------|---------------|-------------|
| `task` (`tasks/NN-*.yaml`) | `status` | `PENDING`, `IN_PROGRESS`, `COMPLETED`, `BLOCKED`, `CANCELLED` | MAYUSCULAS, `_` | `PENDING` | si |
| `change` (`change.yaml`) | `status` | `planned`, `in-progress`, `blocked`, `validation`, `completed`, `cancelled` | minuscula, `-` | `planned` | si |
| `feature` (`feature.yaml`) | `status` | `planned`, `in-progress`, `completed`, `cancelled` | minuscula, `-` | `planned` | no |
| `technical` (`technical.yaml`) | no tiene `status` | no aplica | no aplica | no aplica | no aplica |

`feature.yaml` conserva sus 4 estados: `blocked` y `validation` existen solo en `change.yaml`.
Una feature no se bloquea ni se valida como un todo; lo hacen sus versiones (changes).

`change.dependencies.features[].status` es el estado **requerido** de la feature de la que
depende el cambio y usa el vocabulario de feature (`planned`, `in-progress`, `completed`,
`cancelled`).

Un `technical.yaml` no declara estado: no agregues `status` a nivel raiz. Los `status` que
aparecen dentro de `api_contract` son codigos HTTP, no estados de spec.

## Transiciones

### Task

```text
PENDING ──────► IN_PROGRESS ──────► COMPLETED   (terminal)
   │  ▲            │  ▲
   │  └────────────┘  │
   ▼                  │
BLOCKED ──────────────┘

PENDING | IN_PROGRESS | BLOCKED ──► CANCELLED   (terminal)
```

| Desde | Hacia permitido |
|-------|-----------------|
| `PENDING` | `IN_PROGRESS`, `BLOCKED`, `CANCELLED` |
| `IN_PROGRESS` | `COMPLETED`, `BLOCKED`, `PENDING`, `CANCELLED` |
| `BLOCKED` | `PENDING`, `IN_PROGRESS`, `CANCELLED` |
| `COMPLETED` | ninguno (terminal) |
| `CANCELLED` | ninguno (terminal) |

Una task tiene exactamente 5 estados.

**Semantica de `CANCELLED`:** la task ya no se hara (se descarto o la reemplazo otra task o
version). Se conserva en el change para que quede la trazabilidad y el motivo se documenta en
`scope`. Una task `CANCELLED` no cuenta en el avance de la version: ni como completada ni en el
total. No se usa `BLOCKED` para una task cancelada (`BLOCKED` sigue contando como pendiente).
Si se cancelan todas las tasks de un change, lo que corresponde es cancelar el change
(`status: cancelled`).

**Semantica de `BLOCKED`:** la tarea no puede avanzar por una dependencia externa a ella
(una decision pendiente, un acceso, un servicio de otro equipo, una task de otro change).
El motivo y las dependencias se registran en el bloque `blocked_by` (ver "Bloque
`blocked_by`"), obligatorio cuando la task esta `BLOCKED` y prohibido en cualquier otro
estado. Que una task dependa de otra del mismo change (`depends_on`) no la hace `BLOCKED`:
sigue `PENDING` hasta que sus dependencias se completan.

**Quien fija cada estado:** quien genera la spec (agente `architect`) escribe siempre
`PENDING` en las tasks nuevas. `IN_PROGRESS`, `BLOCKED`, `COMPLETED` y `CANCELLED` solo los
fija quien ejecuta o decide la tarea, nunca se generan al crear. Quien implementa y no puede
avanzar una task la pasa a `BLOCKED` con su `blocked_by`.

### Change

```text
planned ──► in-progress ──► validation ──► completed   (terminal)
                 ▲               │
                 └───────────────┘   (retrabajo encontrado al validar)

planned | in-progress | validation ──► blocked ──► vuelve a donde estaba
planned | in-progress | blocked | validation ──► cancelled   (terminal)
```

| Desde | Hacia permitido |
|-------|-----------------|
| `planned` | `in-progress`, `blocked`, `cancelled` |
| `in-progress` | `validation`, `blocked`, `cancelled` |
| `blocked` | `planned`, `in-progress`, `validation`, `cancelled` (vuelve a donde estaba) |
| `validation` | `completed`, `in-progress` (retrabajo encontrado al validar), `blocked`, `cancelled` |
| `completed` | ninguno (terminal) |
| `cancelled` | ninguno (terminal) |

Un change tiene exactamente 6 estados.

**Semantica de `blocked`:** la version no puede avanzar por una dependencia (otra version,
otra feature, una task de otro change o algo externo, como un acceso). Se fija durante la
implementacion y exige el bloque `blocked_by`; al desbloquear, el change vuelve al estado en
que estaba y el bloque se elimina (la plataforma conserva el historial).

**Semantica de `validation` ("En validacion"):** la implementacion termino (todas las tasks
estan `COMPLETED` o `CANCELLED`) y una persona (el desarrollador o QA) verifica que la
implementacion cumple los `acceptance_criteria`. No son los tests automaticos ni la revision
de la spec. Termina con el PR de cierre del registry, que fija `completed` y agrega a
`scope.description` el parrafo `Validacion (YYYY-MM-DD): ...` con el resultado. Si al
validar se encuentra retrabajo, el change vuelve a `in-progress`.

**Quien fija cada estado:** los agentes que generan specs (`product`, `architect`) crean
siempre el change en `planned`. El resto lo fija quien implementa: `in-progress` al empezar,
`blocked` (con `blocked_by`) si la version no puede avanzar y `validation` en el PR de
implementacion cuando todas las tasks quedan `COMPLETED` o `CANCELLED` (nunca `completed`).
`completed` solo lo fija el PR de cierre tras la validacion humana.

### Feature

```text
planned ──► in-progress ──► completed
   │             │
   └─────────────┴─────────► cancelled
```

Transiciones validas: `planned` -> `in-progress` -> `completed` | `cancelled`. Al crear una
spec nueva el estado inicial es siempre `planned`. La feature no tiene `blocked` ni
`validation`.

## Bloque `blocked_by`

Lo usan `change.yaml` (con `status: blocked`) y las tasks (con `status: BLOCKED`). Es
**obligatorio** en ese estado y **prohibido** en cualquier otro: al desbloquear se elimina el
bloque, porque la plataforma conserva el historial.

```yaml
blocked_by:
  reason: Falta el acceso de lectura al DWH de produccion   # obligatorio, no vacio
  since: "2026-12-20"                                       # obligatorio, YYYY-MM-DD
  depends_on:                                               # obligatorio, minimo 1
    - type: external                                        # change | feature | task | external
      ref: Acceso al DWH de produccion
      note: Solicitado al equipo de datos                   # opcional
    - type: change
      ref: analytics_chat/v2-report-api
```

| `type` | Formato de `ref` | Ejemplo |
|--------|------------------|---------|
| `change` | `<feature>/<change_id>` | `analytics_chat/v2-report-api` |
| `feature` | id de la feature | `analytics_chat` |
| `task` | `<feature>/<change_id>/<task>` | `analytics_chat/v2-report-api/create_report_endpoint` |
| `external` | texto libre | `Acceso al DWH de produccion` |

## Valores INVALIDOS comunes

Todos estos valores se rechazan (error de validacion, no se interpretan):

| Valor escrito | Donde aparece | Por que es invalido | Valor permitido que corresponde |
|---------------|---------------|---------------------|---------------------------------|
| `DONE` | task | no existe en el vocabulario | `COMPLETED` |
| `PLANNED` | task | es de feature/change, y en minuscula | `PENDING` |
| `TODO` | task | no existe en el vocabulario | `PENDING` |
| `IN-PROGRESS` | task | guion medio en un vocabulario de guion bajo | `IN_PROGRESS` |
| `CANCELED` | task | ortografia de un solo `L` | `CANCELLED` |
| `cancelled` | task | minuscula en vocabulario de mayusculas | `CANCELLED` |
| `Completed` | task, change, feature | casing mixto | `COMPLETED` (task) o `completed` (change/feature) |
| `in_progress` | change, feature | guion bajo en un vocabulario de guion medio | `in-progress` |
| `COMPLETED` / `PENDING` | change, feature | mayusculas en vocabulario de minuscula | `completed` / `planned` |
| `pending` | task | minuscula en vocabulario de mayusculas | `PENDING` |
| `BLOCKED` | change | mayusculas en vocabulario de minuscula | `blocked` |
| `in-validation`, `validating`, `VALIDATION` | change | no existen en el vocabulario | `validation` |
| `blocked`, `validation` | feature | solo existen en change.yaml | ninguno (el estado va en el change) |
| `VALIDATION` | task | las tasks no tienen estado de validacion | `COMPLETED` |

La columna "valor permitido que corresponde" es una ayuda para quien corrige: la
correccion debe respetar el estado real de la spec, no solo hacer pasar la validacion.

## Limite del campo `task` (identificador)

El campo `task` es snake_case y su longitud tiene dos niveles:

| Longitud | Resultado del validador | Motivo |
|----------|-------------------------|--------|
| 1 a 47 | OK | guia estricta del repo: deja espacio al prefijo `NN-` del nombre de archivo |
| 48 a 100 | AVISO | cabe en la plataforma, pero excede la guia; acortar |
| mas de 100 | ERROR | limite duro de la plataforma (`task_code`, sdd-flow-ai v28) |

El nombre de archivo de una task es `NN-accion-componente.yaml`: `NN` de dos digitos
(01-99), kebab-case y, sin la extension, maximo 50 caracteres.

## Como verificar

```bash
bash scripts/validate-specs.sh <directorio-o-archivos>
```

El validador lee los valores permitidos de los schemas de `context/sdd-specs/`, por lo que
este documento y los schemas deben cambiar juntos. Ademas comprueba que `blocked_by` exista si y solo si
el change esta `blocked` o la task `BLOCKED`, que `reason` no este vacio, que `since` sea una
fecha `YYYY-MM-DD` y que `depends_on` tenga al menos un item con un `type` valido. La skill `spec-reviewer` ejecuta el
validador y revisa a mano lo que el script no puede comprobar.
