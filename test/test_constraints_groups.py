"""split_events() and part_belongs_to() on real sentences.  The events come from
the issues, from the rulings and from the plain meaning, never from a run."""
from datetime import datetime

import pytest

from chronologia.extract.constraints import facts, groups
from chronologia.extract.constraints.groups import (main_event, part_belongs_to,
                                                   split_events)
from chronologia.extract.constraints.values import Kind
from chronologia.extract.constraints.words import without_short_stops, words_of
from chronologia.extract.pipeline import prematch_tokens
from chronologia.extract.timespan import _compose_core, _timespan_engine

MONDAY = datetime(2026, 6, 1, 9)


def facts_of(text, lang, anchor=MONDAY):
    """The tokens, the function words and the facts of each time word."""
    engine = _timespan_engine(lang)
    tokens = prematch_tokens(text, engine.spec)
    resolved, _ = _compose_core(tokens, engine, anchor, text=text)
    found, _ = facts.facts_of(resolved, engine.spec, tokens, anchor, text)
    return without_short_stops(tokens, found, engine.spec, text), words_of(engine.spec), found


def events_of(text, lang, anchor=MONDAY):
    """The words of the facts of each event, and the rules."""
    tokens, words, found = facts_of(text, lang, anchor)
    events, rules = split_events(found, tokens, words, text)
    assert set(map(id, found)) == {id(fact) for event in events for fact in event}
    return [" ".join(tokens[i].raw for i in sorted(
        {i for fact in event for i in range(*fact.match.span)}))
        for event in events], rules


