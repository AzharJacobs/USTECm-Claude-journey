import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from strats import prep; from s7 import S7, run; from s8 import S8
import eng
from eng import simulate
TODAY={'USTECm':1.12,'US30m':1.3}
M={s:prep(pd.read_pickle(f'{s}.pkl')) for s in ['USTECm','US30m']}
for s in M: M[s]['spr']=TODAY[s]
ALLD=pd.DatetimeIndex(M['USTECm'].sday.unique())
def legs(stretch=None,be=None):
    out=[]
    for leg,sym,f in [('S7 USTEC','USTECm','S7'),('S7 US30','US30m','S7'),('S8 US30','US30m','S8')]:
        m=M[sym]; sig=S7(m,2,np.nan,24) if f=='S7' else S8(m)
        if stretch is not None and f=='S7':
            C=m.close.values; ema=pd.Series(C).ewm(span=20).mean().values; A=m.atr.values
            sig=sig[np.abs(C[sig.i]-ema[sig.i])/A[sig.i]<=stretch]
        t=simulate(m,sig,leg,be=be); t['exit_t']=t.t+pd.to_timedelta(t.bars*5,'min'); out.append(t)
    return pd.concat(out).sort_values('t').reset_index(drop=True)
def overlay(p,daily_loss=None,max_per_day=None,max_open=None,eqf=None):
    keep=[]; open_=[]; closed_today={}; count={}; hist={}
    for r in p.itertuples():
        open_=[x for x in open_ if x.exit_t>r.t]
        d=r.day
        realized=sum(x.R for x in keep if x.day==d and x.exit_t<=r.t)
        ok=True
        if daily_loss is not None and realized<=-daily_loss: ok=False
        if max_per_day is not None and count.get(d,0)>=max_per_day: ok=False
        if max_open is not None and len(open_)>=max_open: ok=False
        if eqf is not None:
            h=hist.setdefault(r.strat,[])
            closed=[x for x in h if x[0]<=r.t]
            if len(closed)>=eqf and sum(x[1] for x in closed[-eqf:])<=0: ok=False
            h.append((r.exit_t,r.R))   # leg's own paper result always recorded
        if ok: keep.append(r); open_.append(r); count[d]=count.get(d,0)+1
    return pd.DataFrame(keep)
def score(p,label):
    rows=[]
    for o in (False,True):
        x=p[p.oos==o]; nd=((ALLD>='2025-01-01')==o).sum()
        eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min()
        mon=x.groupby(pd.to_datetime(x.day).dt.to_period('M')).R.sum()
        rows.append(f"{'25-26' if o else '22-24'}: n/day {len(x)/nd:.2f} avgR {x.R.mean():+.3f} totR {x.R.sum():6.1f} maxDD {dd:6.1f} ret/DD {x.R.sum()/-dd:5.2f} posM {100*(mon>0).mean():.0f}%")
    print(f'{label:34s}',' || '.join(rows))
base=legs(); score(base,'BASE')
for L in (2,3,4): score(overlay(base,daily_loss=L),f'D1 daily loss limit {L}R')
for k in (3,4,5): score(overlay(base,max_per_day=k),f'D2 max {k} trades/day')
for k in (1,2): score(overlay(base,max_open=k),f'D3 max {k} open at once')
for k in (3,4,5): score(legs(stretch=k),f'D4 over-stretch filter k={k}')
score(legs(be=1.0),'D5 breakeven at +1R')
score(overlay(base,eqf=20),'D6 equity-curve filter (20)')
