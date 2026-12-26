import sys,csv,json,zipfile,math,hashlib,unittest,random
from collections import defaultdict
from datetime import datetime,date,timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from bisect import bisect_left
import numpy as np
import study
SRC=Path(sys.argv.pop(1));OUT=Path(sys.argv.pop(1))
class Audit(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.m=json.loads((OUT/"metrics.json").read_text())
  def rows(name):
   with (OUT/name).open(newline="") as f:return list(csv.DictReader(f))
  cls.d=rows("daily_coverage.csv");cls.r=rows("mask_results.csv");cls.mo=rows("monthly_coverage.csv")
  cls.samples={};cls.train=defaultdict(lambda:[0,0]);daily=defaultdict(lambda:[0,0,0]);sha=hashlib.sha256();prev=None
  # independent streaming source pass using Decimal instead of integer split
  selected_dates=sorted(set(r["date"] for r in cls.r));chosen=set(selected_dates[::max(1,len(selected_dates)//12)])
  run=0;runs=[]
  with zipfile.ZipFile(SRC) as z,z.open("household_power_consumption.txt") as f:
   head=next(f);sha.update(head)
   for line in f:
    sha.update(line);ds,ts,p,*_=line.decode("ascii").rstrip("\r\n").split(";")
    dd,mm,yy=map(int,ds.split("/"));hh,mi,ss=map(int,ts.split(":"));day=date(yy,mm,dd);minute=hh*60+mi
    ordmin=day.toordinal()*1440+minute
    if prev is not None:assert ordmin==prev+1
    prev=ordmin
    k=str(day);daily[k][0]+=1
    if p in ("","?"):run+=1;continue
    if run:runs.append(run);run=0
    c=Decimal(p)*1000;assert c==int(c);c=int(c)
    daily[k][1]+=1;daily[k][2]+=c
    if 2007<=yy<=2009:
     v=cls.train[(day.weekday(),minute)];v[0]+=c;v[1]+=1
    if k in chosen:cls.samples.setdefault(k,[]).append(c)
  if run:runs.append(run)
  cls.daily=daily;cls.sha=sha.hexdigest();cls.runs=runs
 def test_full_source_energy_and_coverage(self):
  self.assertEqual(self.sha,self.m["raw_sha256"])
  self.assertEqual(len(self.daily),len(self.d))
  for r in self.d:
   n,a,s=self.daily[r["date"]];self.assertEqual((n,a,s),(int(r["recorded"]),int(r["valid"]),int(r["observed_watt_minutes"])))
  self.assertEqual(sum(x[0] for x in self.daily.values()),2075259)
  self.assertEqual(sum(x[1] for x in self.daily.values()),self.m["valid_minutes"])
  self.assertEqual(sum(x[2] for x in self.daily.values()),self.m["observed_watt_minutes"])
  self.assertEqual(len(self.runs),self.m["missing_run_count"]);self.assertEqual(max(self.runs),self.m["longest_missing_run_minutes"])
  self.assertEqual(sum(x for x in self.runs if x>=60),self.m["missing_minutes_in_runs_at_least_1h"])
  self.assertEqual(sum(x for x in self.runs if x>=1440),self.m["missing_minutes_in_runs_at_least_24h"])
 def test_monthly_reconcile(self):
  for q in self.mo:
   v=[x for d,x in self.daily.items() if d.startswith(q["month"])]
   for i,k in enumerate(("recorded","valid","observed_watt_minutes")):
    self.assertEqual(sum(x[i] for x in v),int(q[k]))
   self.assertEqual(float(q["observed_kwh"]),int(q["observed_watt_minutes"])/60000)
 def test_independent_rational_interpolation_and_hidden_values(self):
  for r in self.r:
   if r["date"] not in self.samples:continue
   day=date.fromisoformat(r["date"]);arr=self.samples[r["date"]];self.assertEqual(len(arr),1440)
   n,kind=int(r["gap"]),r["pattern"];tag={(60,"contiguous"):1,(60,"dispersed"):2,(240,"contiguous"):3,(240,"dispersed"):4}[(n,kind)]
   rng=random.Random(day.toordinal()*10+tag)
   if kind=="contiguous":start=rng.randrange(1441-n);masked=set(range(start,start+n))
   else:masked=set(rng.sample(range(1440),n))
   keep=sorted(set(range(1440))-masked);self.assertEqual(len(masked),n)
   obs=sum(arr[i] for i in keep);interp=Fraction(0);prior=Fraction(0)
   for i in masked:
    p=bisect_left(keep,i)
    if p==0:interp+=arr[keep[0]]
    elif p==len(keep):interp+=arr[keep[-1]]
    else:
     a,b=keep[p-1],keep[p];interp+=Fraction(arr[a]*(b-i)+arr[b]*(i-a),b-a)
    s,c=self.train[(day.weekday(),i)];prior+=Fraction(s,c)
   exp=[Fraction(obs,60000),Fraction(obs*1440,len(keep)*60000),(obs+prior)/60000,(obs+interp)/60000]
   self.assertEqual(float(r["truth_kwh"]),sum(arr)/60000)
   clim=np.array([self.train[(day.weekday(),i)][0]/self.train[(day.weekday(),i)][1] for i in range(1440)])
   aa=np.array(arr);perturbed=aa.copy();idx=np.array(sorted(masked));perturbed[idx]+=100000
   self.assertEqual(study.estimate(aa,clim,idx),study.estimate(perturbed,clim,idx))
   for m,v in zip(study.METHODS,exp):self.assertAlmostEqual(float(r[m]),float(v),places=10)
 def test_all_metrics_and_eligibility(self):
  want={d for d,x in self.daily.items() if d.startswith("2010-") and x[0]==1440 and x[1]==1440}
  self.assertEqual(want,set(r["date"] for r in self.r))
  for scenario,z in self.m["metrics"].items():
   n,kind=scenario.split("_");rows=[r for r in self.r if r["gap"]==n and r["pattern"]==kind]
   self.assertEqual(len(rows),len(want));self.assertEqual(set(r["date"] for r in rows),want)
   for m,v in z.items():
    e=[float(r[m])-float(r["truth_kwh"]) for r in rows];a=sorted(map(abs,e))
    self.assertAlmostEqual(v["mae"],sum(a)/len(a),places=10)
    self.assertAlmostEqual(v["rmse"],math.sqrt(sum(x*x for x in e)/len(e)),places=10)
    self.assertAlmostEqual(v["bias"],sum(e)/len(e),places=10)
    for p,key in ((.5,"median_abs"),(.9,"p90_abs")):
     i=(len(a)-1)*p;l=int(i);h=math.ceil(i);self.assertAlmostEqual(v[key],a[l]*(1-(i-l))+a[h]*(i-l),places=10)
    if m=="observed_only":self.assertTrue(all(x<=1e-12 for x in e))
if __name__=="__main__":unittest.main()