# (language, text, events, the rule of the boundary that the row is about)
SPLIT = [
    # G1, a sentence end: two events
    ("en", "The meeting is at 5 pm. Monday I rest", ["at 5 pm", "monday"], groups.SENTENCE_END),
    ("de", "Wir fahren morgen. Um 9 essen wir", ["morgen", "um 9"], groups.SENTENCE_END),
    ("pt", "viajamos amanhã. às 9 comemos", ["amanhã", "às 9"], groups.SENTENCE_END),
    ("ru", "мы едем завтра. в 9 мы едим", ["завтра", "в 9"], groups.SENTENCE_END),
    # no sentence end: one event, also behind the stop of an ordinal or an abbreviation
    ("en", "we travel tomorrow at 9", ["tomorrow at 9"], groups.TOUCH),
    ("de", "am Freitag dem 13. um 18:30", ["freitag dem 13. 18:30"], groups.TOUCH),
    ("de", "Zahnarzt morgen ca. 9 Uhr", ["morgen 9 uhr"], groups.FILLS_KIND),
    ("pt", "viajamos amanhã às 9", ["amanhã às 9"], groups.TOUCH),
    ("ru", "мы едем завтра в 9", ["завтра в 9"], groups.TOUCH),
    ("sv", "tandläkare i morgon kl. halv nio", ["i morgon halv 9"], groups.TOUCH),
    ("ru", "завтра в 3 час. ночи", ["завтра в 3 час ночи"], groups.TOUCH),
    ("nb", "tannlege i morgen kl. halv ni", ["i morgen halv 9"], groups.TOUCH),
    # the stop of a short month or weekday name decides nothing, and no capital does
    ("de", "wir kommen am 12. Jun. um 9", ["12. jun um 9"], groups.TOUCH),
    ("de", "ZAHNARZT AM 12. JUN. UM 9 AM FREITAG", ["12. jun um 9 freitag"], groups.TOUCH),
    ("de", "wir kommen am 5. Mrz. um 9", ["5. mrz um 9"], groups.TOUCH),
    ("en", "MEETING 12 JUN. AT 9 ON FRIDAY", ["12 jun at 9 friday"], groups.TOUCH),
    ("en", "see you next fri. at 9", ["next fri at 9"], groups.TOUCH),
    ("pt", "DENTISTA EM 12 DE JUN. ÀS 9 NA SEXTA", ["12 de jun às 9 sexta"], groups.TOUCH),
    ("de", "Zahnarzt am 12. Jun. Samstag Abend", ["12. jun", "samstag abend"],
     groups.NOTHING_SHARED),
    ("de", "Zahnarzt am 12. Jun. Samstag Abend um 8 Party", ["12. jun", "samstag abend um 8"],
     groups.NOTHING_SHARED),
    ("de", "Zahnarzt am 12. Jun. wir feiern Samstag Abend um 8",
     ["12. jun", "samstag abend um 8"], groups.NOTHING_SHARED),
    # a full name ends a sentence, and so does a case form of four letters
    ("de", "wir kommen am 12. Juni. um 9 essen wir", ["12. juni", "um 9"], groups.SENTENCE_END),
    ("ru", "мы едем в июне. в 9 мы едим", ["в июне", "в 9"], groups.SENTENCE_END),
    # but not between a written date and the weekday that it is
    ("en", "Dentist on June 12. At 9 on Friday", ["june 12 at 9 friday"], groups.TOUCH),
    ("en", "Dentist on June 12. At 9 on Monday", ["june 12", "at 9 monday"],
     groups.SENTENCE_END),
    ("en", "Dentist on June 12. At 9 we eat", ["june 12", "at 9"], groups.SENTENCE_END),
    ("en", "Dentist on June 12, at 9 on Friday", ["june 12 at 9 friday"], groups.TOUCH),
    ("en", "Dentist on June 12, at 9 on Monday", ["june 12", "at 9 monday"],
     groups.NOTHING_SHARED),
    ("en", "party on friday, 8 pm at tom's place", ["friday 8 pm"], groups.FILLS_KIND),
    ("en", "party on friday; 8 pm at tom's place", ["friday 8 pm"], groups.FILLS_KIND),
    ("en", "party on friday. 8 pm at tom's place", ["friday", "8 pm"], groups.SENTENCE_END),
    ("en", "we are away in july. On friday at 9", ["in july", "friday at 9"],
     groups.SENTENCE_END),
    ("en", "see you tomorrow. At 9 on Tuesday", ["tomorrow at 9 tuesday"], groups.TOUCH),
    ("en", "See you tomorrow. At 9 on Wednesday", ["tomorrow", "at 9 wednesday"],
     groups.SENTENCE_END),
    ("en", "we have guests tomorrow, i am tired, wake me at 7", ["tomorrow", "at 7"],
     groups.UNDECIDED),
    ("en", "party at 8 pm, friday we eat at tom's place", ["at 8 pm", "friday"],
     groups.NEW_CLAUSE),
    ("de", "Zahnarzt am Freitag, dem 12., um 9 Uhr bei Tom", ["freitag dem 12. um 9 uhr"],
     groups.FILLS_KIND),
    ("en", "Dentist on June 12 at 9. At 10 on Friday", ["june 12 at 9", "at 10 friday"],
     groups.SENTENCE_END),
    ("en", "in june we travel. at 9 on friday we eat", ["in june", "at 9 friday"],
     groups.SENTENCE_END),
    # G2, a second clock: two events
    ("en", "at 8 or at 9 pm", ["at 8", "at 9 pm"], groups.TWO_CLOCKS),
    ("en", "friday evening at 8 tomorrow at 9 dentist",
     ["friday evening at 8", "tomorrow at 9"], groups.TWO_CLOCKS),
    ("de", "Freitag Abend um 8 morgen um 9 Zahnarzt",
     ["freitag abend um 8", "morgen um 9"], groups.TWO_CLOCKS),
    ("pt", "sexta à noite às 8 amanhã às 9 dentista",
     ["sexta à noite às 8", "amanhã às 9"], groups.TWO_CLOCKS),
    ("ru", "в пятницу вечером в 8 завтра в 9 врач",
     ["в пятницу вечером в 8", "завтра в 9"], groups.TWO_CLOCKS),
    # one clock with its day and its part of the day: one event
    ("en", "friday evening at 8", ["friday evening at 8"], groups.TOUCH),
    ("de", "Freitag Abend um 8", ["freitag abend um 8"], groups.TOUCH),
    ("pt", "sexta à noite às 8", ["sexta à noite às 8"], groups.TOUCH),
    ("ru", "в пятницу вечером в 8", ["в пятницу вечером в 8"], groups.TOUCH),
    # G3, they touch: one event, with no reading when they disagree (ruling 15)
    ("en", "tomorrow, friday", ["tomorrow friday"], groups.TOUCH),
    ("de", "morgen Montag", ["morgen montag"], groups.TOUCH),
    ("pt", "amanhã segunda-feira", ["amanhã segunda feira"], groups.TOUCH),
    ("ru", "завтра, в понедельник", ["завтра в понедельник"], groups.TOUCH),
    ("en", "friday, july 13", ["friday july 13"], groups.TOUCH),
    ("en", "june 5, monday june 8", ["june 5", "monday june 8"], groups.TOUCH),
    ("en", "friday evening next week", ["friday evening next week"], groups.TOUCH),
    # they touch, but the day beside the clock is another one: two events
    ("en", "call me at 7 tomorrow tonight I'm busy", ["at 7 tomorrow", "tonight"],
     groups.NOTHING_SHARED),
    ("de", "ruf mich um 7 Uhr morgen heute Abend bin ich weg", ["um 7 uhr morgen", "heute abend"],
     groups.NOTHING_SHARED),
    ("pt", "liga-me às 7 amanhã esta noite estou fora", ["às 7 amanhã", "esta noite"],
     groups.NOTHING_SHARED),
    ("ru", "позвони в 7 завтра сегодня вечером я занят", ["в 7 завтра", "сегодня вечером"],
     groups.NOTHING_SHARED),
    # G4, no time obeys all: two events
    ("en", "dentist tomorrow at 9, friday evening party", ["tomorrow at 9", "friday evening"],
     groups.NOTHING_SHARED),
    ("de", "Zahnarzt morgen um 9, Freitag Abend Party", ["morgen um 9", "freitag abend"],
     groups.NOTHING_SHARED),
    ("pt", "amanhã às 8 e sexta à noite", ["amanhã às 8", "sexta à noite"],
     groups.NOTHING_SHARED),
    ("ru", "завтра в 9 врач, в пятницу вечером праздник",
     ["завтра в 9", "в пятницу вечером"], groups.NOTHING_SHARED),
    ("en", "monday friday", ["monday", "friday"], groups.NOTHING_SHARED),
    ("en", "I am busy this evening, let's meet tomorrow at 9",
     ["this evening", "tomorrow at 9"], groups.NOTHING_SHARED),
    ("en", "remind me in the afternoon about the meeting on friday at 10",
     ["afternoon", "friday at 10"], groups.UNDECIDED),
    # the second one names no day: it has the day of the first
    ("en", "tomorrow evening i eat at noon", ["tomorrow evening", "tomorrow at noon"],
     groups.NOTHING_SHARED),
    ("en", "tomorrow morning or evening", ["tomorrow morning", "tomorrow evening"],
     groups.NOTHING_SHARED),
    ("pt", "sexta de manhã e à noite", ["sexta de manhã", "sexta à noite"],
     groups.NOTHING_SHARED),
    # but no day from another clause, and no past day
    ("en", "the exam is tomorrow evening but i work at noon", ["tomorrow evening", "at noon"],
     groups.NOTHING_SHARED),
    ("en", "i am busy tomorrow evening, call me at noon", ["tomorrow evening", "at noon"],
     groups.NOTHING_SHARED),
    ("en", "last night i slept, call me at 9 in the morning",
     ["last night", "at 9 in the morning"], groups.NOTHING_SHARED),
    ("en", "last night i slept badly so call me at 9 in the morning",
     ["last night", "at 9 in the morning"], groups.NOTHING_SHARED),
    ("en", "last night i slept badly call me at 9 in the morning",
     ["last night", "at 9 in the morning"], groups.NOTHING_SHARED),
    # a clock and its own part of the day are one event, with no time (ruling 20)
    ("en", "at 3 pm in the morning", ["at 3 pm morning"], groups.TOUCH),
    ("ru", "завтра в 15:00 утром", ["завтра в 15:00 утром"], groups.TOUCH),
    # a past period behind "of" says which thing is meant
    ("en", "send the invoices of last month on friday at 9 am", ["last month", "friday at 9 am"],
     groups.NEW_CLAUSE),
    ("de", "der Bericht vom letzten Monat ist am Freitag um 9 fällig",
     ["letzten monat", "freitag um 9"], groups.NEW_CLAUSE),
    ("pt", "o relatório do mês passado é para sexta às 9", ["mês passado", "sexta às 9"],
     groups.NEW_CLAUSE),
    ("pt", "não amanhã mas sexta às 9", ["amanhã", "sexta às 9"], groups.NOTHING_SHARED),
    ("en", "last week on friday at 9", ["last week friday at 9"], groups.TOUCH),
    ("en", "on friday of last week at 9", ["friday of last week at 9"], groups.TOUCH),
    ("en", "the notes of last week friday evening", ["last week friday evening"], groups.TOUCH),
    # G5, the second one opens a clause: two events, although one time obeys all
    ("en", "at 11 at night, tomorrow we travel", ["at 11 night", "tomorrow"], groups.NEW_CLAUSE),
    ("de", "um 11 Uhr nachts, morgen fahren wir", ["um 11 uhr nachts", "morgen"],
     groups.NEW_CLAUSE),
    ("pt", "às 11 da noite, amanhã viajamos", ["às 11 da noite", "amanhã"], groups.NEW_CLAUSE),
    ("ru", "завтра у меня экзамен в 9, вечером празднуем", ["завтра в 9", "вечером"],
     groups.NEW_CLAUSE),
    ("en", "the exam is tomorrow but i work at 9", ["tomorrow", "at 9"], groups.NEW_CLAUSE),
    ("en", "tomorrow we eat out and at 9 we watch a film", ["tomorrow", "at 9"],
     groups.NEW_CLAUSE),
    # a comma, and no words of a clause behind it: one event
    ("en", "at 11 at night, tomorrow", ["at 11 night tomorrow"], groups.FILLS_KIND),
    ("de", "morgen um 8, am Abend", ["morgen um 8 abend"], groups.FILLS_KIND),
    ("pt", "às 11 da noite, amanhã", ["às 11 da noite amanhã"], groups.FILLS_KIND),
    ("ru", "завтра в 7, вечером", ["завтра в 7 вечером"], groups.FILLS_KIND),
    # a comma, and no clause in front of it: one event
    ("en", "on friday, at 9 we meet", ["friday at 9"], groups.FILLS_KIND),
    ("de", "am Freitag, um 9 treffen wir uns", ["freitag um 9"], groups.FILLS_KIND),
    ("pt", "na sexta, às 9 saímos", ["sexta às 9"], groups.FILLS_KIND),
    ("ru", "в пятницу, в 9 мы выходим", ["в пятницу в 9"], groups.FILLS_KIND),
    # G6, one clause: one event
    ("en", "meeting tomorrow about the project at 6 pm", ["tomorrow at 6 pm"], groups.FILLS_KIND),
    ("en", "see you at 8 in the cinema on friday", ["at 8 friday"], groups.FILLS_KIND),
    ("en", "tomorrow we go to the cinema at 8", ["tomorrow at 8"], groups.FILLS_KIND),
    ("de", "morgen treffen wir uns um 8 im kino abends", ["morgen um 8 abends"],
     groups.FILLS_KIND),
    ("pt", "amanhã às 8 no cinema à noite", ["amanhã às 8 à noite"], groups.FILLS_KIND),
    ("ru", "завтра в 8 в кино вечером", ["завтра в 8 вечером"], groups.FILLS_KIND),
    # a day with its clock is complete: a part of the day behind other words is of a thing
    ("en", "tomorrow at 9 the meeting in the afternoon", ["tomorrow at 9", "afternoon"],
     groups.UNDECIDED),
    ("de", "das treffen am nachmittag ist auf morgen um 9 uhr verschoben",
     ["nachmittag", "morgen um 9 uhr"], groups.UNDECIDED),
    ("pt", "a aula da noite passou para quinta às 15h", ["da noite", "quinta às 15:00"],
     groups.UNDECIDED),
    ("en", "tomorrow we have in the evening a meeting at 8", ["tomorrow evening at 8"],
     groups.FILLS_KIND),
    # "and" with other words behind it opens a clause
    ("en", "i saw him on monday and call at 9 am", ["monday", "at 9 am"], groups.NEW_CLAUSE),
    ("en", "friday!!! 10 am??", ["friday 10 am"], groups.TOUCH),
    ("en", "dentist on friday. 10 am. bring the card", ["friday 10 am"], groups.TOUCH),
    ("en", "dentist on friday. at 9, please", ["friday", "at 9"], groups.SENTENCE_END),
    ("en", "tomorrow's meeting at 9 is cancelled", ["tomorrow's at 9"], groups.FILLS_KIND),
    ("en", "tonight we meet at 8 please", ["tonight at 8"], groups.FILLS_KIND),
    ("de", "heute Abend treffen wir uns um 8 bitte", ["heute abend um 8"], groups.FILLS_KIND),
    ("pt", "amanhã tenho uma reunião às 18:00 por favor", ["amanhã às 18:00"],
     groups.FILLS_KIND),
    ("ru", "завтра мы встречаемся в 9 пожалуйста", ["завтра в 9"], groups.FILLS_KIND),
    ("en", "the meeting tomorrow is at 9", ["tomorrow at 9"], groups.FILLS_KIND),
    ("en", "we meet at 8 with friends in the evening at home", ["at 8 evening"],
     groups.FILLS_KIND),
    ("en", "next week we meet at 9", ["next week", "at 9"], groups.UNDECIDED),
    ("en", "we are away next week, wake me at 7", ["next week", "at 7"], groups.UNDECIDED),
    # the clock is a limit or is ruled out, so it is not the time of the day
    ("en", "tomorrow not at 9, but at 10", ["tomorrow", "at 9", "at 10"], groups.UNDECIDED),
    ("en", "at 8 we watch the morning show", ["at 8", "morning"], groups.UNDECIDED),
    # G7, a new clause opens at the clock: the composer keeps the two apart
    ("de", "Am Montag sagte er, um 3 Uhr ging er", ["montag", "um 3 uhr"], groups.UNDECIDED),
    ("en", "remind me at 9 about the party on friday", ["at 9", "friday"], groups.UNDECIDED),
    ("en", "tonight we eat out, wake me at 7", ["tonight", "at 7"], groups.UNDECIDED),
    # a clause ends right behind the day: the composer joins the two
    ("en", "we have guests tomorrow, wake me at 7", ["tomorrow at 7"], groups.FILLS_KIND),
]


