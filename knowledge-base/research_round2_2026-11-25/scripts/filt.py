import pandas as pd, numpy as np, itertools, warnings; warnings.filterwarnings('ignore')
from dd import legs, score, ALLD, M
base=legs()
# features for each trade
feat=[]
for sym,key in [('USTECm','USTEC'),('US30m','US30')]:
    m=M[sym]; dd=m.groupby('sday').close.last(); ma=dd.rolling(20).mean()
    tr=np.sign(dd.shift(1)-ma.shift(1))
    x=base[base.strat.str.contains(key)].copy(); sigbar=m.index.get_indexer(x.t)-1
    x['tr20']=tr.reindex(x.day).values; x['spike']=((m.high.values-m.low.values)/m.atr.values)[sigbar]
    x['mao']=m.nymin.values[sigbar]-(9*60+30); feat.append(x)
B=pd.concat(feat).sort_values('t').reset_index(drop=True)
def F(df,f1,f2,f3,f4):
    k=pd.Series(True,index=df.index)
    if f1: k&=(df.tr20==df.side)
    if f2: k&=~(df.strat.str.startswith('S7')&(df.spike>3))
    if f3: k&=~(df.mao<30)
    d=df[k]
    if f4:
        keep=[]; openS7=[]
        for r in d.itertuples():
            openS7=[o for o in openS7 if o[1]>r.t]
            if r.strat.startswith('S7') and any(o[0]==r.side and o[2]!=r.strat for o in openS7): continue
            keep.append(r.Index)
            if r.strat.startswith('S7'): openS7.append((r.side,r.exit_t,r.strat))
        d=d.loc[keep]
    return d
for combo in itertools.product([0,1],repeat=4):
    score(F(B,*combo),'F1 F2 F3 F4 = '+' '.join(map(str,combo)))
