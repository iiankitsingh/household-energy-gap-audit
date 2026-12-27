"""Independent CSV/Decimal input parser and integer-loop aggregate cadence oracle."""
import argparse,csv,hashlib,io,json,zipfile
from collections import Counter
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


def digest(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def percentile(hist,pnum,pden):
    n=sum(hist.values());i,rem=divmod((n-1)*pnum,pden)
    targets=(i,min(i+1,n-1));values=[];cum=0
    for v,count in sorted(hist.items()):
        for j in range(len(values),2):
            if cum+count>targets[j]:values.append(v)
            else:break
        if len(values)==2:break
        cum+=count
    assert len(values)==2
    return Fraction(values[0]*(pden-rem)+values[1]*rem,pden)


def audit(path,out):
    with path.open('rb') as f:assert digest(f)=='9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff'
    cadences=(5,15,30,60);counts={c:Counter() for c in cadences};sums={c:0 for c in cadences};phase_total={c:[0]*c for c in cadences};worst={c:Counter() for c in cadences};blocks={c:0 for c in cadences}
    n=valid=complete=days=0;values=[];prev_date=prev_min=None;start=None
    def finish_day():
        nonlocal complete,days
        if not values:return
        days+=1
        if start!=0 or len(values)!=1440 or any(v is None for v in values):return
        complete+=1;truth=sum(values)
        for c in cadences:
            # No numpy, reshape or original study helpers; direct loop sums each block and phase.
            by_phase=[0]*c;interval_sum=Fraction(0)
            for i in range(0,1440,c):
                block=values[i:i+c]
                for p,v in enumerate(block):by_phase[p]+=v
                interval_sum+=Fraction(sum(block),len(block))*c
                blocks[c]+=1
            assert interval_sum==truth
            estimates=[v*c for v in by_phase];assert sum(estimates)==c*truth
            errors=[v-truth for v in estimates];sums[c]+=sum(errors)
            for p,e in enumerate(errors):phase_total[c][p]+=abs(e);counts[c][abs(e)]+=1
            worst[c][max(map(abs,errors))]+=1
    with zipfile.ZipFile(path) as z:
        with z.open('household_power_consumption.txt') as raw:assert digest(raw)=='4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7'
        with z.open('household_power_consumption.txt') as raw:
            reader=csv.reader(io.TextIOWrapper(raw,encoding='ascii',newline=''),delimiter=';');header=next(reader);assert header[:3]==['Date','Time','Global_active_power']
            old_date_text=None;ordinal=None
            for r in reader:
                assert len(r)==9
                ds,t,p=r[:3]
                if ds!=old_date_text:
                    day,month,year=map(int,ds.split('/'));ordinal=date(year,month,day).toordinal();old_date_text=ds
                hour,minute,second=map(int,t.split(':'));assert 0<=hour<=23 and 0<=minute<=59 and second==0
                index=hour*60+minute
                if prev_date is not None and ordinal!=prev_date:
                    assert ordinal==prev_date+1 and index==0 and prev_min==1439;finish_day();values=[]
                elif prev_date==ordinal:assert index==prev_min+1
                if not values:start=index
                if p in ('','?'):w=None
                else:
                    d=Decimal(p)*1000;assert d.is_finite() and d>=0 and d==d.to_integral_value();w=int(d);valid+=1
                values.append(w);n+=1;prev_date,prev_min=ordinal,index
            finish_day()
    assert (n,valid,days,complete)==(2075259,2049280,1442,1358)
    with (out/'summary.csv').open() as f:rows=list(csv.DictReader(f))
    assert [int(r['cadence_minutes']) for r in rows]==list(cadences)
    comparisons=0
    for r in rows:
        c=int(r['cadence_minutes']);hist=counts[c];w=worst[c];cases=sum(hist.values());assert cases==complete*c and sums[c]==0
        exact={'bias_kwh_exact':Fraction(sums[c],cases*60000),'mae_kwh_exact':Fraction(sum(k*v for k,v in hist.items()),cases*60000),'median_absolute_kwh_exact':percentile(hist,1,2)/60000,'p90_absolute_kwh_exact':percentile(hist,9,10)/60000,'min_phase_mae_kwh_exact':Fraction(min(phase_total[c]),complete*60000),'max_phase_mae_kwh_exact':Fraction(max(phase_total[c]),complete*60000),'mean_day_worst_kwh_exact':Fraction(sum(k*v for k,v in w.items()),complete*60000),'p90_day_worst_kwh_exact':percentile(w,9,10)/60000}
        for field,value in exact.items():assert Fraction(r[field])==value,(c,field)
        for label,t in [('0_5',30000),('1',60000),('2',120000)]:
            nr=sum(v for k,v in hist.items() if k>t);assert int(r[f'count_abs_gt_{label}_kwh'])==nr;assert Fraction(r[f'fraction_abs_gt_{label}_kwh_exact'])==Fraction(nr,cases)
        for field,value in {'phases':c,'complete_days':complete,'day_phase_estimates':cases,'interval_blocks':blocks[c],'interval_mean_day_controls':complete,'all_phase_day_controls':complete}.items():assert int(r[field])==value
        comparisons+=cases
    assert comparisons==149380
    coverage=json.loads((out/'coverage.json').read_text());assert coverage=={'archive_sha256':'9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff','raw_sha256':'4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7','recorded_minutes':n,'valid_minutes':valid,'missing_minutes':n-valid,'calendar_days':days,'complete_days':complete,'excluded_days':days-complete,'total_day_phase_estimates':comparisons,'total_interval_blocks':sum(blocks.values()),'total_day_cadence_controls':complete*4}
    print(f'PASS: {n:,} independently parsed source rows, {complete:,} complete days, {comparisons:,} direct integer phase calculations, {sum(blocks.values()):,} interval-block means, {complete*4:,} exact paired control sets and four complete aggregate summaries')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();audit(a.source,a.out)
