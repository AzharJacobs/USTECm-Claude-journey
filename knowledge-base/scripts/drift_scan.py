# Robustness: is drift_fade a knife-edge? Vary speed cutoff and stop size (London window, first touch).
import pandas as pd, numpy as np, sys
from lib import load
sym=sys.argv[1]; SPREAD=float(sys.argv[2])
ev=pd.read_pickle(f'events_{sym}.pkl'); ev=ev[(ev['var']=='fade_limit75')&(ev.sess=='London')]
m5=load(sym); H,L,C=m5.high.values,m5.low.values,m5.close.values
tr=np.maximum(m5.high-m5.low,(m5.high-m5.close.shift()).abs()); A=tr.rolling(50).mean().values
pos=pd.Series(np.arange(len(m5)),index=m5.index)
def walk(i0,side,e,st,tg,end):
    for j in range(i0,end):
        if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): return -1.0
        if (side>0 and H[j]>=tg) or (side<0 and L[j]<=tg): return abs(tg-e)/abs(e-st)
    return (C[end-1]-e)*side/abs(e-st)
out=[]
for cut in (-1,0,1):
    for k in (1.5,2.5,3.5):
        for oos in (False,True):
            sub=ev[(ev.slope<cut)&((ev.day>=pd.Timestamp('2025-01-01'))==oos)]
            rs=[]
            for _,r in sub.iterrows():
                i=pos[r.time]; S=k*A[i-1]; f=int(r.fade)
                rs.append(walk(i,f,r.lvl,r.lvl-f*S,r.lvl+f*S,min(i+144,len(m5)))-SPREAD/S)
            rs=np.array(rs); out.append(dict(speed_below=cut,stop_atr=k,oos=oos,n=len(rs),win=round((rs>0).mean()*100,1),avgR=round(rs.mean(),3)))
print(sym); print(pd.DataFrame(out).pivot_table(index=['speed_below','stop_atr'],columns='oos',values=['n','win','avgR']).to_string())
