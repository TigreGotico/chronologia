# -*- coding: utf-8 -*-
"""The "to" of a verb or of a place behind a day opens no range.

"remind me tomorrow to call mom at 8" is no range from tomorrow to 8 o'clock.
An unread word stands between the "to" and the clock, and it is no article and
no word of approximation.  The day stays, and the words behind it stay in the
remainder.  "tomorrow to about 8 pm" is still a range, and so are "tomorrow to
work by 8", with a word of an end, and a day to an end with a day of its own:
"june 30 to our wedding on july 7".

Days are of 2017: "28" is 28 June, "07-03" is 3 July.  The anchors are on
Tuesday 27 June, and every value is the same at each of them.
"""
from datetime import datetime, timedelta

import pytest

from chronologia import (extract_candidates, extract_event, extract_recurrence,
                         extract_timespan, extract_timespans)

ANCHORS = [datetime(2017, 6, 27, h, 4) for h in (9, 13, 22)]


def _day(text):
    return datetime.strptime("2017-" + (text if "-" in text else f"06-{text}"),
                             "%Y-%m-%d")


# the text, its day, and the words that stay
DAYS = {"en": """
remind me tomorrow to call mom at 8 | 28 | remind me to call mom at 8
remind me tomorrow to call at 8 pm | 28 | remind me to call at 8 pm
remind me on friday to pay at 9 | 30 | remind me to pay at 9
remind me on friday to pay the rent at 9 am | 30 | remind me to pay the rent at 9 am
set a reminder tomorrow to leave at 7 | 28 | set a reminder to leave at 7
remind me tomorrow to start at 8 | 28 | remind me to start at 8
remind me tomorrow to be there at 8 | 28 | remind me to be there at 8
remind me tomorrow to buy 2 tickets at 8 | 28 | remind me to buy 2 tickets at 8
remind me tomorrow to go to the gym at 8 | 28 | remind me to go to the gym at 8
remind me tomorrow to say hi at 8 | 28 | remind me to say hi at 8
remind me tomorrow to end work at 5 | 28 | remind me to end work at 5
flight tomorrow to the city of london at 8 | 28 | flight to the city of london at 8
remind me tomorrow to call mom at noon | 28 | remind me to call mom at noon
remind me tomorrow to call mom at half past 8 | 28 | remind me to call mom at half past 8
remind me tomorrow to call mom in the morning | 28 | remind me to call mom in the morning
remind me tomorrow to buy milk tonight | 28 | remind me to buy milk tonight
remind me on june 30 to pay the rent at 9 | 30 | remind me to pay the rent at 9
tomorrow i have to go to the doctor at 8 | 28 | i have to go to the doctor at 8
tomorrow i need to be at work at 8 | 28 | i need to be at work at 8
flight tomorrow to london at 8 | 28 | flight to london at 8
friday to church at 10 | 30 | to church at 10
wake me up tomorrow to go fishing at 5 am | 28 | wake me up to go fishing at 5 am
meet me tomorrow to discuss the plan at 3 pm | 28 | meet me to discuss the plan at 3 pm
remind me tomorrow to call mom | 28 | remind me to call mom
remind me tomorrow to call mom before 9 | 28 | remind me to call mom before 9
remind me the day after tomorrow to water the plants at 7 | 29 | remind me to water the plants at 7
saturday to the beach at 11 | 07-01 | to the beach at 11
remind me saturday to clean the garage at 10 am | 07-01 | remind me to clean the garage at 10 am
remind me next monday to renew my passport at 9 | 07-03 | remind me to renew my passport at 9
tell me tomorrow to take my pills at 9 pm | 28 | tell me to take my pills at 9 pm
train tomorrow to porto at 6:30 | 28 | train to porto at 6:30
we drive friday to my sister's at 5 pm | 30 | we drive to my sister's at 5 pm
i want tomorrow to sleep in the afternoon | 28 | i want to sleep in the afternoon
""", "fr": """
demain on va au cinéma ce soir | 28 | on va au cinéma ce soir
demain j'aide au déménagement | 28 | j'aide au déménagement
lundi on va au zoo | 07-03 | on va au zoo
le 30 juin je vais au tribunal | 30 | je vais au tribunal
"""}

