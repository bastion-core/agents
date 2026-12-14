# Consultas de BigQuery (eventos de la app)

Exportación de Firebase Analytics. El proyecto de GCP no se escribe aquí: lo lleva el MCP (`BIGQUERY_MCP_PROJECT`, cargada desde el gestor de secretos; ver `references/setup.md`) y las consultas corren en él. El dataset tampoco: `{dataset}` se obtiene una vez por conversación con la herramienta `list_dataset_ids` del MCP (el que empieza por `analytics_`; si hay más de uno o ninguno, decirlo y parar). MCP `bigquery`, herramienta `execute_sql`. Solo estas plantillas; nada de SQL improvisado. Las demás herramientas del MCP (`ask_data_insights`, `forecast`, `analyze_contribution`, ...) no se usan.

## Reglas que no se saltan

1. **Siempre** `_TABLE_SUFFIX` **y** rango de `event_timestamp` (microsegundos UTC). Ninguna consulta sin los dos.
2. **Solo la lista cerrada de campos** (abajo). Nunca `SELECT *`, nunca la columna `event_params` completa, nunca `user_properties`, `device`, `geo` ni `traffic_source`. Los parámetros se leen uno a uno con una subconsulta sobre `event_params` por su `key`.
3. Ventana máxima 7 días. Por defecto, la misma ventana de la TR de Loki: desde 1 h antes del primer punto de la sesión hasta 12 h después, sin pasar de ahora.
4. Siempre con un id: `{user_id}` interno y, si se conocen, `{session_ref}` / `{session_id}`. Nunca recorrer los eventos de todos los usuarios (en P2, solo para las trazas que se muestran).
5. Nunca el correo, ni como filtro ni como columna.
6. `LIMIT 200` por consulta; si llega a 200, decirlo y acortar la ventana.

## Lista cerrada de campos (K7)

Columnas: `event_name`, `event_timestamp`, `user_id`, `platform`, `app_info.version` (como `app_version`).

Parámetros (`event_params.key`): `voltop_user_id`, `app_env`, `session_ref`, `session_id`, `user_id`, `flow`, `screen`, `firebase_screen_class`, `cta`, `outcome`, `error_code`, `error_type`, `reason`, `fatal`, `firebase_error`, `source`.

Notas de lo que hay hoy en prd (v10, ajuste 2026-12-11):

- La app 1.38.0 no llena el `user_id` de Firebase y manda el id interno como **parámetro** `user_id`; por eso `user_id = COALESCE(user_id de Firebase, parámetro user_id)`.
- La pantalla puede venir como `screen` o como `firebase_screen_class`; el error como `error_code`, `error_type`, `reason` o `fatal`.
- Los nombres de evento de la app llevan prefijo de plataforma (p. ej. `..._cta_tap`, `..._charging_start_failed`); `screen_view` va sin prefijo.
- Staging y producción comparten proyecto de Firebase: se filtra `app_env = 'production'`. Los eventos anteriores a app-observability no traen `app_env` (se aceptan con `app_env IS NULL` y la respuesta lo dice).
- Los datos personales que la app aún manda como parámetros (correo, nombre, celular) **no** están en la lista y nunca se leen.

## Tabla diaria o intradía (para no contar doble)

- Por cada día de la ventana (en UTC, que es como Firebase nombra las tablas): si existe `events_YYYYMMDD`, se usa la diaria; si no, `events_intraday_YYYYMMDD`; nunca las dos para el mismo día.
- Hoy **no hay exportación intradía habilitada**. La tabla diaria llega entre las 07:20 y las 08:15 (hora Colombia) del día siguiente. Para un día sin ninguna de las dos tablas, la respuesta dice «Firebase todavía no exporta el {día}»; **nunca** «no hubo eventos».
- Comprobar qué tablas existen antes de consultar, sin SQL: herramienta `get_table_info` del MCP `bigquery` con dataset `{dataset}` y tabla `events_{AAAAMMDD}` (y, si no está, `events_intraday_{AAAAMMDD}`), una vez por día de la ventana. «Not found» = ese día no está exportado.

## Plantilla T1: eventos de una sesión (tablas diarias)

`{desde_dia}` / `{hasta_dia}`: `AAAAMMDD` en UTC. `{desde_utc}` / `{hasta_utc}`: marca de tiempo UTC (`2026-12-14 08:00:00`). Con `events_*` y `_TABLE_SUFFIX BETWEEN` de fechas, las tablas `events_intraday_*` quedan fuera.

