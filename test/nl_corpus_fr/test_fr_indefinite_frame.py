"""An indefinite article before a day-part noun sets a scene and names no date.

"Un matin d'automne", "par une nuit d'hiver" and "un beau jour" place a story
at no day.  The frame lists are ``fr/marker_frame_indef.voc`` and
``fr/marker_frame_noun.voc`` (TLFi attestations).  The same nouns with a
deictic, a relative word, a weekday or a number still name a date.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.  Day
parts follow the CLDR 47 ``fr`` bands: nuit [00:00, 04:00), matin
[04:00, 12:00), après-midi [12:00, 18:00), soir [18:00, 24:00).
"""
from datetime import datetime as dt

import pytest

from ._corpus import ad, nomatch, span

NO_DATE = [
    "Un matin de printemps, le facteur a sonné deux fois.",
    "Par une nuit d'hiver, les loups sont descendus au village.",
    "Un beau jour, elle a quitté la ville sans prévenir.",
    "Un soir d'orage, nous avons perdu l'électricité.",
    "Une après-midi de soleil suffit à sécher le linge.",
    "Par une belle soirée d'été, ils ont dansé sur la place.",
    "Une nuit de tempête, le phare s'est éteint.",
    "Un matin de brume, le bateau n'est pas sorti du port.",
    "Un soir d'automne, mon grand-père m'a raconté la guerre.",
    "Une soirée de pluie, on a joué aux cartes près du feu.",
    "Par un jour de vent, le cerf-volant s'est envolé.",
    "Un matin d'été, les cigales chantaient déjà.",
    "Une belle matinée de printemps commençait au jardin.",
    "Un beau matin, le chat est revenu à la maison.",
    "Une nuit d'été, nous avons vu des étoiles filantes.",
    "Un soir de neige, la route du col était fermée.",
    "Par une nuit sans lune, les contrebandiers ont passé la frontière.",
]


@pytest.mark.parametrize("text", NO_DATE)
def test_indefinite_frame_is_no_date(text):
    nomatch(text)


KEEP = [
    ("Je l'ai vu ce matin au marché.", dt(2017, 6, 27, 4), dt(2017, 6, 27, 12)),
    ("On se retrouve ce soir chez Paul.", dt(2017, 6, 27, 18), dt(2017, 6, 28)),
    ("Il part demain matin pour Lyon.", dt(2017, 6, 28, 4), dt(2017, 6, 28, 12)),
    ("Le concert a lieu demain soir.", dt(2017, 6, 28, 18), dt(2017, 6, 29)),
    ("Nous avons dîné dehors hier soir.", dt(2017, 6, 26, 18), dt(2017, 6, 27)),
    ("Elle a appelé hier matin.", dt(2017, 6, 26, 4), dt(2017, 6, 26, 12)),
    ("La réunion est cet après-midi.", dt(2017, 6, 27, 12), dt(2017, 6, 27, 18)),
    ("Je passerai demain après-midi.", dt(2017, 6, 28, 12), dt(2017, 6, 28, 18)),
    ("Il a plu hier après-midi.", dt(2017, 6, 26, 12), dt(2017, 6, 26, 18)),
    ("Rendez-vous le matin du 3 mai 2018.", dt(2018, 5, 3, 4), dt(2018, 5, 3, 12)),
    ("Le feu d'artifice est le soir du 14 juillet 2018.", dt(2018, 7, 14, 18), dt(2018, 7, 15)),
    ("La fête commence le soir du 31 décembre 2018.", dt(2018, 12, 31, 18), dt(2019, 1, 1)),
    ("On joue au tennis lundi soir.", dt(2017, 7, 3, 18), dt(2017, 7, 4)),
    ("Le marché a lieu vendredi matin.", dt(2017, 6, 30, 4), dt(2017, 6, 30, 12)),
    ("Ils arrivent samedi après-midi.", dt(2017, 7, 1, 12), dt(2017, 7, 1, 18)),
    ("Nous partons jeudi soir.", dt(2017, 6, 29, 18), dt(2017, 6, 30)),
    ("Le plombier vient mercredi matin.", dt(2017, 6, 28, 4), dt(2017, 6, 28, 12)),
    ("On se voit après-demain soir.", dt(2017, 6, 29, 18), dt(2017, 6, 30)),
    ("Je l'ai croisé avant-hier matin.", dt(2017, 6, 25, 4), dt(2017, 6, 25, 12)),
    ("Le train part demain à 8 heures du matin.", dt(2017, 6, 28, 8), None),
    ("Le dîner est demain à 9 heures du soir.", dt(2017, 6, 28, 21), None),
    ("Le résultat arrive dans un jour.", dt(2017, 6, 28, 13, 4), None),
    ("Le résultat arrive dans deux jours.", dt(2017, 6, 29, 13, 4), None),
    ("Il est parti il y a un jour.", dt(2017, 6, 26, 13, 4), None),
    ("J'en ai un demain matin.", dt(2017, 6, 28, 4), dt(2017, 6, 28, 12)),
    ("J'en ai une demain soir.", dt(2017, 6, 28, 18), dt(2017, 6, 29)),
    ("Il y en a un demain après-midi.", dt(2017, 6, 28, 12), dt(2017, 6, 28, 18)),
    ("J'en ai un lundi matin.", dt(2017, 7, 3, 4), dt(2017, 7, 3, 12)),
    ("J'en ai encore un jeudi soir.", dt(2017, 6, 29, 18), dt(2017, 6, 30)),
    ("Tu en as une vendredi matin ?", dt(2017, 6, 30, 4), dt(2017, 6, 30, 12)),
    ("On s'en fait un samedi soir ?", dt(2017, 7, 1, 18), dt(2017, 7, 2)),
    ("On en a vu un hier soir.", dt(2017, 6, 26, 18), dt(2017, 6, 27)),
    ("Un ce soir, un demain matin.", dt(2017, 6, 27, 18), dt(2017, 6, 28)),
    ("Ils se sont mariés le jour de Noël 2018.", dt(2018, 12, 25), dt(2018, 12, 26)),
]


@pytest.mark.parametrize("text,start,end", KEEP)
def test_daypart_noun_with_a_date_keeps_its_reading(text, start, end):
    s = span(text)
    assert s.start == ad(start), f"{text!r} resolved to {s}"
    if end is not None:
        assert s.end == ad(end), f"{text!r} resolved to {s}"


# "d'ici" is a two-token lead ("d", "ici"): the count still runs from now.
# The next business day after Tuesday 2017-06-27 is Wednesday 2017-06-28.
@pytest.mark.parametrize("text", [
    "Votre commande part d'ici un jour ouvré.",
    "Le dossier sera traité d'ici un jour ouvrable.",
    "La réponse arrive dans un jour ouvré.",
])
def test_lead_before_article_counts_one_business_day(text):
    s = span(text)
    assert (s.start.year, s.start.month, s.start.day) == (2017, 6, 28), f"{text!r} resolved to {s}"


def test_bare_article_business_day_is_no_date():
    nomatch("Pour beaucoup d'infirmières, un jour ouvré semble long.")
