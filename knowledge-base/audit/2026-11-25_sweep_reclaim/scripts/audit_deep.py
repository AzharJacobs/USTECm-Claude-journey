# Deep sweeps (> X ATR past the level): original vs corrected, with bootstrap 95% CI, threshold + year stability
import pandas as pd, numpy as np
from sweep_v2 import *
rng=np.random.default_rng(7)
def ci(r):
    if len(r)<5: return (np.nan,np.nan)
    b=rng.choice(r,(5000,len(r))).mean(1); return np.percentile(b,[2.5,97.5])
def line(x):
    lo,hi=ci(x.R.values); return f"n={len(x):4d} win={100*(x.R>0).mean():5.1f}% avgR={x.R.mean():+.3f}  95%CI [{lo:+.2f},{hi:+.2f}]"
for sym in ['USTECm','US30m']:
    sp=1.2 if sym=='USTECm' else 1.5
    Do=Data(sym,'orig'); evo,_=events(Do,'orig',Ns=(3,)); Dn=Data(sym,'ny'); evn,_=events(Dn,'ny',Ns=(3,))
    configs=[('ORIGINAL',simulate(Do,evo,tm=2,fixed=sp)),
             ('CORRECTED, account cost 1.12/1.3+0.5slip',simulate(Dn,evn,tm=2,entry_tp='deny',dedupe='one_at_a_time',cost='fixed',fixed=1.12 if sym=='USTECm' else 1.3,slip=0.5)),
             ('CORRECTED, recorded spread+0.5slip',simulate(Dn,evn,tm=2,entry_tp='deny',dedupe='one_at_a_time',cost='real',slip=0.5))]
    print('\n########',sym,'(reclaim within 3 candles, 2R)')
    for name,t in configs:
        print(' --',name)
        for thr in (1.5,2.0,2.5,3.0):
            for oos in (False,True):
                x=t[(t.depth>thr)&(t.oos==oos)]; print(f'   depth>{thr} {"2025-26" if oos else "2022-24"}: {line(x)}')
    t=configs[1][1]; x=t[t.depth>2]
    print(' -- corrected (account cost), depth>2, by year:'); print(x.groupby(x.day.dt.year).R.agg(n='size',avgR='mean').round(3).T.to_string())
    print(f' -- days with >1 deep-sweep trade: {(x.groupby("day").size()>1).sum()} of {x.day.nunique()} days')
