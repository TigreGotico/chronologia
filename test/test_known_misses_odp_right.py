"""Known misses from the benchmark audit odp-right-recheck.

Each case is a native sentence. The gold comes from the benchmark dataset:
None means the sentence names no date. The tests are strict xfails: when a case
starts to pass, the run reports XPASS and the case must be removed.
"""
from datetime import datetime

import pytest

from chronologia import Reason, extract_timespan

ANCHOR = datetime(2017, 6, 27, 13, 4)
REFUSE = frozenset(Reason)


def read(text, lang):
    got = extract_timespan(text, lang, ANCHOR, refuse=REFUSE)
    return got and got.span.start


def xf(issue, cause):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"#{issue}: {cause}")


DAY = "inflected day word gives no reading"
DAYPART = "daypart after tomorrow dropped, reads 00:00"
MWR = "winter plus one reads today 00:00"
KAB = "ccetwa as rain reads as the winter season"
HOLIDAY = "holiday in a habitual sentence reads the date"

DATE_CASES = [
    pytest.param("Jeg glemte helt at købe ind, så dagens aftensmad bliver nok bare rugbrød med ost.", "da", "2017-06-27", marks=xf(1787, DAY), id="da-dagens"),
    pytest.param("Wie heeft er eigenlijk nog zin in de vandaagse vergadering, nu de airco op kantoor weer eens het loodje heeft gelegd?", "nl", "2017-06-27", marks=xf(1843, DAY), id="nl-vandaagse"),
    pytest.param("मेरी दादी कल के मेले के लिए अभी से ढेर सारी मिठाइयाँ बनाने में जुटी हैं।", "hi", "2017-06-28", id="hi-kal-ke"),
    pytest.param("बगीचे में लगे नए पौधों को कल की तेज़ धूप से बचाने के लिए माली ने उन पर हरी जाली डाल दी।", "hi", "2017-06-28", marks=xf(1843, "perfective main verb fits a hazard of either day"), id="hi-kal-ki"),
    pytest.param("Rega bem os tomateiros ao fim da tarde, que a canícula de amanhã promete ser impiedosa para a horta.", "pt-PT", "2017-06-28", marks=xf(1849, "canícula read as a day part, amanhã lost"), id="pt-PT-canicula"),
]

DAYPART_CASES = [
    pytest.param("Jeg skal hente min søster i lufthavnen i morgen tidlig, så jeg må nok gå tidligt i seng i aften.", "da", marks=xf(1845, DAYPART), id="da-morgen-tidlig"),
    pytest.param("Mañana temprano me toca llevar el carro al taller porque está sonando muy raro el motor.", "es-CO", marks=xf(1845, DAYPART), id="es-CO-manana-temprano-1"),
    pytest.param("Mi tía nos va a traer unos tamales recién hechos mañana temprano, así que no se le ocurra desayunar antes, mijo.", "es-CO", marks=xf(1845, DAYPART), id="es-CO-manana-temprano-2"),
]

NONE_CASES = [
    pytest.param("सियाळै री एक सवेर म्हारी दादीसा गांव रै कुवै माथै बैठी लोकगीत गावती मिळी, अर बा मीठी आवाज आज भी म्हारै कानां में गूंजै।", "mwr", marks=xf(1844, MWR), id="mwr-1"),
    pytest.param("सियाळै री एक धूंधळी सवेर में म्हारा दादोसा ऊंट लेय'र धोरां कानी निकळग्या, अर गांव आळा आज ई वां री बातां करै।", "mwr", marks=xf(1844, MWR), id="mwr-2"),
    pytest.param("म्हनै आज ई याद है के सियाळै री एक धूंधळी सवेर दादीसा चूल्है माथै बाजरी री रोटियां सेकती थकी म्हांनै जूनी कहाणियां सुणावता हा।", "mwr", marks=xf(1844, MWR), id="mwr-3"),
    pytest.param("सीयाळै रै एक दिन म्हैं गांव री सूनी गळियां में भटकतौ-भटकतौ उण जूनी हवेली तांई पूग ग्यौ, जठै दादीसा री बातां आज भी गूंजती लागै।", "mwr", marks=xf(1844, MWR), id="mwr-4"),
    pytest.param("Ccetwa tessebzeg aqendur-iw akk mi d-ffɣeɣ ɣer webrid.", "kab", marks=xf(1846, KAB), id="kab-1"),
    pytest.param("Tekkat ccetwa s ddehc ɣef uxxam-nneɣ, ihi nqell-d tiqbac akken ad nesseḥbes aman.", "kab", marks=xf(1846, KAB), id="kab-2"),
    pytest.param("Na varanda da avó, a primavera que ela plantou no vaso de barro já está cheia de flores amarelas.", "pt-PT", marks=xf(1817, "primavera as a plant noun reads as the season"), id="pt-PT-primavera"),
    pytest.param("Lá em casa, o bacalhau com todos é sagrado no Natal, e ninguém se atreve a sugerir outra coisa.", "pt-PT", marks=xf(1847, HOLIDAY), id="pt-PT-natal"),
    pytest.param("Lá em casa, o bacalhau com todos é sagrado na consoada, e ninguém se atreve a mudar a receita da avó.", "pt-PT", marks=xf(1847, HOLIDAY), id="pt-PT-consoada"),
    pytest.param("क्रिसमस की खुशबू वाले केक और कैरोल गीतों के बिना मुझे सर्दियाँ अधूरी-सी लगती हैं।", "hi", marks=xf(1847, HOLIDAY), id="hi-krismas"),
    pytest.param("¡Miércoles, se me regó el tinto encima del teclado del computador nuevo!", "es-CO", marks=xf(1848, "weekday as an interjection reads the date"), id="es-CO-miercoles"),
]


@pytest.mark.parametrize("text, lang, date", DATE_CASES)
def test_gold_date(text, lang, date):
    got = read(text, lang)
    assert got is not None and got.isoformat()[:10] == date


@pytest.mark.parametrize("text, lang", DAYPART_CASES)
def test_tomorrow_morning(text, lang):
    got = read(text, lang)
    assert got is not None and got.isoformat()[:10] == "2017-06-28" and 4 <= got.hour <= 12 and got.hour != 0


@pytest.mark.parametrize("text, lang", NONE_CASES)
def test_names_no_date(text, lang):
    assert read(text, lang) is None
