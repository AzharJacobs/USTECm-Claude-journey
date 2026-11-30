# Corrected shared research engine (rules 5-8 of the KB README).
import pandas as pd, numpy as np
RAW='/home/claude/data/1_Raw_Market_Data/'
PT={'USTECm':0.01,'US30m':0.1}
SLIP=0.5
def load(sym):
    a=pd.read_csv(RAW+f'{sym}/{sym}_M5.csv',parse_dates=['time']).set_index('time')
    a['spr']=a.spread*PT[sym]
    a=a[['open','high','low','close','tick_volume','spr']].rename(columns={'tick_volume':'vol'})
    try:
        b=pd.read_csv(RAW+f'{sym}/{sym}_M5_last30.csv',parse_dates=['time_utc']).set_index('time_utc')
        b.index.name='time'; b=b.rename(columns={'volume':'vol','spread':'spr'})[['open','high','low','close','vol','spr']]
        a=pd.concat([a,b[b.index>a.index.max()]])
    except FileNotFoundError: pass
    a=a.sort_index()
    ny=a.index.tz_localize('UTC').tz_convert('America/New_York')
    a['sday']=(ny+pd.Timedelta('6h')).tz_localize(None).normalize()      # session day: 18:00 NY -> 18:00 NY
    a['nymin']=ny.hour*60+ny.minute                                      # minutes after NY midnight (for NY-anchored events)
    a['sast']=(a.index+pd.Timedelta('2h'))
    a['sastmin']=a.sast.dt.hour*60+a.sast.dt.minute
    tr=np.maximum(a.high-a.low,np.maximum((a.high-a.close.shift()).abs(),(a.low-a.close.shift()).abs()))
    a['atr']=tr.rolling(50).mean().shift(1)   # known BEFORE the bar opens
    return a
def simulate(m,sig,name='',be=None):
    """sig: DataFrame with columns i (signal bar index, decision made at its CLOSE), side (+1/-1), stop_dist, tgt_R (None=no target), exit_i (last bar index to hold to; exit at its close).
    Entry = open of bar i+1. Stop checked on every bar incl. entry bar; target NOT on entry bar. One trade at a time.
    Cost = recorded spread at entry + 2*SLIP (price units)."""
    O,H,L,C,SP=[m[k].values for k in ['open','high','low','close','spr']]; idx=m.index; sday=m.sday.values
    out=[]; busy=-1
    for r in sig.sort_values('i').itertuples():
        e_i=r.i+1
        if e_i<=busy or e_i>=len(m) or e_i>r.exit_i: continue
        side=r.side; e=O[e_i]; S=r.stop_dist
        if not (S>0): continue
        st=e-side*S; tg=None if (r.tgt_R is None or (isinstance(r.tgt_R,float) and np.isnan(r.tgt_R))) else e+side*r.tgt_R*S
        res=None; j=e_i
        moved=False
        for j in range(e_i,r.exit_i+1):
            if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): res=0.0 if moved else -1.0; break
            if be is not None and not moved and j>e_i-0 and ((side>0 and H[j]>=e+be*S) or (side<0 and L[j]<=e-be*S)): st=e; moved=True
            if tg is not None and j>e_i and ((side>0 and H[j]>=tg) or (side<0 and L[j]<=tg)): res=r.tgt_R; break
        if res is None: j=r.exit_i; res=(C[j]-e)*side/S
        cost=SP[e_i]+2*SLIP
        out.append(dict(strat=name,day=sday[e_i],t=idx[e_i],side=side,R=res-cost/S,risk=S,cost=cost,pts=(res*S-cost),bars=j-e_i+1))
        busy=j
    d=pd.DataFrame(out)
    if len(d): d['oos']=d.day>=np.datetime64('2025-01-01')
    return d
def metrics(d,ndays=None):
    if len(d)==0: return pd.Series(dtype=float)
    eq=d.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min()
    mon=d.groupby(pd.to_datetime(d.day).dt.to_period('M')).R.sum()
    nd=ndays if ndays else d.day.nunique()
    gw=d.R[d.R>0].sum(); gl=-d.R[d.R<0].sum()
    se=d.R.std()/np.sqrt(len(d))
    return pd.Series({'trades':len(d),'per_day':round(len(d)/nd,2),'win%':round((d.R>0).mean()*100,1),'avgR':round(d.R.mean(),3),
        't':round(d.R.mean()/se,2) if se>0 else np.nan,'PF':round(gw/gl,2) if gl>0 else np.nan,'totR':round(d.R.sum(),1),'maxDD_R':round(dd,1),'pos_months%':round((mon>0).mean()*100)})
