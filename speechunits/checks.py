"""The checks that decide "ask the caller?". Part F of SCORING.md.

A check sees what the system in use wrote, and at most what a second system wrote. It never sees the truth, a
label or a score. That is why this module knows nothing about recordings or systems.
"""

from .quantity import Piece, Quantity
from .score import KEPT, label

EASILY_MISHEARD = frozenset([*range(13, 20), *range(30, 100, 10)])  # thirteen and thirty, fourteen and forty, ...


def second_system_asks(in_use: Quantity, second: Piece | None, size_rule: str) -> bool:
    """Ask when the second system wrote another quantity at this place, or none."""
    return label(in_use, second, size_rule).name != KEPT


def _sounds_like_another(number: float) -> bool:
    """True when the number, said aloud, has a part such as "fifteen" or "fifty" at the end of a group."""
    whole = int(number)
    if whole % 100 == 0 and whole % 1000 and whole // 100 in EASILY_MISHEARD:
        return True  # 1,500 is "fifteen hundred"
    while whole:
        if whole % 100 in EASILY_MISHEARD:
            return True
        whole //= 1000
    return False


def risk_list_asks(in_use: Quantity) -> bool:
    """Ask when the quantity has cents, a decimal point or a fraction, or a number such as 13 or 30."""
    cents = in_use.unit.is_money and round(in_use.base_value * 100) % 100 != 0
    return in_use.not_whole or cents or any(_sounds_like_another(number) for number in in_use.written)
