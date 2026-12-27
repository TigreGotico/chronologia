"""A count per month or year beside a weekday is not a rule for every week.

RFC 5545 has no part for "twice a month", so such a text gives no rule.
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