# the text, its clock, and the words that stay: the day joins the clock
CLOCKS = {"en": """
remind me tomorrow at 8 to call | 28T08:00 | remind me to call
remind me to call mom tomorrow at 8 | 28T08:00 | remind me to call mom
""", "fr": """
demain au bureau à 8 heures | 28T08:00 | au bureau
demain au petit déjeuner à 8h | 28T08:00 | au petit déjeuner
demain je vais au médecin à 8h | 28T08:00 | je vais au médecin
demain je vais au marché à 9 heures | 28T09:00 | je vais au marché
demain on mange au restaurant à 20h | 28T20:00 | on mange au restaurant
demain rendez-vous au garage à 14h30 | 28T14:30 | rendez-vous au garage
vendredi je vais au travail à 7 heures | 30T07:00 | je vais au travail
vendredi on joue au foot à 18h | 30T18:00 | on joue au foot
lundi réunion au siège à 10h | 07-03T10:00 | réunion au siège
rappelle-moi demain d'aller au travail à 8 heures | 28T08:00 | rappelle-moi d'aller au travail
rappelle-moi vendredi de passer au pressing à 17h | 30T17:00 | rappelle-moi de passer au pressing
rappelle-moi demain de téléphoner au docteur à 9h | 28T09:00 | rappelle-moi de téléphoner au docteur
rappelle-moi lundi d'écrire au directeur à 11h | 07-03T11:00 | rappelle-moi d'écrire au directeur
demain je dois être au tribunal à 9h | 28T09:00 | je dois être au tribunal
demain on se retrouve au café à 15 heures | 28T15:00 | on se retrouve au café
on se voit demain au cinéma à 20:00 | 28T20:00 | on se voit au cinéma
vendredi cours au conservatoire à 16h | 30T16:00 | cours au conservatoire
demain apéro au jardin à 19h | 28T19:00 | apéro au jardin
samedi je vais au concert à 20h | 07-01T20:00 | je vais au concert
dimanche repas au village à 12h30 | 07-02T12:30 | repas au village
mercredi piscine au club à 17h | 28T17:00 | piscine au club
demain je passe au garage à 8h30 | 28T08:30 | je passe au garage
demain rendez-vous au stade à 19h | 28T19:00 | rendez-vous au stade
demain entraînement au gymnase à 18 heures | 28T18:00 | entraînement au gymnase
demain je dépose les enfants au collège à 8 heures | 28T08:00 | je dépose les enfants au collège
demain j'emmène le chat au vétérinaire à 11h | 28T11:00 | j'emmène le chat au vétérinaire
vendredi on dîne au japonais à 20h30 | 30T20:30 | on dîne au japonais
vendredi concert au parc à 21h | 30T21:00 | concert au parc
vendredi je serai au bureau à 9 heures | 30T09:00 | je serai au bureau
samedi match au stade à 15h | 07-01T15:00 | match au stade
samedi déjeuner au restaurant à 13 heures | 07-01T13:00 | déjeuner au restaurant
dimanche promenade au bois à 16h | 07-02T16:00 | promenade au bois
lundi je retourne au travail à 9h | 07-03T09:00 | je retourne au travail
lundi oral au lycée à 14 heures | 07-03T14:00 | oral au lycée
réveille-moi demain pour aller au marché à 6 heures | 28T06:00 | réveille-moi pour aller au marché
rappelle-moi demain d'appeler paul au bureau à 10h | 28T10:00 | rappelle-moi d'appeler paul au bureau
rappelle-moi samedi de mettre le rôti au four à 11h | 07-01T11:00 | rappelle-moi de mettre le rôti au four
rappelle-moi lundi de répondre au notaire à 15h | 07-03T15:00 | rappelle-moi de répondre au notaire
le 30 juin je vais au tribunal à 9h | 30T09:00 | je vais au tribunal
le 20 juillet au 5 rue de rome à 8h | 07-20T08:00 | au 5 rue de rome
demain au 5 rue de rome à 8h | 28T08:00 | au 5 rue de rome
"""}

