# Does the type of M5 candle at the level matter? (pin bar / engulfing / plain close-back)
import pandas as pd, numpy as np, sys
from lib import load
sym=sys.argv[1]; SPREAD=float(sys.argv[2])
ev=pd.read_pickle(f'events_{sym}.pkl'); ev=ev[ev['var']=='fade_limit75'][['day','level','time','slope','sess','fade']]
m5=load(sym); O,H,L,C=[m5[k].values for k in ['open','high','low','close']]
tr=np.maximum(m5.high-m5.low,(m5.high-m5.close.shift()).abs()); A=tr.rolling(50).mean().values
pos=pd.Series(np.arange(len(m5)),index=m5.index)
end_of=lambda i: min(i+150,len(m5))
def walk(i0,side,e,st,tg,end):
    for j in range(i0,end):
        if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): return -1.0
        if (side>0 and H[j]>=tg) or (side<0 and L[j]<=tg): return abs(tg-e)/abs(e-st)
    return (C[end-1]-e)*side/abs(e-st)
rows=[]
for _,r in ev.iterrows():
    i=pos[r.time]; lvl=None
    # infer level & side from touch bar
    fade=int(r.fade)
    for k in range(i,min(i+6,len(m5)-1)):
        rng=H[k]-L[k]+1e-9; body=abs(C[k]-O[k])
        if fade<0:
            pin=(H[k]-max(O[k],C[k]))/rng>=0.6
            eng=C[k]<O[k] and C[k]<L[k-1] and O[k]>=C[k-1]-0.5
            close_back=C[k]<O[k]
        else:
            pin=(min(O[k],C[k])-L[k])/rng>=0.6
            eng=C[k]>O[k] and C[k]>H[k-1] and O[k]<=C[k-1]+0.5
            close_back=C[k]>O[k]
        kind='pin' if pin else ('engulf' if eng else ('close_back' if close_back else None))
        if kind:
            ext=max(H[i:k+1]) if fade<0 else min(L[i:k+1]); st=ext-fade*3; R=abs(C[k]-st)
            if R<10 or R>200: break
            for tm in (1,2):
                rows.append(dict(slope=r.slope,day=r.day,sess=r.sess,kind=kind,tm=tm,R=walk(k+1,fade,C[k],st,C[k]+fade*tm*R,end_of(k))-SPREAD/R))
            break
d=pd.DataFrame(rows); d['oos']=d.day>=pd.Timestamp('2025-01-01')
d.to_pickle(f'candles_{sym}.pkl'); print(d.groupby(['tm','kind','oos']).R.agg(['size','mean',lambda x:(x>0).mean()]).round(3).unstack('oos'))
