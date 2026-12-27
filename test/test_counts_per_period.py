"""A count per month or year beside a weekday is not a rule for every week.

RFC 5545 has no part for "twice a month", so such a text gives no rule.  A count
before the weekday governs its clause.  A count after the weekday belongs to the word
that separates the two.
"""
from datetime import datetime

import pytest

from chronologia import extract_recurrence

# a Tuesday
ANCHOR = datetime(2017, 6, 27, 13, 4)


def rule(text, lang):
    found = extract_recurrence(text, lang, ANCHOR)
    return found and (found[0].to_string(), found[1])


@pytest.mark.parametrize("text, lang", [
    ("twice a month on mondays", "en"), ("twice a year on mondays", "en"),
    ("three times a year on fridays at 9", "en"), ("four times per month on mondays", "en"),
    ("on mondays twice a month", "en"), ("on mondays, twice a month", "en"),
    ("on mondays at 9 twice a month", "en"), ("twice a month at 9 on mondays", "en"),
    ("on mondays three times a year", "en"), ("on mondays a few times a year", "en"),
    ("at 9 on mondays, twice a month", "en"),
    ("several times a month on saturdays and sundays", "en"),
    ("montags und donnerstags zweimal im Monat", "de"),
    ("pazartesi günleri saat 9'da ayda iki kez", "tr"),
    # an interval counts from any place in the text
    ("kahden viikon välein siivotaan tiistaisin", "fi"),
    ("Einmal im Monat gehe ich montags schwimmen", "de"),
    ("twice a month i go swimming on mondays", "en"),
    ("dos veces al mes voy a nadar los lunes", "es"),
    ("раз в месяц я хожу в бассейн по понедельникам", "ru"),
    ("montags einmal im Monat", "de"), ("maanantaisin kerran kuussa", "fi"),
    ("hétfőnként egyszer egy hónapban", "hu"), ("esmaspäeviti kaks korda kuus", "et"),
    ("tiistaisin kahden viikon välein", "fi"), ("по средам два раза в месяц", "ru"),
    ("по вторникам в 9 утра раз в месяц", "ru"), ("щопонеділка раз на місяць", "uk"),
    ("una vez al mes los lunes", "es"), ("dos veces al mes los lunes", "es"),
    ("dos veces al año los lunes a las 9", "es"), ("los lunes una vez por mes", "es"),
    ("duas vezes por mês às segundas-feiras", "pt"), ("duas vezes ao mês às segundas", "pt"),
    ("duas vezes por ano às segundas", "pt-BR"),
    ("deux fois par mois le lundi", "fr"), ("deux fois par an le lundi à 9 heures", "fr"),
    ("les lundis une fois par mois", "fr"),
    ("twee keer per maand op maandag", "nl"), ("tweemaal per jaar op maandag", "nl"),
    ("jednou za měsíc v pondělí", "cs"),
    ("to gange om året om mandagen kl 9", "da"),
    ("yılda iki kez pazartesi günleri", "tr"), ("ayda bir pazartesi günleri", "tr"),
])
def test_a_count_per_month_or_year_gives_no_rule(text, lang):
    assert rule(text, lang) is None


@pytest.mark.parametrize("text, lang, expected", [
    ("twice a week on mondays and fridays", "en", ("FREQ=WEEKLY;BYDAY=MO,FR", "")),
    ("once a month on mondays", "en", ("FREQ=MONTHLY", "on mondays")),
    ("uma vez por mês às segundas", "pt", ("FREQ=MONTHLY", "às segundas")),
    ("on mondays at 9", "en", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "")),
    ("pazartesi günleri saat 9'da", "tr", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "")),
    ("los lunes a las 9", "es", ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "")),
])
def test_a_count_per_week_or_no_count_keeps_the_rule(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang, expected", [
    ("on mondays i pay the rent twice a month", "en",
     ("FREQ=WEEKLY;BYDAY=MO", "i pay the rent twice a month")),
    ("on sundays at 10 call grandma, she visits three times a year", "en",
     ("FREQ=WEEKLY;BYDAY=SU;BYHOUR=10", "call grandma, she visits three times a year")),
    ("pay the rent twice a month and remind me on mondays", "en",
     ("FREQ=WEEKLY;BYDAY=MO", "pay the rent twice a month and remind me")),
    ("Miete einmal im Monat zahlen, montags schwimmen", "de",
     ("FREQ=WEEKLY;BYDAY=MO", "Miete einmal im Monat zahlen schwimmen")),
    ("we pay twice a month. on mondays we swim", "en",
     ("FREQ=WEEKLY;BYDAY=MO", "we pay twice a month we swim")),
    ("los lunes a las 9 pagar dos veces al mes", "es",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "pagar dos veces al mes")),
    ("напоминай по вторникам в 9 платить раз в месяц", "ru",
     ("FREQ=WEEKLY;BYDAY=TU;BYHOUR=9", "напоминай платить раз в месяц")),
    ("montags und donnerstags Training, 30 Euro pro Monat", "de",
     ("FREQ=WEEKLY;BYDAY=MO,TH", "Training, 30 Euro pro Monat")),
])
def test_a_count_of_another_word_keeps_the_rule(text, lang, expected):
    assert rule(text, lang) == expected


