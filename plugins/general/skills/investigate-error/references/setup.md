# Alta de los servidores MCP (una vez por persona)

Tres servidores MCP de solo lectura, dados de alta en el **ámbito de usuario** de Claude Code (`-s user`; nunca un `.mcp.json` versionado), con **versión fija** y credenciales y valores de configuración que carga `doppler run` en variables de entorno al arrancar. Este archivo no tiene, ni debe tener, ningún valor de credencial ni datos de la infraestructura (URLs, proyectos, datasets, hosts): solo nombres de variables. Los valores viven en Doppler.

`<proyecto-doppler>` y `<config-doppler>`: el proyecto y la config de Doppler donde el líder técnico guarda estas claves; te los da él (no se escriben aquí).

| MCP | Servidor | Versión fija | Variables (Doppler `<proyecto-doppler>` / `<config-doppler>`) |
|---|---|---|---|
| `grafana` | `grafana/mcp-grafana` (imagen Docker) | `2.8.0` | `GRAFANA_URL`, `GRAFANA_MCP_READONLY_TOKEN` |
| `bigquery` | MCP Toolbox for Databases (`genai-toolbox`), `--prebuilt bigquery` | `v1.20.0` | `BIGQUERY_MCP_PROJECT`, `BIGQUERY_MCP_READONLY_SA_JSON` |
| `voltop-db-lookup` | El mismo `toolbox` con `--config voltop-db-tools.yaml` | `v1.20.0` | `VOLTOP_DB_RO_HOST`, `VOLTOP_DB_RO_PORT`, `VOLTOP_DB_RO_NAME`, `VOLTOP_DB_RO_USER`, `VOLTOP_DB_RO_PASSWORD` |

Requisitos: Claude Code, Docker, la CLI de Doppler con acceso de lectura a `<proyecto-doppler>` (`doppler login`) y `curl`.

## 1. Grafana (Loki de producción)

- Service account de solo lectura en el Grafana de producción, rol **Viewer** y nada más (K1, tarea 01). El rol Viewer es la garantía; `--disable-write` además quita las herramientas de escritura.
- `GRAFANA_URL` y el token salen de Doppler. Si falta alguna de las dos, el comando falla al arrancar en vez de usar un valor por defecto.
- `--max-loki-log-limit 1000` sube el tope de líneas por consulta del servidor (por defecto 100) al límite de K13.

```bash
claude mcp add grafana -s user -- doppler run --project <proyecto-doppler> --config <config-doppler> -- sh -c ': "${GRAFANA_URL:?falta GRAFANA_URL}" "${GRAFANA_MCP_READONLY_TOKEN:?falta GRAFANA_MCP_READONLY_TOKEN}"; export GRAFANA_URL GRAFANA_SERVICE_ACCOUNT_TOKEN="$GRAFANA_MCP_READONLY_TOKEN"; exec docker run --rm -i -e GRAFANA_URL -e GRAFANA_SERVICE_ACCOUNT_TOKEN grafana/mcp-grafana:2.8.0 -t stdio --disable-write --max-loki-log-limit 1000'
```

Imagen: se fija `grafana/mcp-grafana:2.8.0` (publicada por Grafana, mismo servidor que `mcp/grafana`). La imagen `mcp/grafana` del catálogo de Docker solo publica `latest`; si se prefiere esa, fijarla por digest (`mcp/grafana@sha256:...`) en vez de `latest`. Para subir de versión: cambiar el tag aquí, en un PR, y volver a dar de alta.

## 2. BigQuery (eventos de la app)

- Proyecto: `BIGQUERY_MCP_PROJECT` en Doppler. El dataset de la exportación de Firebase lo descubre la skill con `list_dataset_ids` (`references/bigquery-queries.md`).
- Cuenta de servicio de solo lectura (la de la tarea 02 de la spec), con `roles/bigquery.dataViewer` solo sobre el dataset y `roles/bigquery.jobUser` en el proyecto, sin `dataEditor`, y cuota diaria de bytes consultados (K3). TODO (tarea 02): confirmar que `BIGQUERY_MCP_PROJECT` y `BIGQUERY_MCP_READONLY_SA_JSON` existen en Doppler, la segunda con una clave de esa cuenta; si no, la agrega el líder técnico.
- `BIGQUERY_READONLY=true` bloquea escrituras en el servidor; `BIGQUERY_MAXIMUM_BYTES_BILLED` pone un tope por consulta (2 GiB) además de la cuota diaria; `BIGQUERY_MAX_QUERY_RESULT_ROWS=200` coincide con el `LIMIT` de las plantillas.

Instalar el binario con versión fija (macOS Apple Silicon; en Intel cambiar `arm64` por `amd64`, en Linux `darwin` por `linux`):

```bash
mkdir -p ~/.local/bin
curl -fL -o ~/.local/bin/toolbox https://storage.googleapis.com/mcp-toolbox-for-databases/v1.20.0/darwin/arm64/toolbox
chmod +x ~/.local/bin/toolbox
~/.local/bin/toolbox --version   # debe decir 1.20.0
```