@pytest.mark.parametrize("lang, text, expected, rule", SPLIT,
                         ids=[f"{row[0]}-{row[1]}" for row in SPLIT])
def test_split_events(lang, text, expected, rule):
    events, rules = events_of(text, lang)
    assert events == expected
    assert rule in rules
    assert rules.count(groups.TOUCH) + rules.count(groups.FILLS_KIND) \
        <= len(rules) - len(events) + 1


@pytest.mark.xfail(strict=True, reason="#1656: no word of the locale data tells that a "
                                       "clause opens behind the clock")
@pytest.mark.parametrize("lang, text, expected", [
    ("en", "Monday he said at 3 o'clock he left", ["monday", "at 3 o'clock"]),
    ("pt", "na segunda ele disse às 3 horas saio", ["segunda", "às 3 horas"]),
    ("ru", "в понедельник он сказал в 3 часа ушёл", ["в понедельник", "в 3 часа"]),
])
def test_a_clause_with_no_mark(lang, text, expected):
    assert events_of(text, lang)[0] == expected


@pytest.mark.xfail(strict=True, reason="#2621")
@pytest.mark.parametrize("lang, text, expected", [
    ("en", "Monday I said, at 3 o'clock", ["monday", "at 3 o'clock"]),
    ("de", "Treffen im Jun. Samstagabend Party", ["im jun", "samstag abend"]),
])
def test_read_wrong(lang, text, expected):
    assert events_of(text, lang)[0] == expected


