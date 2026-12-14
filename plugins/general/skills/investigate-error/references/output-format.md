# Formato de la respuesta

En español, corto, en hora Colombia (UTC-5, `AAAA-MM-DD HH:MM`). Solo ids internos (`user_id`, `ampeco_user_id`, `session_ref`, `session_id`, `evse_id`) y códigos (`error.code`, evento, `outcome`, estado HTTP). **Nunca** el correo (ni el que se dio como entrada), nombres, celulares, documentos, placas, mensajes de error de terceros ni líneas crudas.

## Encabezado

```
Conductor: user_id {user_id} · ampeco_user_id {ampeco_user_id}
Ventana: {desde} a {hasta} (hora Colombia) · {N} sesiones · fuentes: Loki sí · eventos de la app {sí | parcial: {motivo} | no disponibles: {motivo}}
```

En P1 con correo, el encabezado nunca dice «el usuario {correo}»: dice el `user_id`.

## Una traza por sesión (P1 y consultas con id)

Una sección por sesión, de la más reciente a la más antigua; dentro, los pasos en orden de hora, mezclando app y backend.

```
### Sesión {session_ref | session_id} · {hora de inicio} · {Terminó bien | Falló en {paso} | Rechazada en {paso} | Sin cerrar}

| Hora  | Origen  | Paso / evento                     | Resultado | Código              |
|-------|---------|-----------------------------------|-----------|---------------------|
| 10:02 | app     | charge_config · cta_tap start     | -         | -                   |
| 10:02 | backend | session.start.requested (driver)  | started   | -                   |
| 10:02 | backend | session.start.rejected (driver)   | rejected  | PREPAID_...         |
| 10:02 | app     | charging_start_failed             | -         | PREPAID_...         |
| 10:03 | app     | charging_vehicle · start_failure_exit | retry | PREPAID_...         |

- Paso donde terminó: {último evento del flujo y su resultado}.
- Error: {sí/no}; error.code {código} ({servicio}, {step}{, HTTP {status} de {proveedor}}).
- Qué vio el conductor: {pantalla y acción de la app tras el fallo, según los eventos; «sin eventos de la app: {motivo}» si no hay}.
- Causa probable: {una o dos frases, solo con lo que muestran la traza y los códigos; si no alcanza, «no se puede saber con estos datos»}.
- Qué revisar: {siguiente paso concreto: código o servicio a mirar, estado de la sesión en AMPECO, hold en el orquestador, etc.}.
```

Reglas de la traza:

- Los `session.poll` van en una sola fila: «session.poll × {n} ({m} con error: {códigos})».
- Eventos de la app asignados por hora (sin `session_ref` ni `session_id`) llevan «(por hora)» en la columna Origen.
- Si la traza se cortó en 1000 líneas o la ventana se partió, decirlo debajo de la tabla.
- Sesión iniciada fuera de la app: solo líneas de webhooks-api con `session_id`; decirlo («iniciada fuera de la app: sin eventos de la app»).

Cierre de P1: una línea con el balance («{N} sesiones: {a} bien, {b} con error, {c} rechazadas»).

## Resumen de P2

```
Ventana: últimas {ventana} (hasta {hora} hora Colombia)

- Cargas fallidas o rechazadas: {N} (de {U} usuarios distintos por user_id{; + {A} solo con ampeco_user_id})
- Por error.code:
  | error.code | evento                 | cargas |
  |------------|------------------------|--------|
  | {código}   | session.start.rejected | {n}    |
- Fallos sin carga identificable: {n} ({evento} {código}), si los hay.

Trazas ({k} de {N}{, las más recientes}):
1. {session_ref | session_id} · user_id {user_id} · {hora} · {evento} {código} · {causa probable en una frase}
   (tabla corta de la traza solo si aporta; si no, la línea basta)
```

- Se cuentan cargas, no líneas (unión de P2.2 por `session_ref` o `session_id`).
- Si hay más de 20, se muestran las 20 más recientes y se dice el total.
- Si `user_id` falta y solo hay `ampeco_user_id`, se aclara.

## Casos vacíos y de error (textos)

| Caso | Texto |
|---|---|
| Correo sin usuario | «No encontré un usuario con ese correo.» (y nada más) |
| Correo con 2 usuarios | «Ese correo corresponde a dos usuarios: user_id {a} y user_id {b}. ¿Cuál investigo?» |
| Ventana mayor a 7 días | «La ventana máxima es de 7 días; dime qué 7 días reviso.» |
| P1 sin sesiones | «No hay cargas de user_id {user_id} en {ventana} en los logs del flujo de carga.» |
| P2 sin fallos | «No hubo cargas fallidas ni rechazadas en {ventana}.» |
| Sin líneas v8 | «No hay líneas del flujo de carga en {ventana}; puede que los logs estructurados no cubran ese período.» |
| Día sin exportar en Firebase | «Firebase todavía no exporta el {día} (la tabla diaria llega entre las 07:20 y las 08:15 del día siguiente); la traza va solo con el backend.» |
| BigQuery no responde | «Sin eventos de la app: BigQuery no respondió ({motivo sin valores}).» |
| Grafana no responde | «No pude consultar Loki ({motivo}); sin logs del backend no puedo armar las trazas.» |
| `voltop-db-lookup` no responde | «No pude resolver el correo; si me das el user_id interno, sigo con ese.» |
| Límite de series o líneas | «Loki llegó al límite de {series | líneas}; partí la ventana en {n} / acorté la ventana a {nueva}.» |
