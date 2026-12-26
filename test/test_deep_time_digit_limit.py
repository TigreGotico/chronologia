"""A short text such as "1E99999999" must not stand for a huge integer."""
import tracemalloc

import pytest

from chronologia.cosmology import lookback_time, resolve_cosmic
from chronologia.eras import resolve_bp

READERS = [lambda v: resolve_bp(v, "Ga"), lambda v: resolve_cosmic(v, "ka"), lookback_time]


@pytest.mark.parametrize("read", READERS, ids=["bp", "cosmic", "redshift"])
@pytest.mark.parametrize("value", ["1E4000", "1E-4001", "1E900000", "1E99999999",
                                   "1E-99999999", "9" * 4001, "0." + "9" * 4001])
def test_a_value_over_the_digit_limit_is_a_value_error(read, value):
    tracemalloc.start()
    try:
        with pytest.raises(ValueError, match="more than 4000 digits"):
            read(value)
        assert tracemalloc.get_traced_memory()[1] < 100_000
    finally:
        tracemalloc.stop()


def test_a_value_at_the_digit_limit_is_read_exactly():
    span = resolve_bp("1E3999", "Ma")
    assert span.start.year == 1950 - 10 ** 4005
    assert span.end.year == 1950
