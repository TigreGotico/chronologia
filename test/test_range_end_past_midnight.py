"""A range that starts in the evening and ends at a bare hour.

"from 11 pm to 6" ends at the first 6 o'clock after its start, as "from 11 pm to
6 am" does.  Two bare numbers ("from 22 to 2") can be a count.  An end that fits before midnight stays there.  A clock end takes in
its minute.  Anchor: Tuesday 27 June 2017, 13:04.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
MINUTE = timedelta(minutes=1)


def at(day, hour, minute=0):
    """An hour of June 2017, where day 31 is 1 July."""
    return datetime(2017, 6, 1, hour, minute) + timedelta(days=day - 1)


def ends(lang, text):
    found = extract_timespan(text, lang, ANCHOR)
    return found.span.start.datetime(), found.span.end.datetime(), found.remainder


#: language, a range in the evening, Friday, and a range with a word at each end
FRAMES = [
    ("ar", "من الساعة {} مساء إلى {}", "يوم الجمعة",
     "من الساعة 8 مساء إلى 9 صباحا"),
    ("en", "from {} pm to {}", "on friday",
     "from 8 in the evening to 9 in the morning"),
    ("de", "von {} Uhr abends bis {}", "am Freitag",
     "von 8 Uhr abends bis 9 Uhr morgens"),
    ("da", "fra klokken {} om aftenen til {}", "fredag",
     "fra klokken 8 om aftenen til 9 om morgenen"),
    ("nb", "fra klokka {} om kvelden til {}", "fredag",
     None),
    ("nn", "frå klokka {} om kvelden til {}", "fredag",
     None),
    ("sv", "från klockan {} på kvällen till {}", "på fredag",
     "från klockan 8 på kvällen till 9 på morgonen"),
    ("es", "de {} de la noche a {}", "el viernes",
     "de 8 de la noche a 9 de la mañana"),
    ("es", "de las {} de la noche a las {}", "el viernes",
     "de las 8 de la noche a las 9 de la mañana"),
    ("pt", "das {} da noite às {}", "na sexta-feira",
     "das 8 da noite às 9 da manhã"),
    ("gl", "das {} da noite ás {}", "o venres",
     "das 8 da noite ás 9 da mañá"),
    ("ca", "de les {} del vespre a les {}", "divendres",
     "de les 8 del vespre a les 9 del matí"),
    ("oc", "de las {} del ser a las {}", "divendres",
     "de las 8 del ser a las 9 del matin"),
    ("it", "dalle {} di sera alle {}", "venerdì",
     "dalle 8 di sera alle 9 di mattina"),
    ("ro", "de la {} seara la {}", "vineri",
     "de la 8 seara la 9 dimineața"),
    ("cs", "od {} večer do {}", "v pátek",
     "od 8 večer do 9 ráno"),
    ("sk", "od {} večer do {}", "v piatok",
     "od 8 večer do 9 ráno"),
    ("pl", "od {} wieczorem do {}", "w piątek",
     "od 8 wieczorem do 9 rano"),
    ("bg", "от {} вечерта до {}", "в петък",
     "от 8 вечерта до 9 сутринта"),
    ("hr", "od {} navečer do {}", "u petak",
     "od 8 navečer do 9 ujutro"),
    ("sr", "od {} uveče do {}", "u petak",
     "od 8 uveče do 9 ujutru"),
    ("sl", "od {} zvečer do {}", "v petek",
     "od 8 zvečer do 9 zjutraj"),
    ("sq", "nga ora {} e mbrëmjes deri në {}", "të premten",
     "nga ora 8 e mbrëmjes deri në 9 të mëngjesit"),
    ("he", "מ-{} בערב עד {}", "ביום שישי",
     "מ-8 בערב עד 9 בבוקר"),
    ("ms", "dari pukul {} malam hingga {}", "hari Jumaat",
     "dari pukul 8 malam hingga pukul 9 pagi"),
]


@pytest.mark.parametrize("a,b,start,end", [
    (11, 6, at(27, 23), at(28, 6)),
    (11, 2, at(27, 23), at(28, 2)),
    (11, 12, at(27, 23), at(28, 0)),
    (10, 11, at(27, 22), at(27, 23)),
])
@pytest.mark.parametrize("lang,text", [f[:2] for f in FRAMES])
def test_a_bare_end_is_the_next_one_after_the_start(lang, text, a, b, start, end):
    assert ends(lang, text.format(a, b)) == (start, end + MINUTE, "")


@pytest.mark.parametrize("lang,text,friday", [f[:3] for f in FRAMES])
def test_a_weekday_before_or_behind_is_the_day_of_the_start(lang, text, friday):
    clock = text.format(11, 6)
    night = (at(30, 23), at(31, 6) + MINUTE, "")
    assert ends(lang, f"{friday} {clock}") == night
    assert ends(lang, f"{clock} {friday}") == night


@pytest.mark.parametrize("lang,text", [(f[0], f[3]) for f in FRAMES if f[3]])
def test_an_end_with_its_own_word_keeps_it(lang, text):
    assert ends(lang, text) == (at(27, 20), at(28, 9) + MINUTE, "")


@pytest.mark.parametrize("text,start,end,remainder", [
    ("between 11 pm and 6", at(27, 23), at(28, 6), ""),
    ("11 pm to 6", at(27, 23), at(28, 6), ""),
    ("from 11 pm till 6", at(27, 23), at(28, 6), ""),
    ("from 22:00 to 6", at(27, 22), at(28, 6), ""),
    ("from 22:30 to 2", at(27, 22, 30), at(28, 2), ""),
    ("from half past 10 pm to 2", at(27, 22, 30), at(28, 2), ""),
    ("open from 5 pm to 1", at(27, 17), at(28, 1), "open"),
    ("the bar is open from 6 pm to 2", at(27, 18), at(28, 2), "the bar is open"),
    ("tomorrow from 11 pm to 6", at(28, 23), at(29, 6), ""),
    ("from 11 pm to 6 tomorrow", at(27, 23), at(28, 6), ""),
    ("from june 5 at 11 pm to 6", datetime(2018, 6, 5, 23), datetime(2018, 6, 6, 6), ""),
    ("from 6 pm to 6", at(27, 18), at(28, 6), ""),
    ("from 12 pm to 12", at(28, 12), at(29, 0), ""),
    # these ends fit on the day of the start
    ("from 9 to 5", at(28, 9), at(28, 17), ""),
    ("open from 9 to 5", at(28, 9), at(28, 17), "open"),
    ("from 11 to 6", at(28, 11), at(28, 18), ""),
    ("from 11 to 6 pm", at(28, 11), at(28, 18), ""),
    ("from 8 in the evening to 9", at(27, 20), at(27, 21), ""),
    ("from friday 11 pm to sunday at 6", at(30, 23), at(32, 6), ""),
])
def test_english(text, start, end, remainder):
    assert ends("en", text) == (start, end + MINUTE, remainder)


@pytest.mark.parametrize("lang,text", [
    ("en", "from 22:00 to 2"), ("en", "from 22 to 2 o'clock"),
    ("de", "von 22 Uhr bis 2"), ("de", "von 22 bis 2 Uhr"),
    ("fr", "de 22h à 2"), ("fr", "de 22 heures à 2 heures"),
    ("es", "de las 22 horas a las 2"), ("pt", "das 22h às 2h"),
    ("cs", "od 22 hodin do 2"), ("cs", "od 22 do 2 hodin"),
    ("it", "dalle ore 22 alle 2"), ("nl", "van 22 uur tot 2 uur"),
    ("sv", "från klockan 22 till 2"), ("ro", "de la ora 22 la 2"),
])
def test_one_sign_of_a_clock_is_enough(lang, text):
    assert ends(lang, text) == (at(27, 22), at(28, 2) + MINUTE, "")


@pytest.mark.parametrize("lang,text,start,end", [
    ("fr", "de hier 23h à 6", (21, 23), (22, 6)),
    ("en", "from last night to 6", (21, 21), (22, 6)),
    ("en", "it rained from last night to 6", (21, 21), (22, 6)),
    ("en", "from yesterday 11 pm to 6", (21, 23), (22, 6)),
    ("en", "from last friday night to 6", (20, 21), (21, 6)),
    ("en", "from november 5 2026 11 pm to 6", (5, 23), (6, 6)),
    ("en", "from friday 11 pm to 6", (27, 23), (28, 6)),
    ("en", "from 11 pm to 6 last friday", (20, 23), (21, 6)),
    ("de", "von gestern 11 Uhr abends bis 6", (21, 23), (22, 6)),
    ("sv", "från igår klockan 11 på kvällen till 6", (21, 23), (22, 6)),
    ("da", "fra i går klokken 11 om aftenen til 6", (21, 23), (22, 6)),
    ("cs", "od včera 11 večer do 6", (21, 23), (22, 6)),
    ("pl", "od wczoraj 11 wieczorem do 6", (21, 23), (22, 6)),
])
def test_a_start_in_the_past_ends_the_morning_after_it(lang, text, start, end):
    span = extract_timespan(text, lang, datetime(2026, 11, 22, 9)).span
    assert span.start.datetime() == datetime(2026, 11, *start)
    assert span.end.datetime() == datetime(2026, 11, *end) + MINUTE


def test_a_past_day_behind_the_end_is_not_moved():
    span = extract_timespan("from 11 pm to 6 yesterday", "en",
                            datetime(2026, 11, 22, 9)).span
    assert span.start.datetime() == datetime(2026, 11, 21, 23)


@pytest.mark.parametrize("lang,text", [
    ("es", "bajó de 22 a 2"), ("es", "el viernes de 22 a 2"),
    ("en", "the temperature fell from 22 to 2"), ("en", "open from 22 to 2"),
    ("en", "between 22 and 2"), ("sv", "från 22 till 2"),
    ("nb", "fra 22 til 2"), ("cs", "od 22 do 2"), ("pl", "od 22 do 2"),
    ("ca", "de 22 a 2"), ("ro", "de la 22 la 2"), ("it", "da 22 a 2"),
])
def test_two_bare_numbers_do_not_cross_midnight(lang, text):
    found = extract_timespan(text, lang, ANCHOR)
    assert found is None or found.span.end.datetime() != at(28, 2) + MINUTE


HOUR_WORD = pytest.mark.xfail(
    strict=True, raises=AssertionError,
    reason="https://github.com/TigreGotico/chronologia/issues/2168")


@pytest.mark.parametrize("lang,text", [
    ("nl", "van 11 uur 's avonds tot 6"),
    ("fy", "fan 11 oere jûns oant 6"),
    ("fi", "kello 11 illalla - 6"),
    pytest.param("id", "dari jam 11 malam sampai 6", marks=HOUR_WORD),
    pytest.param("fa", "از ساعت 11 شب تا 6", marks=HOUR_WORD),
])
def test_an_hour_word_in_the_start(lang, text):
    assert ends(lang, text) == (at(27, 23), at(28, 6) + MINUTE, "")
