"""08 — When a phrase is ambiguous: ranked candidates.

Run it with::

    python examples/08_confidence.py

Human dates are often ambiguous. "Spring 2025" could mean the season, or it
could be read as just the year. Rather than silently pick one,
``extract_candidates`` returns *all* the readings it found. The first one is
the reading ``extract_timespan`` selects; the others follow by
**confidence** — a score from 0 to 1 that ranks readings by how often their
kind of reading is right.

Each ``Candidate`` carries:

* ``span`` — the stretch of time this reading resolves to;
* ``confidence`` — the 0-to-1 score;
* ``construction`` — the *kind* of reading (a ``season_ref``, a ``year_ref``…);
* ``remainder`` — words the reading did not consume.
"""
from datetime import datetime

from chronologia import extract_candidates

anchor = datetime(2024, 1, 1)

candidates = extract_candidates("spring 2025", "en", anchor, limit=5)
print("Readings of 'spring 2025', selected reading first:\n")
for c in candidates:
    print(f"  {c.confidence:.2f}  {c.construction:12}  "
          f"{c.span.start_datetime.date()} -> {c.span.end_datetime.date()}")

# There is more than one reading; after the selected one, they come back
# sorted high-to-low.
assert len(candidates) >= 2
scores = [c.confidence for c in candidates[1:]]
assert scores == sorted(scores, reverse=True)

# The selected reading is the season, a spring and not a whole year.  Its
# confidence is low: season readings are rarely right on the date benches.
best = candidates[0]
print(f"\nSelected reading: {best.construction} at {best.confidence:.2f}")
assert best.construction == "season_ref"

print("\nOK — ambiguity surfaced and ranked, never silently resolved.")
