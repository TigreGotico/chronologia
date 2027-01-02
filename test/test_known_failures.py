"""Each sentence of ``known_failures.tsv`` and ``known_list_failures.tsv`` is a strict xfail that
names its open issue.

The change that repairs a reading makes the run red, and moves the row to a test of its own.
"""
import csv
from datetime import datetime, timezone
from pathlib import Path

import pytest

from chronologia import extract_recurrence, extract_timespan, extract_timespans

URL = "https://github.com/TigreGotico/chronologia/issues/"


def xfails(name):
    with open(Path(__file__).with_name(name), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader((line for line in f if not line.startswith("#")),
                                   delimiter="\t", quoting=csv.QUOTE_NONE))
    return [pytest.param(row, id=f"{row['lang']}-{row['text']}", marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason=f"{URL}{row['issue']}")) for row in rows]


def same(moment, expected):
    if "T" not in expected:
        return f"{moment:%Y-%m-%d}" == expected
    return moment == datetime.fromisoformat(expected)


@pytest.mark.parametrize("row", xfails("known_failures.tsv"))
def test_the_right_reading(row):
    found = extract_timespan(row["text"], row["lang"], datetime.fromisoformat(row["now"]))
    if row["start"] == "none":
        assert found is None
        return
    assert found
    assert same(found.span.start.datetime(), row["start"])
    assert not row["end"] or same(found.span.end.datetime(), row["end"])


@pytest.mark.parametrize("row", xfails("known_list_failures.tsv"))
def test_the_right_list(row):
    found = extract_timespans(row["text"], row["lang"], datetime.fromisoformat(row["now"]))
    starts = row["starts"].split(" ; ")
    assert len(found) == len(starts)
    assert all(same(mention.span.start.datetime(), start) for mention, start in zip(found, starts))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}2693")
@pytest.mark.parametrize("text, hour", [
    ("վաղը կեսօրից հետո ժամը 3-ին", 15),
    ("վաղը ժամը 9-ին կեսօրից առաջ", 9),
])
def test_an_armenian_case_ending_belongs_to_its_clock(text, hour):
    found = extract_timespan(text, "hy", datetime(2027, 9, 15, 9))
    assert found.span.start.datetime() == datetime(2027, 9, 16, hour)
    assert found.remainder == ""


TUESDAY, JUNE = datetime(2017, 6, 27, 13, 4), datetime(2026, 6, 10, 9)


@pytest.mark.parametrize("lang, now, text, start", [
    pytest.param(lang, now, text, start, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason=f"{URL}{issue}"))
    for issue, lang, now, text, start in [
        (2684, "az", TUESDAY, "Bu gün günorta saat üçdə müdirlə görüşü təyin etdim, unutma.",
         TUESDAY.replace(hour=15, minute=0)),
        (2684, "az", TUESDAY, "Həkimlə görüşü bu gün günorta saat üçə təyin etdim, gecikməsən yaxşı olar.",
         TUESDAY.replace(hour=15, minute=0)),
        (2684, "az", TUESDAY, "Kitabxanadakı şeir axşamı bu gün günorta saat üçdən altıya qədər davam edəcək.",
         TUESDAY.replace(hour=15, minute=0)),
    ]])
def test_the_list_has_one_time(lang, now, text, start):
    assert [found.span.start.datetime() for found in extract_timespans(text, lang, now)] == [start]


@pytest.mark.parametrize("lang, now, text, starts", [
    pytest.param(lang, now, text, starts, marks=pytest.mark.xfail(
        strict=True, raises=AssertionError, reason=f"{URL}{issue}"))
    for issue, lang, now, text, starts in [
        (2755, "en", JUNE, "until december every friday at 9:00",
         ["2026-06-12T09:00"]),
        (2755, "de", JUNE, "bis dezember jeden freitag um 9:00",
         ["2026-06-12T09:00"]),
        (2755, "id", JUNE, "sampai desember setiap jumat pukul 9.00",
         ["2026-06-12T09:00"]),
        (2755, "ms", JUNE, "sehingga disember setiap jumaat pukul 9.00",
         ["2026-06-12T09:00"]),
        (2755, "ga", JUNE, "go dtí Nollaig gach Aoine ag 9:00",
         ["2026-06-12T09:00"]),
        (2755, "ha", JUNE, "zuwa disamba kowace jummaʼa da ƙarfe 9:00",
         ["2026-06-12T09:00"]),
        (2755, "bn", JUNE, "ডিসেম্বর পর্যন্ত প্রতি শুক্রবার ৯টায়",
         ["2026-06-12T09:00"]),
        (2755, "is", JUNE, "fram í desember hvern föstudag klukkan 9",
         ["2026-06-12T09:00"]),
        (2755, "cy", JUNE, "tan fis rhagfyr bob dydd gwener am 9:00",
         ["2026-06-12T09:00"]),
        (2755, "eo", JUNE, "ĝis decembro ĉiun vendredon je la 9-a",
         ["2026-06-12T09:00"]),
        (2755, "mwr", JUNE, "दिसंबर ताई हर सुकरवार 9 बज्या",
         ["2026-06-12T09:00"]),
        (2755, "sw", JUNE, "hadi desemba kila ijumaa saa 9:00",
         ["2026-06-12"]),
        (2756, "fr", TUESDAY, "la nuit de samedi à dimanche",
         ["2017-07-02T00:00"]),
        (2756, "fr", TUESDAY, "nuit de samedi à dimanche",
         ["2017-07-02T00:00"]),
        (2757, "fr", TUESDAY, "le soir du 3 au 5 mai",
         ["2018-05-03T18:00"]),
        (2751, "es", JUNE, "quitar mi alarma de las ocho de la tarde y ponla a a las siete de la tarde",
         ["2026-06-10T20:00", "2026-06-10T19:00"]),
        (2755, "hi", JUNE, "दिसंबर तक हर शुक्रवार 9 बजे",
         ["2026-06-12T09:00"]),
        (2756, "fr", TUESDAY, "dans la nuit de samedi à dimanche",
         ["2017-07-02T00:00"]),
        (2756, "fr", TUESDAY, "la nuit de samedi prochain à dimanche",
         ["2017-07-02T00:00"]),
    ]])
