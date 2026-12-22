"""Danish «dagens» + a day-bound noun reads today, and yields to any other reading."""
from datetime import datetime

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 9, 0)


def span(text):
    got = extract_timespan(text, "da", ANCHOR)
    return got and (got.span.start.isoformat()[:16], got.span.end.isoformat()[:16])


@pytest.mark.parametrize("text, start, end", [
    ("Dagens ret er stegt flæsk med persillesovs.", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("Har du læst dagens avis?", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("Dagens møde er aflyst.", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("Dagens frokost var god, så jeg tager en portion mere.", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens middag i går var god", "2017-06-26T00:00", "2017-06-27T00:00"),
    ("dagens frokost den 3. juli", "2017-07-03T00:00", "2017-07-04T00:00"),
    ("dagens møde kl. 14 i morgen", "2017-06-28T14:00", "2017-06-28T14:01"),
    ("Dagens Nyheder er en avis fra 1868", "1868-01-01T00:00", "1869-01-01T00:00"),
    ("dagens møde er flyttet til næste uge", "2017-07-03T00:00", "2017-07-10T00:00"),
    ("dagens møde er i lokale 3", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens tilbud: 2 for 1", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens avis side 12", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens frokost er til 4 personer", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens ret koster 89 kr", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens ret koster otteogfirs kroner", "2017-06-27T00:00", "2017-06-28T00:00"),
    ("dagens møde kl. 9 til 11", "2017-06-27T09:00", "2017-06-27T11:01"),
    ("fra dagens møde til fredag", "2017-06-30T00:00", "2017-07-01T00:00"),
    ("dagens møde til kl. 16", "2017-06-27T16:00", "2017-06-27T16:01"),
    ("Jeg skal hente min søster i lufthavnen i morgen tidlig, så jeg må nok gå tidligt i seng i aften.",
     "2017-06-28T05:00", "2017-06-28T10:00"),
])
def test_reads(text, start, end):
    assert span(text) == (start, end)


@pytest.mark.parametrize("text", [
    "Det tåler ikke dagens lys.",
    "I dagens løb skiftede vejret flere gange.",
    "Dagens Danmark er et andet land end før.",
    "Søndagens ret var bedre.",
])
def test_no_date(text):
    assert span(text) is None
