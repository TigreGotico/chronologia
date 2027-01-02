"""A day and its clock with a comma, a colon, brackets or a line break between them, in
the constraint core.  The expected times are written by hand."""
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import extract_timespan

ROWS = [line.split("\t") for line in Path(__file__).with_name(
    "constraints_punctuation_cases.tsv").read_text().splitlines()[1:]]


@pytest.mark.parametrize("lang, text, anchor, expected", [
    pytest.param(*row[1:5], marks=pytest.mark.xfail(strict=True, reason=row[5])
                 if "known:" in row[5] else ()) for row in ROWS])
def test_punctuation_between_a_day_and_its_clock(lang, text, anchor, expected):
    span = extract_timespan(text.replace("\\n", "\n"), lang,
                            datetime.fromisoformat(anchor)).span
    assert "/".join(at.isoformat()[:16] for at in (span.start, span.end)) == expected
