---
name: data-analyst-bi
description: Estándares de análisis de negocio y BI sobre el DWH en PostgreSQL. Traduce una pregunta de negocio en una ficha de KPI sin ambigüedad, una consulta SQL analítica reproducible y una especificación de dashboard (Superset o Metabase). La ficha de KPI es la definición única de la métrica que usan el analista, el pipeline y el reviewer.
routing:
  stacks:
  - sql
  - postgresql
  - superset
  - metabase
  path_globs:
  - "**/kpis/**"
  - "**/analyses/**/*.sql"
  task_kinds:
  - docs
  - implementation
  pairs_with_skills:
  - "general:data-architecture-postgre"
library:
  id: c2641872-988b-462a-9a28-c473eafc3485
---

# Data Analyst & BI Skill

Convierte preguntas de negocio en métricas definidas una sola vez y en consultas y dashboards que se pueden
reproducir. Trabaja sobre las capas `core` y `marts`/`mart` del DWH, que construyen los pipelines del
scaffold de Airflow o dbt.

## Referencias

- `references/kpi_card.md`: de la pregunta de negocio a la ficha de KPI, y cómo se registra la métrica.
- `references/sql_analytical_patterns.md`: patrones de SQL analítico (CTEs, ratios seguros, variaciones,
  cohortes, embudos, ventanas móviles) con fechas reproducibles.
- `references/dashboard_specifications.md`: especificación de un dashboard, con reglas para Superset y Metabase.

## Flujo

```
Pregunta de negocio -> Ficha de KPI -> SQL analítico -> Dashboard
```

1. **Pregunta**: escribir qué decisión se tomará con la respuesta y quién la toma. Desambiguar cada
   término ("activo", "venta", "este mes") en una regla que se pueda verificar en datos.
2. **Ficha de KPI**: llenar la ficha completa (`kpi_card.md`). Si la métrica ya existe en el registro de
   métricas del repo, reutilizar su definición; no crear una segunda versión con otro nombre.
3. **SQL**: escribir la consulta sobre `core`/`marts`, con la ventana de fechas explícita y el ratio
   calculado desde numerador y denominador agregados.
4. **Dashboard**: especificarlo (`dashboard_specifications.md`) antes de construirlo en la herramienta de BI que use la organización (Superset o Metabase).

## Cuándo la métrica pasa a producción

Una consulta ad hoc puede vivir en el dashboard. Si la métrica se va a monitorear, alimentar otro proceso
o la consultan varias personas, se convierte en un mart: la ficha de KPI pasa a la especificación de la
funcionalidad (`feature.yaml` / `change.yaml`), y el mart lo implementa `python-development:data-engineer-airflow`
(pipeline Python o dbt, según el dominio). El analista no crea tablas a mano en el DWH.

## Checklist

- [ ] La pregunta de negocio y la decisión que habilita están escritas, con sus supuestos.
- [ ] La ficha de KPI está completa: fórmula, numerador, denominador, grano, filtros, exclusiones, ventana
      UTC, cadencia y responsable.
- [ ] La métrica no duplica otra ya registrada.
- [ ] La consulta lee de `core` o `marts`, nunca de `raw` ni `stg`.
- [ ] Las divisiones usan `NULLIF(denominador, 0)` y los ratios no promedian promedios.
- [ ] Las fechas son explícitas y en UTC; si la consulta usa `current_date`, el resultado dice la fecha de
      corte.
- [ ] No hay `SELECT *` en la consulta final.
- [ ] El resultado no expone PII directa (ver `general:data-architecture-postgre`).
- [ ] El dashboard tiene audiencia, decisiones, filtros y tipo de gráfico justificado.
