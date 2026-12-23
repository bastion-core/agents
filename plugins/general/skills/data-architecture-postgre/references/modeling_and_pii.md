# Modelado del DWH y clasificación de PII

## 1. Responsabilidad de cada capa

| Capa | Qué contiene | Quién la escribe |
|---|---|---|
| `raw` | El payload de la fuente casi sin cambios, con `record_hash`. Append o upsert `DO NOTHING`. | Pipeline Python (Steps del scaffold) |
| `stg` | Datos limpios, tipados, en UTC y deduplicados por clave natural. | Pipeline Python o dbt, según el dominio |
| `core` | Modelo dimensional: `dim_*`, `fact_*`, `bridge_*`. | Pipeline Python o dbt, según el dominio |
| `marts` / `mart` | Agregados listos para BI y para consumidores (dashboards, modelos, agentes). | dbt o SQL del pipeline |

- La ingesta a `raw` es siempre Python. Lo que va de `stg` hacia arriba lo escribe **una sola**
  herramienta por dominio: Python o dbt, no ambas. Si un dominio migra a dbt, se migra completo y la tabla
  vieja queda como vista de compatibilidad hasta que nadie la lea.
- Los consumidores (Superset, modelos, agentes) leen de `core` o `marts`, nunca de `raw` ni `stg`.

## 2. Hechos y dimensiones

- Cada `fact_*` tiene un grano escrito (por ejemplo "un viaje" o "conductor por día") y una constraint
  `UNIQUE` que lo garantiza. Sin grano no se aprueba la tabla.
- Medidas: aditivas (montos, conteos) se pueden sumar en cualquier dimensión; semi-aditivas (saldos) no se
  suman en el tiempo; no aditivas (ratios, promedios) se guardan como numerador y denominador y el ratio
  se calcula al consultar.
- Dimensiones: `<entity>_sk` + `<entity>_nk` + ids externos. SCD2 solo cuando el negocio necesita ver el
  atributo como era en el pasado; las columnas de SCD2 son `valid_from`, `valid_to` (`TIMESTAMPTZ`) e
  `is_current`.

## 3. Autodocumentación

Cada tabla nueva lleva `COMMENT ON TABLE` con su propósito y su grano. Cada columna clave, cada medida y
cada columna con PII lleva `COMMENT ON COLUMN`. En dbt, lo mismo va en `description` del `schema.yml`.

## 4. Clasificación de PII

Toda columna con datos personales se marca con un comentario que empieza con `PII:`:

| Categoría | Ejemplos | Tratamiento mínimo |
|---|---|---|
| `Directa` | nombre, documento, email, teléfono, placa | No exponer en marts ni dashboards; usar el `_sk` o un hash para joins |
| `Indirecta` | dirección, coordenadas exactas, fecha de nacimiento, IP | Generalizar en marts (ciudad, año, zona) |
| `Sensible` | salud, datos financieros personales, credenciales | No cargar al DWH salvo caso aprobado |

```sql
COMMENT ON COLUMN core.dim_driver.phone_number IS
    'PII: Directa - Teléfono del conductor. No exponer en marts.';
```

En dbt: `description: "PII: Directa - Teléfono del conductor."`.

Reglas:

- Un mart o un dashboard no expone PII directa. Si un análisis la necesita, se pide acceso a `core` y se
  deja registrado.
- Para joins entre sistemas sin exponer el dato, usar la clave subrogada o un hash con salt calculado en el
  pipeline (el salt vive en un secreto, nunca en el repo).
- Credenciales, cadenas de conexión y contraseñas nunca van en el repo: ni en `.sql`, ni en scripts, ni en
  `profiles.yml`. Se leen de variables de entorno o del gestor de secretos.

## 5. Contratos con consumidores

El contrato de una tabla que consume otro equipo o herramienta es su DDL más sus comentarios: columnas,
tipos, grano y constraint de clave. Un cambio que rompe el contrato (renombrar, borrar o cambiar el tipo de
una columna, o cambiar el grano) sigue expand-contract (ver `safe_ddl_and_migrations.md`) y se avisa al
consumidor antes de retirar lo viejo. En dbt, los marts públicos usan `contract: {enforced: true}`.
