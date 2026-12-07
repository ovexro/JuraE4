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


def cups_per_day(data, days=14, today=None):
    """[(date, cups)] for the last `days` days. Cups made while the app was not
    running are counted on the next day it reads the counters."""
    today = today or datetime.date.today()
    result = []
    for back in range(days - 1, -1, -1):
        date = today - datetime.timedelta(days=back)
        entry = data.get(date.isoformat())
        cups = 0
        if entry:
            earlier = [k for k in data if k < date.isoformat()]
            base = data[max(earlier)]["total"] if earlier else entry["first"]
            cups = max(0, entry["total"] - base)
        result.append((date, cups))
    return result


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
