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


def test_blank_form_t_1975():
    # lines from data/T-1975.pdf: labels present, no values for 7 and 8
    d = _parse(
        "1.Sexo 1 2.Edad 4 3.E. civil 4.Convive 5.Asiduidad",
        "6.Problema P   8         7.Naturaleza 8.Inicio",
        "9.Actitud ante el orientador 10.Presentación 11.Paralenguaje",
    )
    assert d["llamante_problema"] == "P 8"
    assert d["llamante_naturaleza"] is None
    assert d["llamante_inicio"] is None


def test_blank_form_v_723():
    # lines from data/v-723.pdf
    d = _parse(
        "(CAMBIAR) LLAMANTE HABITUAL:  Ficha Borrada",
        "6.Problema F   8         7.Naturaleza 8.Inicio",
        "9.Actitud ante el orientador 10.Presentación 11.Paralenguaje",
    )
    assert d["llamante_problema"] == "F 8"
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


def test_x_marks_in_naturaleza_and_inicio():
    # lines from 383-Z.pdf and 372-V.pdf: the form has an X instead of a number
    d = _parse("6.Problema D   10         7.Naturaleza X 8.Inicio X")
    assert d["llamante_problema"] == "D 10"
    assert d["llamante_naturaleza"] == "X"
    assert d["llamante_inicio"] == "X"

    d = _parse("6.Problema D   4         7.Naturaleza X 8.Inicio 0")
    assert d["llamante_naturaleza"] == "X"
    assert d["llamante_inicio"] == "0"


def test_blank_values_with_pf_problems_stay_none():
    # lines from 768-AC.pdf and 2030-AE.pdf: P/F problem listed, nothing for 7 and 8
    d = _parse("6.Problema A   3   A   35   P   4 7.Naturaleza 8.Inicio")
    assert d["llamante_problema"] == "A 3 A 35 P 4"
    assert d["llamante_naturaleza"] is None
    assert d["llamante_inicio"] is None
