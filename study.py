import csv,json,math,hashlib,sys,random,zipfile
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path
import numpy as np
ZIP_HASH="9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff"
METHODS=("observed_only","mean_scaled","prior_slot","interpolated")
SCENARIOS=((60,"contiguous"),(60,"dispersed"),(240,"contiguous"),(240,"dispersed"))
def watts(s):
    if s in (b"",b"?"):return -1
    a,b=s.split(b".")
    assert len(b)==3
    v=int(a)*1000+int(b)
    assert v>=0
    return v
def load(path):
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==ZIP_HASH
    sha=hashlib.sha256();daily=[];training_sums=np.zeros((7,1440),dtype=np.int64);training_n=np.zeros((7,1440),dtype=np.int64);test={}
    missing_runs=[];current_run=0;last_d=None;last_min=None;nrows=0;v=[];start_min=None
    def flush(day,vals,first):
        arr=np.array(vals,dtype=np.int64);ok=arr>=0;n=int(ok.sum());d={"date":str(day),"calendar_minutes":1440,"recorded":len(vals),"valid":n,"missing":len(vals)-n,"unrecorded_boundary":1440-len(vals),"observed_watt_minutes":int(arr[ok].sum())}
        daily.append(d)
        if 2007<=day.year<=2009:
            idx=np.arange(first,first+len(vals))[ok];training_sums[day.weekday(),idx]+=arr[ok];training_n[day.weekday(),idx]+=1
        if day.year==2010 and len(vals)==1440 and n==1440:test[day]=arr
    with zipfile.ZipFile(path) as z,z.open("household_power_consumption.txt") as f:
        head=next(f);sha.update(head);assert head.startswith(b"Date;Time;Global_active_power;")
        last_date_str=None
        for line in f:
            sha.update(line);fields=line.rstrip(b"\r\n").split(b";");assert len(fields)==9
            ds,ts,p=fields[:3]
            if ds!=last_date_str:
                dd,mm,yy=map(int,ds.split(b"/"));day=date(yy,mm,dd)
                if last_d is not None:
                    assert day==last_d+timedelta(days=1) and last_min==1439
                    flush(last_d,v,start_min);v=[]
                last_date_str=ds
            hh,mi,ss=map(int,ts.split(b":"));assert ss==0
            minute=hh*60+mi
            if last_d==day:assert minute==last_min+1
            elif last_d is not None:assert minute==0
            if not v:start_min=minute
            x=watts(p);v.append(x);nrows+=1;last_d=day;last_min=minute
            if x<0:current_run+=1
            elif current_run:missing_runs.append(current_run);current_run=0
    if v:flush(last_d,v,start_min)
    if current_run:missing_runs.append(current_run)
    assert nrows==2075259
    assert np.all(training_n>0)
    return daily,training_sums,training_n,test,missing_runs,sha.hexdigest()
def mask_idx(day,n,kind):
    tag={ (60,"contiguous"):1,(60,"dispersed"):2,(240,"contiguous"):3,(240,"dispersed"):4 }[(n,kind)]
    r=random.Random(day.toordinal()*10+tag)
    if kind=="contiguous":
        start=r.randrange(1441-n);return np.arange(start,start+n)
    return np.array(sorted(r.sample(range(1440),n)))
def estimate(arr,clim,missing):
    mask=np.ones(1440,dtype=bool);mask[missing]=False
    known=np.arange(1440)[mask];s=arr[known].sum()
    return (float(s)/60000,float(s)*1440/len(known)/60000,
          (s+clim[missing].sum())/60000,(s+np.interp(missing,known,arr[known]).sum())/60000)
def counterfactual(test,sums,n):
    out=[]
    for day,arr in sorted(test.items()):
        truth=arr.sum()/60000
        for gap,kind in SCENARIOS:
            idx=mask_idx(day,gap,kind);pred=estimate(arr,sums[day.weekday()]/n[day.weekday()],idx)
            row={"date":str(day),"gap":gap,"pattern":kind,"truth_kwh":truth}
            row.update(dict(zip(METHODS,pred)));out.append(row)
    return out
def quantile(x,q):
    z=sorted(x);p=(len(z)-1)*q;i=int(p);return z[i]+(p-i)*(z[min(i+1,len(z)-1)]-z[i])
def metric(rows,m):
    err=[r[m]-r["truth_kwh"] for r in rows];n=len(err)
    return {"n":n,"mae":math.fsum(map(abs,err))/n,"rmse":math.sqrt(math.fsum(e*e for e in err)/n),"bias":math.fsum(err)/n,
      "median_abs":quantile(list(map(abs,err)),.5),"p90_abs":quantile(list(map(abs,err)),.9)}
def save(out,daily,train_sums,train_n,cf,runs,rawsha):
    out.mkdir(parents=True,exist_ok=True)
    def csvout(p,rows):
        with p.open("w",newline="") as f:
            w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n");w.writeheader();w.writerows(rows)
    csvout(out/"daily_coverage.csv",daily);csvout(out/"mask_results.csv",cf)
    monthly=defaultdict(lambda:{"recorded":0,"valid":0,"missing":0,"unrecorded_boundary":0,"observed_watt_minutes":0})
    for r in daily:
        a=monthly[r["date"][:7]]
        for k in a:a[k]+=r[k]
    csvout(out/"monthly_coverage.csv",[{"month":k,**a,"observed_kwh":a["observed_watt_minutes"]/60000} for k,a in sorted(monthly.items())])
    s={"python":sys.version.split()[0],"numpy":np.__version__,"archive_sha256":ZIP_HASH,"raw_sha256":rawsha,
        "protocol_sha256":hashlib.sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
       "recorded_minutes":sum(r["recorded"] for r in daily),"valid_minutes":sum(r["valid"] for r in daily),
       "missing_minutes":sum(r["missing"] for r in daily),"observed_watt_minutes":sum(r["observed_watt_minutes"] for r in daily),
       "complete_days":sum(r["valid"]==1440 for r in daily),"days_with_missing":sum(r["missing"]>0 for r in daily),
       "partial_boundary_days":sum(r["recorded"]<1440 for r in daily),"missing_run_count":len(runs),"longest_missing_run_minutes":max(runs),
       "missing_minutes_in_runs_at_least_1h":sum(x for x in runs if x>=60),"missing_minutes_in_runs_at_least_24h":sum(x for x in runs if x>=1440),
       "train_valid_minutes":int(train_n.sum()),"train_min_per_slot":int(train_n.min()),"test_complete_days":len(cf)//len(SCENARIOS),
       "metrics":{f"{gap}_{kind}":{m:metric([r for r in cf if r["gap"]==gap and r["pattern"]==kind],m) for m in METHODS} for gap,kind in SCENARIOS}}
    (out/"metrics.json").write_text(json.dumps(s,sort_keys=True,indent=2)+"\n")
def main():
    path,out=sys.argv[1:];d,a,b,t,r,sha=load(path);save(Path(out),d,a,b,counterfactual(t,a,b),r,sha)
if __name__=="__main__":main()
