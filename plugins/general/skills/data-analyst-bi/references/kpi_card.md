# De la pregunta de negocio a la ficha de KPI

## 1. Desambiguar la pregunta

| Paso | Qué se escribe | Ejemplo |
|---|---|---|
| Decisión | Qué acción se tomará con la respuesta y quién la toma | Operaciones decide a qué conductores contactar para reactivar |
| Términos | Cada palabra ambigua como regla verificable | "Conductor activo" = al menos un viaje completado en los últimos 30 días UTC |
| Grano | Qué representa una fila del resultado | Una fila por conductor y semana ISO |
| Supuestos | Lo que se asume y debe validar el negocio | Los viajes cancelados por el pasajero no cuentan |

Preguntas frecuentes que siempre esconden una ambigüedad:

| Pregunta | Ambigüedad | Hay que fijar |
|---|---|---|
| "¿Cuánto vendimos?" | Bruto, neto, cobrado | Estado válido del registro y si se restan devoluciones |
| "¿Cuántos perdimos?" | Definición de churn | Días de inactividad y desde qué evento |
| "¿Cuál es el promedio?" | Promedio de qué grano | Numerador y denominador agregados, no promedio de promedios |
| "¿Cómo vamos este mes?" | Mes en curso o mes cerrado | Fechas de inicio y fin en UTC |

## 2. Ficha de KPI

Cada KPI tiene una ficha. Es la definición única de la métrica.

| Campo | Descripción | Ejemplo |
|---|---|---|
| `metric_nk` | Identificador único en `snake_case` | `screen_conversion_rate` |
| `metric_name` | Nombre para el negocio | Conversión en pantalla de monto |
| `metric_category` | Agrupación | `funnel`, `usage`, `revenue`, `operations` |
| `metric_type` | Forma del cálculo | `ratio`, `count`, `sum`, `average`, `duration` |
| `metric_description` | Qué responde y qué decisión habilita | Mide qué parte de los usuarios que ven la pantalla de monto pagan |
| `formula_text` | Fórmula legible | sesiones convertidas / sesiones expuestas |
| Numerador | Qué se cuenta o suma, con sus filtros | Sesiones con pago completado tras ver la pantalla |
| Denominador | Base del ratio (si aplica) | Sesiones que vieron la pantalla |
| `calculation_logic` | Reglas exactas: filtros, exclusiones, deduplicación | Excluir sesiones internas y de prueba; una sesión cuenta una vez |
| Grano | Nivel de agregación publicado | Diario por estación |
| Ventana y zona | Cómo se corta el tiempo | Día calendario UTC (`data_interval_start` a `data_interval_end`) |
| Cadencia | Cada cuánto se recalcula | Diario, después del DAG de ingesta |
| `owner_team` | Responsable de la definición | `bi-team` |
| `anomaly_effect_threshold` | Variación que dispara revisión (si se monitorea) | `0.20` |
| Fuente | Tabla o mart de donde sale | `marts.mrt_prepaid_kpis_daily` |

## 3. Dónde vive la ficha

- **En la especificación**: cuando un KPI nuevo o un cambio de definición es parte de una funcionalidad,
  la ficha va en el `feature.yaml` o `change.yaml` (en `business_rules` y `outputs`), para que el pipeline
  y el reviewer verifiquen contra ella.
- **En el registro de métricas**: si el repo tiene un registro (por ejemplo `cfg.app_metric_registry`, con
  sus dependencias en `cfg.app_metric_event_dependency`), la métrica se agrega ahí por el mecanismo del repo
  (seed de dbt o migración de `cfg`), con los mismos campos de la ficha. El nombre de cada campo de la
  tabla anterior coincide con su columna en ese registro.
- Una métrica no se redefine en un dashboard: si la definición cambia, cambia la ficha y el registro.

## 4. Reglas de cálculo

- Ratios: agregar numerador y denominador por separado y dividir al final, con `NULLIF(denominador, 0)`.
  Nunca promediar ratios ya calculados.
- Métricas semi-aditivas (saldos, inventario): tomar el valor al cierre del periodo, no sumarlo en el tiempo.
- Variaciones (MoM, WoW): comparar periodos cerrados; el periodo en curso se marca como parcial.
