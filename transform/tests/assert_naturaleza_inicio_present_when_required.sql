{{ config(severity='warn') }}

-- Fails for calls where naturaleza (7) or inicio (8) should have been filled in
-- (no problem letter is P or F) but is NULL. Typically means the extractor
-- stopped parsing these fields, or the form is a layout it does not handle.
-- Only looks at the last 45 days of imports, so the monthly run flags the new
-- batch (with slack for late or re-run months) and not the whole history.
-- Full-history version: analyses/naturaleza_inicio_full_history.sql
select
    codigo_id,
    imported_at,
    gcs_path,
    llamante_problema_1,
    llamante_naturaleza,
    llamante_inicio
from {{ ref('int_calls_parsed') }}
where llamante_naturaleza_inicio_required
  and (llamante_naturaleza is null or llamante_inicio is null)
  and imported_at >= timestamp_sub(current_timestamp(), interval 45 day)
