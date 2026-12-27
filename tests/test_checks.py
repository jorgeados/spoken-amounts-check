"""Part F of SCORING.md: when a check asks."""

import pytest

from speechunits.checks import risk_list_asks, second_system_asks
from speechunits.quantity import pieces, read
from speechunits.score import EVERY_DIGIT, HALF_PERCENT


def second_asks(in_use: str, second: str, rule: str = HALF_PERCENT) -> bool:
    return second_system_asks(read(in_use)[0], next(iter(pieces(second)), None), rule)


def test_the_second_system_leads_to_a_question_only_when_it_disagrees():
    assert not second_asks("15 bar", "fifteen bar")
    assert not second_asks("$1,250", "1250 dollars")
    assert second_asks("50 bar", "15 bar")
    assert second_asks("15 bar", "15")
    assert second_asks("15 bar", "")
    assert second_asks("15 bar", "15 meters")


def test_two_systems_with_the_same_wrong_quantity_lead_to_no_question():
    """The check cannot know the truth. This is the case where it fails, and it must fail."""
    assert not second_asks("50 bar", "50 bar")


def test_the_size_rule_also_decides_what_different_means():
    assert not second_asks("$4,310.16", "$4,310.60", HALF_PERCENT)
    assert second_asks("$4,310.16", "$4,310.60", EVERY_DIGIT)


@pytest.mark.parametrize("text", [
    "$8.28", "8 dollars and 28 cents", "28 cents", "2.5 liters", "two and a half tons", "3/8 inch",  # not whole
    "13 bar", "fifteen percent", "19 days", "30 bar", "$50", "90%",  # 13 to 19, and 30 to 90
    "$115", "250 volts", "$30,000", "15 million dollars", "$1.2 million", "1,500 rpm", "1300 units",
])
def test_the_risk_list_asks_about_a_quantity_that_is_easily_misheard(text):
    assert risk_list_asks(read(text)[0])


@pytest.mark.parametrize("text", [
    "$8", "12 bar", "20 bar", "48 pounds", "72 GB", "$1,200", "$3,000", "5 feet 10 inches", "100%", "$2,000,000",
])
def test_the_risk_list_stays_silent_about_other_quantities(text):
    assert not risk_list_asks(read(text)[0])
