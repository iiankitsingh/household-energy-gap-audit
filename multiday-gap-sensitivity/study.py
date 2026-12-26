"""Aggregate-only retrospective whole-day missing-block sensitivity."""
import calendar
from collections import defaultdict
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import sys
import zipfile

ZIP_HASH = "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
RAW_HASH = "4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7"
DAY = timedelta(days=1)
START = date(2010, 1, 1)
END = date(2010, 12, 31)
LENGTHS = (1, 3, 5)
METHODS = ("observed_only", "historical_global", "historical_weekday", "previous_week", "bracketing_weeks")


def load(path):
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == ZIP_HASH
    sha = hashlib.sha256()
    days = {}
    counts = defaultdict(lambda: [0, 0, 0])
    prev = None
    with zipfile.ZipFile(path) as z, z.open("household_power_consumption.txt") as f:
        line = next(f)
        sha.update(line)
        assert line.startswith(b"Date;Time;Global_active_power;")
        for line in f:
            sha.update(line)
            fields = line.rstrip(b"\r\n").split(b";")
            assert len(fields) == 9
            ds, ts, ps = fields[:3]
            dd, mm, yy = map(int, ds.split(b"/"))
            day = date(yy, mm, dd)
            hh, mi, ss = map(int, ts.split(b":"))
            assert 0 <= hh < 24 and 0 <= mi < 60 and ss == 0
            stamp = day.toordinal() * 1440 + hh * 60 + mi
            assert prev is None or stamp == prev + 1
            prev = stamp
            a = counts[day]
            a[0] += 1
            if ps not in (b"?", b""):
                whole, frac = ps.split(b".")
                assert len(frac) == 3
                w = int(whole) * 1000 + int(frac)
                assert w >= 0
                a[1] += 1
                a[2] += w
    assert sha.hexdigest() == RAW_HASH
    assert sum(a[0] for a in counts.values()) == 2075259
    for d, a in counts.items():
        if a[:2] == [1440, 1440]:
            days[d] = a[2]
    return days, {"recorded_minutes": sum(a[0] for a in counts.values()),
                  "complete_days_all_years": len(days),
                  "partial_or_incomplete_days": sum(a[:2] != [1440, 1440] for a in counts.values())}


def references(days):
    train = {d: v for d, v in days.items() if 2007 <= d.year <= 2009}
    by_weekday = [[v for d, v in train.items() if d.weekday() == i] for i in range(7)]
    return sum(train.values()) / len(train), [sum(x) / len(x) for x in by_weekday], [len(x) for x in by_weekday]


def eligible_starts(days):
    # All three five-day windows must be complete in 2010.
    eligible = []
    for i in range((END - START).days + 1):
        d = START + i * DAY
        needed = [d + (j + off) * DAY for j in range(5) for off in (-7, 0, 7)]
        if all(START <= x <= END and x in days for x in needed):
            eligible.append(d)
    return eligible


def predict(visible_days, dates, global_mean, weekday_means):
    # No access to masked target days. An assertion guards accidental future edits.
    assert not any(d in visible_days for d in dates)
    assert all(d - 7 * DAY in visible_days and d + 7 * DAY in visible_days for d in dates)
    before = [visible_days[d - 7 * DAY] for d in dates]
    after = [visible_days[d + 7 * DAY] for d in dates]
    return {
        "observed_only": [0.0] * len(dates),
        "historical_global": [global_mean] * len(dates),
        "historical_weekday": [weekday_means[d.weekday()] for d in dates],
        "previous_week": list(before),
        "bracketing_weeks": [(a + b) / 2 for a, b in zip(before, after)],
    }


def quantile(vals, q):
    x = sorted(vals)
    p = (len(x) - 1) * q
    i = int(p)
    return x[i] + (p - i) * (x[min(i + 1, len(x) - 1)] - x[i])


def metrics(blocks, length, method):
    errors = [math.fsum(b[method]) for b in blocks]
    abs_errors = [abs(e) for e in errors]
    mae = math.fsum(abs_errors) / len(errors)
    return {
        "n": len(errors),
        "mae_kwh": mae,
        "rmse_kwh": math.sqrt(math.fsum(e * e for e in errors) / len(errors)),
        "bias_kwh": math.fsum(errors) / len(errors),
        "median_abs_kwh": quantile(abs_errors, 0.5),
        "p90_abs_kwh": quantile(abs_errors, 0.9),
        "mae_per_day_equivalent_kwh": mae / length,
        "mean_daywise_abs_kwh": math.fsum(abs(e) for b in blocks for e in b[method]) / (len(errors) * length),
        "zero_block_errors": sum(e == 0.0 for e in errors),
    }


def analyze(days, source):
    gm, wm, train_counts = references(days)
    starts = eligible_starts(days)
    cohorts = {"rolling": starts, "nonoverlap": [d for d in starts if (d - date(2010, 1, 8)).days % 5 == 0]}
    result = {
        "source": source,
        "archive_sha256": ZIP_HASH,
        "raw_sha256": RAW_HASH,
        "protocol_sha256": hashlib.sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
        "python": sys.version.split()[0],
        "historical_complete_days": sum(train_counts),
        "historical_weekday_reference_counts_mon_sun": train_counts,
        "complete_2010_days": sum(d.year == 2010 for d in days),
        "cohorts": {},
    }
    for label, anchors in cohorts.items():
        assert anchors
        summaries = {}
        for length in LENGTHS:
            blocks = []
            dates_seen = set()
            for d in anchors:
                hidden = [d + j * DAY for j in range(length)]
                dates_seen.update(hidden)
                visible = {x: days[x] for t in hidden for x in (t - 7 * DAY, t + 7 * DAY)}
                preds = predict(visible, hidden, gm, wm)
                truth = [days[x] for x in hidden]
                blocks.append({m: [(p-y)/60000 for p, y in zip(preds[m], truth)] for m in METHODS})
            if label == "nonoverlap":
                assert len(dates_seen) == len(anchors) * length
            summaries[str(length)] = {
                "eligible_starts": len(anchors),
                "unique_target_days": len(dates_seen),
                "methods": {m: metrics(blocks, length, m) for m in METHODS},
            }
        result["cohorts"][label] = summaries
    return result


def main():
    path, out = sys.argv[1:]
    days, source = load(path)
    result = analyze(days, source)
    Path(out).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
