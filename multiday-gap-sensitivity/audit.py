"""Independent source and metric oracle. No raw or dated output written."""
from collections import defaultdict
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import sys
import unittest
import zipfile
import study

SOURCE = Path(sys.argv[1])
RESULT = Path(sys.argv[2])
sys.argv = sys.argv[:1]
D = timedelta(days=1)


def decimal_source():
    by = defaultdict(list)
    rows = 0
    prev = None
    with zipfile.ZipFile(SOURCE) as z:
        with z.open("household_power_consumption.txt") as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="ascii"), delimiter=";")
            for r in reader:
                dd, mm, yyyy = map(int, r["Date"].split("/"))
                h, m, s = map(int, r["Time"].split(":"))
                ts = datetime(yyyy, mm, dd, h, m, s)
                if prev is not None:
                    assert ts-prev == timedelta(minutes=1)
                prev = ts
                p = r["Global_active_power"]
                v = None if p in ("?", "") else Decimal(p)
                if v is not None:
                    assert v >= 0 and v * 1000 == int(v * 1000)
                by[ts.date()].append(v)
                rows += 1
    assert rows == 2075259
    return {d: int(sum(v) * 1000) for d, v in by.items() if len(v) == 1440 and None not in v}


def oracle(days):
    start = datetime(2010, 1, 1).date()
    end = datetime(2010, 12, 31).date()
    train = {d: Fraction(v, 60000) for d, v in days.items() if 2007 <= d.year <= 2009}
    training_week = defaultdict(list)
    for d, v in train.items():
        training_week[d.isoweekday()].append(v)
    global_mean = statistics.mean(train.values())
    weekday = {w: statistics.mean(v) for w, v in training_week.items()}
    # Independent method: find complete 5-day run starts, then intersect shifted sets.
    t = {d for d in days if start <= d <= end}
    five = set(t)
    for j in range(1, 5):
        five &= {d - j * D for d in t}
    starts = sorted(five & {d + 7 * D for d in five} & {d - 7 * D for d in five})
    non = []
    d = datetime(2010, 1, 8).date()
    while d <= end:
        if d in starts:
            non.append(d)
        d += 5 * D
    values = {d: Fraction(v, 60000) for d, v in days.items()}
    result = {}
    for key, anchors in (("rolling", starts), ("nonoverlap", non)):
        result[key] = {}
        for length in (1, 3, 5):
            uniq = set()
            block_errors = defaultdict(list)
            day_errors = defaultdict(list)
            for anchor in anchors:
                targets = {anchor+j*D for j in range(length)}
                uniq.update(targets)
                local = {d for t in targets for d in (t-7*D,t+7*D)}
                assert targets.isdisjoint(local)
                for method in study.METHODS:
                    err = []
                    for d in sorted(targets):
                        p = {"observed_only": Fraction(0), "historical_global": global_mean,
                             "historical_weekday": weekday[d.isoweekday()],
                             "previous_week": values[d-7*D],
                             "bracketing_weeks": statistics.mean((values[d-7*D],values[d+7*D]))}[method]
                        err.append(p-values[d])
                    block_errors[method].append(sum(err))
                    day_errors[method].extend(abs(e) for e in err)
            out = {}
            for m, e in block_errors.items():
                a = [abs(x) for x in e]
                p90 = statistics.quantiles(a, n=10, method="inclusive")[8]
                mae = statistics.mean(a)
                out[m] = {
                    "n": len(e), "mae_kwh": float(mae),
                    "rmse_kwh": math.sqrt(statistics.mean(x*x for x in e)),
                    "bias_kwh": float(statistics.mean(e)),
                    "median_abs_kwh": float(statistics.median(a)),
                    "p90_abs_kwh": float(p90),
                    "mae_per_day_equivalent_kwh": float(mae/length),
                    "mean_daywise_abs_kwh": float(statistics.mean(day_errors[m])),
                    "zero_block_errors": e.count(0),
                }
            result[key][str(length)] = {"eligible_starts": len(anchors), "unique_target_days": len(uniq), "methods": out}
    return result, [len(training_week[w]) for w in range(1,8)]


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = decimal_source()
        cls.primary, cls.source = study.load(SOURCE)
        cls.expected, cls.week_counts = oracle(cls.raw)
        cls.actual = json.loads(RESULT.read_text())

    def test_exact_source(self):
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), study.ZIP_HASH)
        with zipfile.ZipFile(SOURCE) as z, z.open("household_power_consumption.txt") as f:
            self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), study.RAW_HASH)
        self.assertEqual(self.raw, self.primary)
        self.assertEqual(len(self.raw), 1358)
        self.assertEqual(self.actual["complete_2010_days"],304)
        self.assertEqual(self.actual["historical_weekday_reference_counts_mon_sun"], self.week_counts)

    def test_matched_cohorts(self):
        for cohort in self.expected:
            counts = []
            for l in ("1","3","5"):
                a = self.actual["cohorts"][cohort][l]
                b = self.expected[cohort][l]
                for k in ("eligible_starts","unique_target_days"):
                    self.assertEqual(a[k],b[k])
                counts.append(a["eligible_starts"])
                if cohort == "nonoverlap":
                    self.assertEqual(a["unique_target_days"], a["eligible_starts"]*int(l))
            self.assertEqual(len(set(counts)), 1)

    def test_all_metrics(self):
        n=0
        for c in self.expected:
            for l, e in self.expected[c].items():
                for m in e["methods"]:
                    for k,v in e["methods"][m].items():
                        a=self.actual["cohorts"][c][l]["methods"][m][k]
                        self.assertAlmostEqual(a,v,places=10,msg=(c,l,m,k))
                        n+=1
        self.assertEqual(n,270)

    def test_hidden_isolation(self):
        gm, wm, _=study.references(self.primary)
        starts=study.eligible_starts(self.primary)
        for d in starts:
            for l in study.LENGTHS:
                targets=[d+j*D for j in range(l)]
                context={x:self.primary[x] for t in targets for x in (t-7*D,t+7*D)}
                self.assertTrue(set(context).isdisjoint(targets))
                prior=study.predict(context,targets,gm,wm)
                altered=dict(self.primary)
                for t in targets:
                    altered[t]+=123456789
                after={x:altered[x] for x in context}
                self.assertEqual(prior,study.predict(after,targets,*study.references(altered)[:2]))
                self.assertEqual(study.eligible_starts(altered), starts)

    def test_lower_bound_and_cancellation(self):
        for c in self.actual["cohorts"].values():
            for l in c.values():
                observed=l["methods"]["observed_only"]
                self.assertAlmostEqual(observed["mae_kwh"],-observed["bias_kwh"])
                for m in l["methods"].values():
                    self.assertLessEqual(m["mae_per_day_equivalent_kwh"],m["mean_daywise_abs_kwh"]+1e-12)
                    self.assertGreaterEqual(m["rmse_kwh"]+1e-12,m["mae_kwh"])


if __name__=="__main__":
    unittest.main()
