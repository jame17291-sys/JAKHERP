"""HR-12 (HR Phase 2, December 2026): how much of a worked span falls in the summer midday break (pure, no ORM).

The window is set each year: a first and last day, and the hours of the break on each of those days (12:30 to 15:00
under Ministerial Resolution 44 of 2022, as the UAE published it; HR enters each year's dates). Times are the worker's
local wall-clock times.
"""
from collections import namedtuple
from datetime import datetime, time, timedelta

Window = namedtuple('Window', 'key date_from date_to hour_from hour_to')
Overlap = namedtuple('Overlap', 'key day minutes')


def clock(hours):
    """12.5 -> 12:30."""
    minutes = round(hours * 60)
    if not 0 <= minutes <= 24 * 60:
        raise ValueError('An hour of the day is from 0 to 24')
    return time.max if minutes == 24 * 60 else time(minutes // 60, minutes % 60)


def overlaps(start, end, windows):
    """[Overlap] for each day of each window the span ``start`` to ``end`` (local, naive) works into, in whole minutes
    (rounded down). A span that only touches the window's edge is not in it."""
    if end <= start:
        return []
    found = []
    day = start.date()
    while day <= end.date():
        for window in windows:
            if not window.date_from <= day <= window.date_to:
                continue
            first = datetime.combine(day, clock(window.hour_from))
            last = datetime.combine(day, clock(window.hour_to))
            inside = min(end, last) - max(start, first)
            if inside > timedelta(0):
                found.append(Overlap(window.key, day, int(inside.total_seconds() // 60)))
        day += timedelta(days=1)
    return found