# the text, its first and last day or clock, and the words that stay
RANGES = {"en": """
monday to friday | 07-03 | 07-07 |
today to friday | 27 | 30 |
monday to at least friday | 07-03 | 07-07 | at least
monday to about friday | 07-03 | 07-07 | about
monday to around friday | 07-03 | 07-07 | around
monday to early friday | 07-03 | 07-07 | early
monday to late friday | 07-03 | 07-07 | late
monday to sometime friday | 07-03 | 07-07 | sometime
monday to somewhere around friday | 07-03 | 07-07 | somewhere around
monday to maybe friday | 07-03 | 07-07 | maybe
monday to hopefully friday | 07-03 | 07-07 | hopefully
monday to the end of friday | 07-03 | 07-07 | the end of
monday to the start of friday | 07-03 | 07-07 | the start of
monday to end of day friday | 07-03 | 07-07 | end of day
monday to close of business friday | 07-03 | 07-07 | close of business
july to the month of august | 07-01 | 08-31 | the month of
june 30 to our wedding on july 7 | 30 | 07-07 | our wedding
tomorrow to almost 5 pm | 28T00:00 | 28T17:00 | almost
tomorrow to no more than 8 pm | 28T00:00 | 28T20:00 | no more than
monday to and including friday | 07-03 | 07-07 | and including
monday to or before friday | 07-03 | 07-07 | or before
monday to no later than friday | 07-03 | 07-07 | no later than
monday to at the latest friday | 07-03 | 07-07 | at the latest
monday to the following friday | 07-03 | 07-07 |
monday to the coming friday | 07-03 | 07-07 | the
june 5 to the end of june | 06-05 | 06-30 |
july 5 to around july 10 | 07-05 | 07-10 | around
july 5 to, say, july 10 | 07-05 | 07-10 | say
closed monday to friday for repairs | 07-03 | 07-07 | closed for repairs
tomorrow to around 8 pm | 28T00:00 | 28T20:00 | around
remind me to call the bank tomorrow morning | 28T06:00 | 28T11:59 | remind me to call the bank
monday 9 am to early evening friday | 07-03T09:00 | 07-07T20:59 | early
tomorrow until the party at 8 | 28T00:00 | 28T08:00 | the party
tomorrow until dinner at 8 | 28T00:00 | 28T08:00 | dinner
tomorrow to approx 6 pm | 28T00:00 | 28T18:00 | approx
tomorrow to precisely 6 pm | 28T00:00 | 28T18:00 | precisely
saturday to shortly before 5 pm | 07-01T00:00 | 07-01T17:00 | shortly before
tomorrow to slightly before 5 pm | 28T00:00 | 28T17:00 | slightly before
tomorrow to a bit after 5 pm | 28T00:00 | 28T17:00 | a bit after
tomorrow to a little after 5 pm | 28T00:00 | 28T17:00 | a little after
tomorrow to only 5 pm | 28T00:00 | 28T17:00 | only
tomorrow to high noon | 28T00:00 | 28T12:00 | high
open tomorrow to like 6 pm | 28T00:00 | 28T18:00 | open like
closed tomorrow to very early morning | 28T00:00 | 28T11:59 | closed very early
tomorrow to 8 or 9 pm | 28T00:00 | 28T21:00 | 8 or
going tomorrow to the beach until 6 pm | 28T00:00 | 28T18:00 | going the beach until
remind me tomorrow to work until 6 pm | 28T00:00 | 28T18:00 | remind me work until
remind me tomorrow to work till 6 pm | 28T00:00 | 28T18:00 | remind me work till
remind me tomorrow to work until about 6 pm | 28T00:00 | 28T18:00 | remind me work until about
remind me tomorrow to work until the meeting at 6 pm | 28T00:00 | 28T18:00 | remind me work until the meeting
going tomorrow to the beach until sunset at 8 pm | 28T00:00 | 28T20:00 | going the beach until sunset
block my calendar tomorrow to prepare the talk until 3 pm | 28T00:00 | 28T15:00 | block my calendar prepare the talk until
going tomorrow to the beach til 6 pm | 28T00:00 | 28T18:00 | going the beach til
going tomorrow to the beach 'til 6 pm | 28T00:00 | 28T18:00 | going the beach 'til
going tomorrow to the beach up to 6 pm | 28T00:00 | 28T18:00 | going the beach up to
going tomorrow to the beach through 6 pm | 28T00:00 | 28T18:00 | going the beach through
off tomorrow to rest til noon | 28T00:00 | 28T12:00 | off rest til
block my calendar tomorrow to write til 3 pm | 28T00:00 | 28T15:00 | block my calendar write til
remind me tomorrow to work up to 6 pm | 28T00:00 | 28T18:00 | remind me work up to
remind me tomorrow to call mom before 9 am | 28T00:00 | 28T09:00 | remind me call mom before
remind me tomorrow to finish this by 5 pm | 28T00:00 | 28T17:00 | remind me finish this by
remind me tomorrow to be there no later than 9 am | 28T00:00 | 28T09:00 | remind me be there no later than
open saturday to closing time at 6 pm | 07-01T00:00 | 07-01T18:00 | open closing time
open saturday to circa 6 pm | 07-01T00:00 | 07-01T18:00 | open circa
open saturday to dusk at 8 pm | 07-01T00:00 | 07-01T20:00 | open dusk
open tomorrow to something like 7 pm | 28T00:00 | 28T19:00 | open something like
open tomorrow to as late as 6 pm | 28T00:00 | 28T18:00 | open as late as
open tomorrow to and including 6 pm | 28T00:00 | 28T18:00 | open and including
open tomorrow to beyond 9 pm | 28T00:00 | 28T21:00 | open beyond
going tomorrow to a conference ending at 6 pm | 28T00:00 | 28T18:00 | going a conference ending
open tomorrow to the public to 6 pm | 28T00:00 | 28T18:00 | open the public to
open tomorrow to the public to 18:00 | 28T00:00 | 28T18:00 | open the public to
open tomorrow to the public to six pm | 28T00:00 | 28T18:00 | open the public to
i want tomorrow to sleep in to noon | 28T00:00 | 28T12:00 | i want sleep in to
""", "fr": """
lundi au vendredi | 07-03 | 07-07 |
lundi au plus tard vendredi | 07-03 | 07-07 | plus tard
lundi au jeudi soir | 07-03T00:00 | 07-06T23:59 |
lundi au mercredi matin | 07-03T00:00 | 07-05T11:59 |
du lundi au vendredi | 07-03 | 07-07 |
du lundi au vendredi à 8 heures | 07-03T00:00 | 07-07T08:00 |
du lundi au mercredi fermé pour travaux | 07-03 | 07-05 | fermé pour travaux
demain au plus tard à 8 heures | 28T00:00 | 28T08:00 | plus tard
lundi au moins mercredi | 07-03 | 07-05 | moins
juillet au mois de septembre | 07-01 | 09-30 | mois de
lundi au plus vendredi | 07-03 | 07-07 | plus
lundi au plus tôt mercredi | 07-03 | 07-05 | plus tôt
ouvert lundi au vendredi | 07-03 | 07-07 | ouvert
congés lundi au jeudi | 07-03 | 07-06 | congés
stage lundi au vendredi à lyon | 07-03 | 07-07 | stage à lyon
1er juillet au 5 juillet | 07-01 | 07-05 |
mercredi au samedi | 28 | 07-01 |
demain au petit matin | 28T00:00 | 28T11:59 | petit
ouvert demain au grand maximum 18h | 28T00:00 | 28T18:00 | ouvert grand maximum
demain au beau milieu de l'après-midi | 28T00:00 | 28T17:59 | beau milieu de l
demain au tout début de l'après-midi | 28T00:00 | 28T17:59 | tout début de l
demain au bureau jusqu'à 18h | 28T00:00 | 28T18:00 | bureau jusqu'à
demain au bureau jusqu'à environ 18h | 28T00:00 | 28T18:00 | bureau jusqu'à environ
demain au bureau jusqu'à la réunion à 18h | 28T00:00 | 28T18:00 | bureau jusqu'à la réunion
demain au musée jusqu'à la fermeture à 18h | 28T00:00 | 28T18:00 | musée jusqu'à la fermeture
samedi au marché jusqu'à midi | 07-01T00:00 | 07-01T12:00 | marché jusqu'à
ouvert demain au grand maximum jusqu'à 18h | 28T00:00 | 28T18:00 | ouvert grand maximum jusqu'à
demain au bureau jusqu à 18h | 28T00:00 | 28T18:00 | bureau jusqu
demain au bureau jusqu' à 18h | 28T00:00 | 28T18:00 | bureau jusqu
demain au bureau jusqu'a 18h | 28T00:00 | 28T18:00 | bureau jusqu'a
demain au bureau jusqu’à 18h | 28T00:00 | 28T18:00 | bureau jusqu’à
samedi au parc jusqu à midi | 07-01T00:00 | 07-01T12:00 | parc jusqu
demain au bureau avant 8h | 28T00:00 | 28T08:00 | bureau avant
demain au bureau d'ici 18h | 28T00:00 | 28T18:00 | bureau d'ici
demain au bureau pour 9h | 28T00:00 | 28T09:00 | bureau pour
demain au bureau vers 9h | 28T00:00 | 28T09:00 | bureau vers
demain au bureau au plus tard à 18h | 28T00:00 | 28T18:00 | bureau au plus tard
demain au bureau au maximum à 18h | 28T00:00 | 28T18:00 | bureau au maximum
demain au bureau pas plus tard que 18h | 28T00:00 | 28T18:00 | bureau pas plus tard que
demain au bureau l'après-midi | 28T00:00 | 28T17:59 | bureau l
demain au marché le matin | 28T00:00 | 28T11:59 | marché
demain au bureau la nuit | 28T00:00 | 28T03:59 | bureau la
demain au bureau jusqua 18h | 28T00:00 | 28T18:00 | bureau jusqua
demain au bureau jusquà 18h | 28T00:00 | 28T18:00 | bureau jusquà
samedi au parc jusqua midi | 07-01T00:00 | 07-01T12:00 | parc jusqua
demain au bureau jusquau dîner à 20h | 28T00:00 | 28T20:00 | bureau jusquau dîner
demain au bureau jusquaux vêpres à 18h | 28T00:00 | 28T18:00 | bureau jusquaux vêpres
demain au bureau à peu près 18h | 28T00:00 | 28T18:00 | bureau à peu près
demain au bureau a peu pres 18h | 28T00:00 | 28T18:00 | bureau a peu pres
demain au bureau pas après 18h | 28T00:00 | 28T18:00 | bureau pas après
demain au bureau pas apres 18h | 28T00:00 | 28T18:00 | bureau pas apres
demain au bureau au maxi 18h | 28T00:00 | 28T18:00 | bureau au maxi
ouvert demain au pire à 18h | 28T00:00 | 28T18:00 | ouvert pire
demain au bureau au mieux 18h | 28T00:00 | 28T18:00 | bureau au mieux
demain au bureau fin à 17h | 28T00:00 | 28T17:00 | bureau fin
demain au bureau dici 9h | 28T00:00 | 28T09:00 | bureau dici
"""}


