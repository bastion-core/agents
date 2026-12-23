# Patrones dbt en los repos de DAGs

## 1. Estructura

```
<dbt_project>/
├── dbt_project.yml
├── profiles.yml          # solo env_var(), sin secretos
├── packages.yml          # opcional, versiones fijas
├── macros/
│   └── generate_schema_name.sql
├── models/
│   ├── staging/          # stg_<source>__<entity>.sql + sources.yml + schema.yml
│   ├── intermediate/     # int_<concepto>.sql + schema.yml
│   └── marts/            # dim_*, fct_*, mrt_* + schema.yml
├── seeds/                # catálogos de configuración pequeños
└── tests/                # tests singulares (assert_<regla>.sql)
```

- Un `schema.yml` por carpeta, con todos los modelos de esa carpeta.
- Seguir los prefijos que el proyecto ya usa (por ejemplo `app_fct_`, `app_mrt_` en Voltop). No mezclar
  convenciones dentro del mismo proyecto.

## 2. Esquemas

Por defecto dbt concatena el esquema del target con el configurado (`public_mart`). Para que los modelos
caigan en los esquemas reales del DWH (`stg`, `core`, `marts`), el proyecto debe tener:

```sql
-- macros/generate_schema_name.sql
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
```

y configurar `+schema` por carpeta en `dbt_project.yml`. Si un proyecto no tiene este macro, revisar en qué
esquema está escribiendo antes de agregar modelos.

## 3. Materializaciones

| Caso | Materialización |
|---|---|
| Staging e intermedios livianos | `view` o `table` (seguir lo que el proyecto ya usa) |
| Marts chicos o medianos | `table` |
| Hechos grandes que se recalculan por ventana | `incremental` con `unique_key` |

Incremental por ventana, con la ventana que pasa Airflow:

```sql
{{ config(
    materialized='incremental',
    unique_key=['station_sk', 'metric_date'],
    incremental_strategy='delete+insert'
) }}

SELECT ...
FROM {{ ref('int_sessions') }}
{% if is_incremental() %}
WHERE session_started_at >= '{{ var("window_start") }}'::timestamptz
  AND session_started_at < '{{ var("window_end") }}'::timestamptz
{% endif %}
```

Nunca filtrar con `now()` o `current_date`: el backfill de una fecha pasada debe dar el mismo resultado.

## 4. Fuentes, tests y documentación

```yaml
# models/staging/sources.yml
version: 2
sources:
  - name: raw
    schema: raw
    tables:
      - name: app_events
        description: "Eventos de la app cargados por el pipeline Python."
```

```yaml
# models/marts/schema.yml
version: 2
models:
  - name: mrt_prepaid_kpis_daily
    description: "KPIs diarios del flujo prepago. Grano: kpi_code + metric_date."
    config:
      contract: {enforced: true}   # marts que consumen Superset, modelos o agentes
    columns:
      - name: kpi_code
        data_type: varchar
        description: "metric_nk de la ficha de KPI."
        tests: [not_null]
      - name: metric_date
        data_type: date
        tests: [not_null]
    tests:
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns: [kpi_code, metric_date]
```

- Mínimo por modelo de `marts`: `description`, test de unicidad del grano y `not_null` en la clave.
- FKs hacia dimensiones: `relationships`. Columnas de estado: `accepted_values`.
- Reglas de negocio que no caben en un test genérico: test singular en `tests/assert_<regla>.sql` que
  devuelve las filas que violan la regla.
- PII: `description: "PII: Directa - ..."`, igual que en `COMMENT ON COLUMN`.

## 5. Seeds

Solo para catálogos de configuración pequeños y versionados (registro de métricas, mapeos). Declarar
`+column_types` para que los tipos no dependan de la inferencia, y `+schema` explícito. Datos de negocio
no van en seeds.

## 6. `profiles.yml` y secretos

```yaml
dwh:
  target: "{{ env_var('DBT_TARGET', 'prd') }}"
  outputs:
    prd:
      type: postgres
      host: "{{ env_var('DWH_HOST') }}"
      port: "{{ env_var('DWH_PORT', '5432') | as_number }}"
      user: "{{ env_var('DWH_USER') }}"
      password: "{{ env_var('DWH_PASSWORD') }}"
      dbname: "{{ env_var('DWH_DBNAME') }}"
      schema: public
      threads: 4
```

Ningún archivo del repo (ni `profiles.yml`, ni scripts `.sh`/`.py` de ayuda) contiene contraseñas, hosts
con credenciales o URLs de conexión completas. Si aparece uno, es un hallazgo crítico y la credencial se
debe rotar, porque ya quedó en el historial de git.

## 7. Ejecución desde Airflow

dbt vive en un entorno aislado dentro de la imagen de Airflow (su ejecutable está en el `PATH`). El DAG lo
ejecuta como una tarea más, después de la carga:

```python
dbt_build = BashOperator(
    task_id="dbt_build_prepaid",
    bash_command=(
        "dbt build --project-dir {{ params.project_dir }} --profiles-dir {{ params.project_dir }} "
        "--select tag:prepaid "
        "--vars '{\"window_start\": \"{{ data_interval_start }}\", \"window_end\": \"{{ data_interval_end }}\"}'"
    ),
    params={"project_dir": "/opt/airflow/dags/repo/sql/dbt_project"},
    retries=2,
    execution_timeout=timedelta(minutes=30),
)
load >> dbt_build
```

También vale un Step o función Python que llame al ejecutable con `subprocess` (como el `dbt_runner` de
Voltop), siempre que propague el código de salida para que la tarea falle si dbt falla.

- `dbt build` (modelos + tests) en lugar de `dbt run` solo: si un test falla, la tarea falla.
- `--select` acotado al dominio del DAG; no correr el proyecto completo desde cada DAG.
- Sin Cosmos (ver SKILL.md).

## 8. Validación en CI

- `dbt parse` (o `dbt compile`) en el CI del repo valida sintaxis, `ref()` y `source()` sin tocar la base.
- Los tests de pytest que solo leen el texto de `.sql`/`.yml` no reemplazan `dbt parse` ni los tests de dbt.
