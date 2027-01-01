"""scripts/shadow.py replaces the two functions wherever they are called."""
import importlib.util
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ANCHOR = datetime(2017, 6, 27, 13, 4)


@pytest.fixture(scope="module")
def shadow():
    spec = importlib.util.spec_from_file_location("shadow", ROOT / "scripts" / "shadow.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_original_beside_itself_differs_nowhere_and_every_call_site_is_reached(shadow):
    sites = Counter()
    rows = [("en", text, ANCHOR) for text in (
        "tomorrow at 8", "at 8", "dentist at 9, party on friday")]
    assert shadow.compare(rows, shadow.ORIGINALS, sites) == ([], 0)
    assert {site.rpartition(" ")[2] for site in sites} >= {
        "chronologia.extract.timespan._compose_with",
        "chronologia.extract.reading._read",
        "chronologia.extract.reading._read.<locals>.resolve",
        "chronologia.extract.nseries._timespans"}


def test_no_module_keeps_the_original_while_it_is_replaced(shadow):
    assert len(shadow.holders(shadow.ORIGINALS["_compose"])) == 1
    assert len(shadow.holders(shadow.ORIGINALS["_lone_spoken_hour"])) == 3
    with shadow.replaced(shadow.ORIGINALS, Counter()):
        assert [shadow.holders(f) for f in shadow.ORIGINALS.values()] == [[], []]
    assert len(shadow.holders(shadow.ORIGINALS["_lone_spoken_hour"])) == 3


def test_a_compose_that_reads_nothing_differs(shadow):
    given = {**shadow.ORIGINALS, "_compose": lambda *args, **kwargs: (None, set(), None)}
    differences, errors = shadow.compare([("en", "tomorrow at 8", ANCHOR)], given, Counter())
    assert errors == 0
    assert differences[0] == (
        "en", "2017-06-27T13:04:00", "tomorrow at 8", "extract_timespan",
        "2017-06-28T08:00:00/2017-06-28T08:01:00 |  | ", "none")


def test_a_lone_hour_that_stays_as_said_differs_in_each_reader(shadow):
    given = {**shadow.ORIGINALS, "_lone_spoken_hour": lambda res, *args: res}
    differences, _ = shadow.compare([("en", "at 8", ANCHOR)], given, Counter())
    assert [row[3] for row in differences] == [
        "extract_timespan", "extract_timespans", "extract_candidates"]


def test_a_compose_that_raises_is_an_error_and_a_difference(shadow):
    def broken(*args, **kwargs):
        raise KeyError("boom")

    differences, errors = shadow.compare(
        [("en", "tomorrow", ANCHOR)], {**shadow.ORIGINALS, "_compose": broken}, Counter())
    assert errors == len(differences) > 0
    assert differences[0][5] == "ERROR KeyError: 'boom'"


def test_stored_readings_are_the_other_side(shadow, tmp_path):
    rows = [("en", "tomorrow at 8", ANCHOR)]
    shadow.store(tmp_path / "dev.json", rows)
    stored = shadow.load_stored(tmp_path / "dev.json")
    assert shadow.compare(rows, shadow.ORIGINALS, Counter(), stored) == ([], 0)
    stored[rows[0]][0] = ["none", False]
    (found,), _ = shadow.compare(rows, shadow.ORIGINALS, Counter(), stored)
    assert found[3:5] == ("extract_timespan", "none")


def test_rows_come_from_tsv_and_json(shadow, tmp_path):
    (tmp_path / "de.tsv").write_text("text\tstart\nmorgen\t\n", encoding="utf-8")
    (tmp_path / "own.tsv").write_text(
        "lang\ttext\tanchor\npt\tamanhã\t2026-01-01T09:00:00\n", encoding="utf-8")
    (tmp_path / "all.json").write_text(json.dumps(
        [["en", "7", "today", []], {"lang": "ru", "text": "завтра"}]), encoding="utf-8")
    anchors = ["2017-06-27T13:04:00", "2017-06-27T22:00:00"]
    late = datetime(2017, 6, 27, 22)
    assert shadow.load(tmp_path / "de.tsv", anchors) == [
        ("de", "morgen", ANCHOR), ("de", "morgen", late)]
    assert shadow.load(tmp_path / "own.tsv", anchors) == [
        ("pt", "amanhã", datetime(2026, 1, 1, 9))]
    assert shadow.load(tmp_path / "all.json", anchors[:1]) == [
        ("en", "today", ANCHOR), ("ru", "завтра", ANCHOR)]


NINE, EVENING = "2026-06-02T09:00/2026-06-02T09:01", "2026-06-05T18:00/2026-06-05T21:00"


@pytest.mark.parametrize("expected, first, spans, right", [
    (NINE, NINE, {NINE}, True),
    (NINE, EVENING, {NINE}, False),
    (NINE, None, set(), False),
    ("none", None, set(), True),
    ("none", NINE, {NINE}, False),
    (f"{NINE} + {EVENING}", NINE, {NINE, EVENING}, True),
    (f"{NINE} + {EVENING}", NINE, {NINE}, False),
    (f"{NINE} + {EVENING}", EVENING, {NINE, EVENING}, False),
    (f"{NINE} + open", NINE, {NINE, EVENING}, True),
    (f"{NINE} + open", NINE, {EVENING}, True),
    (f"{NINE} + open", EVENING, {NINE}, False),
    (f"open + {NINE}", EVENING, {NINE, EVENING}, True),
    (f"open + {NINE}", EVENING, {EVENING}, False),
])
def test_a_case_is_right_when_each_settled_event_is_read(shadow, expected, first, spans, right):
    assert shadow._is_right(expected, (first, spans)) is right


def test_held_cases_are_counted_and_never_printed(shadow, tmp_path, capsys):
    path = tmp_path / "cases.tsv"
    path.write_text(
        "issue\tlang\ttext\tanchor\texpected\tsource\theld\tsecond\tcheck\tdev\n"
        "1\ten\ttomorrow at 9\t2026-06-01T09:00\tnone\tmade up\t0\t\tagree\t\n"
        "2\ten\tfriday at 9\t2026-06-01T09:00\tnone\tmade up\t1\t\tagree\t\n"
        "3\ten\tmonday at 9\t2026-06-01T09:00\topen\tmade up\t0\t\topen\t\n"
        "4\ten\ttwo hours\tnone\tDURATION:PT2H\tmade up\t0\t\tagree\t\n", encoding="utf-8")
    shadow.print_score(path, False, shadow.ORIGINALS, Counter())
    shown = capsys.readouterr()
    assert "tomorrow at 9" in shown.out and "friday at 9" not in shown.out + shown.err
    assert "cases 4, held False: 3, scored 1, skipped 2" in shown.err and "right 0" in shown.err
    shadow.print_score(path, True, shadow.ORIGINALS, Counter())
    shown = capsys.readouterr()
    assert shown.out == "" and "scored 1" in shown.err
    shadow.record(path)
    assert "right" not in capsys.readouterr().out
    assert [row["dev"] for row in shadow._load_cases(path)] == ["wrong", "wrong", "", ""]
