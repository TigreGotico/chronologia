"""split_events() and part_belongs_to() on real sentences.  The events come from
the issues, from the rulings and from the plain meaning, never from a run."""
from datetime import datetime, time, timedelta

import pytest

from chronologia.astrodate import DateSpan, civil_add
from chronologia.extract.constraints import groups
from chronologia.extract.constraints.groups import part_belongs_to, split_events
from chronologia.extract.constraints.values import DaySet, Fact, Kind, PartOfDay
from chronologia.extract.pipeline import prematch_tokens
from chronologia.extract.timespan import (_compose_core, _is_part_of_today,
                                          _timespan_engine)

MONDAY = datetime(2026, 6, 1, 9)
#: what is said with a part of the day, by rulings 20, 36 and 40
AFTERNOON = {**{h: (h + 12, 0) for h in range(1, 7)}, 12: (12, 0),
             **{h: (h, 0) for h in range(13, 24)}}
EVENING = {**{h: (h + 12, 0) for h in range(5, 12)}, 12: (0, 1),
           **{h: (h, 0) for h in range(13, 24)}}
MORNING = {h: (h, 0) for h in range(13)}
NIGHT = {**EVENING, **{h: (h, 1) for h in range(1, 6)}}
HOURS = {"night": NIGHT, "nacht_de": NIGHT, "noite_pt": NIGHT, "noch_ru": NIGHT,
         "evening": EVENING, "abend_de": EVENING, "vecher_ru": EVENING,
         "afternoon": AFTERNOON, "nachmittag_de": AFTERNOON, "tarde_pt": AFTERNOON}


def facts_of(text, lang, anchor=MONDAY):
    """The tokens, the language data and the facts of each time word."""
    engine = _timespan_engine(lang)
    tokens = prematch_tokens(text, engine.spec)
    resolved, _ = _compose_core(tokens, engine, anchor, text=text)
    return tokens, engine.spec, [fact for match, res in resolved
                                 for fact in _facts(match, res, engine.spec)]


def _facts(match, res, spec):
    start, end = res.value.start, res.value.end
    if match.construction == "clock_time":
        times = [time(start.hour, start.minute)]
        if start.hour in range(1, 13) and not {"MERIDIEM", "LANDMARK"} & match.slots.keys():
            times.append(time((start.hour + 12) % 24, start.minute))
        yield Fact(Kind.CLOCK, match, res, times=tuple(times))
        return
    midnight = start.replace(hour=0, minute=0, second=0, microsecond=0)
    if match.construction == "daypart_ref":
        if _is_part_of_today(match, spec):
            day = DateSpan(midnight, civil_add(midnight, days=1))
            yield Fact(Kind.DAY, match, res, days=DaySet((day,)))
        word = match.slots["DAYPART"].text
        hours = HOURS.get(spec.dayparts[word], MORNING)
        yield Fact(Kind.PART, match, res, part=PartOfDay(word, res.value, 0, hours))
        return
    if match.construction == "weekday_ref" and "REL_MARKER" not in match.slots:
        days = DaySet(weekday=start.weekday())
    elif match.construction == "month_day_ref":
        days = DaySet(day=start.day,
                      weekday=start.weekday() if "WEEKDAYFULL" in match.slots else None)
    elif match.construction == "calendar_date" and "YEAR" not in match.slots:
        days = DaySet(month=start.month,
                      day=start.day if end - start <= timedelta(days=1) else None)
    elif end - start <= timedelta(days=1):
        days = DaySet((DateSpan(midnight, civil_add(midnight, days=1)),))
    else:
        days = DaySet((res.value,))
    yield Fact(Kind.DAY, match, res, days=days)


def events_of(text, lang, anchor=MONDAY):
    """The words of the facts of each event, and the rules."""
    tokens, spec, facts = facts_of(text, lang, anchor)
    events, rules = split_events(facts, tokens, spec, text)
    assert set(map(id, facts)) == {id(fact) for event in events for fact in event}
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
    ("de", "Zahnarzt morgen ca. 9 Uhr", ["morgen 9 uhr"], groups.TOUCH),
    ("pt", "viajamos amanhã às 9", ["amanhã às 9"], groups.TOUCH),
    ("ru", "мы едем завтра в 9", ["завтра в 9"], groups.TOUCH),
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
     ["afternoon", "friday at 10"], groups.NOTHING_SHARED),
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
    # G7, a new clause opens at the clock: the composer keeps the two apart
    ("en", "Monday he said at 3 o'clock he left", ["monday", "at 3 o'clock"], groups.UNDECIDED),
    ("de", "Am Montag sagte er, um 3 Uhr ging er", ["montag", "um 3 uhr"], groups.UNDECIDED),
    ("pt", "na segunda ele disse às 3 horas saio", ["segunda", "às 3 horas"], groups.UNDECIDED),
    ("ru", "в понедельник он сказал в 3 часа ушёл", ["в понедельник", "в 3 часа"],
     groups.UNDECIDED),
    ("en", "remind me at 9 about the party on friday", ["at 9", "friday"], groups.UNDECIDED),
    ("en", "tonight we eat out, wake me at 7", ["tonight", "at 7"], groups.UNDECIDED),
    # a clause ends right behind the day: the composer joins the two
    ("en", "we have guests tomorrow, wake me at 7", ["tomorrow at 7"], groups.UNDECIDED),
]


@pytest.mark.parametrize("lang, text, expected, rule", SPLIT,
                         ids=[f"{row[0]}-{row[1]}" for row in SPLIT])
def test_split_events(lang, text, expected, rule):
    events, rules = events_of(text, lang)
    assert events == expected
    assert rule in rules
    assert rules.count(groups.TOUCH) + rules.count(groups.FILLS_KIND) \
        <= len(rules) - len(events) + 1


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
    ("pt", "sexta à noite às 2", Kind.DAY),
    ("pt", "na noite de sexta às 2", Kind.DAY),
    ("ru", "в пятницу ночью в 2", Kind.DAY),
    ("ru", "в пятницу в 2 ночью", Kind.CLOCK),
])
def test_part_belongs_to(lang, text, owner):
    tokens, spec, facts = facts_of(text, lang)
    (event,), _ = split_events(facts, tokens, spec, text)
    part = next(fact for fact in event if fact.kind is Kind.PART)
    assert part_belongs_to(part, event, tokens, spec) is owner
