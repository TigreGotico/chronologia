"""The clock of a sentence does not take its hour from the word of another thing."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

NOW = datetime(2027, 9, 15, 9)     # a Wednesday


@pytest.mark.parametrize("lang, text, start", [
    # the reminder has its own time, and "tonight" is that of the party
    ("en", "remind me at 2 about the party tonight", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 2 about the party tomorrow night", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 11 about the party tonight", datetime(2027, 9, 15, 11)),
    ("de", "erinnere mich um 2 an die party heute abend", datetime(2027, 9, 15, 14)),
    ("es", "recuérdame a las 2 la fiesta de esta noche", datetime(2027, 9, 15, 14)),
    ("en", "remind me at 8 to call mum tonight", datetime(2027, 9, 15, 20)),
    ("ro", "amintește-mi la 3 de petrecerea de diseară", datetime(2027, 9, 15, 15)),
    ("en", "meeting at 3, dinner at 8 pm", datetime(2027, 9, 15, 15)),
    ("sv", "tandläkare klockan 3, fest ikväll", datetime(2027, 9, 15, 15)),
    ("tr", "saat 3'te dişçi, bu akşam parti", datetime(2027, 9, 15, 15)),
    ("vi", "nha sĩ lúc 3 giờ, tiệc tối nay", datetime(2027, 9, 15, 15)),
    ("nl", "verplaats de vergadering van 10 uur naar vanavond", datetime(2027, 9, 15, 10)),
    # "dagen" is the day, and no form of "eftermiddagen"
    ("sv", "fredag klockan tolv på dagen lunch med anna", datetime(2027, 9, 17, 12)),
    ("sv", "fredag klockan tio på dagen", datetime(2027, 9, 17, 10)),
    # "middag" is noon and also dinner: 20:00 is no form of noon
    ("sv", "klockan 20 på fredag middag på restaurangen", datetime(2027, 9, 17, 20)),
    ("sv", "fredag klockan 20 middag på restaurangen", datetime(2027, 9, 17, 20)),
    ("nb", "middag på fredag klokken 18", datetime(2027, 9, 17, 18)),
    ("da", "klokken 18 på lørdag middag hos mormor", datetime(2027, 9, 18, 18)),
    # the noon is in the name of the thing: "öğle yemeği" is lunch
    ("tr", "yarın öğle yemeği saat 1'de", datetime(2027, 9, 16, 13)),
    ("en", "tomorrow noon and a meeting at 1", datetime(2027, 9, 16, 12)),
    ("nl", "morgen om drie uur in de middag", datetime(2027, 9, 16, 15)),
    # a length is no start of a range and no clock
    ("pt", "amanhã uma reunião de 2 horas às 9", datetime(2027, 9, 16, 9)),
    ("es", "mañana una reunión de dos horas a las 9", datetime(2027, 9, 16, 9)),
    ("ca", "demà una reunió de 2 hores a les 9", datetime(2027, 9, 16, 9)),
    ("gl", "mañá unha reunión de 2 horas ás 9", datetime(2027, 9, 16, 9)),
    ("ro", "mâine o ședință de 2 ore la 9", datetime(2027, 9, 16, 9)),
    ("pl", "jutro spotkanie na 2 godziny o 9", datetime(2027, 9, 16, 9)),
    # "this evening" is another time than the noon of the alarm
    ("en", "cancel the alarm at 12 noon this evening", datetime(2027, 9, 15, 12)),
    ("es", "cancela la alarma del mediodía esta noche", datetime(2027, 9, 15, 12)),
    ("it", "cancella la sveglia di mezzogiorno stasera", datetime(2027, 9, 15, 12)),
    ("nl", "annuleer het alarm van 12 uur 's middags vanavond", datetime(2027, 9, 15, 12)),
    ("en", "10 pm this morning", datetime(2027, 9, 15, 22)),
    # a monday of 2027 is over or to come, and the year says which days
    ("en", "monday in 2027", datetime(2027, 9, 20)),
])
def test_the_clock_is_its_own(lang, text, start):
    assert extract_timespan(text, lang, NOW).span.start_datetime == start


def test_three_at_noon_is_no_clock():
    span = extract_timespan("friday at 3 at noon", "en", NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2027, 9, 17), datetime(2027, 9, 18))


@pytest.mark.parametrize("lang, text", [
    ("en", "which day is it on monday 2027"), ("de", "montag 2027"),
    ("ru", "понедельник 2027")])
def test_a_weekday_and_a_later_year_are_two_dates(lang, text):
    first, year = extract_timespans(text, lang, datetime(2026, 10, 17, 9))
    assert first.span.start_datetime == datetime(2026, 10, 19)
    assert year.span.start_datetime == datetime(2027, 1, 1)


@pytest.mark.parametrize("text", [
    "lembra-me em uma hora e meia da festa de sexta",
    "daqui a uma hora e meia da festa de sexta"])
def test_a_length_is_no_clock_of_friday(text):
    span = extract_timespan(text, "pt", NOW).span
    assert (span.start_datetime, span.end_datetime) == (
        datetime(2027, 9, 17), datetime(2027, 9, 18))


def test_a_repeated_word_is_read_once():
    assert extract_timespan("this evening " * 60, "en", NOW).span.start_datetime == \
        datetime(2027, 9, 15, 18)


@pytest.mark.parametrize("lang, text, start", [
    ("cs", "připomeň mi ve 3 večírek dnes večer", datetime(2027, 9, 16, 3)),
    ("en", "remind me at 10 to call mum this afternoon", datetime(2027, 9, 16, 10)),
])
def test_a_part_of_the_day_without_the_hour(lang, text, start):
    """Said at 21:30: 15:00 today is over, and no afternoon has a ten."""
    assert extract_timespan(text, lang, datetime(2027, 9, 15, 21, 30)
                            ).span.start_datetime == start


@pytest.mark.parametrize("lang, text", [
    ("en", "today friday"), ("pt", "hoje sábado"), ("es", "que fecha es hoy lunes"),
    ("ru", "сегодня понедельник не так ли"), ("pt", "amanhã sexta vamos ao cinema")])
def test_today_with_the_weekday_of_another_day_has_no_time(lang, text):
    """Ruling 15, as for "amanhã, segunda-feira"."""
    assert extract_timespan(text, lang, NOW) is None


def test_twelve_with_its_noon_word_has_the_day_behind_it():
    text = "czy możesz ustawić modlitwę o dwunastej w południu w każdy piątek"
    assert extract_timespan(text, "pl", NOW).span.start_datetime == datetime(2027, 9, 17, 12)


@pytest.mark.parametrize("text, start", [
    ("दोपहर से 2 दिन पहले", datetime(2027, 9, 13, 12)),     # two days before noon
    ("दोपहर से 2 दिन बाद", datetime(2027, 9, 17, 12)),      # two days after noon
])
def test_a_from_behind_its_word_opens_no_other_time(text, start):
    result = extract_timespan(text, "hi", NOW)
    assert (result.span.start_datetime, result.remainder) == (start, "")
