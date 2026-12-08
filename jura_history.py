"""Daily snapshots of the machine's lifetime counters: cups per day and a
rough "how many cups until the next service" estimate."""
import datetime
import json
import os

KEEP_DAYS = 400
MIN_WEAR_CHANGE = 3     # percent points before an estimate means anything


def path():
    return os.path.expanduser("~/.config/jura-desktop/history.json")


def load():
    try:
        with open(path()) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def record(stats, today=None):
    """Store a reading. A failed read (all zero) is ignored."""
    if stats.total_products <= 0:
        return
    day = (today or datetime.date.today()).isoformat()
    data = load()
    entry = data.get(day) or {"first": stats.total_products}
    entry.update(total=stats.total_products, cleaning=stats.cleaning_pct,
                 descaling=stats.descaling_pct)
    data[day] = entry
    for old in sorted(data)[:-KEEP_DAYS]:
        del data[old]
    os.makedirs(os.path.dirname(path()), mode=0o700, exist_ok=True)
    tmp = path() + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path())


def _split(data, date):
    """(drinks of that day, drinks since the last reading that belong to no
    known day). Days are only known apart when read on consecutive days."""
    entry = data.get(date.isoformat())
    if not entry:
        return None, 0
    earlier = [k for k in data if k < date.isoformat()]
    if not earlier:
        return max(0, entry["total"] - entry["first"]), 0
    before = data[max(earlier)]["total"]
    if max(earlier) == (date - datetime.timedelta(days=1)).isoformat():
        return max(0, entry["total"] - before), 0
    return (max(0, entry["total"] - entry["first"]),
            max(0, entry["first"] - before))


def _dates(days, today):
    today = today or datetime.date.today()
    return [today - datetime.timedelta(days=back) for back in range(days - 1, -1, -1)]


def cups_per_day(data, days=14, today=None):
    """[(date, drinks)] for the last `days` days; None = not read that day."""
    return [(date, _split(data, date)[0]) for date in _dates(days, today)]


def cups_without_day(data, days=14, today=None):
    """Drinks made during gaps that ended within the last `days` days."""
    return sum(_split(data, date)[1] for date in _dates(days, today))


def cups_until_service(data, key):
    """Estimate from how fast the wear percentage has grown since the last
    service; None until there is enough to go on."""
    readings = [(e["total"], e.get(key, -1)) for _, e in sorted(data.items())]
    readings = [r for r in readings if r[1] >= 0]
    if not readings:
        return None
    start = 0
    for i in range(1, len(readings)):
        if readings[i][1] < readings[i - 1][1]:     # wear dropped: serviced
            start = i
    (total0, wear0), (total1, wear1) = readings[start], readings[-1]
    if wear1 - wear0 < MIN_WEAR_CHANGE or total1 <= total0:
        return None
    return max(0, round((100 - wear1) * (total1 - total0) / (wear1 - wear0)))
