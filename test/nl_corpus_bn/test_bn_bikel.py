"""বিকেল, the colloquial spelling of বিকাল, names the afternoon.

Bangla Academy, Adhunik Bangla Abhidhan (Dhaka 2016), p. 62, অপরাহ্ণ:
"মধ্যাহ্ন থেকে সূর্যাস্ত পর্যন্ত সময়, বিকেল"; p. 960, বিকেলবেলা: "দিবার শেষ
প্রহর, বিকাল; অপরাহ্ণ".  The band is CLDR bn afternoon2, 16:00 to 18:00.
Gold is calendar arithmetic on the anchor (Tuesday 2017-06-27 13:04).
"""
import pytest

from ._corpus import span


@pytest.mark.parametrize("text, day", [
    ("আগামীকাল বিকেলে আমরা মাঠে ফুটবল খেলব।", 28),
    ("আজ বিকেলে দিদি বাড়ি ফিরবে।", 27),
    ("আগামীকাল বিকেলবেলায় বাজারে যাব।", 28),
])
def test_bikel_is_the_afternoon(text, day):
    s = span(text)
    assert (s.start.day, s.start.hour, s.end.day, s.end.hour) == (day, 16, day, 18)


@pytest.mark.parametrize("text, hour", [
    ("বিকেল তিনটের সময় ছাদে চা খাব।", 15),
    ("বিকেল ছ'টায় মাঠে খেলা হবে।", 18),
    ("তিনটের সময় দোকান খুলবে।", 15),
])
def test_a_clock_after_bikel_keeps_its_hour(text, hour):
    # -টের is the genitive of -টে (Thompson 2012 §5.2.11.2, p. 63, "mejhe floor mejhe-r");
    # ছ' is ছয় with the lost vowel marked (Chatterji 1926 §189).
    s = span(text)
    assert (s.start.day, s.start.hour, s.start.minute) == (27, hour, 0)
