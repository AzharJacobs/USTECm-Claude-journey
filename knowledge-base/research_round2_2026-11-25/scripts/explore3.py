# Exploration on 2022-24 ONLY (gross R before costs, and net at TODAY cost)
# A) London: does the S7 idea work there, or does the OPPOSITE (fade) work?
# B) NY trend pullback: on a trending NY session, buy dips / sell rallies to the 20-EMA
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from strats import prep, cutoff_idx, mk
from s7 import S7, run
pd.set_option('display.width',220)
def rep(name,t):
    x=t[~t.oos]; g=(x.R+x.cost/x.risk)
    return f'{name:38s} n={len(x):5d} perday={len(x)/775:.2f} win={100*(x.R>0).mean():4.1f}% gross={g.mean():+.3f} net_today={x.R.mean():+.3f}'
def S8(m,trendA=3,hold=24,stopA=2,start=10*60+30,end=15*60):
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values; nm=m.nymin.values
    ema=pd.Series(C).ewm(span=20).mean().values
    co=m.open.where(m.nymin==9*60+30).groupby(m.sday).transform('max').values   # cash open
    trend=(C-co)/A
    up=(trend>=trendA)&(L<=ema)&(C>ema); dn=(trend<=-trendA)&(H>=ema)&(C<ema)
    w=(nm>=start)&(nm<=end)&(up|dn); i=np.where(w)[0]; cut=cutoff_idx(m,15*60+55)
    return mk(i,np.where(up[i],1,-1),stopA*A[i],np.nan,np.minimum(i+hold,cut[i]))
for sym in ['USTECm','US30m']:
    m=prep(pd.read_pickle(f'{sym}.pkl')); print('\n#####',sym,'(2022-24)')
    for X in (3,4):
        sig=S7(m,2,np.nan,24,X=X,start=3*60,end=9*60); print(rep(f'London momentum newExtreme X={X}',run(m,sig,'',sym,'today')))
        sig2=sig.copy(); sig2['side']=-sig2.side; sig2['tgt_R']=1.0; print(rep(f'London FADE newExtreme X={X} 1R',run(m,sig2,'',sym,'today')))
        sig=S7(m,2,np.nan,24,X=X,start=20*60,end=23*60+59); print(rep(f'Asia momentum newExtreme X={X}',run(m,sig,'',sym,'today')))
    for tA in (2,3,4):
        for hd in (12,24):
            print(rep(f'NY pullback trend>={tA}ATR hold{hd*5}',run(m,S8(m,tA,hd),'',sym,'today')))
