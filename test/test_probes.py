"""Hand probes collected from reviews, one TSV per language in test/probes/.

Columns: text, anchor (ISO with offset), expected, kind, source.
`expected` is "none" for no reading, else the start of the span. A date or
month alone matches by prefix. Values with a time compare as datetimes; aware
values compare as instants. Must-stay rows are dev snapshots, so their expected
value can be "none" when dev gave no reading.
"""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from chronologia import AstroDate, Reason, extract_timespan

PROBES = Path(__file__).parent / "probes"

#: language, text -> issue (or "no issue: <group>") for rows that fail today
KNOWN = {}
for line in (PROBES / "xfail.txt").read_text(encoding="utf8").splitlines():
    lang, text, reason = line.split("\t")
    KNOWN[lang, text] = reason


def load():
    rows = []
    keys = set()
    for path in sorted(PROBES.glob("*.tsv")):
        with path.open(encoding="utf8", newline="") as f:
            for n, row in enumerate(csv.DictReader(f, delimiter="\t",
                                                   quoting=csv.QUOTE_NONE), 2):
                keys.add((path.stem, row["text"]))
                rows.append(pytest.param(
                    path.stem, row, id=f"{path.stem}:{n}"))
    orphans = set(KNOWN) - keys
    assert not orphans, f"xfail.txt names no probe row: {sorted(orphans)}"
    return rows


def assert_start(start, expected):
    """Check a span start against a probe's expected value."""
    if "T" not in expected:
        assert start.isoformat().startswith(expected), (
            f"{start.isoformat()} does not start with {expected}")
        return
    wanted = datetime.fromisoformat(expected)
    actual = start.datetime()
    assert actual is not None, f"{start.isoformat()} is outside datetime range"
    if wanted.utcoffset() is not None:
        assert actual.utcoffset() is not None, (
            f"expected aware {expected}, got naive {start.isoformat()}")
    assert actual == wanted, f"{start.isoformat()} != {expected}"


@pytest.mark.parametrize("lang, row", load())
def test_probe(lang, row, request):
    reason = KNOWN.get((lang, row["text"]))
    if reason:
        request.applymarker(pytest.mark.xfail(strict=True, reason=reason))
    anchor = datetime.fromisoformat(row["anchor"])
    got = extract_timespan(row["text"], lang=lang, anchor=anchor,
                           refuse=frozenset(Reason))
    expected = row["expected"]
    if expected == "none":
        assert got is None, row["kind"]
    else:
        assert got is not None, row["kind"]
        assert_start(got.span.start, expected)


def test_aware_values_compare_as_instants():
    start = AstroDate(2017, 6, 27, 20, 0,
                      tzinfo=timezone(timedelta(hours=1)))
    assert_start(start, "2017-06-27T19:00+00:00")


def test_aware_expected_rejects_naive_start():
    with pytest.raises(AssertionError, match="got naive"):
        assert_start(AstroDate(2017, 6, 27, 19, 0),
                     "2017-06-27T19:00+00:00")


def test_naive_expected_rejects_aware_start():
    start = AstroDate(2017, 6, 27, 19, 0, tzinfo=timezone.utc)
    with pytest.raises(AssertionError):
        assert_start(start, "2017-06-27T19:00")


def test_time_values_compare_as_datetimes():
    assert_start(AstroDate(2017, 6, 27, 8, 15), "2017-06-27T08:15")
    with pytest.raises(AssertionError):
        assert_start(AstroDate(2017, 6, 27, 8, 15, 1), "2017-06-27T08:15")


def test_date_and_month_values_keep_prefix_matching():
    assert_start(AstroDate(2017, 6, 28), "2017-06-28")
    assert_start(AstroDate(2018, 2, 1), "2018-02")
