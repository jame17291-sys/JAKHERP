"""The UAE working calendar used by the demonstration seeds: public holidays and working days.

Public holidays are the private-sector days announced by the Ministry of Human
Resources and Emiratisation (MoHRE) under Cabinet Resolution No. 27 of 2024
(u.ae lists the occasions). Islamic holidays follow the moon sighting and the
Cabinet may move a holiday to the start or end of the week, so every date is
copied from the announcements (checked online on 22 October 2026) and never
calculated. Only the UAE calendar is used; there is no other country here.

The working week follows the UAE's Saturday-Sunday weekend: offices work Monday
to Friday and construction sites also work on Saturday.
"""
from datetime import date, datetime, time, timedelta

# (first day, last day, occasion), as announced for the private sector.
PUBLIC_HOLIDAYS = [
    (date(2025, 1, 1), date(2025, 1, 1), "New Year's Day"),
    (date(2025, 3, 30), date(2025, 4, 1), 'Eid Al Fitr'),  # Ramadan 1446 had 29 days
    (date(2025, 6, 5), date(2025, 6, 5), 'Arafat Day'),
    (date(2025, 6, 6), date(2025, 6, 8), 'Eid Al Adha'),
    (date(2025, 6, 27), date(2025, 6, 27), 'Hijri New Year'),  # moved to Friday
    (date(2025, 9, 5), date(2025, 9, 5), "Prophet Muhammad's Birthday"),  # moved to Friday
    (date(2025, 12, 1), date(2025, 12, 2), 'Eid Al Etihad (National Day)'),  # moved to Monday and Tuesday
    (date(2026, 1, 1), date(2026, 1, 1), "New Year's Day"),
    (date(2026, 3, 19), date(2026, 3, 22), 'Eid Al Fitr'),  # Ramadan 1447 had 30 days, so 30 Ramadan is included
    (date(2026, 5, 26), date(2026, 5, 26), 'Arafat Day'),
    (date(2026, 5, 27), date(2026, 5, 29), 'Eid Al Adha'),
    (date(2026, 6, 15), date(2026, 6, 15), 'Hijri New Year'),  # moved to Monday
    (date(2026, 8, 28), date(2026, 8, 28), "Prophet Muhammad's Birthday"),  # moved to Friday
    # The days the resolution sets; MoHRE had not announced the 2026 days by 22 October 2026.
    (date(2026, 12, 2), date(2026, 12, 3), 'Eid Al Etihad (National Day)'),
    (date(2027, 1, 1), date(2027, 1, 1), "New Year's Day"),
]
# The list is complete for these days. The next holiday after 1 January 2027 is
# Eid Al Fitr 1448, in March 2027; add the announced dates once that day has come.
COVERED_FROM, COVERED_UNTIL = date(2025, 1, 1), date(2027, 2, 28)

HOLIDAY_DATES = frozenset(first + timedelta(days=offset) for first, last, _occasion in PUBLIC_HOLIDAYS
                          for offset in range((last - first).days + 1))


def today():
    return date.today()


def require_covered(first, last):
    """Refuse days that have passed and that the reviewed holiday list does not cover, instead of guessing them.

    Days still to come may lie after the last announcement: MoHRE announces a holiday shortly before it. The samples then
    plan like everybody else, by the weekend alone. Without this the sample company could not be built in the two months
    before the end of the list (found on 1 January 2027)."""
    if first < COVERED_FROM or min(last, today()) > COVERED_UNTIL:
        raise ValueError('The UAE public holidays are reviewed from %s to %s only; add the official MoHRE dates '
                         'for %s to %s first' % (COVERED_FROM, COVERED_UNTIL, first, last))


def is_working_day(day, six_day=False):
    """Monday to Friday (offices) or to Saturday (sites), and not a UAE public holiday."""
    require_covered(day, day)
    return day.weekday() < (6 if six_day else 5) and day not in HOLIDAY_DATES


def working_day(day, back=0, six_day=False):
    """The latest working day on or before `day`, then `back` working days earlier."""
    while not is_working_day(day, six_day):
        day -= timedelta(days=1)
    for _step in range(back):
        day -= timedelta(days=1)
        while not is_working_day(day, six_day):
            day -= timedelta(days=1)
    return day


def working_moment(today, days_ago, hour, after=None):
    """The hour of a sample step `days_ago` days before `today`, on the latest working day; 0 is today itself.

    Weekends and holidays move a step back, which can put two steps on one day. `after` is the earliest moment the
    ERP allows the step, such as the end of curing: then it waits for the next working day."""
    moment = datetime.combine(working_day(today - timedelta(days=days_ago)) if days_ago else today, time(hour))
    while after and (moment < after or not is_working_day(moment.date())):
        moment += timedelta(days=1)
    return moment


def working_days(start, count, six_day=False):
    """The first `count` working days from `start` onwards."""
    days, day = [], start
    while len(days) < count:
        if is_working_day(day, six_day):
            days.append(day)
        day += timedelta(days=1)
    return days


def holidays_between(first, last):
    """The public holidays (first day, last day, occasion) that overlap `first`..`last`."""
    return [holiday for holiday in PUBLIC_HOLIDAYS if holiday[1] >= first and holiday[0] <= last]


def next_leave_day(today, ahead=10):
    """A working day some days ahead for a leave example, and the last day of its balance: the end of that day's own year.
    Late in December the leave falls in January, where a balance that ends in December cannot pay for it."""
    day = today + timedelta(days=ahead)
    while day.weekday() > 4:
        day += timedelta(days=1)
    return day, day.replace(month=12, day=31)