@pytest.mark.parametrize("text, lang", [
    ("todos los lunes una vez al mes", "es"), ("chaque lundi deux fois par mois", "fr"),
    ("каждый понедельник раз в месяц", "ru"),
])
def test_a_weekday_after_every_keeps_the_rule(text, lang):
    assert rule(text, lang)[0] == "FREQ=WEEKLY;BYDAY=MO"


@pytest.mark.parametrize("text, expected", [
    ("every monday i pay the rent twice a month",
     ("FREQ=WEEKLY;BYDAY=MO", "i pay the rent twice a month")),
    ("every monday at 9 i pay the rent twice a month",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "i pay the rent twice a month")),
    ("every weekday i brush my teeth twice a day",
     ("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", "i brush my teeth twice a day")),
    ("every other monday i pay the rent twice a month",
     ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO", "i pay the rent twice a month")),
    ("every 3 days water the plants twice",
     ("FREQ=DAILY;INTERVAL=3", "water the plants twice")),
    ("every year on july 4 we meet twice",
     ("FREQ=YEARLY;BYMONTH=7;BYMONTHDAY=4", "we meet twice")),
    ("backup daily at 3 and restart twice a week",
     ("FREQ=DAILY;BYHOUR=3", "backup and restart twice a week")),
    # "and", a comma or the end of a sentence ends the clause of the count
    ("pay the rent twice a month and call mom every monday",
     ("FREQ=WEEKLY;BYDAY=MO", "pay the rent twice a month and call mom")),
    ("pay the rent twice a month, call mom every monday at 9",
     ("FREQ=WEEKLY;BYDAY=MO;BYHOUR=9", "pay the rent twice a month, call mom")),
    ("we pay twice a month. every monday we swim",
     ("FREQ=WEEKLY;BYDAY=MO", "we pay twice a month we swim")),
])
def test_twice_of_another_word_keeps_the_rule(text, expected):
    assert rule(text, "en") == expected


@pytest.mark.parametrize("text", [
    "every monday twice a month", "every monday at 9 twice a month",
    "every weekend twice a month", "twice a month every monday",
    "twice a month i swim every monday", "take the pill twice a day every day",
    "twice a year on july 4", "twice a week", "wash the car twice a month",
])
def test_twice_beside_the_rule_gives_no_rule(text):
    assert rule(text, "en") is None


@pytest.mark.parametrize("text, lang", [
    ("on mondays in the evening twice a month", "en"),
    ("on mondays from 9 to 10 twice a month", "en"),
    ("every monday morning twice a month", "en"),
    ("every monday in the evening twice a month", "en"),
    ("every monday from 9 to 10 twice a month", "en"),
    ("every monday until august twice a month", "en"),
    ("los lunes por la mañana dos veces al mes", "es"),
    ("montags von 9 bis 10 Uhr zweimal im Monat", "de"),
])
def test_a_count_beside_the_time_of_the_rule_gives_no_rule(text, lang):
    assert rule(text, lang) is None


@pytest.mark.xfail(strict=True, reason="#2217: no reader takes a start, so it "
                                       "separates the count from the weekday")
def test_a_count_after_a_start_gives_no_rule():
    assert rule("every monday starting next week twice a month", "en") is None


@pytest.mark.parametrize("text, expected", [
    ("take the medicine every day for two weeks 3 times a day",
     ("FREQ=DAILY;COUNT=14", "take the medicine 3 times a day")),
    ("every day for two weeks take the medicine twice a day",
     ("FREQ=DAILY;COUNT=14", "take the medicine twice a day")),
    ("every monday until august call mom twice",
     ("FREQ=WEEKLY;UNTIL=20170801T000000;BYDAY=MO", "call mom twice")),
    ("every monday until august call mom",
     ("FREQ=WEEKLY;UNTIL=20170801T000000;BYDAY=MO", "call mom")),
])
def test_the_words_after_a_bound_stay_in_the_remainder(text, expected):
    assert rule(text, "en") == expected