def _rows(table):
    return [pytest.param(lang, *[c.strip() for c in line.split("|")], id=line)
            for lang, lines in table.items() for line in lines.strip().splitlines()]


def _value(text):
    """The start and the end of a day or of the minute of a clock."""
    if "T" not in text:
        return _day(text), _day(text) + timedelta(days=1)
    day, clock = text.split("T")
    start = datetime.combine(_day(day), datetime.strptime(clock, "%H:%M").time())
    return start, start + timedelta(minutes=1)


def _check(lang, text, start, end, remainder, anchor):
    got = extract_timespan(text, lang, anchor)
    assert (got.span.start, got.span.end, got.remainder) == (start, end, remainder)
    for first in (extract_timespans(text, lang, anchor)[0],
                  extract_candidates(text, lang, anchor)[0],
                  extract_event(text, lang, anchor)):
        assert (first.span.start, first.span.end) == (start, end)
    assert extract_recurrence(text, lang, anchor) is None


@pytest.mark.parametrize("anchor", ANCHORS, ids="{:%H}h".format)
@pytest.mark.parametrize("lang,text,value,remainder", _rows(DAYS) + _rows(CLOCKS))
def test_the_to_of_a_verb_or_a_place(lang, text, value, remainder, anchor):
    _check(lang, text, *_value(value), remainder, anchor)


