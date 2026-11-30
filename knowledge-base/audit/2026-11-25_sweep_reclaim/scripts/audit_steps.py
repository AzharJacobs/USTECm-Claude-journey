# Corrections applied ONE AT A TIME, cumulative. Headline config: reclaim within 3 candles (N=3), 2R. Also N=1.
import pandas as pd, numpy as np
from sweep_v2 import *
def stat(x):
    return f"n={len(x):4d} win={100*(x.R>0).mean():5.1f}% avgR={x.R.mean():+.3f}"
rows=[]
for sym,sp in [('USTECm',1.2),('US30m',1.5)]:
    Do=Data(sym,'orig'); evo,_=events(Do,'orig'); Dn=Data(sym,'ny'); evn,_=events(Dn,'ny')
    steps=[('A original (as published)',Do,evo,dict(fixed=sp)),
           ('B + entry candle cannot hit target',Do,evo,dict(fixed=sp,entry_tp='deny')),
           ('C + correct session clock (DST)',Dn,evn,dict(fixed=sp,entry_tp='deny')),
           ('D + one trade at a time (no overlaps)',Dn,evn,dict(fixed=sp,entry_tp='deny',dedupe='one_at_a_time')),
           ('E + real recorded spread + 0.5pt slip each way',Dn,evn,dict(cost='real',slip=0.5,entry_tp='deny',dedupe='one_at_a_time'))]
    for N in (3,1):
        for name,D,ev,kw in steps:
            t=simulate(D,ev[ev.N==N],tm=2,**kw)
            for oos in (False,True):
                x=t[t.oos==oos]; rows.append(dict(sym=sym,N=N,step=name,period='2025-26' if oos else '2022-24',n=len(x),win=round(100*(x.R>0).mean(),1),avgR=round(x.R.mean(),3)))
    if sym=='USTECm': pass
r=pd.DataFrame(rows)
p=r.pivot_table(index=['sym','N','step'],columns='period',values=['n','avgR'],sort=False)
pd.set_option('display.width',200); print(p.to_string())
r.to_csv('audit_steps.csv',index=False)
