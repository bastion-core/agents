# Patrones de SQL analítico (PostgreSQL)

Todas las consultas leen de `core` o `marts`/`mart`, usan CTEs con nombre y fechas explícitas en UTC.

## 1. Estructura con CTEs

```sql
-- Purpose: conversión semanal por estación, semanas cerradas de 2026-11
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-02 00:00:00+00' AS window_start,
        TIMESTAMPTZ '2026-11-30 00:00:00+00' AS window_end
),
sessions AS (
    SELECT s.station_sk, s.session_started_at, s.is_exposed, s.is_converted
    FROM core.fact_prepaid_sessions s
    CROSS JOIN params p
    WHERE s.session_started_at >= p.window_start
      AND s.session_started_at < p.window_end
      AND NOT s.is_internal
),
weekly AS (
    SELECT
        station_sk,
        date_trunc('week', session_started_at) AS week_start,
        count(*) FILTER (WHERE is_converted) AS converted_sessions,
        count(*) FILTER (WHERE is_exposed) AS exposed_sessions
    FROM sessions
    GROUP BY 1, 2
)
SELECT
    station_sk,
    week_start,
    converted_sessions,
    exposed_sessions,
    round(converted_sessions::numeric / NULLIF(exposed_sessions, 0), 4) AS conversion_rate
FROM weekly
ORDER BY week_start, station_sk;
```

- Ventanas semiabiertas: `>= inicio` y `< fin`. Evita contar dos veces el borde.
- Si la consulta usa `current_date` (por ejemplo en un dashboard), el resultado muestra la fecha de corte.
- `count(*) FILTER (WHERE ...)` es más legible que `sum(CASE ...)`.

## 2. Variación entre periodos

```sql
WITH monthly AS (
    SELECT date_trunc('month', trip_date)::date AS month_start, sum(gross_amount_cop) AS revenue_cop
    FROM core.fact_trips_daily
    WHERE trip_date < date_trunc('month', current_date)  -- solo meses cerrados
    GROUP BY 1
)
SELECT
    month_start,
    revenue_cop,
    lag(revenue_cop) OVER (ORDER BY month_start) AS prev_revenue_cop,
    round(
        (revenue_cop - lag(revenue_cop) OVER (ORDER BY month_start))
        / NULLIF(lag(revenue_cop) OVER (ORDER BY month_start), 0), 4
    ) AS mom_growth
FROM monthly;
```

## 3. Cohortes y retención

```sql
WITH first_activity AS (
    SELECT driver_sk, date_trunc('month', min(trip_date))::date AS cohort_month
    FROM core.fact_trips_daily
    GROUP BY 1
),
activity AS (
    SELECT DISTINCT driver_sk, date_trunc('month', trip_date)::date AS activity_month
    FROM core.fact_trips_daily
),
cohorts AS (
    SELECT
        f.cohort_month,
        (extract(year FROM age(a.activity_month, f.cohort_month)) * 12
         + extract(month FROM age(a.activity_month, f.cohort_month)))::int AS month_number,
        count(DISTINCT a.driver_sk) AS active_drivers
    FROM first_activity f
    JOIN activity a USING (driver_sk)
    GROUP BY 1, 2
)
SELECT
    c.cohort_month,
    c.month_number,
    c.active_drivers,
    round(c.active_drivers::numeric / NULLIF(base.active_drivers, 0), 4) AS retention_rate
FROM cohorts c
JOIN cohorts base ON base.cohort_month = c.cohort_month AND base.month_number = 0
ORDER BY 1, 2;
```

## 4. Embudo secuencial

```sql
WITH steps AS (
    SELECT
        session_id,
        bool_or(event_name = 'screen_amount_selection') AS saw_amount,
        bool_or(event_name = 'payment_started') AS started_payment,
        bool_or(event_name = 'payment_completed') AS completed_payment
    FROM core.fact_app_events
    WHERE event_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND event_at < TIMESTAMPTZ '2026-12-01 00:00:00+00'
    GROUP BY 1
)
SELECT
    count(*) FILTER (WHERE saw_amount) AS step_1_saw_amount,
    count(*) FILTER (WHERE saw_amount AND started_payment) AS step_2_started,
    count(*) FILTER (WHERE saw_amount AND started_payment AND completed_payment) AS step_3_completed
FROM steps;
```

## 5. Ventanas móviles

```sql
SELECT
    trip_date,
    daily_trips,
    round(avg(daily_trips) OVER (ORDER BY trip_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2)
        AS rolling_7d_avg
FROM (
    SELECT trip_date, sum(trips_count) AS daily_trips
    FROM core.fact_trips_daily
    GROUP BY 1
) d
ORDER BY trip_date;
```

`ROWS` asume que no faltan días. Si puede haber huecos, cruzar antes con una dimensión de calendario.

## Antipatrones

- `SELECT *` en la consulta final.
- Leer de `raw` o `stg`.
- `avg(ratio)` en lugar de `sum(numerador) / sum(denominador)`.
- Comparar el mes en curso con un mes cerrado sin marcarlo como parcial.
- Exponer columnas con PII directa en el resultado.
