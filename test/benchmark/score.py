"""Load and score the chronologia-benchmark dataset from the Hugging Face Hub.

The dataset is LLM-written text. It is a regression set: a drop in its counts
shows a change in behaviour, and its counts are never a held-out accuracy
claim.

Outcomes: correct, wrong (a reading that is not the gold), none (no reading
where the gold has one), error (the reader raised). A gold with a remainder
also compares the leftover text: edge when one short word at the phrase edge
differs, else leftover or eaten. A time-zone gold compares UTC instants; a
naive reading is in the anchor zone. A no-date gold is correct when the reader
gives nothing and wrong when it gives a date. A mentions gold lists every date
that the sentence names: it is correct when the reader finds the same number
of dates and each one, in text order, is correct.
"""
import json
import signal
import threading
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from chronologia import (Reason, extract_duration, extract_recurrence,
                         extract_timespan, extract_timespans)

REPO_ID = "TigreGotico/chronologia-benchmark"
REVISION = "5ae0db28e7353e910871e35f7b51bbf3ce2387cb"
#: the reasons the consumers refuse: a weak reading counts as no reading
REFUSE = frozenset(Reason)
COLUMNS = ["id", "bench", "kind", "locale_missing", "lang", "text", "anchor", "gold"]

HERE = Path(__file__).parent
FLOORS = HERE / "floors.json"
OUTCOMES = ("correct", "wrong", "none", "eaten", "leftover", "edge", "error")
# A no-date row (gold none) where the reader gave a date. Counted next to the
# outcomes; it is a subset of wrong.
FALSE_DATE = "false_date"
# Ceilings that the gate compares. The other outcomes partition the rows, so a
# ceiling on them would block a fix that turns a wrong row into none.
CEILINGS = ("wrong", "error", FALSE_DATE)
# Per-language sum of the per-bench false_date ceilings.
NO_DATE = "no_date_false_dates"

# Per-locale bands from CLDR dayPeriods, one hour wider on both sides. A locale
# with no CLDR rules uses DEFAULT_BANDS.
BANDS = json.loads((HERE / "day_periods.json").read_text(encoding="utf-8"))["bands"]
DEFAULT_BANDS = {"morning": [5, 12], "afternoon": [12, 18], "evening": [18, 22]}


def load_rows():
    """All dataset rows at REVISION, with gold decoded from JSON.

    The dataset has one parquet file per language in data/.
    """
    import pyarrow.parquet as pq
    from huggingface_hub import snapshot_download

    root = Path(snapshot_download(REPO_ID, repo_type="dataset", revision=REVISION,
                                  allow_patterns="data/*.parquet"))
    rows = [r for f in sorted(root.glob("data/*.parquet")) for r in pq.read_table(f, columns=COLUMNS).to_pylist()]
    for r in rows:
        r["gold"] = r["gold"] and json.loads(r["gold"])
    return sorted(rows, key=lambda r: r["id"])


def seconds(d):
    # A relativedelta that names months or years has no length in seconds.
    if hasattr(d, "total_seconds"):
        return int(d.total_seconds())
    return -1 if d.months or d.years else int(d.days * 86400 + d.hours * 3600 + d.minutes * 60 + d.seconds)


def minute(a):
    return f"{a.year:04d}-{a.month:02d}-{a.day:02d}T{a.hour:02d}:{a.minute:02d}"


def norm(t):
    return " ".join(t.split()).strip(" ,.;:!?¡¿।॥")


def remainder_outcome(gold, rest):
    want, got = norm(gold["remainder"]).split(), norm(rest or "").split()
    if want == got:
        return "correct"
    extra, missing = [w for w in got if w not in want], [w for w in want if w not in got]
    if len(extra) + len(missing) == 1 and len((extra + missing)[0]) <= 3:
        return "edge"
    return "leftover" if len(got) > len(want) else "eaten"


def read(r):
    """The reading as a comparable value, or None for no reading."""
    a = datetime.fromisoformat(r["anchor"])
    k = r["kind"]
    if k == "duration":
        got = extract_duration(r["text"], r["lang"])
        return got and seconds(got.duration)
    if k == "span":
        got = extract_timespan(r["text"], r["lang"], a, refuse=REFUSE)
        return got and [minute(got.span.start), minute(got.span.end)]
    if k == "mentions":
        found = extract_timespans(r["text"], r["lang"], a, refuse=REFUSE)
        return [minute(m.span.start) for m in sorted(found, key=lambda m: m.char_span)]
    if k == "rrule":
        got = extract_recurrence(r["text"], r["lang"], a)
        return got and dict(p.split("=", 1) for p in str(got.recurrence).split(";"))
    got = extract_timespan(r["text"], r["lang"], a, refuse=REFUSE)
    if "remainder" in (r["gold"] or {}):
        return got and (minute(got.span.start), got.remainder)
    got = got and got.span.start
    if got and "utc" in (r["gold"] or {}):
        got = (got if got.tzinfo else got.replace(tzinfo=a.tzinfo)).astimezone(timezone.utc)
    return got and minute(got)


def in_band(lang, part, hour):
    lo, hi = BANDS.get(lang, BANDS.get(lang.split("-")[0], DEFAULT_BANDS)).get(part, DEFAULT_BANDS[part])
    return lo - 1 <= hour < hi + 1


def correct(gold, got, lang):
    if "mentions" in gold:
        return len(got) == len(gold["mentions"]) and all(
            correct(g, m, lang) for g, m in zip(gold["mentions"], got))
    if "span" in gold:
        return got == gold["span"]
    if "duration_s" in gold:
        return got == gold["duration_s"]
    if "rrule" in gold:
        return all(got.get(k) == v for k, v in gold["rrule"].items())
    if "utc" in gold:
        return got == gold["utc"]
    if "month" in gold:
        return got[:7] == gold["month"]
    if "daypart" in gold:
        # 00:00 never passes: a reader also gives it for a date with no part.
        return got[:10] == gold["date"] and got[11:] != "00:00" and in_band(lang, gold["daypart"], int(got[11:13]))
    if "date" in gold:
        return got[:10] == gold["date"]
    return got == gold["datetime"]


def _timeout(*_):
    raise TimeoutError()


def outcome(r):
    """One outcome from OUTCOMES for one row."""
    alarm = threading.current_thread() is threading.main_thread()
    try:
        if alarm:
            signal.signal(signal.SIGALRM, _timeout)
            signal.alarm(30)
        got = read(r)
    except Exception:
        return "error"
    finally:
        if alarm:
            signal.alarm(0)
    gold = r["gold"]
    if gold is None:
        return "correct" if got in (None, 0) else "wrong"
    if got in (None, 0, [], {}):
        return "none"
    if "remainder" in gold:
        return remainder_outcome(gold, got[1]) if correct(gold, got[0], r["lang"]) else "wrong"
    return "correct" if correct(gold, got, r["lang"]) else "wrong"


def score(rows):
    """{lang: Counter of outcomes} for rows."""
    counts = defaultdict(Counter)
    for r in rows:
        o = outcome(r)
        counts[r["lang"]][o] += 1
        if o == "wrong" and r["gold"] is None:
            counts[r["lang"]][FALSE_DATE] += 1
    return counts


def floor_row(c):
    """The floors.json entry for one Counter of outcomes."""
    return {o: c[o] for o in OUTCOMES + (FALSE_DATE,)}
