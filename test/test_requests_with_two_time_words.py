"""Ordinary requests with two or more time words that name one time.

The anchor is Wednesday 10 June 2026 at 09:00, 14:00 and 22:00, unless a test
names one hour.  Each value is counted on the calendar, or comes from the ruling
of docs/rulings.md that the test names.  A clock lasts one minute, and a range
ends with the minute of its last clock.  The bands are those of CLDR 47.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import extract_timespan, extract_timespans

HOURS = [9, 14, 22]
READERS = pytest.mark.parametrize("read", [extract_timespan, extract_timespans])


def wrong(issue):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=issue)


def june(day, hour=0, minute=0):
    return datetime(2026, 6, day, hour, minute)


def clock(start):
    return start, start + timedelta(minutes=1)


def whole(day):
    return day, day + timedelta(days=1)


def _ends(span):
    return span.start_datetime, span.end_datetime


def _mentions(text, lang, hour=9):
    return [_ends(m.span) for m in extract_timespans(text, lang, june(10, hour))]


def check(read, text, lang, hour, expected):
    if read is extract_timespans:
        assert expected in _mentions(text, lang, hour)
    else:
        found = read(text, lang, june(10, hour))
        assert found and _ends(found.span) == expected


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start", [
    ("pt", "gostaria de um alarme para acordar às sete da manhã de amanhã", june(11, 7)),
    ("es", "pon una alarma para las siete de la mañana de mañana", june(11, 7)),
    ("en", "i have a nine am meeting on friday send me a reminder", june(12, 9)),
    ("de", "ist der siebzehn uhr zug am freitag nach gera pünktlich", june(12, 17)),
    pytest.param("nl", "is er een zeventien uur trein op vrijdag naar rotterdam", june(12, 17),
                 marks=wrong("https://github.com/TigreGotico/chronologia/issues/2683")),
    ("es", "tres de la tarde reunión mañana recuérdame llevar el informe", june(11, 15)),
    ("it", "tre del pomeriggio riunione domani ricordami di portare il rapporto", june(11, 15)),
    ("pl", "czy możesz ustawić modlitwę o dwunastej w południe w każdy piątek", june(12, 12)),
    ("de", "stell den wecker jeden freitag um zwölf uhr mittags", june(12, 12)),
])
def test_a_clock_has_the_day_of_its_request(lang, text, start, hour, read):
    check(read, text, lang, hour, clock(start))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start", [
    ("nl", "stel een herinnering in om morgen om tien uur s'ochtends een vriend te feliciteren",
     june(11, 10)),
    ("nl", "zet een reminder dat ik elke ochtend om vijf uur 'smorgens wakker moet worden",
     june(11, 5)),
    ("fr", "s'il est six heures d'avant-midi ici quelle heure est-il à paris", june(11, 6)),
    ("hr", "rezervirala sam stol u restoranu za danas u sedam i četvrt navečer", june(10, 19, 15)),
    ("id", "tolong ingatkan saya menyiram tanaman hari ini pukul enam lewat seperempat sore",
     june(10, 18, 15)),
    ("hr", "sutra u sedam i dvadeset navečer", june(11, 19, 20)),
    ("id", "besok jam tiga lewat seperempat sore", june(11, 15, 15)),
    pytest.param("az", "bu gün günorta saat üçdə müdirlə görüşü təyin etdim", june(10, 15),
                 marks=wrong("https://github.com/TigreGotico/chronologia/issues/2684")),
    ("fy", "de túnman komt hjoed fan 'e middei om healwei trijen", june(10, 14, 30)),
    ("ru", "включи песню со вчерашнего вечера в шесть вечера", june(9, 18)),
])
def test_the_part_of_the_day_decides_the_half_of_the_clock(lang, text, start, hour, read):
    check(read, text, lang, hour, clock(start))


@READERS
def test_two_hours_of_the_afternoon(read):
    check(read, "définir un rappel pour deux heures après-midi à propos de ma réunion", "fr", 9,
          clock(june(10, 14)))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end", [
    ("it", "cosa devo fare oggi tra le tre e le quattro di pomeriggio", june(10, 15), june(10, 16)),
    ("hr", "radionica keramike za djecu održat će se danas poslijepodne od tri do šest sati",
     june(10, 15), june(10, 18)),
    ("hr", "sastanak volontera u knjižnici traje danas poslijepodne od pet do šest sati",
     june(10, 17), june(10, 18)),
    ("pt", "quantas reuniões tenho hoje das nove às cinco da tarde", june(10, 9), june(10, 17)),
    ("it", "domani dalle nove alle quindici", june(11, 9), june(11, 15)),
    ("pt", "amanhã das nove às dezassete", june(11, 9), june(11, 17)),
    ("nl", "vergadering om acht uur s'ochtends tot twaalf uur s'middags", june(11, 8), june(11, 12)),
    ("it", "ho qualcosa di programmato per domani da mezzogiorno alle quindici",
     june(11, 12), june(11, 15)),
    ("pt", "tenho alguma coisa marcada para amanhã do meio-dia às quinze horas",
     june(11, 12), june(11, 15)),
    ("it", "aggiungi un pranzo al calendario per il quindici marzo da mezzogiorno all'una",
     datetime(2027, 3, 15, 12), datetime(2027, 3, 15, 13)),
    ("pt", "adicionar um almoço ao meu calendário para quinze de março do meio dia à uma da tarde",
     datetime(2027, 3, 15, 12), datetime(2027, 3, 15, 13)),
])
def test_a_range_of_hours_keeps_its_day_and_both_ends(lang, text, start, end, hour, read):
    check(read, text, lang, hour, (start, end + timedelta(minutes=1)))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end", [
    ("pt", "de 2010 a 2020", 2010, 2020),
    ("es", "de 2010 a 2020", 2010, 2020),
    ("fr", "de 2018 à 2020", 2018, 2020),
])
def test_a_year_behind_a_year_is_no_clock(lang, text, start, end, hour, read):
    check(read, text, lang, hour, (datetime(start, 1, 1), datetime(end + 1, 1, 1)))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,end", [
    ("pt", "do dia 2, terça, até hoje", june(11)),
    ("pt", "do dia 2, terça, até ontem", june(10)),
    ("pt", "entre o dia 2, terça, e hoje", june(11)),
])
def test_a_start_named_twice_opens_the_range(lang, text, end, hour, read):
    check(read, text, lang, hour, (june(2), end))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,day", [
    ("pt", "adicionar o aniversário da maria no dia vinte e dois do meu calendário", june(22)),
    ("pt", "elimina os eventos no dia dezanove do meu calendário", june(19)),
    # June 2026 starts on a Monday, so its third week is 15 to 21 June
    ("de", "gib mir das datum von montag in der dritten woche diesen monat", june(15)),
    ("en", "give me the date of monday in the third week of this month", june(15)),
    ("nl", "de laatste vrijdag van april 2022", datetime(2022, 4, 29)),
    pytest.param("fy", "de lêste freed fan april 2022", datetime(2022, 4, 29),
                 marks=wrong("https://github.com/TigreGotico/chronologia/issues/2685")),
    # ruling C: the next one, inside the months that are named
    ("es", "cada lunes de junio a agosto", june(15)),
    ("fr", "chaque vendredi de juin à août", june(12)),
    ("pt", "toda sexta-feira junho a agosto", june(12)),
    ("ru", "Сегодня среда. Встреча состоится в пятницу.", june(10)),
    ("pl", "Dziś jest środa. Spotkanie odbędzie się w piątek.", june(10)),
])
def test_the_day_of_a_request(lang, text, day, hour, read):
    check(read, text, lang, hour, whole(day))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("it", "imposta la sveglia alle dieci di mattina per il mese di aprile"),
    ("pt", "programar o alarme às dez da manhã no mês de abril"),
    ("en", "set an alarm at ten am for the month of april"),
    # the whole week stands between the clock and its month
    ("pt", "programar o alarme das dez da manhã a semana toda no mês de abril"),
    ("es", "programa la alarma a las diez de la mañana toda la semana en el mes de abril"),
    ("it", "imposta la sveglia alle dieci di mattina l'intera settimana nel mese di aprile"),
    ("fr", "mets l'alarme à dix heures du matin toute la semaine au mois d'avril"),
    ("nl", "zet de wekker om tien uur in de ochtend de hele week in de maand april"),
    ("en", "set the alarm at ten am all week in april"),
])
def test_a_clock_with_a_month_is_its_first_one(lang, text, hour, read):
    check(read, text, lang, hour, clock(datetime(2027, 4, 1, 10)))


@READERS
@pytest.mark.parametrize("hour", [9, 14])
@pytest.mark.parametrize("lang,text", [
    ("pt", "liga à mãe às 8 para a viagem em abril"),
    ("en", "call mum at 8 about the trip in july"),
])
def test_the_month_of_a_noun_takes_no_clock(lang, text, hour, read):
    check(read, text, lang, hour, clock(june(10, 20)))


@READERS
@pytest.mark.parametrize("hour,day", [(9, 10), (14, 11), (22, 11)])
@pytest.mark.parametrize("lang,text", [
    ("it", "imposta la sveglia alle dieci di mattina per il mese di giugno"),
    ("en", "set an alarm at ten am for the month of june"),
])
def test_a_clock_with_the_month_that_runs_is_not_past(lang, text, hour, day, read):
    check(read, text, lang, hour, clock(june(day, 10)))


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("it", "in che giorni lavorerò di notte nel mese di marzo"),
    ("pt", "que dias irei trabalhar à noite no mês de março"),
    ("en", "which days do i work at night in march"),
])
def test_a_part_of_the_day_with_a_month_is_the_month(lang, text, hour):
    march = datetime(2027, 3, 1), datetime(2027, 4, 1)
    check(extract_timespan, text, lang, hour, march)
    assert _mentions(text, lang, hour) == [march]


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text,start,end", [
    # the night that ended this morning
    ("fr", "joue la playlist que nous écoutions la nuit dernière", june(10), june(10, 4)),
    ("it", "metti la playlist che ascoltavamo la notte scorsa", june(10), june(10, 6)),
    # ruling 28: "this" holds today's band
    ("pt", "o que há a acontecer hoje na cidade esta noite", june(10, 19), june(11)),
    ("es", "qué hay hoy en la ciudad esta noche", june(10, 20), june(11)),
])
def test_the_night_of_a_request(lang, text, start, end, hour, read):
    check(read, text, lang, hour, (start, end))


@READERS
@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("lang,text", [
    ("da", "hver nat klokken 23"),
    ("fr", "à 23h chaque nuit"),
    ("it", "ogni notte alle 23"),
    ("is", "klukkan 23 hverja nótt"),
    ("ar", "الساعة 23:00 كل ليلة"),
])
def test_the_late_hour_of_every_night(lang, text, hour, read):
    check(read, text, lang, hour, clock(june(10, 23)))


@pytest.mark.parametrize("hour", [9, 14])
@pytest.mark.parametrize("lang,text", [
    ("es", "cada día a las 18:00 hasta diciembre"),
    ("ca", "cada dia a les 18:00 fins al desembre"),
    ("ja", "毎日 18時に 12月まで"),
    ("zh", "每天 18点 直到12月"),
])
def test_a_rule_with_a_last_month_starts_today(lang, text, hour):
    found = extract_timespan(text, lang, june(10, hour))
    assert found and found.span.start_datetime == june(10, 18)


@pytest.mark.parametrize("hour", [9, 14])
@pytest.mark.parametrize("lang,text", [
    ("it", "ricordami di prendere la mia medicina tutti i giorni alle sette di sera"
           " per le prossime due settimane"),
    ("nl", "herinner me eraan dat ik elke dag om zeven uur in de avond mijn medicijnen"
           " moet innemen voor de komende twee weken"),
])
def test_a_rule_with_a_length_lasts_two_weeks(lang, text, hour):
    found = extract_timespan(text, lang, june(10, hour))
    assert found and _ends(found.span) == (june(10, 19), june(24, 19))


@pytest.mark.parametrize("lang,text,day", [
    ("de", "Eines Morgens am 3. März 2018 kam er.", datetime(2018, 3, 3)),
    ("nl", "Op een ochtend op 3 maart 2018 kwam hij.", datetime(2018, 3, 3)),
    ("fr", "donnez-moi un avertissement de deux heures avant la réunion de samedi prochain", june(13)),
    ("en", "give me a two hour warning before the meeting on saturday", june(13)),
])
def test_an_article_or_a_length_is_no_clock_of_the_day(lang, text, day):
    found = _mentions(text, lang)
    assert any(start.date() == day.date() for start, _ in found)
    for hour in 1, 2, 13, 14:
        assert clock(day.replace(hour=hour)) not in found


@pytest.mark.parametrize("hour", [
    *(pytest.param(hour, marks=wrong("https://github.com/TigreGotico/chronologia/issues/2686")) for hour in (9, 14)), 22])
def test_a_clock_of_tomorrow_is_not_today(hour):
    text = "¿marcará que estoy ocupado para un evento de mañana a las dos p. m."
    assert clock(june(10, 14)) not in _mentions(text, "es", hour)


@pytest.mark.parametrize("hour", HOURS)
@pytest.mark.parametrize("text", [
    "¿marcará que estoy ocupado para un evento de mañana a las dos p. m.",
    "tengo un evento de mañana a las dos de la tarde",
])
def test_the_reading_of_a_clock_of_tomorrow_is_not_today(text, hour):
    found = extract_timespan(text, "es", june(10, hour))
    assert found is None or found.span.start_datetime == june(11, 14)
