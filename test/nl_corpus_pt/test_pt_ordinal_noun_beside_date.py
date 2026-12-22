"""A numeral before "de"/"da" that is part of a noun phrase ("o primeiro da
fila", "o quarto de hóspedes") is no stranded day of a month, so it does not
refuse the date in the same sentence.

Anchor: Tuesday 2017-06-27 13:04.  Gold values are read off a calendar.
"""
from datetime import datetime

from ._corpus import start_end


def test_amanha_de_manha_with_primeiro_da_fila():
    got = start_end("Amanhã de manhã a padaria da esquina vai finalmente "
                    "reabrir depois da reforma, e eu quero ser o primeiro da "
                    "fila pra provar o pão de queijo novo.")
    assert got == (datetime(2017, 6, 28, 6), datetime(2017, 6, 28, 12))


def test_segunda_que_vem_with_quarto_de_hospedes():
    got = start_end("Minha avó finalmente volta do sítio agora nesta "
                    "segunda-feira que vem, então já comecei a arrumar o "
                    "quarto de hóspedes para recebê-la.")
    assert got == (datetime(2017, 7, 3), datetime(2017, 7, 4))
