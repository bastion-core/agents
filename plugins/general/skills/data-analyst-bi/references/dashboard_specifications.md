# Especificación de dashboards (Superset)

Un dashboard se especifica antes de construirlo. La especificación es corta y se guarda junto a la
funcionalidad o en el repo de DAGs (por ejemplo `docs/dashboards/<nombre>.md`).

## 1. Plantilla

```markdown
# Dashboard: <nombre>

- Audiencia: <dirección | operaciones | producto | finanzas>
- Decisiones que habilita: <qué hará el usuario con lo que ve>
- KPIs: <metric_nk de cada ficha de KPI>
- Fuente: <tablas o marts de core/marts; nunca raw/stg>
- Cadencia de datos: <diaria, después del DAG X>

## Filtros
| Filtro | Columna | Valor por defecto | Depende de |
|---|---|---|---|
| Rango de fechas | <tabla>.<columna_fecha> | Últimos 30 días cerrados | - |

## Gráficos
| Posición | KPI / pregunta | Tipo de gráfico | Por qué |
|---|---|---|---|
| Fila 1 | <metric_nk> | Big Number con tendencia | Valor actual frente al periodo anterior |

## Umbrales
| KPI | En meta | Alerta | Crítico |
|---|---|---|---|
```

## 2. Elección del gráfico

| Objetivo | Gráfico | Evitar |
|---|---|---|
| Valor actual de un KPI | Big Number (con tendencia) | Tablas largas |
| Evolución en el tiempo | Línea | Torta |
| Comparar categorías | Barras horizontales, ordenadas | Radar, torta con más de 5 partes |
| Composición de un total | Barras apiladas al 100% | Torta con muchas partes |
| Distribución | Histograma o box plot | Un promedio sin dispersión |
| Embudo | Funnel chart o barras por paso | Líneas |

## 3. Distribución

De lo general a lo particular:

1. Filtros globales.
2. Una fila de Big Numbers con los KPIs principales.
3. Tendencias en el tiempo.
4. Desgloses por dimensión.
5. Tabla de detalle (sin PII directa).

## 4. Reglas para Superset

- Cada gráfico lee de un dataset que apunta a `core`/`marts`. Si un gráfico necesita SQL complejo, esa
  lógica va a un mart, no a un dataset virtual largo en Superset.
- Las métricas del dataset usan la misma fórmula de la ficha de KPI; los ratios se definen como
  `SUM(numerador) / NULLIF(SUM(denominador), 0)`.
- La zona horaria de los filtros de fecha se indica en el título o la descripción del gráfico (UTC, o la
  hora local si el negocio la pide y el mart ya la trae convertida).
