"""Exact aggregate cadence-thinning sensitivity, no dated or within-day outputs."""
import argparse
import csv
from datetime import date
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np

ZIP_SHA='9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff'
RAW_SHA='4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7'
CADENCES=(5,15,30,60)
UNIT=60000


def watts(value):
    if value in (b'',b'?'):return -1
    whole,frac=value.split(b'.')
    if len(frac)!=3:raise ValueError('Expected exact three decimal places')
    w=int(whole)*1000+int(frac)
    if w<0:raise ValueError('Unexpected negative value')
    return w


def eligible(values,first):return first==0 and len(values)==1440 and min(values)>=0


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()


def scan(path,visit):
    if digest(path)!=ZIP_SHA:raise ValueError('Original source ZIP fingerprint mismatch')
    h=hashlib.sha256();n=valid=complete=days=0;last_day=last_minute=first=None;values=[]
    def flush():
        nonlocal complete,days
        if values:
            days+=1
            if eligible(values,first):visit(np.asarray(values,dtype=np.int64));complete+=1
    with zipfile.ZipFile(path) as z,z.open('household_power_consumption.txt') as f:
        head=next(f);h.update(head)
        if not head.startswith(b'Date;Time;Global_active_power;'):raise ValueError('Unexpected source header')
        ds0=None;day=None
        for line in f:
            h.update(line);cols=line.rstrip(b'\r\n').split(b';')
            if len(cols)!=9:raise ValueError('Malformed source row')
            ds,ts,value=cols[:3]
            if ds!=ds0:
                a,b,c=map(int,ds.split(b'/'));day=date(c,b,a).toordinal();ds0=ds
            hh,mm,ss=map(int,ts.split(b':'));minute=hh*60+mm
            if not (0<=hh<24 and 0<=mm<60 and ss==0):raise ValueError('Invalid minute')
            if last_day is not None and day!=last_day:
                if day!=last_day+1 or last_minute!=1439 or minute!=0:raise ValueError('Nonconsecutive day')
                flush();values=[]
            elif last_day==day and minute!=last_minute+1:raise ValueError('Nonconsecutive minute')
            if not values:first=minute
            w=watts(value);values.append(w);n+=1;valid+=w>=0;last_day,last_minute=day,minute
        flush()
    if h.hexdigest()!=RAW_SHA:raise ValueError('Original raw source fingerprint mismatch')
    if (n,valid,days,complete)!=(2075259,2049280,1442,1358):raise ValueError('Unexpected source coverage')
    return {'archive_sha256':ZIP_SHA,'raw_sha256':RAW_SHA,'recorded_minutes':n,'valid_minutes':valid,'missing_minutes':n-valid,'calendar_days':days,'complete_days':complete,'excluded_days':days-complete}


def phase_estimates(values,c):
    if len(values)!=1440 or 1440%c:raise ValueError('Invalid complete-day cadence')
    blocks=values.reshape(-1,c)
    truth=int(values.sum())
    estimates=[int(x)*c for x in blocks.sum(axis=0)]
    # Exact arithmetic interval means, not rounded proxy snapshots.
    control=sum(F(int(x),c)*c for x in blocks.sum(axis=1))
    if control!=truth or sum(estimates)!=c*truth:raise ValueError('Exact energy control failed')
    return [v-truth for v in estimates],len(blocks)


def quantile(values,q):
    a=sorted(values);rank=F(len(a)-1)*q;i=rank.numerator//rank.denominator;return F(a[i])+(rank-i)*(a[min(i+1,len(a)-1)]-a[i])


def kwh(x):return str(F(x)/UNIT)


def build(source,out):
    pooled={c:[] for c in CADENCES};phase_abs={c:[0]*c for c in CADENCES};worst={c:[] for c in CADENCES};block_counts={c:0 for c in CADENCES};controls={c:0 for c in CADENCES}
    def visit(arr):
        for c in CADENCES:
            errors,blocks=phase_estimates(arr,c);pooled[c].extend(errors);abs_errors=list(map(abs,errors));worst[c].append(max(abs_errors));block_counts[c]+=blocks;controls[c]+=1
            for i,e in enumerate(abs_errors):phase_abs[c][i]+=e
    coverage=scan(source,visit);out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for c in CADENCES:
        err=pooled[c];abs_err=list(map(abs,err));n=len(err);days=controls[c];phase_mae=[F(x,days) for x in phase_abs[c]]
        assert n==days*c and sum(err)==0 and block_counts[c]==days*1440//c
        metrics=[F(sum(err),n),F(sum(abs_err),n),quantile(abs_err,F(1,2)),quantile(abs_err,F(9,10)),min(phase_mae),max(phase_mae),F(sum(worst[c]),days),quantile(worst[c],F(9,10))]
        thresholds=[sum(a>v for a in abs_err) for v in (30000,60000,120000)]
        row=[c,c,days,n,block_counts[c],days,days,*[kwh(x) for x in metrics],*thresholds,*[str(F(x,n)) for x in thresholds]]
        rows.append(row)
    header=['cadence_minutes','phases','complete_days','day_phase_estimates','interval_blocks','interval_mean_day_controls','all_phase_day_controls','bias_kwh_exact','mae_kwh_exact','median_absolute_kwh_exact','p90_absolute_kwh_exact','min_phase_mae_kwh_exact','max_phase_mae_kwh_exact','mean_day_worst_kwh_exact','p90_day_worst_kwh_exact','count_abs_gt_0_5_kwh','count_abs_gt_1_kwh','count_abs_gt_2_kwh','fraction_abs_gt_0_5_kwh_exact','fraction_abs_gt_1_kwh_exact','fraction_abs_gt_2_kwh_exact']
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(rows)
    coverage['total_day_phase_estimates']=sum(len(v) for v in pooled.values());coverage['total_interval_blocks']=sum(block_counts.values());coverage['total_day_cadence_controls']=sum(controls.values());assert coverage['total_day_phase_estimates']==149380
    (out/'coverage.json').write_text(json.dumps(coverage,sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();build(a.source,a.out)
