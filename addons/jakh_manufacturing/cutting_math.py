"""Cutting plans without the database: bars in one direction, sheets with straight cuts from edge to edge.

Lengths are whole tenths of a millimetre here, so that sums are exact. Both planners try several known methods and keep the
result that uses the least new material. They give a good plan, not a proof that no better one exists.
"""


def plan_bars(pieces, stock, kerf=0, trim=0):
    """Put pieces on bars.

    pieces: [(key, length, count)]. stock: [(key, length, count or None, is_offcut)]; None means as many as needed.
    Returns (bars, left): bars = [(stock key, length, [(piece key, length)])], left = {piece key: count without a place}.
    """
    items = sorted(((length, key) for key, length, count in pieces for _unit in range(count)), key=lambda item: (-item[0], str(item[1])))
    offcuts = sorted((row for row in stock if row[3]), key=lambda row: row[1])
    new = [row for row in stock if not row[3]]
    variants = [(old, fresh, first) for old in ([offcuts, []] if offcuts else [[]])
                for fresh in ([new] if len(new) < 2 else [new, *([row] for row in new)]) for first in (True, False)]
    best = min((_fill(items, old, fresh, kerf, trim, first) for old, fresh, first in variants), key=lambda plan: _bar_score(plan, offcuts))
    left = {}
    for _length, key in best[1]:
        left[key] = left.get(key, 0) + 1
    return best[0], left


def _bar_score(plan, offcuts):
    bars, left = plan
    old = {row[0] for row in offcuts}
    return (sum(length for length, _key in left), sum(length for key, length, _cuts in bars if key not in old),
            sum(length for key, length, _cuts in bars if key in old), len(bars))


def _fill(items, offcuts, new, kerf, trim, keep_longest):
    left, bars = list(items), []
    for key, length, count, _old in offcuts:
        for _bar in range(count or 0):
            chosen = _best_set(left, length - 2 * trim + kerf, kerf, keep_longest)
            if chosen:
                bars.append((key, length, _take(left, chosen)))
    room = {row[0]: row[2] for row in new}
    while left:
        found = None
        for key, length, _count, _old in new:
            if room[key] is None or room[key] > 0:
                chosen = _best_set(left, length - 2 * trim + kerf, kerf, keep_longest)
                if chosen:
                    share = sum(left[index][0] for index in chosen) / length
                    if not found or share > found[0]:
                        found = share, key, length, chosen
        if not found:
            break
        _share, key, length, chosen = found
        if room[key] is not None:
            room[key] -= 1
        bars.append((key, length, _take(left, chosen)))
    return bars, left


def _take(left, chosen):
    cuts = [(left[index][1], left[index][0]) for index in chosen]
    for index in sorted(chosen, reverse=True):
        del left[index]
    return cuts


def _best_set(items, room, kerf, keep_longest):
    """The indexes of the pieces that fill this bar best. Every reachable length is one bit of a whole number."""
    fitting = [index for index, (length, _key) in enumerate(items) if length + kerf <= room]
    if not fitting:
        return []
    first = []
    if keep_longest:  # The longest piece that is still open always goes on this bar.
        first, fitting = [fitting[0]], fitting[1:]
        room -= items[first[0]][0] + kerf
    mask, steps = (1 << (room + 1)) - 1, [1]
    for index in fitting:
        steps.append((steps[-1] | steps[-1] << (items[index][0] + kerf)) & mask)
    reach = steps[-1].bit_length() - 1
    for place in range(len(fitting), 0, -1):
        if not steps[place - 1] >> reach & 1:
            first.append(fitting[place - 1])
            reach -= items[fitting[place - 1]][0] + kerf
    return first


def plan_sheets(pieces, stock, kerf=0, trim=0):
    """Put rectangles on sheets, with cuts that run from edge to edge.

    pieces: [(key, length, width, count, may turn)]. stock: [(key, length, width, count or None, is_offcut)].
    Returns (sheets, left): sheets = [(stock key, length, width, [(piece key, x, y, length, width)])].
    """
    items = [(length, width, turn, key) for key, length, width, count, turn in pieces for _unit in range(count)]
    offcuts = sorted((row for row in stock if row[4]), key=lambda row: row[1] * row[2])
    new = [row for row in stock if not row[4]]
    old = {row[0] for row in offcuts}
    orders = (lambda item: -item[0] * item[1], lambda item: -max(item[:2]), lambda item: -item[1], lambda item: -item[0], lambda item: -item[0] - item[1])
    best = None
    for order in orders:
        ranked = sorted(items, key=lambda item: (order(item), str(item[3])))  # noqa: B023 - used at once
        for short_side in (True, False):
            for along in (True, False):
                for before in ([offcuts, []] if offcuts else [[]]):
                    for fresh in ([new] if len(new) < 2 else [new, *([row] for row in new)]):
                        sheets, left = _lay(ranked, before, fresh, kerf, trim, short_side, along)
                        score = (sum(item[0] * item[1] for item in left), sum(row[1] * row[2] for row in sheets if row[0] not in old),
                                 sum(row[1] * row[2] for row in sheets if row[0] in old), len(sheets))
                        if best is None or score < best[0]:
                            best = score, sheets, left
    count = {}
    for item in best[2]:
        count[item[3]] = count.get(item[3], 0) + 1
    return best[1], count


def _lay(items, offcuts, new, kerf, trim, short_side, along):
    left, sheets = list(items), []
    queue = [row for row in offcuts for _sheet in range(row[3] or 0)]
    room = {row[0]: row[3] for row in new}
    while left:
        if queue:
            candidates = [queue.pop(0)]
        else:
            candidates = [row for row in new if room[row[0]] is None or room[row[0]] > 0]
            if not candidates:
                break
        found = None
        for row in candidates:
            placed, rest = _one_sheet(left, row[1] - 2 * trim + kerf, row[2] - 2 * trim + kerf, kerf, trim, short_side, along)
            if placed:
                share = sum(cut[3] * cut[4] for cut in placed) / (row[1] * row[2])
                if not found or share > found[0]:
                    found = share, row, placed, rest
        if not found:
            if candidates[0][4]:
                continue
            break
        _share, row, placed, left = found
        if not row[4] and room[row[0]] is not None:
            room[row[0]] -= 1
        sheets.append((row[0], row[1], row[2], placed))
    return sheets, left


def _one_sheet(items, length, width, kerf, trim, short_side, along):
    free, placed, rest = [(0, 0, length, width)], [], []
    for item in items:
        best = None
        for long, wide in ({item[:2], item[1::-1]} if item[2] else {item[:2]}):
            for place in free:
                spare = place[2] - long - kerf, place[3] - wide - kerf
                if min(spare) >= 0:
                    score = (min(spare) if short_side else place[2] * place[3], max(spare), place[:2])
                    if best is None or score < best[0]:
                        best = score, place, long, wide
        if best is None:
            rest.append(item)
            continue
        _score, place, long, wide = best
        free.remove(place)
        x, y, room_long, room_wide = place
        used_long, used_wide = long + kerf, wide + kerf
        # One straight cut parts the free area. It runs along the sheet or across it.
        if (room_long - used_long <= room_wide - used_wide) == along:
            parts = (x + used_long, y, room_long - used_long, used_wide), (x, y + used_wide, room_long, room_wide - used_wide)
        else:
            parts = (x + used_long, y, room_long - used_long, room_wide), (x, y + used_wide, used_long, room_wide - used_wide)
        free.extend(part for part in parts if part[2] > kerf and part[3] > kerf)
        placed.append((item[3], x + trim, y + trim, long, wide))
    return placed, rest
