---
name: investigate-error
description: "Investiga errores de carga de Voltop en solo lectura (Loki + BigQuery). Úsala ante «investiga el error de…», «Revisa las últimas sesiones de este usuario {correo} para ver si tuvo errores y qué pasó» o «¿Ha habido algún error de carga de algún usuario en las últimas 3 horas?»."
library:
  id: 1e4f4e5b-3f64-4f61-bd72-31b8b54593c2
---

# Investigate Error Skill

Arma, en solo lectura, qué le pasó a un conductor en sus cargas: une las líneas del backend (Loki de producción, vía Grafana) con los eventos de la app (exportación de Firebase en BigQuery) por `user_id`, `session_ref` y `session_id`, y responde en qué paso terminó cada carga, el `error.code`, qué vio el conductor, la causa probable y qué revisar. Spec: `features/observability/changes/v9-claude-investigates-logs-and-events` (K1-K13).

Referencias (lo propio de Voltop vive ahí, no aquí):

- `references/setup.md`: alta de los tres servidores MCP (una sola vez por persona).
- `references/loki-queries.md`: selectores y consultas P1.1, P2.1-P2.3 y TR; límites de Loki; marcadores.
- `references/bigquery-queries.md`: plantillas de eventos de la app; diaria vs intradía; campos permitidos.
- `references/voltop-db-tools.yaml`: la única consulta a la BD de Voltop (correo → ids).
- `references/output-format.md`: formato de la respuesta y textos de los casos vacíos.

## Cuándo usarla

- «investiga el error de {user_id | session_id | session_ref | ventana}».
- **P1**: «Revisa las últimas sesiones de este usuario {correo} para ver si tuvo errores y qué pasó».
- **P2**: «¿Ha habido algún error de carga de algún usuario en las últimas 3 horas?».

## Entradas y ventana

- Una de: correo del conductor, `user_id` interno (UUID), `session_id` (AMPECO) o `session_ref` (app), o solo una ventana.
- Ventana por defecto: **24 h**; en P1, **7 días** o las últimas N sesiones si las pide.
- Ventana máxima: **7 días**. Si piden más, se rechaza: «La ventana máxima es de 7 días; dime qué 7 días reviso.» Nada anterior a 90 días (retención de Loki).
- Horas en hora Colombia (UTC-5) en la respuesta; las consultas van en UTC.

## Pasos

Antes de empezar, comprobar que están los MCP `grafana`, `bigquery` y (para P1) `voltop-db-lookup`. Si falta uno, decir cuál y remitir a `references/setup.md`.

La skill no trae URLs, proyectos, datasets ni namespaces: los MCP los cargan desde Doppler y el resto se descubre al empezar, una vez por conversación:
- `{ns_flujo}` y `{ns_todos}` con `list_loki_label_values` (`references/loki-queries.md`).
- `{dataset}` con `list_dataset_ids`, solo si se va a consultar BigQuery (`references/bigquery-queries.md`).

Esos valores no se repiten en la respuesta.

**P1, por correo**
1. `voltop_user_ids_by_email(email={correo})` (MCP `voltop-db-lookup`), única llamada en la que viaja el correo.
   - 0 filas: responder «No encontré un usuario con ese correo» y **terminar**, sin consultar Loki ni BigQuery.
   - 2 filas: listar los dos `user_id` (sin correo) y preguntar cuál investigar.
   - 1 fila: seguir con `user_id` y `ampeco_user_id`.
2. P1.1 en Loki (consulta de rango, step 1 h) sobre la ventana: lista de sesiones con su primera hora; quedarse con las últimas N si las pidieron.
3. Por cada sesión: TR en Loki y la plantilla de traza de BigQuery con el `user_id` y los ids de la sesión.
4. Una traza por sesión, en orden de hora (`references/output-format.md`).

**Con `user_id`, `session_id` o `session_ref`**: igual que P1 desde el paso 2 (con `user_id`) o desde el 3 (con un id de sesión).

**P2, sin id**
1. P2.1, P2.2 y P2.3 en Loki (instantáneas al final de la ventana): conteos, nunca líneas.
2. Unir las series de P2.2 por carga (misma `session_ref` o mismo `session_id`); contar cargas, no líneas.
3. TR de cada carga fallida, como mucho **20** (las más recientes; decir el total si hay más). BigQuery solo para esas trazas y solo si tienen `user_id`.
4. Resumen de P2 (`references/output-format.md`). Si no hay ninguna: «No hubo cargas fallidas ni rechazadas en {ventana}».

## Reglas del correo (K11)

- El correo solo es parámetro de `voltop_user_ids_by_email`. **Nunca** entra en una consulta de Loki o BigQuery, en un archivo, en memoria ni en la respuesta, y **nunca se repite**.
- La respuesta identifica al conductor solo por `user_id` interno y `ampeco_user_id`.

## Datos personales y credenciales (K7)

- **Nunca se copia una línea cruda** de Loki ni una fila cruda de BigQuery: se resume con ids internos, evento, código y estado. TR ya trae solo campos permitidos (`line_format`).
- BigQuery: solo las plantillas de `references/bigquery-queries.md`, siempre con `_TABLE_SUFFIX` y rango de `event_timestamp`, solo la lista cerrada de campos. Nunca `SELECT *`, `event_params` completo ni `user_properties`.
- Si aun así aparece un correo, nombre, celular, documento o placa en un resultado, no se repite ni se usa.
- Nunca mostrar, pedir ni escribir una credencial, token o clave. Si un MCP devuelve un error con un valor sensible, se resume sin el valor.
- Todo es lectura: ninguna herramienta de escritura, ningún SQL libre contra la BD de Voltop.

## Si una fuente no responde

- **Grafana/Loki** caído o token vencido: decirlo y parar (sin Loki no hay trazas). El token caduca a los 90 días (ver `references/setup.md`).
- **BigQuery** caído, sin permiso o sobre la cuota: entregar las trazas solo con backend y marcar «sin eventos de la app: {motivo}».
- **Día sin exportar**: la tabla diaria de Firebase llega entre las 07:20 y las 08:15 (hora Colombia) del día siguiente y hoy no hay exportación intradía. Para hoy (o ayer antes de esa hora) decir «Firebase todavía no exporta el {día}», nunca «no hubo eventos».
- **`voltop-db-lookup`** caído: decirlo y pedir un `user_id` interno en su lugar; no buscar el correo por otra vía.
- **Límites de Loki** («maximum of series», 1000 líneas): partir la ventana o acortarla y decirlo (`references/loki-queries.md`).
- **Sin líneas v8** en la ventana: decir que no hay líneas del flujo de carga para ese usuario o ventana, no inventar causas.