@pytest.mark.parametrize("text, expected", [
    ("I am busy this evening, let's meet tomorrow at 9", "tomorrow at 9"),
    ("remind me at 5, the exam is tomorrow at 9", "at 5"),
    ("dinner friday evening at 8, the exam is on sunday at 9", "friday evening at 8"),
    ("remind me tonight that the meeting is at 9 am", "tonight"),
    ("remind me tonight that the meeting is on friday at 9 am", "tonight"),
    ("tell me this evening whether the game is on friday at 8 pm", "this evening"),
    ("we do it tomorrow. friday evening at 8 is cinema", "tomorrow"),
    ("tonight we celebrate and wake me at 9 am", "tonight"),
    ("in two days. at 3 pm we meet", "in 2 days"),
    ("the meeting is on monday, party on friday evening", "monday"),
])
def test_main_event(text, expected):
    tokens, words, found = facts_of(text, "en")
    events, _ = split_events(found, tokens, words, text)
    said = {at for fact in main_event(events, tokens, words) for at in range(*fact.match.span)}
    assert " ".join(tokens[at].raw for at in sorted(said)) == expected


def test_no_facts_give_no_event():
    assert events_of("hello there", "en") == ([], [])
    assert events_of("see you tomorrow", "en") == (["tomorrow"], [])