def test_the_starts_of_the_list(lang, now, text, starts):
    found = extract_timespans(text, lang, now)
    assert len(found) == len(starts)
    assert all(same(mention.span.start.datetime(), start) for mention, start in zip(found, starts))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}2762")
def test_in_a_broadcast_is_no_clock():
    """Albanian "në" is "in" and "at". 21:00 CET is 20:00 UTC."""
    text = "Drejtori i ri do t'u flasë qytetarëve në një transmetim të drejtpërdrejtë që nis " \
           "në orën 21:00 CET, prandaj mos e humbisni."
    found = extract_timespan(text, "sq", TUESDAY)
    assert found.span.start_datetime == datetime(2017, 6, 27, 20, tzinfo=timezone.utc)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}2768")
def test_midnight_in_a_title_does_not_hide_the_clock():
    """"At 6" has no half of the day, so the morning and the evening are right."""
    found = extract_timespans("tomorrow at 6 midnight movie", "en", datetime(2027, 9, 15, 9))
    assert [mention.span.start.datetime() for mention in found] in (
        [datetime(2027, 9, 16, 6)], [datetime(2027, 9, 16, 18)])


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}2767")
@pytest.mark.parametrize("read, lang, text, remainder", [
    (extract_timespan, "de", "weck mich um 7:30 uhr", "weck mich"),
    (extract_recurrence, "de", "weck mich jeden montag um 7:30 uhr", "weck mich"),
    (extract_recurrence, "de", "weck mich jede nacht um 2:00 uhr", "weck mich"),
    (extract_timespan, "nl", "zet een wekker om 7:30 uur", "zet een wekker"),
    (extract_recurrence, "nl", "zet een wekker iedere dag om 7:00 uur", "zet een wekker"),
])
def test_the_word_for_o_clock_leaves_with_its_clock(read, lang, text, remainder):
    assert read(text, lang, JUNE).remainder == remainder


@pytest.mark.parametrize("lang, text", [
    ("da", "hver nat klokken 23 indtil december"),
    ("de", "jede nacht um 23 uhr bis dezember"),
    ("fy", "elke nacht om 23 oere oant desimber"),
    ("nb", "hver natt klokka 23 til desember"),
    ("nl", "elke nacht om 23 uur tot december"),
    ("nn", "kvar natt klokka 23 til desember"),
    ("sv", "varje natt klockan 23 till december"),
])
def test_the_end_of_a_nightly_rule_is_no_second_time(lang, text):
    """"Each night at 23 until december", #2715."""
    found = extract_timespans(text, lang, JUNE)
    assert [mention.span.start.datetime() for mention in found] == [datetime(2026, 6, 10, 23)]


def test_every_day_before_friday_is_a_rule():
    """``extract_timespan`` reads one wrong day here (#2675), and the rule is right."""
    found = extract_recurrence("every day before friday", "en", datetime(2026, 6, 1, 9))
    assert str(found.recurrence) == "FREQ=DAILY;UNTIL=20260605T000000"


@pytest.mark.parametrize("name", ["known_failures.tsv", "known_list_failures.tsv"])
def test_each_row_names_an_issue(name):
    rows = [param.values[0] for param in xfails(name)]
    assert all(row["issue"].isdigit() for row in rows)
    assert len({(row["lang"], row["now"], row["text"]) for row in rows}) == len(rows)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"{URL}2779")
def test_the_list_of_today_is_no_end_of_the_clock():
    text = "aggiungi chiamata di conferenza alle sedici ai miei promemoria di oggi"
    assert [found.span.end.datetime() for found in extract_timespans(text, "it", JUNE)] == [
        datetime(2026, 6, 10, 16, 1)]
