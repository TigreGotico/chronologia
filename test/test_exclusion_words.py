"""The day behind "except" is not the answer, in each language with a word for it."""
from datetime import datetime

import pytest

from chronologia import extract_timespan, extract_timespans

_NOW = datetime(2017, 6, 27, 14, 4)  # a Tuesday
_FRIDAY = datetime(2017, 6, 30)

_EXCLUDED = [
    ("ru", "каждый день кроме пятницы"),
    ("ru", "каждый день за исключением пятницы"),
    ("uk", "будь-який день крім п'ятниці"),
    ("uk", "щодня за винятком п'ятниці"),
    ("be", "кожны дзень акрамя пятніцы"),
    ("be", "кожны дзень за выключэннем пятніцы"),
    ("bg", "всеки ден освен петък"),
    ("bg", "всеки ден освен в петък"),
    ("mk", "секој ден освен петок"),
    ("hr", "svaki dan osim petka"),
    ("hr", "svaki dan s iznimkom petka"),
    ("sr", "сваки дан осим петка"),
    ("sr", "сваки дан са изузетком петка"),
    ("sr", "svaki dan osim petka"),
    ("sl", "vsak dan razen v petek"),
    ("pl", "każdy dzień oprócz piątku"),
    ("pl", "każdy dzień z wyjątkiem piątku"),
    ("cs", "každý den kromě pátku"),
    ("cs", "každý den s výjimkou pátku"),
    ("sk", "každý deň okrem piatku"),
    ("sk", "každý deň s výnimkou piatku"),
    ("sv", "varje dag utom fredag"),
    ("sv", "varje dag förutom på fredag"),
    ("da", "hver dag undtagen fredag"),
    ("nb", "hver dag unntatt fredag"),
    ("nn", "kvar dag unntatt fredag"),
    ("nn", "kvar dag unnateke fredag"),
    ("nl", "elke dag behalve vrijdag"),
    ("nl", "elke dag behalve op vrijdag"),
    ("ca", "cada dia excepte divendres"),
    ("gl", "todos os días agás o venres"),
    ("gl", "todos os días excepto o venres"),
    ("el", "κάθε μέρα εκτός από Παρασκευή"),
    ("el", "κάθε μέρα εκτός από την Παρασκευή"),
    ("el", "όλες τις μέρες εκτός Παρασκευής"),
    ("fi", "joka päivä paitsi perjantaina"),
    ("fi", "kauppa on auki kaikkina päivinä paitsi perjantaina"),
    ("hu", "minden nap, kivéve pénteken"),
    ("lt", "kiekvieną dieną, išskyrus penktadienį"),
    ("lv", "katru dienu, izņemot piektdienu"),
    ("eo", "ĉiutage krom vendredo"),
    ("is", "alla daga nema föstudag"),
    ("ro", "în fiecare zi cu excepția zilei de vineri"),
    ("en", "every day excluding friday"),
    ("uk", "щодня окрім п'ятниці"),
    ("bg", "всеки ден с изключение на петък"),
    ("ru", "все дни кроме пятницы"),
    ("ru", "ежедневно, кроме пятницы"),
    ("uk", "усі дні крім п'ятниці"),
    ("be", "штодня акрамя пятніцы"),
    ("bg", "всички дни освен петък"),
    ("mk", "сите денови освен петок"),
    ("hr", "sve dane osim petka"),
    ("pl", "codziennie oprócz piątku"),
    ("cs", "všechny dny kromě pátku"),
    ("sk", "všetky dni okrem piatku"),
    ("sv", "alla dagar utom fredag"),
    ("da", "alle dage undtagen fredag"),
    ("nb", "alle dager unntatt fredag"),
    ("nl", "dagelijks behalve vrijdag"),
    ("ca", "tots els dies excepte divendres"),
    ("fi", "päivittäin paitsi perjantaina"),
    ("hu", "naponta, kivéve pénteken"),
    ("lt", "visomis dienomis, išskyrus penktadienį"),
    ("lv", "visas dienas, izņemot piektdienu"),
    ("eo", "ĉiuj tagoj krom vendredo"),
    ("is", "opið alla daga nema á föstudag"),
    ("is", "hvern dag nema föstudag"),
    ("ro", "zilnic cu excepția zilei de vineri"),
    # all but friday
    ("sv", "alla utom fredag"),
    ("nl", "alle behalve vrijdag"),
    ("en", "any time but friday"),
    # closed in another clause or sentence
    ("en", "we were closed. open every day excluding friday"),
    ("en", "we are closed. every day but friday"),
    ("en", "we are closed now, open every day but friday"),
    ("en", "the shop is closed now and open every day but friday"),
    ("en", "the office is closed, call me any day but friday"),
    ("en", "we're closed at the moment, come any day but friday"),
    ("en", "the case is closed, you can call every day but friday"),
    ("en", "the ticket is closed call me any day but friday"),
    ("en", "the ticket is closed, call me any day excluding friday"),
    ("nl", "de deur is dicht, bel elke dag behalve vrijdag"),
    ("ru", "телефон не работает, пиши каждый день кроме пятницы"),
]


