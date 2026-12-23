-- Manual check over the whole table, not scheduled.
-- Compile with `dbt compile --select naturaleza_inicio_full_history`, then run the
-- result in target/compiled/llamatel_calls/analyses/ in BigQuery.
select
    format_date('%Y-%m', date(imported_at)) as mes,
    count(*) as filas,
    countif(llamante_naturaleza is null and llamante_inicio is null) as ambos_nulos
from {{ ref('int_calls_parsed') }}
where llamante_naturaleza_inicio_required
  and (llamante_naturaleza is null or llamante_inicio is null)
group by 1
order by 1
