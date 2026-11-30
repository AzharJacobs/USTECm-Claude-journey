import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M
    import freq
    from exits2 import sim
from strats import cutoff_idx, mk
def LF(m,X,mode):
    C=m.close.values; O=m.open.values; A=m.atr.values; nm=m.nymin.values
    lo=m.open.where(m.nymin==3*60).groupby(m.sday).transform('max').values
    tr=freq.tr20(m).reindex(m.sday).values
    mv=(C-lo)/A; cut=cutoff_idx(m,9*60+25); out=[]; done=set()
    for i in np.where((nm>=3*60+30)&(nm<9*60)&(np.abs(mv)>=X))[0]:
        d=m.sday.values[i]
        if d in done: continue
        if mode=='HA':
            if not (tr[i]!=0 and np.sign(mv[i])==-tr[i]): continue
            side=int(tr[i])
        else: side=-int(np.sign(mv[i]))
        if np.sign(C[i]-O[i])==side:   # candle closes back in trade direction
            out.append((i,side,2*A[i],np.nan,cut[i])); done.add(d)
    return mk(*map(np.array,zip(*out)))
for mode in ('HA','HB'):
    for X in (1.5,2,3):
        for sym in ['USTECm','US30m']:
            m=M[sym]; t=sim(m,LF(m,X,mode),mode,'combo'); line=[]
            for o in (False,True):
                x=t[t.oos==o]; nd=m[(m.sday>='2025-01-01')==o].sday.nunique(); eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min(); se=x.R.std()/np.sqrt(len(x))
                line.append(f"{'25-26' if o else '22-24'}: n/day {len(x)/nd:.2f} win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} t {x.R.mean()/se:+.1f} DD {dd:6.1f}")
            print(f'{mode} X={X} {sym:7s}',' | '.join(line))
