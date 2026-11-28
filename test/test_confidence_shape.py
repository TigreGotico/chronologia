# -*- coding: utf-8 -*-
"""A reading with the false-date shape scores below a marked real date.

A lone season or month word with no temporal marker in front of it is a
common noun in prose ("o verão estava quente"), and a reading that leaves a
time unit of its own phrase unread ("el viernes de la otra semana") explains
only part of it.  Each sentence pair below is in one locale: the false-date
sentence and a sentence where the same word is a date, marked by a
preposition.
"""
from datetime import datetime

import pytest

from chronologia.extract import extract_candidates
from chronologia.extract.confidence import (_STRANDED_FACTOR,
                                            _UNANCHORED_FACTOR,
                                            anchoring_factor, stranded_factor)
from chronologia.extract.timespan import _timespan_engine
from chronologia.extract.model import Match, Token

ANCHOR = datetime(2017, 6, 27, 13, 4)

PAIRS = [
    ("pt-PT", "O verão estava muito quente e seco.",
     "No verão vamos todos à praia."),
    ("pt-BR", "O verão daquele ano foi muito chuvoso.",
     "No verão vamos viajar para o Nordeste."),
    ("es-CO", "Me compré ropa de verano.",
     "En verano vamos a la playa con mi abuela."),
    ("fr", "Les ingénieurs ont envoyé un petit robot explorer la surface "
           "poussiéreuse de Mars.",
     "Nous partirons en mars pour voir ma grand-mère."),
    ("fr", "L'été était très chaud et sec.",
     "Nous irons à la plage en été."),
]


@pytest.mark.parametrize("lang,false_text,real_text", PAIRS)
def test_lone_period_word_scores_below_marked_date(lang, false_text,
                                                   real_text):
    false = extract_candidates(false_text, lang, ANCHOR)
    real = extract_candidates(real_text, lang, ANCHOR)
    assert false and real, (false, real)
    assert false[0].confidence < real[0].confidence, (
        false[0], real[0])


def test_stranded_unit_scores_below_whole_reading():
    # the daypart reading leaves "de une heure à cinq heures" unread
    stranded = extract_candidates(
        "La réunion du comité se tiendra cet après-midi de une heure à cinq "
        "heures dans la grande salle.", "fr", ANCHOR)
    whole = extract_candidates(
        "La réunion du comité se tiendra cet après-midi dans la grande "
        "salle.", "fr", ANCHOR)
    assert stranded[0].construction == whole[0].construction == "daypart_ref"
    assert stranded[0].confidence == pytest.approx(
        whole[0].confidence * _STRANDED_FACTOR, abs=1e-3)


def _tokens(*words):
    return [Token(text=w, raw=w, index=i) for i, w in enumerate(words)]


class TestAnchoringFactor:
    spec = _timespan_engine("pt-PT").spec

    def test_article_and_lone_season_is_unanchored(self):
        toks = _tokens("o", "verão", "estava", "quente")
        m = Match("season_ref", (0, 2), {})
        assert anchoring_factor(m, toks, self.spec) == _UNANCHORED_FACTOR

    def test_preposition_before_the_span_anchors(self):
        toks = _tokens("vamos", "em", "março")
        m = Match("calendar_date", (2, 3), {})
        assert anchoring_factor(m, toks, self.spec) == 1.0

    def test_of_word_does_not_anchor(self):
        # "de" is both "of" and "from"; as "of" it links nouns
        toks = _tokens("festa", "de", "verão")
        m = Match("season_ref", (2, 3), {})
        assert anchoring_factor(m, toks, self.spec) == _UNANCHORED_FACTOR

    def test_weekday_alone_is_not_judged(self):
        toks = _tokens("sábado", "vamos", "à", "praia")
        m = Match("weekday_ref", (0, 1), {})
        assert anchoring_factor(m, toks, self.spec) == 1.0

    def test_no_tokens_is_neutral(self):
        m = Match("season_ref", (0, 1), {})
        assert anchoring_factor(m, (), self.spec) == 1.0


class TestStrandedFactor:
    spec = _timespan_engine("fr").spec

    def test_unit_after_function_words(self):
        toks = _tokens("cet", "après midi", "de", "1", "heure")
        toks[3] = Token(text="1", raw="une", index=3, is_number=True, value=1)
        m = Match("daypart_ref", (0, 2), {})
        assert stranded_factor(m, toks, self.spec) == _STRANDED_FACTOR

    def test_content_word_ends_the_phrase(self):
        toks = _tokens("noël", "chez", "mamie", "cette", "année")
        m = Match("holiday_ref", (0, 1), {})
        assert stranded_factor(m, toks, self.spec) == 1.0

    def test_clause_break_ends_the_phrase(self):
        toks = _tokens("cet", "après midi", "et", "la", "semaine")
        toks[2] = Token(text="et", raw="et", index=2, break_before=True)
        m = Match("daypart_ref", (0, 2), {})
        assert stranded_factor(m, toks, self.spec) == 1.0


@pytest.mark.parametrize("lang,words", [
    ("fr", ("à", "19", "heures")),
    ("pt-PT", ("às", "7", "horas")),
])
def test_clock_hour_word_is_not_stranded(lang, words):
    # the hour word belongs to the clock that the span ends on
    spec = _timespan_engine(lang).spec
    toks = _tokens(*words)
    toks[1] = Token(text=words[1], raw=words[1], index=1, is_number=True,
                    value=int(words[1]))
    m = Match("clock_time", (0, 2), {})
    assert stranded_factor(m, toks, spec) == 1.0


@pytest.mark.parametrize("words,construction", [
    (("no", "dia", "3", "horas", "depois"), "month_day_ref"),
    (("em", "2020", "horas"), "year_ref"),
])
def test_hour_word_after_non_clock_number_is_stranded(words, construction):
    # a day or a year that ends on a number does not own the hour word
    spec = _timespan_engine("pt-PT").spec
    toks = _tokens(*words)
    n = words.index("horas") - 1
    toks[n] = Token(text=words[n], raw=words[n], index=n, is_number=True,
                    value=int(words[n]))
    m = Match(construction, (0, n + 1), {})
    assert stranded_factor(m, toks, spec) == _STRANDED_FACTOR


def test_pt_day_before_hour_word_scores_stranded():
    cands = extract_candidates("Cheguei no dia 3 horas depois do previsto",
                               "pt-PT", ANCHOR)
    day = [c for c in cands if c.construction == "month_day_ref"
           and c.remainder.startswith("Cheguei horas")]
    assert day and day[0].confidence < 0.7, cands


def test_fr_clock_runner_up_keeps_its_score():
    # "à 19" scores like "19 heures": the same claim on the same region
    cands = extract_candidates("à 19 heures", "fr", ANCHOR)
    by_span = {c.char_span: c.confidence for c in cands}
    assert by_span[(0, 4)] == by_span[(2, 11)], by_span
