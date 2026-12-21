"""Download specific call-form PDFs from GCS into a local folder.

    uv run --active python warehouse/download_pdfs.py blank_pdfs/blanks.txt \
        --out blank_pdfs --credentials /path/to/credentials.json

LIST is a text file with one PDF basename per line. Where a basename exists in
several date folders, the newest one is downloaded (same rule as the backfill).
Already-downloaded files are skipped, so it is safe to re-run.
"""
import argparse
import os
import sys
from pathlib import Path

# Running `python warehouse/download_pdfs.py` only puts warehouse/ on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from warehouse.backfill_naturaleza_inicio import get_clients, index_blobs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("list_file", help="text file, one PDF basename per line")
    ap.add_argument("--out", default="blank_pdfs", help="destination folder (default: blank_pdfs)")
    ap.add_argument("--credentials", default=os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
                    help="service-account JSON (default: $GOOGLE_APPLICATION_CREDENTIALS, then ADC)")
    args = ap.parse_args()

    names = [n.strip() for n in Path(args.list_file).read_text().splitlines() if n.strip()]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    _, gcs = get_clients(args.credentials)
    blobs = index_blobs(gcs)

    done = skipped = 0
    missing = []
    for name in names:
        blob = blobs.get(name)
        if blob is None:
            missing.append(name)
            continue
        dest = out / name
        if dest.exists():
            skipped += 1
            continue
        blob.download_to_filename(str(dest))
        done += 1

    print(f"requested: {len(names)}  downloaded: {done}  already present: {skipped}  not in bucket: {len(missing)}")
    print(f"saved to {out.resolve()}")
    if missing:
        print("not found:", ", ".join(missing))


if __name__ == "__main__":
    main()
