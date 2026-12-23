# DDL seguro en el runner sql/

El runner del scaffold (`python -m pipelines.utils.migrate`) aplica `sql/raw`, luego `sql/stg`, luego
`sql/core` (y los esquemas extra que el repo haya agregado), en orden alfabético, **cada archivo en su
propia transacción** y con `SET LOCAL lock_timeout = '5s'` por defecto. Registra el SHA-256 de cada archivo
en `_migrations.applied_files` y falla si un archivo aplicado cambia.

## 1. Idempotencia

Todo archivo debe poder correr dos veces sin error:

```sql
-- core/014_fact_trips_daily.sql
-- Owner: bi-team
-- Purpose: viajes por conductor y día (grano: driver_sk + trip_date).

CREATE SCHEMA IF NOT EXISTS core;

CREATE TABLE IF NOT EXISTS core.fact_trips_daily (
    driver_sk BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    trip_date DATE NOT NULL,
    trips_count INTEGER NOT NULL DEFAULT 0,
    gross_amount_cop NUMERIC(18, 2) NOT NULL DEFAULT 0,
    CONSTRAINT uq_fact_trips_daily_grain UNIQUE (driver_sk, trip_date)
);

CREATE INDEX IF NOT EXISTS idx_fact_trips_daily_trip_date
    ON core.fact_trips_daily (trip_date);

COMMENT ON TABLE core.fact_trips_daily IS
    'Viajes por conductor y día. Grano: driver_sk + trip_date.';
```

- `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`.
- Constraints con guarda, porque `ADD CONSTRAINT` no acepta `IF NOT EXISTS`:

```sql
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_fact_trips_daily_dim_driver'
    ) THEN
        ALTER TABLE core.fact_trips_daily
            ADD CONSTRAINT fk_fact_trips_daily_dim_driver
            FOREIGN KEY (driver_sk) REFERENCES core.dim_driver (driver_sk) NOT VALID;
    END IF;
END $$;
```

## 2. Bloqueos

- El runner ya pone `lock_timeout`. Un archivo puede bajarlo (`SET LOCAL lock_timeout = '2s'`), nunca
  quitarlo. Si una migración falla por timeout, se reintenta en un momento de menos carga; no se sube el
  timeout para "forzarla".
- **No usar `CREATE INDEX CONCURRENTLY`**: no corre dentro de una transacción y el runner no tiene modo
  sin transacción. En tablas chicas o nuevas, `CREATE INDEX IF NOT EXISTS` normal. En una tabla grande y
  con escrituras, coordinar la creación del índice fuera del runner (ventana de mantenimiento) y luego
  agregar el archivo con `IF NOT EXISTS` para que quede versionado.
- FKs y `CHECK` sobre tablas con datos: agregar con `NOT VALID` y validar en un archivo posterior
  (`ALTER TABLE ... VALIDATE CONSTRAINT ...`), que no bloquea escrituras.
- Evitar cambios que reescriben la tabla entera bajo `ACCESS EXCLUSIVE`: cambiar el tipo de una columna
  grande, o `ADD COLUMN` con un default volátil. Para cambiar un tipo, usar expand-contract:
  1. agregar la columna nueva;
  2. el pipeline escribe ambas;
  3. backfill por lotes desde un Step o script, no desde la migración;
  4. un archivo posterior deja de usar y elimina la vieja.

## 3. Cambios y drift

- Nunca editar un archivo aplicado. El cambio va en `NNN_<tabla>_<descripcion>.sql`.
- Numerar dentro del esquema, sin reutilizar números.
- `DROP` de tablas o columnas solo cuando ningún DAG, mart, modelo dbt ni dashboard las lee. Revisarlo
  con `grep` en el repo (DAGs, `scripts/`, modelos dbt) antes de escribir el archivo.

## 4. Datos en migraciones

Las migraciones crean estructura. Los backfills y correcciones de datos van en un Step, un DAG de backfill
o un script, con la ventana explícita, para que sean reintentables y no alarguen la transacción del runner.
Excepción: seeds de configuración pequeños (catálogos de `cfg`), con `INSERT ... ON CONFLICT DO NOTHING`.
