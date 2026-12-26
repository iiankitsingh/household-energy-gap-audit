"""Opt-in stricter coverage checks, retaining original audit.py unchanged.

Run with the same two arguments as audit.py. The original class streams the
pinned source once and already supplies independent daily/training totals.
"""
import copy
import hashlib
import unittest
from collections import defaultdict

import audit as baseline

# Fixed protocol coverage is independent of whichever rows/metrics happen
# to be present in a saved report.
SCENARIOS={(60,"contiguous"),(60,"dispersed"),(240,"contiguous"),(240,"dispersed")}
METHODS={"observed_only","mean_scaled","prior_slot","interpolated"}
METRICS={"n","mae","rmse","bias","median_abs","p90_abs"}
def check_coverage(daily, daily_rows, monthly_rows, mask_rows, report):
 def require(ok,label):
  if not ok:raise ValueError(label)
 def unique(rows,field,expected,label):
  keys=[r[field] for r in rows]
  require(len(keys)==len(set(keys)) and set(keys)==expected,label)
 unique(daily_rows,"date",set(daily),"daily key coverage")
 expected_months={d[:7] for d in daily}
 unique(monthly_rows,"month",expected_months,"monthly key coverage")
 monthly=defaultdict(lambda:[0,0,0,0,0])
 for r in daily_rows:
  d=r["date"];n,a,s=daily[d]
  expected={"calendar_minutes":1440,"recorded":n,"valid":a,"missing":n-a,
            "unrecorded_boundary":1440-n,"observed_watt_minutes":s}
  require(all(int(r[k])==v for k,v in expected.items()),"daily coverage values")
  for i,v in enumerate((n,a,n-a,1440-n,s)):monthly[d[:7]][i]+=v
 for r in monthly_rows:
  keys=("recorded","valid","missing","unrecorded_boundary","observed_watt_minutes")
  require([int(r[k]) for k in keys]==monthly[r["month"]],"monthly coverage values")
  require(float(r["observed_kwh"])==monthly[r["month"]][-1]/60000,"monthly energy total")
 want={d for d,(n,a,s) in daily.items() if d.startswith("2010-") and n==a==1440}
 keys=[(r["date"],int(r["gap"]),r["pattern"]) for r in mask_rows]
 expected={(d,gap,kind) for d in want for gap,kind in SCENARIOS}
 require(len(keys)==len(expected) and set(keys)==expected,"mask scenario/day coverage")
 for r in mask_rows:
  require(float(r["truth_kwh"])==daily[r["date"]][2]/60000,"mask truth total")
 summaries=report["metrics"]
 require(set(summaries)=={f"{gap}_{kind}" for gap,kind in SCENARIOS},"metric scenario coverage")
 for z in summaries.values():
  require(set(z)==METHODS,"metric method coverage")
  for v in z.values():
   require(set(v)==METRICS and type(v["n"]) is int and v["n"]==len(want),"metric field/count coverage")
 checks={"recorded_minutes":sum(v[0] for v in daily.values()),
         "valid_minutes":sum(v[1] for v in daily.values()),
         "missing_minutes":sum(v[0]-v[1] for v in daily.values()),
         "observed_watt_minutes":sum(v[2] for v in daily.values()),
         "complete_days":sum(v[1]==1440 for v in daily.values()),
         "days_with_missing":sum(v[0]!=v[1] for v in daily.values()),
         "partial_boundary_days":sum(v[0]<1440 for v in daily.values()),
         "test_complete_days":len(want)}
 require(all(report[k]==v for k,v in checks.items()),"aggregate coverage metadata")

class StrictAudit(baseline.Audit):
 def test_full_source_energy_and_coverage(self):
  super().test_full_source_energy_and_coverage()
  self.assertEqual(hashlib.sha256(baseline.SRC.read_bytes()).hexdigest(),"9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff")
  self.assertEqual(self.sha,"4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7")
  self.assertEqual(self.sha,self.m["raw_sha256"])
  self.assertEqual(self.m["train_valid_minutes"],sum(v[1] for v in self.train.values()))
  self.assertEqual(self.m["train_min_per_slot"],min(v[1] for v in self.train.values()))
  check_coverage(self.daily,self.d,self.mo,self.r,self.m)

 def test_reject_omitted_or_duplicate_coverage(self):
  # Exercise the actual saved records in memory; no raw or dated output is written.
  check_coverage(self.daily,self.d,self.mo,self.r,self.m)
  report=copy.deepcopy(self.m)
  removed=[r for r in self.r if (int(r["gap"]),r["pattern"])!=(240,"dispersed")]
  del report["metrics"]["240_dispersed"]
  with self.assertRaisesRegex(ValueError,"mask scenario/day coverage"):
   check_coverage(self.daily,self.d,self.mo,removed,report)
  with self.assertRaisesRegex(ValueError,"metric scenario coverage"):
   check_coverage(self.daily,self.d,self.mo,self.r,report)
  with self.assertRaisesRegex(ValueError,"monthly key coverage"):
   check_coverage(self.daily,self.d,self.mo[:-1],self.r,self.m)
  with self.assertRaisesRegex(ValueError,"daily key coverage"):
   check_coverage(self.daily,self.d[:-1]+self.d[:1],self.mo,self.r,self.m)
  report=copy.deepcopy(self.m);del report["metrics"]["60_contiguous"]["observed_only"]
  with self.assertRaisesRegex(ValueError,"metric method coverage"):
   check_coverage(self.daily,self.d,self.mo,self.r,report)
  report=copy.deepcopy(self.m);report["metrics"]["60_contiguous"]["observed_only"]["n"]-=1
  with self.assertRaisesRegex(ValueError,"metric field/count coverage"):
   check_coverage(self.daily,self.d,self.mo,self.r,report)

if __name__=="__main__":unittest.main()