@pytest.mark.parametrize("anchor", ANCHORS, ids="{:%H}h".format)
@pytest.mark.parametrize("lang,text,first,last,remainder", _rows(RANGES))
def test_the_to_of_a_range(lang, text, first, last, remainder, anchor):
    _check(lang, text, _value(first)[0], _value(last)[1], remainder, anchor)


# without the range "15 to five" is a clock of another day, and "5 de" vetoes the
# date of a month; the end of these ranges is not right
@pytest.mark.parametrize("anchor", ANCHORS, ids="{:%H}h".format)
@pytest.mark.parametrize("lang,text,day", [
    ("en", "july 15 to five ish in the evening", "07-15"),
    ("en", "july 15 to around five ish in the evening", "07-15"),
    ("en", "july 15 to five or six in the evening", "07-15"),
    ("en", "july 15 to first thing in the evening", "07-15"),
    ("en", "july fifteen to five ish in the evening", "07-15"),
    ("en", "remind me on july 20 to 5 star hotel at 8 pm", "07-20"),
    ("en", "remind me on 20 july to 5 star hotel at 8 pm", "07-20"),
    ("en", "remind me on july 20 to ten pin bowling at 8 pm", "07-20"),
    ("en", "remind me on july 20 to a 5 star hotel at 8 pm", "07-20"),
    ("en", "remind me on july 20 to call 5 of my friends at 8 pm", "07-20"),
    ("fr", "le 20 juillet au 5 de la rue de rome à 8h", "07-20"),
])
def test_a_number_behind_a_month_date_keeps_the_day(lang, text, day, anchor):
    assert extract_timespan(text, lang, anchor).span.start == _day(day)


