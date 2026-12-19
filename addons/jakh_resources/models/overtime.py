"""Overtime bands and pay (HR Phase 1, HR-03).

The UAE Government portal (u.ae, working hours, updated 12 August 2026): overtime is paid at the normal hourly wage on
basic plus 25%, or plus 50% between 22:00 and 04:00; work on a rest day earns a substitute day or basic plus 50%; in
Ramadan the normal working day is 2 hours shorter. Public holiday work is treated like rest-day work until a lawyer
says otherwise. The rates, the night window, the hourly basis and the Ramadan dates are company settings, not code.

Pure functions without the ORM, so the portable tests run them directly. Times are local naive datetimes.
"""
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal('0.01')
BANDS = ('normal', 'night', 'rest_day', 'public_holiday', 'ramadan')


def _hours(delta):
    return Decimal(int(delta.total_seconds())) / Decimal(3600)


def _hour(value):
    """A float hour of the day (22.5) as a time (22:30)."""
    minutes = int(round(float(value) * 60))
    return time(min(minutes // 60, 23), minutes % 60) if minutes < 24 * 60 else time(23, 59, 59, 999999)


def night_windows(day, night_start, night_end):
    """The night window pieces on the calendar date ``day``: from midnight to the end hour and from the start hour to
    midnight when the window crosses midnight (22:00 to 04:00), else the one piece."""
    midnight = datetime.combine(day, time())
    start, end = float(night_start), float(night_end)
    if start == end:
        return []
    if start > end:
        return [(midnight, midnight + timedelta(hours=end)), (midnight + timedelta(hours=start),
                                                              midnight + timedelta(days=1))]
    return [(midnight + timedelta(hours=start), midnight + timedelta(hours=end))]


def split_bands(start, end, day_kind, night_start=22, night_end=4):
    """Hours of one overtime span by band. ``day_kind(date)`` gives 'work', 'rest' or 'holiday' for each calendar
    date the span touches; time on a rest day or public holiday is in that band whatever the hour, otherwise the part
    in the night window is night and the rest normal."""
    result = {}
    cursor = start
    while cursor < end:
        day = cursor.date()
        stop = min(end, datetime.combine(day + timedelta(days=1), time()))
        kind = day_kind(day)
        if kind in ('rest', 'holiday'):
            band = 'rest_day' if kind == 'rest' else 'public_holiday'
            result[band] = result.get(band, Decimal(0)) + _hours(stop - cursor)
        else:
            night = Decimal(0)
            for window_start, window_end in night_windows(day, night_start, night_end):
                overlap = min(stop, window_end) - max(cursor, window_start)
                if overlap > timedelta(0):
                    night += _hours(overlap)
            if night:
                result['night'] = result.get('night', Decimal(0)) + night
            normal = _hours(stop - cursor) - night
            if normal:
                result['normal'] = result.get('normal', Decimal(0)) + normal
        cursor = stop
    return result


def hourly_rate(basic, days_per_month=30, hours_per_day=8):
    """The hourly wage on basic: basic / days / hours (default basic / 30 / 8), unrounded."""
    days, hours = Decimal(str(days_per_month)), Decimal(str(hours_per_day))
    if days <= 0 or hours <= 0:
        raise ValueError('The hourly basis needs positive days and hours')
    return Decimal(str(basic)) / days / hours


def ramadan_extra(worked, normal_day, reduction, already):
    """Hours past the shortened Ramadan day that the attendance rules did not already count as overtime."""
    shortened = max(Decimal(str(normal_day)) - Decimal(str(reduction)), Decimal(0))
    return max(Decimal(str(worked)) - shortened - Decimal(str(already)), Decimal(0))


@dataclass
class OvertimePay:
    """One worker's overtime of the month: hours and pay per band, and the attendance records paid."""
    hours: dict = field(default_factory=dict)
    amounts: dict = field(default_factory=dict)
    attendance_ids: list = field(default_factory=list)
    exact: dict = field(default_factory=dict, repr=False)

    @property
    def total(self):
        return sum(self.amounts.values(), Decimal(0))

    def add(self, band, hours, hourly, rate):
        """Pay ``hours`` of ``band`` at ``hourly`` x ``rate``; amounts are rounded per band at the end."""
        if hours <= 0:
            return
        self.hours[band] = self.hours.get(band, Decimal(0)) + hours
        self.exact[band] = self.exact.get(band, Decimal(0)) + hours * hourly * Decimal(str(rate))
        self.amounts[band] = self.exact[band].quantize(CENT, ROUND_HALF_UP)

    def snapshot(self):
        return {'hours': {band: str(value.quantize(Decimal('0.0001'))) for band, value in self.hours.items()},
                'amounts': {band: str(value) for band, value in self.amounts.items()},
                'attendances': sorted(self.attendance_ids), 'total': str(self.total)}
