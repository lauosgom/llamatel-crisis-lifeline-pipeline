from pathlib import Path

import pytest

from ingestion.extractor import _parse_lines, extract

SAMPLE_PDF = Path(__file__).parent.parent / "data" / "AK-971.pdf"


def _parse(*lines):
    return _parse_lines(list(lines), 1)


def test_problema_naturaleza_inicio_same_line():
    # line as reconstructed from data/AK-971.pdf
    d = _parse("6.Problema A   8         7.Naturaleza 3 8.Inicio 4")
    assert d["llamante_problema"] == "A 8"
    assert d["llamante_naturaleza"] == "3"
    assert d["llamante_inicio"] == "4"


def test_multi_digit_values():
    d = _parse("6.Problema B 12 7.Naturaleza 10 8.Inicio 11")
    assert d["llamante_naturaleza"] == "10"
    assert d["llamante_inicio"] == "11"


def test_missing_values_stay_none():
    d = _parse("6.Problema A 8 7.Naturaleza 8.Inicio")
    assert d["llamante_naturaleza"] is None
    assert d["llamante_inicio"] is None


@pytest.mark.xfail(
    reason="fields 7/8 on a different line than 6.Problema are not handled yet",
    strict=True,
)
def test_fields_split_across_lines():
    d = _parse("6.Problema A 8", "7.Naturaleza 3 8.Inicio 4")
    assert d["llamante_naturaleza"] == "3"
    assert d["llamante_inicio"] == "4"


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="sample PDF not present")
def test_extract_sample_pdf():
    row = extract(str(SAMPLE_PDF)).iloc[0]
    assert row["llamante_problema"] == "A 8"
    assert row["llamante_naturaleza"] == "3"
    assert row["llamante_inicio"] == "4"
