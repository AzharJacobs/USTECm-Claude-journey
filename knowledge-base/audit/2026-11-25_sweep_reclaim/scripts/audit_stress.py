# Stress test on the CORRECTED base (clock fixed, entry candle can't hit target, one trade at a time)
import pandas as pd, numpy as np, itertools
from sweep_v2 import *
rows=[]
for sym in ['USTECm','US30m']:
    D=Data(sym,'ny'); ev,_=events(D,'ny',Ns=(3,)); ev=ev[ev.N==3]
    for (buf,mn),tm,(cname,ckw) in itertools.product([(0.1,0),(0.25,0),(0.5,0),(0.1,1.0),(0.1,2.0)],(1,2,3),
            [('account 1.12/1.3 + 0.5 slip',dict(cost='fixed',fixed=1.12 if sym=='USTECm' else 1.3,slip=0.5)),('recorded spread + 0.5 slip',dict(cost='real',slip=0.5))]):
        t=simulate(D,ev,tm=tm,entry_tp='deny',dedupe='one_at_a_time',buffer=buf,min_stop_atr=mn,**ckw)
        for oos in (False,True):
            x=t[t.oos==oos]; rows.append(dict(sym=sym,stop=f'sweep+{buf}ATR'+(f', min {mn}ATR' if mn else ''),target=f'{tm}R',cost=cname,period='2025-26' if oos else '2022-24',n=len(x),avgR=round(x.R.mean(),3)))
r=pd.DataFrame(rows); r.to_csv('audit_stress.csv',index=False)
p=r.pivot_table(index=['cost','stop','target'],columns=['sym','period'],values='avgR',sort=False)
pd.set_option('display.width',250); print(p.to_string())
print('\nCells with avgR>0:',(r.avgR>0).sum(),'of',len(r))
allpos=p[(p>0).all(axis=1)]; print('Settings positive in ALL 4 samples:'); print(allpos if len(allpos) else 'none')
