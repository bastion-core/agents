---
name: data-architecture-postgre
description: Estándares para diseñar y evolucionar tablas del DWH en PostgreSQL (raw/stg/core/marts) dentro del runner de migraciones sql/ del scaffold de Airflow. Cubre naming, tipos, orden de columnas, índices, DDL seguro sin downtime, modelado dimensional y clasificación de PII.
routing:
  stacks:
  - sql
  - postgresql
  path_globs:
  - "**/sql/**/*.sql"
  - "!**/sql/dbt_project/**"
  task_kinds:
  - implementation
  - migration
  - review
  pairs_with_skills:
  - "python-development:qa-airflow-dags-py"
library:
  id: 89c40ca0-7810-4d9e-a8ef-8070eb30fea4
---

# PostgreSQL Data Architecture Skill (DWH)

Guía para crear y cambiar tablas del Data Warehouse en PostgreSQL. Aplica a los archivos de
`sql/<schema>/NNN_<tabla>.sql` que aplica el runner `python -m pipelines.utils.migrate` del scaffold
`airflow-dags-scaffold`, y a los marts que crea dbt donde el repo lo usa.

**Alcance**: tablas del DWH. Las tablas internas de una aplicación (auditoría de la app, estado interno)
siguen en Alembic y se rigen por `python-development:backend-py-alembic`.

**Fuente de verdad**: este skill complementa, no reemplaza, `context/airflow-python-dags/` y el reviewer
`reviewer-airflow-dags-py`. Si algo choca, mandan ellos.

## Referencias

- `references/naming_and_types.md`: naming de esquemas, tablas, columnas, constraints e índices; tipos
  recomendados; orden físico de columnas.
- `references/safe_ddl_and_migrations.md`: cómo escribir un archivo de `sql/` que el runner pueda aplicar
  sin bloquear el DWH (idempotencia, `lock_timeout`, índices, constraints, cambios de tipo, backfills).
- `references/modeling_and_pii.md`: capas raw/stg/core/marts, hechos y dimensiones, SCD2,
  autodocumentación con `COMMENT ON` y clasificación de PII.

## Flujo para una tabla nueva o un cambio

1. **Ubicar la capa**: `raw` (payload de la fuente + `record_hash`), `stg` (limpio, clave natural `_nk`),
   `core` (`dim_*`, `fact_*`, `bridge_*`), `marts`/`mart` (agregados para BI, según el nombre que ya use
   el repo). No crear esquemas nuevos sin acordarlo.
2. **Definir el grano y la clave**: una frase que diga qué representa una fila, y la constraint
   `UNIQUE`/`PRIMARY KEY` que lo garantiza. Esa constraint es el `conflict target` del upsert del
   `PostgresLoader` (`mode="upsert"`), así que deben coincidir.
3. **Elegir tipos**: `TIMESTAMPTZ` para instantes, `NUMERIC` para dinero, `BIGINT` identity para claves
   subrogadas, `JSONB` y nunca `JSON`.
4. **Escribir el archivo**: idempotente, un archivo por tabla al crearla y un archivo nuevo por cada
   cambio. Nunca editar un archivo ya aplicado: el runner lo detecta como drift y falla.
5. **Documentar**: `COMMENT ON TABLE` con el grano, y `COMMENT ON COLUMN` al menos en claves, métricas y
   columnas con PII.

## Lo que este skill NO exige

Para no encarecer cada tabla, estas prácticas quedan como recomendación y no bloquean un PR:

- Orden físico de columnas por tamaño: recomendado en tablas que superen ~1M de filas o crezcan rápido.
  En tablas chicas prima la legibilidad. Si el repo ya ordena por bytes (comentarios `-- 8-byte alignment`),
  seguir ese estilo.
- Row-Level Security, `pgcrypto` y vistas enmascaradas: solo si un caso de negocio lo pide. El mínimo
  obligatorio de PII es clasificarla (ver `modeling_and_pii.md`).
- `statement_timeout` fijo en las migraciones: no se usa; puede cortar backfills legítimos.
- Scripts de rollback: solo donde el repo ya los mantiene (por ejemplo `sql/down/`). El scaffold no los
  ejecuta; el rollback normal es un archivo nuevo que revierte el cambio.

## Checklist

- [ ] La tabla está en la capa correcta y sigue el naming de su capa.
- [ ] El grano está escrito en `COMMENT ON TABLE` y lo garantiza una constraint `UNIQUE`/`PRIMARY KEY`
      con nombre explícito.
- [ ] El conflict target del loader coincide con esa constraint.
- [ ] Instantes en `TIMESTAMPTZ` (nunca `TIMESTAMP` sin zona); dinero en `NUMERIC` (nunca `REAL`/`FLOAT`).
- [ ] El archivo es idempotente (`IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`, bloques `DO $$` con guardas).
- [ ] Es un archivo nuevo; no edita uno ya aplicado.
- [ ] No usa `CREATE INDEX CONCURRENTLY` (el runner corre cada archivo en una transacción).
- [ ] Las columnas con PII tienen `COMMENT ON COLUMN ... IS 'PII: <categoría> - ...'`.
- [ ] Las FKs que se usan en joins o borrados del padre tienen índice.