@pytest.mark.parametrize("lang, text, owner", [
    # ruling 40
    ("en", "at 2 friday night", Kind.DAY),
    ("en", "friday night at 2", Kind.DAY),
    ("en", "tomorrow night we leave at 2", Kind.DAY),
    ("en", "tonight at 2", Kind.DAY),
    ("en", "friday at 2 at night", Kind.CLOCK),
    ("en", "at 2 at night on friday", Kind.CLOCK),
    ("en", "at 2 in the night of friday", Kind.DAY),
    ("en", "the night of june 3 at 1 am", Kind.DAY),
    ("de", "um 2 morgen Nacht", Kind.DAY),
    ("de", "Freitag Nacht um 2", Kind.DAY),
    ("de", "am Freitag um 2 in der Nacht", Kind.CLOCK),
    ("de", "um 5 Uhr in der Nacht morgen", Kind.CLOCK),
    ("de", "am Mittwoch um 11 Uhr mittags", Kind.CLOCK),
    ("pt", "sexta à noite às 2", Kind.DAY),
    ("pt", "na noite de sexta às 2", Kind.DAY),
    ("ru", "в пятницу ночью в 2", Kind.DAY),
    ("ru", "в пятницу в 2 ночью", Kind.DAY),
])
def test_part_belongs_to(lang, text, owner):
    tokens, words, found = facts_of(text, lang)
    (event,), _ = split_events(found, tokens, words, text)
    part = next(fact for fact in event if fact.kind is Kind.PART)
    assert part_belongs_to(part, event, tokens, words) is owner