La clave JSON de la cuenta se escribe en un archivo temporal privado (`umask 077`, `mktemp`) solo mientras corre el servidor y se borra al salir:

```bash
claude mcp add bigquery -s user -- doppler run --project <proyecto-doppler> --config <config-doppler> -- bash -c ': "${BIGQUERY_MCP_PROJECT:?falta BIGQUERY_MCP_PROJECT}" "${BIGQUERY_MCP_READONLY_SA_JSON:?falta BIGQUERY_MCP_READONLY_SA_JSON}"; umask 077; k="$(mktemp)"; trap "rm -f \"$k\"" EXIT; printf "%s" "$BIGQUERY_MCP_READONLY_SA_JSON" > "$k"; GOOGLE_APPLICATION_CREDENTIALS="$k" BIGQUERY_PROJECT="$BIGQUERY_MCP_PROJECT" BIGQUERY_READONLY=true BIGQUERY_MAXIMUM_BYTES_BILLED=2147483648 BIGQUERY_MAX_QUERY_RESULT_ROWS=200 "$HOME/.local/bin/toolbox" --prebuilt bigquery --stdio'
```

## 3. BD de Voltop: solo correo → ids (`voltop-db-lookup`)

- Una segunda instancia del mismo `toolbox` v1.20.0, cargada **solo** con `references/voltop-db-tools.yaml`: una fuente Postgres y una única herramienta, `voltop_user_ids_by_email`. Sin SQL libre (K9).
- Rol de solo lectura de la tarea 06 (K10; lo crea solo el líder técnico): SELECT solo sobre `id`, `email` y `external_id` de `users`, sin escritura, read only por defecto, `statement_timeout` de 5 s y 2 conexiones.
- `--config` es el nombre actual de la opción que la spec llama `--tools-file` (en v1.20.0 `--tools-file` sigue funcionando, marcada como obsoleta).

Copiar el archivo de herramientas a una ruta estable (la ruta del plugin cambia con cada versión) y registrar el servidor:

```bash
mkdir -p ~/.config/voltop-mcp
cp <directorio-de-la-skill>/references/voltop-db-tools.yaml ~/.config/voltop-mcp/voltop-db-tools.yaml
claude mcp add voltop-db-lookup -s user -- doppler run --project <proyecto-doppler> --config <config-doppler> -- sh -c 'exec "$HOME/.local/bin/toolbox" --config "$HOME/.config/voltop-mcp/voltop-db-tools.yaml" --stdio'
```

`<directorio-de-la-skill>`: con el plugin instalado, `~/.claude/plugins/cache/seven-samurai-agents/general/<versión>/skills/investigate-error`. Al actualizar el plugin, volver a copiar el archivo si cambió (`cmp` entre los dos).

**Ruta de red a la BD de prd**: TODO de la tarea 06 (`obs_v9_voltop_db_readonly_role`, PENDING). La tarea anota aquí, sin valores, cómo se llega desde la máquina de quien pregunta: la ruta que hoy usa el equipo (host directo con `VOLTOP_DB_RO_HOST`/`VOLTOP_DB_RO_PORT`) o, si es Cloud SQL sin ruta directa, la fuente `type: cloud-sql-postgres` del toolbox (proyecto, región, instancia, `ipType`) con el mismo usuario y clave. Hasta entonces este MCP no funciona y P1 pide un `user_id` en lugar del correo.

## Cómo comprobar

1. `claude mcp list`: los tres aparecen como conectados.
2. Grafana: en Claude, «lista los datasources de Grafana» → aparece Loki. `list_loki_label_values` de la etiqueta `namespace` devuelve los namespaces de producción, y una consulta de 5 minutos sobre el de `driver-api` con límite 1 devuelve algo. Sin herramientas de escritura en la lista del MCP (`--disable-write`).
3. BigQuery: `get_table_info` de `events_<ayer en AAAAMMDD>` en el dataset que devuelve `list_dataset_ids` responde (después de las 08:15 hora Colombia). Un `CREATE TABLE` en el dataset es rechazado.
4. `voltop-db-lookup`: la lista de herramientas del MCP tiene **una sola**, `voltop_user_ids_by_email`. Probar con el correo de un conductor de prueba, nunca con el de una persona real, y comprobar que devuelve solo `user_id` y `ampeco_user_id`.
5. Ningún comando de este archivo imprime una credencial; no pegar la salida de `doppler secrets` en ningún chat, PR ni archivo.

## Rotación

- Token de Grafana: caduca a los **90 días** de creado (K1). Fecha de caducidad: TODO, la anota la tarea 01 al crearlo (`obs_v9_grafana_readonly_access`). Para rotarlo: nuevo token en el mismo service account, reemplazar `GRAFANA_MCP_READONLY_TOKEN` en Doppler y reiniciar Claude Code; no hay que volver a dar de alta el MCP.
- Clave de BigQuery y clave del rol de la BD: se rotan reemplazando el valor en Doppler (lo hace el líder técnico); los MCP la leen al arrancar.
- Versiones: subir `grafana/mcp-grafana` o `toolbox` es un PR a esta skill que cambia la versión aquí y en la tabla de arriba.
