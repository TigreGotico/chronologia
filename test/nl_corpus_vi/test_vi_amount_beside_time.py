"""An amount beside every shape of a time expression.

An amount changes no reading: "trả hai triệu năm giờ chiều" has the time of
"năm giờ chiều".  The other files of this corpus work out the readings of the
time expressions by hand, so this one takes each expression alone as the
expected value.
"""
import pytest

from chronologia import extract_duration

from ._corpus import ANCHOR, parse

AMOUNTS = ("hai trăm nghìn", "hai triệu", "mười triệu", "hai tỷ", "2 triệu", "200 nghìn", "hai triệu đồng")
#: Five is "năm", which is also the year.  Ten closes a number after a scale
#: word.
COUNTS = ("ba", "năm", "mười", "hai mươi lăm", "5")
UNITS = ("giây", "phút", "giờ", "ngày", "tuần", "tháng", "năm")
CLOCKS = [f"{n} {shape}" for n in ("ba", "năm", "mười", "5") for shape in (
    "giờ", "giờ sáng", "giờ chiều", "giờ tối", "giờ rưỡi", "giờ kém mười")]
RELATIVE = [f"{n} {unit} {direction}" for n in COUNTS for unit in UNITS
            for direction in ("trước", "nữa", "sau")]
DATES = ["hôm nay", "hôm qua", "hôm kia", "ngày mai", "ngày kia", "sáng nay", "tối nay", "chiều mai",
         "sáng hôm qua", "thứ hai", "thứ năm", "chủ nhật", "thứ năm tuần sau", "cuối tuần",
         "ngày năm tháng ba", "ngày 5 tháng 3", "mười tháng ba", "tháng năm", "tháng mười", "tháng ba năm 2020",
         "năm 2020", "năm sau", "tháng trước", "tháng sau",
         "mười rưỡi chiều", "tuần trước", "tuần sau", "mùa hè", "buổi sáng", "nửa đêm"]


def reading(text):
    span, length = parse(text), extract_duration(text, "vi", anchor=ANCHOR)
    return (span and (span[0].start, span[0].end)), length and length.duration


@pytest.mark.parametrize("phrase", CLOCKS + RELATIVE + DATES)
def test_an_amount_keeps_the_reading_beside_it(phrase):
    alone = reading(phrase)
    assert alone != (None, None)
    for amount in AMOUNTS:
        assert reading(f"trả {amount} {phrase}") == alone, amount
        assert reading(f"{phrase} trả {amount}") == alone, amount


@pytest.mark.parametrize("text,start,days", [
    # "a million years ago" has the same words as "a million, last year"
    ("trả hai triệu năm trước", None, None),
    # 2.3 million in March, or two million on 3 March
    ("trả hai triệu ba tháng ba", (2018, 3, 1, 0), None),
    # 2.3 million and a half: the clock has no "giờ"
    ("trả hai triệu ba rưỡi chiều", (2017, 6, 27, 12), None),
    # 5000 days ago, or five thousand the day before
    ("trả năm nghìn ngày trước", (2003, 10, 19, 13), 5000),
])
def test_the_words_of_two_readings(text, start, days):
    """The amount takes the digit or the unit that the time could take too."""
    first, length = reading(text)
    assert (first and (first[0].year, first[0].month, first[0].day, first[0].hour)) == start
    assert (length and length.days) == days
