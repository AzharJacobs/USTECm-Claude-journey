import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M
    from exits2 import sim
from strats import cutoff_idx, mk
def R1(m,N,X):
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values; nm=m.nymin.values
    ema=pd.Series(C).ewm(span=20).mean().values
    g=m.groupby('sday'); dlo=g.low.cummin().values; dhi=g.high.cummax().values
    daily=g.agg(h=('high','max'),l=('low','min'))
    plo=daily.l.rolling(N).min().shift(1).reindex(m.sday).values; phi=daily.h.rolling(N).max().shift(1).reindex(m.sday).values
    low30=pd.Series(L).rolling(6).min().values; high30=pd.Series(H).rolling(6).max().values
    up=(dlo<=plo)&((C-low30)/A>=X)&(C>ema)&(low30<=dlo+0.5*A)
    dn=(dhi>=phi)&((high30-C)/A>=X)&(C<ema)&(high30>=dhi-0.5*A)
    w=(nm>=9*60+45)&(nm<=15*60)&(up|dn); cut=cutoff_idx(m,15*60+55); out=[]; done=set()
    for i in np.where(w)[0]:
        d=m.sday.values[i]
        if d in done: continue
        s=1 if up[i] else -1; ext=dlo[i] if s>0 else dhi[i]
        stop=max(abs(C[i]-(ext-s*0.25*A[i])),2*A[i]); out.append((i,s,stop,np.nan,cut[i])); done.add(d)
    return mk(*map(np.array,zip(*out)))
for N in (3,5):
    for X in (3,4):
        for sym in ['USTECm','US30m']:
            m=M[sym]; t=sim(m,R1(m,N,X),'R1','combo'); line=[]
            for o in (False,True):
                x=t[t.oos==o]; nd=m[(m.sday>='2025-01-01')==o].sday.nunique(); eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min(); se=x.R.std()/np.sqrt(max(len(x),2))
                line.append(f"{'25-26' if o else '22-24'}: n {len(x):3d} ({len(x)/nd*21:.1f}/mo) win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} t {x.R.mean()/se:+.1f} DD {dd:5.1f}")
            print(f'N={N} X={X} {sym:7s}',' | '.join(line))
            if N==3 and X==3: t.to_pickle(f'r1_{sym}.pkl')
