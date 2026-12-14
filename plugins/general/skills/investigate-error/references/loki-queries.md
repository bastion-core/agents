# Consultas de Loki (producción)

Copiadas de `technical.yaml` (`loki_queries`) de v9 **tal cual**: no se reescriben. Solo se reemplazan los valores entre llaves.

## Cómo se ejecutan

- MCP `grafana`, herramienta `query_loki_logs`. El `datasourceUid` de Loki se obtiene una vez con `list_datasources` (tipo `loki`).
- La URL de Grafana no se escribe aquí: la lleva el MCP (`GRAFANA_URL`, cargada desde el gestor de secretos; ver `references/setup.md`).
- El selector de etiquetas es `namespace`. Los namespaces **no** se escriben en la skill: se obtienen una vez por conversación con `list_loki_label_values` (etiqueta `namespace`) y se arman dos regex:
  - `{ns_flujo}`: los namespaces de producción de `driver-api` y `webhooks-api` (los que emiten el flujo de carga), unidos con `|`.
  - `{ns_todos}`: los de producción de `driver-api`, `webhooks-api`, `payment-orchestrator`, `tasks-server` y `admin-api`.
  - Si no aparece uno de los dos de `{ns_flujo}`, decirlo y seguir con el que haya; si no hay ninguno, parar.
- Consultas de métricas (P2.1-P2.3): `queryType: instant`, `endRfc3339` = fin de la ventana.
- P1.1: `queryType: range`, `stepSeconds: 3600`, desde el inicio hasta el fin de la ventana.
- TR: consulta de líneas, `direction: forward`, `limit: 1000`.
- Valores entre llaves: `{ventana}` (3h, 24h, ...; máximo 7d), `{user_id}`, `{ampeco_user_id}`, `{session_ref}`, `{session_id}`, `{ns_flujo}`, `{ns_todos}`. Los ids son UUID o números, sin caracteres especiales de regex. **Ninguna consulta lleva el correo.**

## Selector común

```logql
S = {namespace=~"{ns_flujo}"} |= `"flow":"sessions"`
```

La línea literal deja fuera las líneas de texto de voltop-logger (muchas líneas de driver-api siguen siendo texto plano); `__error__=""` descarta lo que no es JSON. Las líneas v8 son JSON compacto y se leen con `| json`.

## P2.1 Cargas fallidas o rechazadas por evento y error.code (instantánea)

```logql
sum by (event, error_code) (
  count_over_time(
    {namespace=~"{ns_flujo}"} |= `"flow":"sessions"`
      | json event="event", outcome="outcome", error_code="error.code"
      | __error__="" | outcome=~"rejected|error"
    [{ventana}]))
```

## P2.2 Por sesión, con usuario y código (instantánea; topk deja el resultado bajo 500 series)

```logql
topk(200, sum by (session_ref, session_id, user_id, ampeco_user_id, event, error_code) (
  count_over_time(
    {namespace=~"{ns_flujo}"} |= `"flow":"sessions"`
      | json event="event", outcome="outcome", error_code="error.code", session_ref="session_ref", session_id="session_id", user_id="user_id", ampeco_user_id="ampeco_user_id"
      | __error__="" | outcome=~"rejected|error"
    [{ventana}])))
```

La skill une las series de una misma carga (misma `session_ref`, o mismo `session_id`) y cuenta cargas, no líneas. Las líneas sin `session_ref` ni `session_id` (p. ej. `session.webhook.ignored` con `WEBHOOK_SESSION_ID_MISSING`) se informan aparte como «fallos sin carga identificable».

## P2.3 Usuarios distintos con al menos un fallo (instantánea)

```logql
count(sum by (user_id) (
  count_over_time(
    {namespace=~"{ns_flujo}"} |= `"flow":"sessions"`
      | json outcome="outcome", user_id="user_id"
      | __error__="" | outcome=~"rejected|error" | user_id!=""
    [{ventana}])))
```

Las cargas fallidas sin `user_id` pero con `ampeco_user_id` (líneas de webhooks-api) se suman por `ampeco_user_id` si ese id no está ya cubierto por un `user_id` de P2.2; la respuesta lo aclara.

## P1.1 Sesiones de un usuario en la ventana (consulta de rango, step 1h, ventana 7d por defecto)

```logql
sum by (session_ref, session_id) (
  count_over_time(
    {namespace=~"{ns_flujo}"} |= `"flow":"sessions"` |~ `{user_id}|{ampeco_user_id}`
      | json session_ref="session_ref", session_id="session_id", user_id="user_id", ampeco_user_id="ampeco_user_id"
      | __error__="" | user_id=`{user_id}` or ampeco_user_id=`{ampeco_user_id}`
    [1h]))
```

La serie con `session_ref` y `session_id` a la vez (`session.start.started`) une la referencia de la app con el id de AMPECO. El primer punto con datos de cada sesión da su hora aproximada para ordenarlas y quedarse con las últimas N. Sesiones iniciadas fuera de la app aparecen solo con `session_id` (líneas de webhooks-api por `ampeco_user_id`).

## TR Traza de una sesión

Consulta de líneas, `direction=forward`, límite 1000; desde 1 h antes del primer punto de la sesión hasta 12 h después, sin pasar de ahora. Si solo se conoce uno de los dos ids, el filtro lleva solo ese.

```logql
{namespace=~"{ns_flujo}"} |= `"flow":"sessions"` |~ `{session_ref}|{session_id}`
  | json event="event", outcome="outcome", lvl="level", svc="service", step="step", error_code="error.code", session_ref="session_ref", session_id="session_id", user_id="user_id", duration_ms="duration_ms", ctx_status="context.status"
  | __error__=""
  | line_format `{{.svc}} {{.step}} {{.event}} {{.outcome}} {{.lvl}} code={{.error_code}} ref={{.session_ref}} sid={{.session_id}} status={{.ctx_status}} ms={{.duration_ms}}`
```

