# warehouse/backfill_naturaleza_inicio.py
"""
One-off backfill for llamante_naturaleza / llamante_inicio.

Commit 5ade7f3 (2026-05-05) stopped the extractor from setting these two
fields, so every row imported since then has NULLs. This script re-extracts
the PDFs of the affected rows from GCS and fills ONLY the two columns, and
only where they are still NULL. Nothing else in the row is touched
(imported_at, gcs_path, ... stay as they are).

Dry run by default (reads only, writes nothing):
    uv run --active python warehouse/backfill_naturaleza_inicio.py --since 2026-05-05 --credentials /path/to/credentials.json

Apply (after taking a backup, e.g. `bq cp raw.llamatel-llamadas raw.llamatel-llamadas_bak`):
    uv run python warehouse/backfill_naturaleza_inicio.py --since 2026-05-05 --apply
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import argparse
import os
import tempfile
from datetime import datetime, timezone

import pandas as pd
from google.cloud import bigquery, storage
from google.oauth2 import service_account

from config.settings import GCP_PROJECT_ID, BQ_DATASET_RAW, BQ_TABLE_CALLS, BQ_LOCATION, GCS_BUCKET_NAME, GCS_PDF_PREFIX
from ingestion.extractor import extract

TARGET = f"{GCP_PROJECT_ID}.{BQ_DATASET_RAW}.{BQ_TABLE_CALLS}"
STAGING = f"{GCP_PROJECT_ID}.{BQ_DATASET_RAW}._backfill_naturaleza_inicio"
BASENAME_SQL = "REGEXP_EXTRACT(filename, r'[^/\\\\]+$')"


def get_clients(credentials_path: str | None) -> tuple[bigquery.Client, storage.Client]:
    """Service-account file if given, otherwise Application Default Credentials
    (GOOGLE_APPLICATION_CREDENTIALS or `gcloud auth application-default login`)."""
    if credentials_path:
        creds = service_account.Credentials.from_service_account_file(
            credentials_path, scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        return (
            bigquery.Client(credentials=creds, project=GCP_PROJECT_ID, location=BQ_LOCATION),
            storage.Client(credentials=creds, project=GCP_PROJECT_ID),
        )
    return (
        bigquery.Client(project=GCP_PROJECT_ID, location=BQ_LOCATION),
        storage.Client(project=GCP_PROJECT_ID),
    )


def _window_params(since: datetime, until: datetime | None) -> list:
    params = [bigquery.ScalarQueryParameter("since", "TIMESTAMP", since)]
    if until is not None:
        params.append(bigquery.ScalarQueryParameter("until", "TIMESTAMP", until))
    return params


def find_affected(bq: bigquery.Client, since: datetime, until: datetime | None = None) -> pd.DataFrame:
    """Rows imported in [since, until) where either field is still NULL."""
    until_sql = "AND imported_at < @until" if until is not None else ""
    sql = f"""
        SELECT {BASENAME_SQL} AS basename, imported_at
        FROM `{TARGET}`
        WHERE imported_at >= @since
          {until_sql}
          AND (llamante_naturaleza IS NULL OR llamante_inicio IS NULL)
    """
    job = bq.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=_window_params(since, until)))
    return job.result().to_dataframe()


def index_blobs(gcs) -> dict:
    """basename -> newest blob under the PDF prefix (PDFs live in date folders)."""
    index = {}
    for blob in gcs.list_blobs(GCS_BUCKET_NAME, prefix=f"{GCS_PDF_PREFIX}/"):
        if not blob.name.lower().endswith(".pdf"):
            continue
        name = os.path.basename(blob.name)
        if name not in index or blob.name > index[name].name:  # date folders sort lexically
            index[name] = blob
    return index


def re_extract(basenames: list[str], blobs: dict) -> tuple[pd.DataFrame, list[str], list[str]]:
    rows, missing, failed = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        for i, name in enumerate(basenames, 1):
            blob = blobs.get(name)
            if blob is None:
                missing.append(name)
                continue
            local = os.path.join(tmp, name)
            try:
                blob.download_to_filename(local)
                row = extract(local).iloc[0]
                rows.append({
                    "basename": name,
                    "llamante_naturaleza": row["llamante_naturaleza"],
                    "llamante_inicio": row["llamante_inicio"],
                })
            except Exception as e:  # keep going, report at the end
                failed.append(f"{name}: {e}")
            finally:
                if os.path.exists(local):
                    os.remove(local)
            if i % 25 == 0:
                print(f"  extracted {i}/{len(basenames)}")
    df = pd.DataFrame(rows, columns=["basename", "llamante_naturaleza", "llamante_inicio"])
    return df.drop_duplicates("basename"), missing, failed


def apply_merge(bq: bigquery.Client, df: pd.DataFrame, since: datetime, until: datetime | None = None) -> int:
    """Stage the results and fill only NULL cells in the target."""
    schema = [bigquery.SchemaField(c, "STRING") for c in df.columns]
    bq.load_table_from_dataframe(
        df.astype(object).where(df.notna(), None), STAGING,
        job_config=bigquery.LoadJobConfig(
            schema=schema, write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE
        ),
    ).result()

    until_sql = "AND T.imported_at < @until" if until is not None else ""
    sql = f"""
        MERGE `{TARGET}` T
        USING `{STAGING}` S
        ON {BASENAME_SQL.replace('filename', 'T.filename')} = S.basename
           AND T.imported_at >= @since
           {until_sql}
        WHEN MATCHED AND (
            (T.llamante_naturaleza IS NULL AND S.llamante_naturaleza IS NOT NULL)
            OR (T.llamante_inicio IS NULL AND S.llamante_inicio IS NOT NULL)
        ) THEN UPDATE SET
            T.llamante_naturaleza = COALESCE(T.llamante_naturaleza, S.llamante_naturaleza),
            T.llamante_inicio     = COALESCE(T.llamante_inicio, S.llamante_inicio)
    """
    job = bq.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=_window_params(since, until)))
    job.result()
    bq.delete_table(STAGING, not_found_ok=True)
    return job.num_dml_affected_rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default="2026-05-05", help="YYYY-MM-DD, imported_at lower bound (default: 2026-05-05)")
    ap.add_argument("--until", default=None, help="YYYY-MM-DD, imported_at upper bound, exclusive (default: no upper bound)")
    ap.add_argument("--credentials", default=os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
                    help="service-account JSON (default: $GOOGLE_APPLICATION_CREDENTIALS, then ADC)")
    ap.add_argument("--blank-list", metavar="FILE", help="write basenames of PDFs where both fields are still blank to FILE")
    ap.add_argument("--apply", action="store_true", help="write to BigQuery (default is a dry run)")
    args = ap.parse_args()

    since = datetime.strptime(args.since, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    until = datetime.strptime(args.until, "%Y-%m-%d").replace(tzinfo=timezone.utc) if args.until else None
    bq, gcs = get_clients(args.credentials)

    affected = find_affected(bq, since, until)
    names = sorted(affected["basename"].dropna().unique())
    print(f"Rows with a NULL in [{args.since}, {args.until or 'now'}): {len(affected)} ({len(names)} distinct PDFs)")
    if not names:
        return

    print("Indexing bucket...")
    blobs = index_blobs(gcs)
    print(f"  {len(blobs)} PDFs in gs://{GCS_BUCKET_NAME}/{GCS_PDF_PREFIX}/")

    df, missing, failed = re_extract(names, blobs)
    filled = df.dropna(subset=["llamante_naturaleza", "llamante_inicio"], how="all")

    print("\n--- summary ---")
    print(f"re-extracted:             {len(df)}")
    print(f"not found in bucket:      {len(missing)}")
    print(f"extraction errors:        {len(failed)}")
    print(f"naturaleza non-null:      {df['llamante_naturaleza'].notna().sum()}")
    print(f"inicio non-null:          {df['llamante_inicio'].notna().sum()}")
    print(f"still blank (genuine?):   {len(df) - len(filled)}")
    print("\nsample:")
    print(filled.head(10).to_string(index=False))
    blank = sorted(set(df["basename"]) - set(filled["basename"]))
    if args.blank_list and blank:
        Path(args.blank_list).write_text("\n".join(blank) + "\n")
        print(f"\nWrote {len(blank)} blank basenames to {args.blank_list}")
    for label, items in (("MISSING", missing), ("FAILED", failed)):
        if items:
            print(f"\n{label} (first 10):")
            print("\n".join(f"  {x}" for x in items[:10]))

    if not args.apply:
        print("\nDry run, nothing written. Re-run with --apply after taking a backup.")
        return
    if filled.empty:
        print("\nNothing to write.")
        return

    updated = apply_merge(bq, filled, since, until)
    print(f"\nMERGE updated {updated} rows in {TARGET}")


if __name__ == "__main__":
    main()