```sql
WITH base AS (
  SELECT
    event_name,
    event_timestamp,
    platform,
    app_info.version AS app_version,
    COALESCE(user_id, (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'user_id')) AS user_id,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'voltop_user_id') AS voltop_user_id,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'app_env') AS app_env,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'session_ref') AS session_ref,
    (SELECT COALESCE(value.string_value, CAST(value.int_value AS STRING)) FROM UNNEST(event_params) WHERE key = 'session_id') AS session_id,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'flow') AS flow,
    COALESCE(
      (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'screen'),
      (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'firebase_screen_class')) AS screen,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'cta') AS cta,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'outcome') AS outcome,
    (SELECT COALESCE(value.string_value, CAST(value.int_value AS STRING)) FROM UNNEST(event_params) WHERE key = 'error_code') AS error_code,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'error_type') AS error_type,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'reason') AS reason,
    (SELECT COALESCE(value.string_value, CAST(value.int_value AS STRING)) FROM UNNEST(event_params) WHERE key = 'fatal') AS fatal,
    (SELECT COALESCE(value.string_value, CAST(value.int_value AS STRING)) FROM UNNEST(event_params) WHERE key = 'firebase_error') AS firebase_error,
    (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'source') AS source
  FROM `{dataset}.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '{desde_dia}' AND '{hasta_dia}'
    AND event_timestamp BETWEEN UNIX_MICROS(TIMESTAMP('{desde_utc}')) AND UNIX_MICROS(TIMESTAMP('{hasta_utc}'))
)
SELECT
  FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%S', TIMESTAMP_MICROS(event_timestamp), 'America/Bogota') AS hora_colombia,
  event_name, platform, app_version, user_id, voltop_user_id, app_env, session_ref, session_id,
  flow, screen, cta, outcome, error_code, error_type, reason, fatal, firebase_error, source
FROM base
WHERE (voltop_user_id = '{user_id}' OR user_id = '{user_id}')
  AND (app_env = 'production' OR app_env IS NULL)
ORDER BY event_timestamp
LIMIT 200
```

Sin `{session_ref}` ni `{session_id}` en la sesión, se dejan todos los eventos del usuario en la ventana y se asignan por hora (ver «Unión por sesión»). Con ellos, no se agrega un filtro: se usan para marcar qué eventos son de la sesión con certeza.

## Plantilla T2: lo mismo sobre la tabla intradía de un día

Igual que T1 cambiando solo el `FROM` y el filtro de sufijo (un día por consulta):

```sql
  FROM `{dataset}.events_intraday_*`
  WHERE _TABLE_SUFFIX = '{dia}'
    AND event_timestamp BETWEEN UNIX_MICROS(TIMESTAMP('{desde_utc}')) AND UNIX_MICROS(TIMESTAMP('{hasta_utc}'))
```

Si la ventana cruza un día con tabla diaria y otro solo con intradía, se hacen dos consultas (T1 para los días con diaria, T2 para el otro) y se juntan; nunca T1 y T2 sobre el mismo día.

## Unión por sesión (bigquery_for_traces)

Por sesión de P1 (o por las trazas que se muestran en P2): eventos de la app en la misma ventana que TR, filtro `_TABLE_SUFFIX` + rango de `event_timestamp`, campos de la lista cerrada y condición `voltop_user_id = {user_id}` (o `user_id` de Firebase = `{user_id}`) y, cuando existan, `session_ref`/`session_id` de la sesión.

- Evento con `session_ref` o `session_id` de la sesión: es de esa sesión.
- Evento sin ninguno de los dos: se asigna a la sesión por hora (entre el primer y el último punto de TR) y la respuesta lo marca como **asignación por hora**.
- Evento con `session_ref`/`session_id` de otra sesión: no se mezcla.
- Si los eventos no traen `voltop_user_id` ni `user_id` (versiones viejas de la app), no hay unión posible: decirlo («la app de esta sesión no manda el id; sin eventos de la app»), sin buscar por otros datos.

## Errores y costo

- Cuota diaria de bytes de la cuenta y tope por consulta (`BIGQUERY_MAXIMUM_BYTES_BILLED`, ver `setup.md`): si una consulta los supera, acortar la ventana; no reintentar igual.
- Permiso denegado o tabla inexistente: decirlo con el motivo, seguir solo con el backend.
