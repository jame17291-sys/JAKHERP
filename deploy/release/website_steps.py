#!/usr/bin/env python3
"""Count the website's four visitor steps from its private log (website R39; owner, 29 December 2026).

The website writes one fixed line per step, for example {"event":"visitor_step","step":"tour_opened"}: no name, cookie,
address or page. `show` prints the totals by week. `save` keeps the totals of the running container in one small file,
because a release replaces the container and its log; every website release from R39 on saves them before it switches over.
Run on the server as root:  python3 website_steps.py show | save
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

WEBSITE = 'jakh-public-website-1'
LEDGER = Path(os.path.expanduser('~' + os.environ.get('SUDO_USER', ''))) / '.jakh-releases/website-steps.json'
STEPS = (('tour_opened', 'Tour opened'), ('video_played', 'Video played'), ('form_started', 'Form started'), ('form_sent', 'Form sent'))
DUBAI = datetime.timezone(datetime.timedelta(hours=4))


def count(lines):
    """{Dubai day: {step: total}} from `docker logs --timestamps` lines; every other line is ignored."""
    days, names = {}, {name for name, _ in STEPS}
    for line in lines:
        stamp, _, text = line.strip().partition(' ')
        if '"visitor_step"' not in text:
            continue
        try:
            entry = json.loads(text)
            moment = datetime.datetime.fromisoformat(stamp[:19] + '+00:00')
        except ValueError:
            continue
        if not isinstance(entry, dict) or set(entry) != {'event', 'step'} or entry['event'] != 'visitor_step' or entry['step'] not in names:
            continue
        day = days.setdefault(moment.astimezone(DUBAI).date().isoformat(), {})
        day[entry['step']] = day.get(entry['step'], 0) + 1
    return days


def read_ledger(path):
    """Totals by container, so saving the same container twice never counts a step twice."""
    return json.loads(path.read_text()) if path.is_file() else {'schema': 1, 'containers': {}}


def merged(ledger, container, days):
    """The higher total of each day wins: an older log line may already have been rotated away."""
    known = {day: dict(steps) for day, steps in ledger['containers'].get(container, {}).items()}
    for day, steps in days.items():
        kept = known.setdefault(day, {})
        for step, total in steps.items():
            kept[step] = max(total, kept.get(step, 0))
    return {**ledger, 'containers': {**ledger['containers'], container: known}} if known else ledger


def totals_by_week(ledger):
    """{Monday: {step: total}} over every container, oldest week first."""
    weeks = {}
    for days in ledger['containers'].values():
        for day, steps in days.items():
            date = datetime.date.fromisoformat(day)
            week = weeks.setdefault((date - datetime.timedelta(days=date.weekday())).isoformat(), {})
            for step, total in steps.items():
                week[step] = week.get(step, 0) + total
    return dict(sorted(weeks.items()))


def table(weeks):
    if not weeks:
        return 'No visitor steps counted yet.'
    rows = [['Week from'] + [label for _, label in STEPS]]
    rows += [[week] + [str(steps.get(name, 0)) for name, _ in STEPS] for week, steps in weeks.items()]
    rows.append(['Total'] + [str(sum(steps.get(name, 0) for steps in weeks.values())) for name, _ in STEPS])
    widths = [max(len(row[at]) for row in rows) for at in range(len(rows[0]))]
    return '\n'.join('  '.join(cell.ljust(width) if at == 0 else cell.rjust(width) for at, (cell, width) in enumerate(zip(row, widths))) for row in rows)


def docker(*args):
    return subprocess.run(['docker', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True, timeout=300).stdout.decode(errors='replace')


def current(path):
    """The saved totals plus those still in the running website's log."""
    container = docker('inspect', '--format', '{{.Id}}', WEBSITE).strip()
    return merged(read_ledger(path), container, count(docker('logs', '--timestamps', container).splitlines()))


def save(path=LEDGER):
    ledger = current(path)
    draft = path.with_name(path.name + '.new')
    draft.write_text(json.dumps(ledger, indent=1, sort_keys=True) + '\n')
    os.chmod(draft, 0o600)
    draft.replace(path)
    return ledger


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('show', 'save'))
    action = parser.parse_args().action
    print(table(totals_by_week(save() if action == 'save' else current(LEDGER))))


if __name__ == '__main__':
    sys.exit(main())
