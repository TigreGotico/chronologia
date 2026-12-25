"""``spoken_date(at=True)`` and ``spoken_date_time``.

The expected texts are written by hand from the sources that the "at date:"
line of each chronologia/locale/<lang>/spoken.json quotes.
"""
from datetime import date

import pytest

from chronologia.spoken import (UnsupportedForm, spoken_date,
                                spoken_date_time)

FRIDAY = {"day": 5, "month": 6, "year": 2026, "weekday": 4}
MORNING = {"clock": "12h", "style": "phrase", "period": True}

# Friday; Friday 5 June 2026; the fifth; 5 June; June; June 2026; 2026.
SHAPES = ({"weekday": 4}, FRIDAY, {"day": 5}, {"day": 5, "month": 6},
          {"month": 6}, {"month": 6, "year": 2026}, {"year": 2026})
DATES = {
    "pt": ["na sexta-feira", None, "no dia cinco", "no dia cinco de junho",
           "em junho", "em junho de dois mil e vinte e seis",
           "em dois mil e vinte e seis"],
    "it": ["venerdì", "venerdì cinque giugno duemilaventisei", "il cinque",
           "il cinque giugno", "in giugno", "nel giugno duemilaventisei",
           "nel duemilaventisei"],
    "es": ["el viernes", "el viernes cinco de junio de dos mil veintiséis",
           "el cinco", "el cinco de junio", "en junio",
           "en junio de dos mil veintiséis", "en dos mil veintiséis"],
    "ca": ["divendres", "el divendres cinc de juny de dos mil vint-i-sis",
           "el dia cinc", "el dia cinc de juny", "al juny", None,
           "l'any dos mil vint-i-sis"],
    "gl": ["o venres", "o venres cinco de xuño de dous mil vinte e seis",
           "o día cinco", "o día cinco de xuño", "en xuño", None,
           "en dous mil vinte e seis"],
    "fr": ["vendredi", "le vendredi cinq juin deux mille vingt-six",
           "le cinq", "le cinq juin", "en juin", "en juin deux mille vingt-six",
           "en deux mille vingt-six"],
    "de": ["am Freitag",
           "am Freitag, dem fünften Juni zweitausendsechsundzwanzig", None,
           "am fünften Juni", "im Juni", "im Juni zweitausendsechsundzwanzig",
           "im Jahr zweitausendsechsundzwanzig"],
    "nl": ["op vrijdag", "op vrijdag vijf juni tweeduizend zesentwintig",
           None, "op vijf juni", "in juni", "in juni tweeduizend zesentwintig",
           "in tweeduizend zesentwintig"],
    "en": ["on Friday", "on Friday, June fifth twenty twenty-six",
           "on the fifth", "on June fifth", "in June",
           "in June twenty twenty-six", "in twenty twenty-six"],
    "da": ["på fredag", "fredag den femte juni to tusind og seksogtyve", None,
           "den femte juni", "i juni", "i juni to tusind og seksogtyve",
           "i to tusind og seksogtyve"],
}


@pytest.mark.parametrize("tag", DATES)
def test_the_shapes_of_a_date(tag):
    found = []
    for fields in SHAPES:
        try:
            found.append(spoken_date(tag, at=True, **fields))
        except UnsupportedForm:
            found.append(None)
    assert found == DATES[tag]


@pytest.mark.parametrize("tag,fields,expected", [
    ("pt", {"weekday": 5}, "no sábado"),
    ("pt", {"weekday": 6}, "no domingo"),
    ("pt", {"weekday": 0}, "na segunda-feira"),
    ("pt", {"day": 1, "month": 5}, "no dia primeiro de maio"),
    ("it", {"day": 8, "month": 9}, "l'otto settembre"),
    ("it", {"day": 11}, "l'undici"),
    ("it", {"day": 1, "month": 5}, "il primo maggio"),
    ("ca", {"month": 10}, "a l'octubre"),
    ("de", {"day": 1, "month": 4}, "am ersten April"),
    ("da", {"day": 1, "month": 7}, "den første juli"),
])
def test_the_form_follows_the_first_field(tag, fields, expected):
    assert spoken_date(tag, at=True, **fields) == expected