# the day joins the clock behind the verb; the anchor is 13:04
JOINED = {"en": """
remind me tomorrow to call mom at 8 | 28T08:00
remind me tomorrow to call at 8 pm | 28T20:00
remind me on friday to pay at 9 | 30T09:00
set a reminder tomorrow to leave at 7 | 28T07:00
tomorrow i have to go to the doctor at 8 | 28T08:00
remind me at 8 to call mom at 9 | 27T20:00
remind me tomorrow morning to call mom at 8 | 28T08:00
remind me on friday to call mom on sunday | 30
""", "da": """
mind mig i morgen om at gå til lægen klokken 8 | 28T08:00
""", "nb": """
minn meg i morgen på å gå til legen klokken 8 | 28T08:00
""", "sv": """
påminn mig i morgon att gå till affären klockan 8 | 28T08:00
""", "cs": """
zítra jdu do práce v 8 | 28T08:00
""", "sk": """
zajtra idem do práce o 8 | 28T08:00
""", "sl": """
jutri grem do zdravnika ob 8 | 28T08:00
""", "uk": """
завтра йти до лікаря о 8 | 28T08:00
""", "ru": """
завтра дойти до врача в 8 | 28T08:00
""", "it": """
domani al lavoro alle 8 | 28T08:00
domani vado al mare alle 8 | 28T08:00
domani vado al mercato alle 9 | 28T09:00
domani ceniamo al ristorante alle 20 | 28T20:00
venerdì devo essere al lavoro alle 7 | 30T07:00
venerdì giochiamo al parco alle 18 | 30T18:00
lunedì riunione al ministero alle 10 | 07-03T10:00
ricordami domani di andare al lavoro alle 8 | 28T08:00
ricordami domani di telefonare al dottore alle 9 | 28T09:00
ricordami venerdì di passare al supermercato alle 17 | 30T17:00
ricordami lunedì di scrivere al direttore alle 11 | 07-03T11:00
domani devo essere al tribunale alle 9 | 28T09:00
domani ci troviamo al bar alle 15 | 28T15:00
ci vediamo domani al cinema alle 20:00 | 28T20:00
venerdì lezione al conservatorio alle 16 | 30T16:00
sabato vado al concerto alle 20 | 07-01T20:00
domenica pranzo al mare alle 12:30 | 07-02T12:30
mercoledì nuoto al circolo alle 17 | 28T17:00
sabato parrucchiere al centro alle 10 | 07-01T10:00
venerdì riunione al comune alle 16:30 | 30T16:30
svegliami venerdì per andare al porto alle 5 | 30T05:00
domani passo al garage alle 8:30 | 28T08:30
domani appuntamento al campo alle 19 | 28T19:00
domani porto i bambini al nido alle 8 | 28T08:00
domani porto il gatto al veterinario alle 11 | 28T11:00
venerdì ceniamo al giapponese alle 20:30 | 30T20:30
venerdì concerto al parco alle 21 | 30T21:00
venerdì sarò al lavoro alle 9 | 30T09:00
sabato partita al campo alle 15 | 07-01T15:00
sabato pranzo al ristorante alle 13 | 07-01T13:00
domenica passeggiata al lago alle 16 | 07-02T16:00
lunedì torno al lavoro alle 9 | 07-03T09:00
lunedì esame al liceo alle 14 | 07-03T14:00
svegliami domani per andare al mercato alle 6 | 28T06:00
ricordami domani di chiamare paolo al lavoro alle 10 | 28T10:00
ricordami sabato di mettere l'arrosto al forno alle 11 | 07-01T11:00
ricordami lunedì di rispondere al notaio alle 15 | 07-03T15:00
il 30 giugno vado al tribunale alle 9 | 30T09:00
domani al 5 di via roma alle 8 | 28T08:00
""", "pt": """
amanhã vou até à loja às 8 | 28T08:00
"""}


@pytest.mark.xfail(strict=True, reason="the day does not join the clock behind "
                   "a verb or a place: TigreGotico/chronologia#2629")
@pytest.mark.parametrize("lang,text,value", _rows(JOINED))
def test_the_day_joins_the_clock_behind_a_verb(lang, text, value):
    got = extract_timespan(text, lang, ANCHORS[1])
    assert (got.span.start, got.span.end) == _value(value)
