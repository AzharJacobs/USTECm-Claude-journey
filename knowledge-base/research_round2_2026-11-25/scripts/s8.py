import pandas as pd, numpy as np
from strats import cutoff_idx, mk
def S8(m,trendA=4,hold=24,stopA=2,start=10*60+30,end=15*60):
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values; nm=m.nymin.values
    ema=pd.Series(C).ewm(span=20).mean().values
    co=m.open.where(m.nymin==9*60+30).groupby(m.sday).transform('max').values
    trend=(C-co)/A
    up=(trend>=trendA)&(L<=ema)&(C>ema); dn=(trend<=-trendA)&(H>=ema)&(C<ema)
    w=(nm>=start)&(nm<=end)&(up|dn); i=np.where(w)[0]; cut=cutoff_idx(m,15*60+55)
    return mk(i,np.where(up[i],1,-1),stopA*A[i],np.nan,np.minimum(i+hold,cut[i]))
