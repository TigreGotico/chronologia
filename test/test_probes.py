"""Hand probes collected from reviews, one TSV per language in test/probes/.

Columns: text, anchor (ISO with offset), expected, kind, source.
`expected` is "none" for no reading, else the start of the span. A date or
month alone matches by prefix; a "+00:00" suffix marks UTC wall time, which
is what a span gives for an aware anchor.
"""
import csv
from datetime import datetime
from pathlib import Path

import pytest

from chronologia import extract_timespan

PROBES = Path(__file__).parent / "probes"

#: language, text -> issue (or "no issue: <group>") for rows that fail today
KNOWN = {}
for line in (PROBES / "xfail.txt").read_text(encoding="utf8").splitlines():
    lang, text, reason = line.split("\t")
    KNOWN[lang, text] = reason


def load():
    rows = []
    for path in sorted(PROBES.glob("*.tsv")):
        with path.open(encoding="utf8", newline="") as f:
            for n, row in enumerate(csv.DictReader(f, delimiter="\t",
                                                   quoting=csv.QUOTE_NONE), 2):
                rows.append(pytest.param(
                    path.stem, row, id=f"{path.stem}:{n}"))
    return rows


@pytest.mark.parametrize("lang, row", load())
def test_probe(lang, row, request):
    reason = KNOWN.get((lang, row["text"]))
    if reason:
        request.applymarker(pytest.mark.xfail(strict=True, reason=reason))
    anchor = datetime.fromisoformat(row["anchor"])
    got = extract_timespan(row["text"], lang=lang, anchor=anchor)
    expected = row["expected"].removesuffix("+00:00")
    if expected == "none":
        assert got is None, row["kind"]
    else:
        assert got is not None, row["kind"]
        assert got.span.start.isoformat().startswith(expected)