@pytest.mark.parametrize("tag,word", [
    ("pt", "amanhã"), ("it", "domani"), ("es", "mañana"), ("de", "morgen"),
    ("da", "i morgen"), ("en", "tomorrow"),
])
def test_a_day_word_has_no_preposition(tag, word):
    assert spoken_date(tag, at=True, now=date(2026, 6, 4), **FRIDAY) == word


NINE = [
    ("pt", "sexta-feira às nove da manhã", "na sexta-feira às nove da manhã",
     "amanhã às nove da manhã"),
    ("it", "venerdì alle nove di mattina", "venerdì alle nove di mattina",
     "domani alle nove di mattina"),
    ("es", "viernes a las nueve de la mañana",
     "el viernes a las nueve de la mañana",
     "mañana a las nueve de la mañana"),
    ("ca", "divendres a les nou del matí", "divendres a les nou del matí",
     "demà a les nou del matí"),
    ("gl", "venres ás nove da mañá", "o venres ás nove da mañá",
     "mañá ás nove da mañá"),
    ("fr", "vendredi à neuf heures du matin",
     "vendredi à neuf heures du matin", "demain à neuf heures du matin"),
    ("de", "Freitag um neun Uhr morgens", "am Freitag um neun Uhr morgens",
     "morgen um neun Uhr morgens"),
    ("nl", "vrijdag om negen uur 's ochtends",
     "op vrijdag om negen uur 's ochtends",
     "morgen om negen uur 's ochtends"),
    ("en", "Friday at nine o'clock in the morning",
     "on Friday at nine o'clock in the morning",
     "tomorrow at nine o'clock in the morning"),
    ("da", "fredag klokken ni om morgenen",
     "på fredag klokken ni om morgenen", "i morgen klokken ni om morgenen"),
]


@pytest.mark.parametrize("tag,plain,with_at,day_word", NINE)
def test_a_date_with_a_time(tag, plain, with_at, day_word):
    assert [spoken_date_time(tag, 9, weekday=4, **MORNING),
            spoken_date_time(tag, 9, weekday=4, at=True, **MORNING),
            spoken_date_time(tag, 9, at=True, now=date(2026, 6, 4), **FRIDAY,
                             **MORNING)] == [plain, with_at, day_word]


@pytest.mark.parametrize("tag,expected", [
    ("fr", "le vendredi cinq juin, à dix-neuf heures"),
    ("de", "am Freitag, dem fünften Juni, um neunzehn Uhr"),
    ("gl", "o venres cinco de xuño, ás dezanove horas"),
    ("da", "fredag den femte juni klokken nitten"),
    ("it", "venerdì cinque giugno alle diciannove"),
])
def test_the_text_between_a_full_date_and_a_time(tag, expected):
    assert spoken_date_time(tag, 19, day=5, month=6, weekday=4,
                            at=True) == expected


@pytest.mark.parametrize("options", [
    {"standalone": True}, {"case": "dative"}, {"declension": "weak"}])
def test_at_excludes_the_other_forms(options):
    with pytest.raises(ValueError, match="at takes no"):
        spoken_date("de", day=5, month=6, at=True, **options)


def test_a_language_with_no_source():
    with pytest.raises(UnsupportedForm, match="at=True"):
        spoken_date("ro", weekday=4, at=True)
    with pytest.raises(UnsupportedForm, match="date and time"):
        spoken_date_time("ro", 9, weekday=4)


@pytest.mark.parametrize("fields", [{"month": 6}, {"year": 2026}])
def test_a_time_needs_a_day(fields):
    with pytest.raises(ValueError, match="needs a weekday or a day"):
        spoken_date_time("en", 9, **fields)