@pytest.mark.parametrize("lang,text", _EXCLUDED)
def test_the_excluded_day_is_no_reading(lang, text):
    assert extract_timespan(text, lang, _NOW) is None


@pytest.mark.parametrize("lang,text", _EXCLUDED)
def test_the_excluded_day_is_no_mention(lang, text):
    assert extract_timespans(text, lang, _NOW) == []


@pytest.mark.parametrize("lang,text", [
    # an exception of a person, or "besides that", says nothing about the day
    ("ru", "кроме Ивана все придут в пятницу"),
    ("ru", "кроме того, в пятницу магазин закрыт"),
    ("uk", "крім того, у п'ятницю магазин зачинений"),
    ("be", "акрамя таго, у пятніцу крама зачынена"),
    ("bg", "освен това в петък магазинът е затворен"),
    ("mk", "освен тоа во петок продавницата е затворена"),
    ("hr", "osim toga u petak je trgovina zatvorena"),
    ("sr", "осим тога у петак је радња затворена"),
    ("sl", "razen tega je v petek trgovina zaprta"),
    ("pl", "oprócz tego w piątek sklep jest zamknięty"),
    ("cs", "kromě toho v pátek je obchod zavřený"),
    ("sk", "okrem toho v piatok je obchod zatvorený"),
    ("sv", "alla utom Anna kommer på fredag"),
    ("da", "alle undtagen Anna kommer på fredag"),
    ("nb", "alle unntatt Anna kommer på fredag"),
    ("nl", "iedereen behalve Emma komt vrijdag"),
    ("ca", "tothom excepte en Joan ve divendres"),
    ("gl", "todos agás Xoán veñen o venres"),
    ("el", "είμαι εκτός γραφείου την Παρασκευή"),
    # the same word is "out", "not only" or "safe"
    ("el", "θα είμαι εκτός την Παρασκευή"),
    ("el", "θα είμαι εκτός από την Παρασκευή"),
    ("fi", "olen vapaa paitsi perjantaina myös iltaisin"),
    ("gl", "estamos a salvo o venres"),
    ("fi", "kaikki paitsi Anna tulevat perjantaina"),
    ("lt", "visi, išskyrus Oną, ateis penktadienį"),
    ("lv", "visi, izņemot Annu, nāks piektdienā"),
    ("eo", "ĉiu krom Anna venos vendredon"),
    ("is", "allir nema Anna koma á föstudag"),
    ("ro", "toți cu excepția Anei vin vineri"),
    ("en", "excluding tax the bill is due on friday"),
    # an exception that is not "with"
    ("ru", "он был исключением в пятницу"),
    ("uk", "винятком у п'ятницю буде Анна"),
    ("be", "выключэннем у пятніцу будзе Ганна"),
    ("pl", "sklep był wyjątkiem w piątek"),
    ("cs", "výjimkou v pátek bude Anna"),
    ("sk", "výnimkou v piatok bude Anna"),
    ("hr", "iznimkom u petak bit će Ana"),
    ("sr", "изузетком у петак биће Ана"),
    ("ro", "excepția: vineri e închis"),
    # out all day, and "not until"
    ("el", "θα είμαι όλη μέρα εκτός την Παρασκευή"),
    ("is", "ekki opið nema á föstudag"),
    ("is", "ég kem ekki nema á föstudag"),
    # closed on the other days
    ("en", "closed excluding friday"),
    ("nl", "gesloten behalve op vrijdag"),
    ("da", "lukket undtagen fredag"),
    ("sv", "stängt utom fredag"),
    ("nb", "stengt unntatt fredag"),
    ("ru", "закрыто, кроме пятницы"),
    ("bg", "не работи освен в петък"),
    ("hr", "ne radi osim u petak"),
    ("ca", "tancat excepte divendres"),
    # the noun with its preposition is no "every day"
    ("ru", "закрыто, за исключением пятницы"),
    ("uk", "зачинено, за винятком п'ятниці"),
    ("be", "зачынена, за выключэннем пятніцы"),
    ("bg", "не работим, с изключение на петък"),
    ("hr", "zatvoreno, s iznimkom petka"),
    ("sr", "zatvoreno, sa izuzetkom petka"),
    ("pl", "sklep nieczynny z wyjątkiem piątku"),
    ("cs", "obchod je zavřený s výjimkou pátku"),
    ("sk", "zatvorené, s výnimkou piatku"),
    ("ro", "nu lucrez cu excepția zilei de vineri"),
    # everything is closed
    ("ru", "все закрыто, кроме пятницы"),
    ("be", "усе зачынена, акрамя пятніцы"),
    ("hu", "minden zárva, kivéve pénteken"),
    # closed every day except friday
    ("en", "closed every day excluding friday"),
    ("en", "closed all week excluding friday"),
    ("en", "we are closed every day, excluding friday"),
    ("en", "closed every day but friday"),
    ("en", "closed, every day but friday"),
    ("en", "we are closed on every day but friday"),
    ("cs", "zavřeno: všechny dny, kromě pátku"),
    ("ru", "каждый день закрыто, кроме пятницы"),
    ("ru", "магазин не работает каждый день кроме пятницы"),
    ("uk", "зачинено щодня, крім п'ятниці"),
    ("be", "зачынена кожны дзень акрамя пятніцы"),
    ("bg", "затворено всеки ден освен петък"),
    ("mk", "затворено секој ден освен петок"),
    ("hr", "zatvoreno svaki dan osim petka"),
    ("sr", "затворено сваки дан осим петка"),
    ("sl", "zaprto vsak dan razen v petek"),
    ("pl", "zamknięte codziennie oprócz piątku"),
    ("cs", "zavřeno každý den kromě pátku"),
    ("sk", "zatvorené každý deň okrem piatku"),
    ("sv", "stängt alla dagar utom fredag"),
    ("da", "lukket alle dage undtagen fredag"),
    ("nb", "stengt alle dager unntatt fredag"),
    ("nn", "stengt kvar dag unntatt fredag"),
    ("nl", "gesloten elke dag behalve vrijdag"),
    ("is", "lokað alla daga nema föstudag"),
    ("ca", "tancat cada dia excepte divendres"),
    ("gl", "pechado todos os días agás o venres"),
    ("ro", "închis în fiecare zi cu excepția zilei de vineri"),
    ("el", "κλειστό κάθε μέρα εκτός από Παρασκευή"),
    ("fi", "suljettu joka päivä paitsi perjantaina"),
    ("hu", "zárva minden nap, kivéve pénteken"),
    ("lt", "uždaryta kiekvieną dieną, išskyrus penktadienį"),
    ("lv", "slēgts katru dienu, izņemot piektdienu"),
    ("eo", "fermita ĉiutage krom vendredo"),
    # besides friday
    ("nl", "behalve vrijdag ben ik vrij"),
    ("ru", "кроме пятницы я свободен"),
])
def test_an_exception_of_other_things_keeps_the_day(lang, text):
    assert extract_timespan(text, lang, _NOW)[0].start_datetime == _FRIDAY
    assert [m.span.start_datetime for m in extract_timespans(text, lang, _NOW)] \
        == [_FRIDAY]


def test_a_range_of_clocks_is_not_on_the_excluded_day():
    text = ("alle dage undtagen mandag er museet åbent "
            "fra klokken 9 til klokken 18")
    got = extract_timespan(text, "da", _NOW)[0]
    assert got.start_datetime.date() != datetime(2017, 7, 3).date()
