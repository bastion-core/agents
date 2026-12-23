---
name: analytics-engineer
description: Estándares para modelos dbt (dbt-postgres) en los repos de DAGs de Airflow que ya tienen un proyecto dbt. Cubre la frontera con el pipeline Python del scaffold, estructura staging/intermediate/marts, esquemas, materializaciones, tests, documentación, PII, seeds de configuración y cómo Airflow ejecuta dbt sin Cosmos.
routing:
  stacks:
  - dbt
  - sql
  - postgresql
  path_globs:
  - "**/dbt/**"
  - "**/dbt_project/**"
  task_kinds:
  - implementation
  - review
  pairs_with_skills:
  - "general:data-architecture-postgre"
  - "general:data-analyst-bi"
library:
  id: 5e36c9ac-9cd6-4553-a8cd-f2e3d8a97c90
---

# Analytics Engineer Skill (dbt)

Aplica solo a repos de DAGs que ya tienen un proyecto dbt (por ejemplo `sql/dbt_project/` o `dbt/`). No
agrega dbt a un repo que no lo usa: esa decisión es de arquitectura (ADR) y no de una tarea.

## Frontera con el pipeline Python

| Responsabilidad | Herramienta |
|---|---|
| Extraer de la fuente y cargar `raw` (idempotente, `record_hash`) | Pipeline Python del scaffold (Steps) |
| DDL de `raw`, `stg`, `core` que escribe Python, y esquemas | `sql/` + runner de migraciones |
| Transformaciones dentro del DWH del dominio que usa dbt (`stg` → `core`/`marts`) | dbt |
| Orquestación (cuándo corre cada cosa) | DAG de Airflow |

- **Un dueño por tabla.** Una tabla la escribe Python o la materializa dbt, nunca ambos. Si dbt la
  materializa, no tiene archivo de creación en `sql/`. Un dominio que pasa a dbt migra completo y deja
  vistas de compatibilidad con los nombres viejos hasta que nadie las lea.
- dbt no extrae de APIs ni archivos. Python no vuelve a leer del DWH para transformar lo que dbt puede
  hacer en SQL.

## Referencias

- `references/dbt_patterns.md`: estructura del proyecto, esquemas, materializaciones, tests, docs, seeds,
  `profiles.yml` y ejecución desde Airflow.

## Lo que queda fuera (sin sobreingeniería)

- **Cosmos**: no se usa. Airflow ejecuta `dbt build` como una tarea (ver referencias). Se reevalúa si el
  proyecto crece al punto de necesitar reintentos por modelo.
- **Semantic Layer / MetricFlow**: no se usa. La definición única de una métrica es su ficha de KPI
  (`general:data-analyst-bi`) y el registro de métricas del repo, si existe.
- **`exposures.yml`**: opcional. Útil cuando un mart alimenta un dashboard, un modelo o un agente que no se
  debe romper.
- **Paquetes externos**: solo `dbt_utils` si hace falta. Cada paquete nuevo se fija en `packages.yml` y
  debe instalarse en la imagen.

## Checklist

- [ ] El modelo pertenece a un dominio que ya está en dbt, y ninguna tabla tiene dos dueños.
- [ ] Capas y prefijos: `stg_` (una fuente, limpieza) → `int_` (lógica intermedia) → `dim_`/`fct_`/`mrt_`.
- [ ] Los modelos leen fuentes con `source()` y otros modelos con `ref()`; no hay nombres de tabla fijos.
- [ ] El esquema destino es el esperado (macro `generate_schema_name` que respeta el esquema configurado).
- [ ] La clave del grano de cada `fct_`/`mrt_`/`dim_` tiene tests `unique` y `not_null`; las FKs, `relationships`.
- [ ] Modelos y columnas clave tienen `description`; las columnas con PII llevan `PII: <categoría> - ...`.
- [ ] Ningún mart expone PII directa.
- [ ] Los incrementales tienen `unique_key` y filtran por la ventana recibida en `vars`, no por `now()`.
- [ ] `profiles.yml` lee credenciales con `env_var()`; no hay contraseñas, hosts ni URLs con credenciales
      en el repo (tampoco en scripts auxiliares).
- [ ] El DAG ejecuta `dbt build --select <selector>` después de la carga, con la ventana del run.
