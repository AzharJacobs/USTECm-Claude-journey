# What makes NY momentum (S1) work better? Explored on 2022-24 ONLY (gross R, before costs).
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from strats import prep, S1
from eng import simulate
pd.set_option('display.width',220)
for sym in ['USTECm','US30m']:
    m=prep(pd.read_pickle(f'{sym}.pkl'))
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values
    g=m.groupby('sday')
    sopen=g.open.transform('first').values                               # session open (18:00 NY)
    nyo=m.close.where(m.nymin==9*60+25).groupby(m.sday).transform('max').values   # close just before cash open
    dh=g.high.cummax().shift(1).values; dl=g.low.cummin().shift(1).values         # day high/low so far (before this bar)
    dr=(dh-dl)/A
    sig=S1(m,3); t=simulate(m,sig,'S1'); t=t[~t.oos].copy()
    i=m.index.get_indexer(t.t)-1        # signal bar
    t['gross']=t.R+t.cost/t.risk; side=t.side.values
    t['with_day']=np.sign(C[i]-sopen[i])==side
    t['with_cash']=np.where(m.nymin.values[i]>=9*60+30,np.sign(C[i]-nyo[i])==side,np.nan)
    t['new_extreme']=np.where(side>0,H[i]>=dh[i],L[i]<=dl[i])
    t['day_range']=pd.qcut(dr[i],3,labels=['small','mid','big'])
    t['tod']=pd.cut(m.nymin.values[i],[0,10*60+30,12*60,13*60+30,15*60+1],labels=['09:45-10:30','10:30-12','12-13:30','13:30-15'])
    t['mvsize']=pd.cut(np.abs(C[i]-C[i-6])/A[i],[3,4,6,99])
    print('\n#####',sym,'S1 X=3, 2022-24, gross avgR by feature')
    for c in ['with_day','with_cash','new_extreme','day_range','tod','mvsize']:
        print(t.groupby(c,observed=True).gross.agg(['mean','size']).round(3).T.to_string(),'\n')