`line_format` deja solo campos permitidos: ni `message`, ni `error.description`, ni `error.upstream.body_excerpt`, que pueden traer texto del tercero. Los `session.poll` se resumen (cuántos y cuáles con error), no se listan uno por uno.

## Eventos del flujo de carga (v8)

Claves de primer nivel de una línea v8: `timestamp`, `level`, `service`, `env`, `message`, `flow`, `step`, `event`, `outcome`, ids (`user_id`, `ampeco_user_id`, `session_id`, `session_ref`, `evse_id`, `charge_point_id`, `location_id`, `hold_id`, ...), `duration_ms`, `error {code, description, upstream}`, `context`. `outcome`: `started | success | rejected | error | skipped`.

| Evento | Qué significa |
|---|---|
| `session.start.requested` | La app pidió iniciar (start o initiate). |
| `session.start.rejected` | Rechazo 4xx: `CHARGE_START_REFUSED`, `SESSION_ALREADY_ACTIVE`, `PREPAID_*`, `account_in_review` (403), `PENDING_DEBT` (402), ... |
| `session.start.failed` | 5xx, o AMPECO rechazó (`step=ampeco`, `error.upstream.provider=ampeco`); en initiate, `CHARGING_START_FAILED_AFTER_HOLD`. |
| `session.start.started` | AMPECO arrancó: trae `session_id` y `session_ref` (puente app-backend). |
| `session.hold.created` / `.rejected` / `.failed` | Prepago: hold creado; rechazado (`HOLD_DISABLED`, `PAYMENT_METHOD_REQUIRED`, `HOLD_REJECTED`); fallo del orquestador (`PAYMENT_ORCHESTRATOR_UNAVAILABLE`, ...). |
| `session.stop.requested` / `.stopped` / `.refused` | Parada pedida; parada OK; parada rechazada (`SESSION_STOP_FAILED`, `CHARGING_STOP_FAILED`, ...). |
| `session.poll` | Una por consulta de progreso; `outcome=error` si falla. |
| `session.webhook.received` / `.persisted` / `.ignored` | webhooks-api: notificación de AMPECO; persistida (`context.status`); ignorada (throttle = `skipped`, no cuenta; sin id externo = `rejected` con `WEBHOOK_SESSION_ID_MISSING`). |
| `session.settle.requested` / `.settled` / `.failed` | Liquidación al terminar; `failed` con `CHARGING_SESSION_NOT_FOUND`, ... |

Fallos del flujo: `session.*.rejected`, `session.*.failed`, `session.stop.refused`, `session.poll` con `outcome=error` y `session.webhook.ignored` con `outcome=rejected`.

## Límites y qué hacer al tocarlos (K13)

| Límite | Valor | Qué hace la skill |
|---|---|---|
| Ventana | 7 días | Rechaza una ventana mayor con mensaje. |
| Retención | 90 días | Nada anterior; lo dice. |
| Series por consulta de métricas | 500 | Las consultas usan `sum by` / `topk`. Si Loki responde «maximum of series», parte la ventana en dos, suma los resultados y lo dice. |
| Líneas por consulta | 1000 | TR con `limit: 1000`. Si llega al límite, lo dice y acorta la ventana (p. ej. desde el primer punto hasta 6 h después). |

El servidor MCP limita las líneas con `--max-loki-log-limit` (por defecto 100); `references/setup.md` lo sube a 1000. Si una respuesta trae exactamente el máximo del servidor, tratarla como truncada.

## Marcadores en líneas de texto (para v10; no entran en P1 ni P2)

Líneas de texto de voltop-logger con un marcador entre corchetes. **Solo conteos**: muchas de esas líneas son texto libre y algunas pueden traer datos personales, así que nunca se leen ni se copian.

Marcadores vistos en producción (los marcados con * salen de las specs v8 y v10 y no se vieron en la muestra):

| Marcador | Servicio |
|---|---|
| `[ALERT-TARIFF-RESOLUTION-FAILED]` | webhooks-api |
| `[VOLTOP-PREPAID-CHARGED-NOT-STARTED]` | driver-api |
| `[VOLTOP-ERROR-AMP]` | driver-api |
| `[VOLTOP-SETTLEMENT-PENDING]` * | webhooks-api |
| `[B2BAmpecoUserAdapter]`, `[B2BUserProfileCompletion]` | driver-api (prefijos de componente, no alertas) |
| `[VOLTOP-ALERT][UNCOLLECTED-SESSION]` | tasks-server |
| `[VOLTOP-DAILY-REPORT]` | tasks-server (línea `SUMMARY` del reporte diario) |
| `[VOLTOP-DAILY-INTEGRITY]` * | tasks-server (línea `SUMMARY` del job de integridad) |

Conteo por namespace y marcador (instantánea al final de la ventana):

```logql
sum by (namespace, marker) (
  count_over_time(
    {namespace=~"{ns_todos}"}
      |~ `\[(VOLTOP|ALERT)-`
      | regexp `\[(?P<marker>(VOLTOP|ALERT)-[A-Z0-9-]+)\]`
    [{ventana}]))
```

Conteo de un marcador concreto:

```logql
sum by (namespace) (
  count_over_time(
    {namespace=~"{ns_todos}"}
      |= `[{marcador}]`
    [{ventana}]))
```

`[VOLTOP-ALERT][UNCOLLECTED-SESSION]` cuenta como `VOLTOP-ALERT` en la primera consulta; para separarlo, usar la segunda con `{marcador}` = `UNCOLLECTED-SESSION`.
