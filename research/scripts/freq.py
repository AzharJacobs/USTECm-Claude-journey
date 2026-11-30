import pandas as pd, numpy as np, itertools, warnings, io, contextlib; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import score, M, ALLD
from s7 import S7; from s8 import S8; from eng import simulate
def tr20(m):
    dd=m.groupby('sday').close.last(); ma=dd.rolling(20).mean(); return np.sign(dd.shift(1)-ma.shift(1))
def leg(sym,kind,**kw):
    m=M[sym]; sig=S7(m,2,np.nan,24,**kw) if kind=='S7' else S8(m,**kw)
    t=simulate(m,sig,f'{kind} {sym}'); t['exit_t']=t.t+pd.to_timedelta(t.bars*5,'min')
    t=t[tr20(m).reindex(t.day).values==t.side]    # F1
    return t
def F4(d):
    keep=[]; op=[]
    for r in d.sort_values('t').itertuples():
        op=[o for o in op if o[1]>r.t]
        if r.strat.startswith('S7') and any(o[0]==r.side and o[2]!=r.strat for o in op): continue
        keep.append(r.Index)
        if r.strat.startswith('S7'): op.append((r.side,r.exit_t,r.strat))
    return d.loc[keep]
base=[leg('USTECm','S7'),leg('US30m','S7'),leg('US30m','S8')]
cands={'a S8 USTEC':leg('USTECm','S8'),'b S7 X=2.5 (replaces X=3)':None,'c S8 T=3 (replaces T=4)':None,'d S7 until 15:30':None}
def build(opts):
    L=[leg('USTECm','S7',X=2.5 if 'b' in opts else 3,end=15*60+30 if 'd' in opts else 15*60),
       leg('US30m','S7',X=2.5 if 'b' in opts else 3,end=15*60+30 if 'd' in opts else 15*60),
       leg('US30m','S8',trendA=3 if 'c' in opts else 4)]
    if 'a' in opts: L.append(leg('USTECm','S8',trendA=3 if 'c' in opts else 4))
    return F4(pd.concat(L).reset_index(drop=True))
for k in range(0,5):
    for opts in itertools.combinations('abcd',k):
        score(build(opts),'F1+F4 + '+(''.join(opts) or 'none'))
