import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M
    import freq
from strats import cutoff_idx, mk
from exits2 import sim
def L1(m,T):
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values; nm=m.nymin.values
    ema=pd.Series(C).ewm(span=20).mean().values
    lo=m.open.where(m.nymin==3*60).groupby(m.sday).transform('max').values
    tr=(C-lo)/A; up=(tr>=T)&(L<=ema)&(C>ema); dn=(tr<=-T)&(H>=ema)&(C<ema)
    w=(nm>=3*60+30)&(nm<9*60)&(up|dn); i=np.where(w)[0]; cut=cutoff_idx(m,9*60+25)
    return mk(i,np.where(up[i],1,-1),2*A[i],np.nan,cut[i])
for T in (1.5,2,3):
    for sym in ['USTECm','US30m']:
        m=M[sym]; t=sim(m,L1(m,T),'L1','combo'); t=t[freq.tr20(m).reindex(t.day).values==t.side]
        line=[]
        for o in (False,True):
            x=t[t.oos==o]; nd=m[(m.sday>='2025-01-01')==o].sday.nunique(); eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min()
            se=x.R.std()/np.sqrt(len(x))
            line.append(f"{'25-26' if o else '22-24'}: n/day {len(x)/nd:.2f} win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} t {x.R.mean()/se:+.1f} DD {dd:6.1f}")
        print(f'T={T} {sym:7s}',' | '.join(line))
