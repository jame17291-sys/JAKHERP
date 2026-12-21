"""HR-20 (HR Phase 3, December 2026): an establishment's Emiratisation position against the year's figures (pure).

Every figure is data that HR enters for the year from the ministry's notices: the size from which the percentage
target applies and the target itself, the size from which smaller establishments in listed activities must employ a
minimum number of UAE nationals and that number, the contribution per missing position a month, and how a part
position is rounded. JAKH ships none of them. Nothing here says an establishment complies: it compares the live
count with the figures entered, for HR to check against the ministry's own assessment.
"""
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal

ROUNDING = {'down': ROUND_FLOOR, 'nearest': ROUND_HALF_UP, 'up': ROUND_CEILING}


@dataclass(frozen=True)
class Position:
    rule: object           # 'percent', 'minimum' or None when no figure of the year applies
    required: int          # UAE nationals in skilled jobs required
    gap: int               # required less those employed, never below 0
    monthly: Decimal       # contribution a month for the gap
    yearly: Decimal        # the same for twelve months, if the gap stays all year


def required_positions(skilled, percent, rounding):
    """``percent`` of ``skilled`` workers, as whole positions rounded by ``rounding`` (down, nearest or up)."""
    exact = Decimal(skilled) * Decimal(str(percent)) / Decimal(100)
    return int(exact.to_integral_value(rounding=ROUNDING[rounding]))


def position(headcount, skilled, nationals, figures, listed=False):
    """``headcount``: employees of the establishment; ``skilled``: those in skilled jobs; ``nationals``: UAE nationals
    among the skilled. ``figures``: the year's {large_from, target_percent, small_from, small_minimum,
    monthly_contribution, rounding}, any of them empty. ``listed``: the establishment's activity is on the list the
    smaller-establishment minimum applies to."""
    large_from, percent = figures.get('large_from') or 0, figures.get('target_percent') or 0
    small_from, minimum = figures.get('small_from') or 0, figures.get('small_minimum') or 0
    if large_from and percent and headcount >= large_from:
        rule, required = 'percent', required_positions(skilled, percent, figures.get('rounding') or 'down')
    elif listed and small_from and minimum and headcount >= small_from and (not large_from or headcount < large_from):
        rule, required = 'minimum', int(minimum)
    else:
        return Position(None, 0, 0, Decimal('0.00'), Decimal('0.00'))
    gap = max(required - nationals, 0)
    monthly = (Decimal(gap) * Decimal(str(figures.get('monthly_contribution') or 0))).quantize(Decimal('0.01'))
    return Position(rule, required, gap, monthly, monthly * 12)
