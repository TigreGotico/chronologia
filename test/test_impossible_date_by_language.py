"""A date that does not exist refuses in each language with an "of" word.

June has 30 days, February has at most 29, and no month has a week 0, so no
sentence here has an answer: the month alone would be a wrong one.  be, fa and
ja read the month alone from this word order, so they have no row.
"""
from datetime import datetime

import pytest

from chronologia import extract_timespan
from chronologia.extract.matcher import ConstructionMatcher

A = datetime(2017, 6, 27, 13, 4)

NO_SUCH_DATE = {
    "an": ["31 de chunyo", "30 de febrero", "0 semana de chunyo"],
    "ar": ["31 من يونيو", "30 من فبراير", "0 أسبوع من يونيو"],
    "ast": ["31 de xunu", "30 de febreru"],
    "bg": ["31 в юни", "30 в февруари"],
    "ca": ["31 de juny", "30 de febrer"],
    "cs": ["31 v červen", "30 v únor"],
    "cy": ["31 o mehefin", "30 o chwefror", "0 wythnos o mehefin"],
    "da": ["31 af juni", "30 af februar", "0 uge af juni"],
    "de": ["31 des juni", "30 des februar", "0 woche des juni"],
    "el": ["31 του ιούνιος", "30 του φεβρουάριος", "0 εβδομάδα του ιούνιος"],
    "en": ["31 of june", "30 of february"],
    "eo": ["31 de junio", "30 de februaro", "0 semajno de junio"],
    "es": ["31 de junio", "30 de febrero"],
    "eu": ["31 -ko ekaina", "30 -ko otsaila", "0 aste -ko ekaina"],
    "fr": ["31 de juin", "30 de février"],
    "fy": ["31 fan juny", "30 fan febrewaris", "0 wike fan juny"],
    "gl": ["31 de xuño", "30 de febreiro"],
    "ha": ["31 na yuni", "30 na faburairu", "0 mako na yuni"],
    "he": ["31 של יוני", "30 של פברואר", "0 שבוע של יוני"],
    "hi": ["31 का जून", "30 का फ़रवरी", "0 हफ़्ता का जून"],
    "hr": ["31 u lipanj", "30 u veljača"],
    "hu": ["31 -i június", "30 -i február", "0 hét -i június"],
    "it": ["31 di giugno", "30 di febbraio"],
    "kab": ["31 n yunyu", "30 n fuṛar", "0 amalas n yunyu"],
    "mk": ["31 на јуни", "30 на февруари", "0 седмица на јуни"],
    "mt": ["31 ta' ġunju", "30 ta' frar", "0 ġimgħa ta' ġunju"],
    "mwl": ["31 de júnio", "30 de febreiro", "0 sumana de júnio"],
    "mwr": ["31 रा जून", "30 रा फरवरी", "0 हफ्तौ रा जून"],
    "nb": ["31 av juni", "30 av februar", "0 uke av juni"],
    "nl": ["31 van juni", "30 van februari", "0 week van juni"],
    "nn": ["31 av juni", "30 av februar", "0 veke av juni"],
    "oc": ["31 de junh", "30 de febrièr"],
    "pl": ["31 w czerwiec", "30 w luty"],
    "pt": ["31 de junho", "30 de fevereiro"],
    "ro": ["31 din iunie", "30 din februarie"],
    "ru": ["31 в июнь", "30 в февраль"],
    "sk": ["31 v jún", "30 v február"],
    "sl": ["31 v junij", "30 v februar"],
    "sr": ["31 u jun", "30 u februar", "0 sedmica u jun"],
    "sv": ["31 av juni", "30 av februari", "0 vecka av juni"],
    "uk": ["31 у червень", "30 у лютий"],
}

THIRTIETH_OF_JUNE = {
    "an": "30 de chunyo",
    "ar": "30 من يونيو",
    "ast": "30 de xunu",
    "bg": "30 в юни",
    "ca": "30 de juny",
    "cs": "30 v červen",
    "cy": "30 o mehefin",
    "da": "30 af juni",
    "de": "30 des juni",
    "el": "30 του ιούνιος",
    "en": "30 of june",
    "eo": "30 de junio",
    "es": "30 de junio",
    "eu": "30 -ko ekaina",
    "fr": "30 de juin",
    "fy": "30 fan juny",
    "gl": "30 de xuño",
    "he": "30 של יוני",
    "hr": "30 u lipanj",
    "it": "30 di giugno",
    "kab": "30 n yunyu",
    "mk": "30 на јуни",
    "mt": "30 ta' ġunju",
    "mwl": "30 de júnio",
    "nb": "30 av juni",
    "nl": "30 van juni",
    "nn": "30 av juni",
    "oc": "30 de junh",
    "pl": "30 w czerwiec",
    "pt": "30 de junho",
    "ro": "30 din iunie",
    "ru": "30 в июнь",
    "sk": "30 v jún",
    "sl": "30 v junij",
    "sr": "30 u jun",
    "sv": "30 av juni",
    "uk": "30 у червень",
}


@pytest.mark.parametrize("lang,text", [
    (lang, text) for lang, texts in NO_SUCH_DATE.items() for text in texts])
def test_no_such_date_refuses(lang, text):
    assert extract_timespan(text, lang, A) is None


@pytest.mark.parametrize("lang,text", THIRTIETH_OF_JUNE.items())
def test_the_last_day_of_june_reads(lang, text):
    span = extract_timespan(text, lang, A).span
    assert (span.start.month, span.start.day) == (6, 30)


@pytest.mark.parametrize("text,runs", [
    ("tomorrow", 1),
    ("the meeting is on 3 july 2018", 1),
    ("book a table for 4 tomorrow", 1),
    # "0th" has no slot, and "june" is the winner: the reading at "weekend"
    # shows that the number is lost
    ("the 0th weekend of june", 2),
])
def test_matcher_runs(monkeypatch, text, runs):
    seen = []
    match = ConstructionMatcher.match

    def counting(self, tokens, *args, **kwargs):
        seen.append(len(tokens))
        return match(self, tokens, *args, **kwargs)

    monkeypatch.setattr(ConstructionMatcher, "match", counting)
    extract_timespan(text, "en", A)
    assert len(seen) == runs
