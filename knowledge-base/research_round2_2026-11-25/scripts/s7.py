import pandas as pd, numpy as np, itertools, sys, warnings; warnings.filterwarnings('ignore')
import eng
from strats import prep, cutoff_idx, mk
from eng import simulate, metrics
TODAY={'USTECm':1.12,'US30m':1.3}
def S7(m,stopA=2,tgt=2.0,hold=12,X=3,start=9*60+45,end=15*60):
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values
    g=m.groupby('sday'); dh=g.high.cummax().shift(1).values; dl=g.low.cummin().shift(1).values
    first=(m.sday.values!=np.roll(m.sday.values,1))
    mv=(C-np.roll(C,6))/A; same=m.sday.values==np.roll(m.sday.values,6); nm=m.nymin.values
    newx=np.where(mv>0,H>=dh,L<=dl)&~first
    w=(nm>=start)&(nm<=end)&same&(np.abs(mv)>=X)&newx
    i=np.where(w)[0]; cut=cutoff_idx(m,15*60+55)
    ex=cut[i] if hold is None else np.minimum(i+hold,cut[i])
    return mk(i,np.sign(mv[i]),stopA*A[i],tgt,ex)
def run(m,sig,name,sym,cost):
    if cost=='today': m=m.copy(); m['spr']=TODAY[sym]
    return simulate(m,sig,name)
if __name__=='__main__':
    rows=[]
    for sym in ['USTECm','US30m']:
        m=prep(pd.read_pickle(f'{sym}.pkl')); nd=m[m.sday<'2025-01-01'].sday.nunique()
        for sA,tg,hd in itertools.product([2,3],[2.0,3.0,np.nan],[12,24,None]):
            t=run(m,S7(m,sA,tg,hd),'S7',sym,'hist'); t2=run(m,S7(m,sA,tg,hd),'S7',sym,'today')
            for lab,x in [('hist',t),('today',t2)]:
                x=x[~x.oos]; s=metrics(x,nd); s['gross']=round((x.R+x.cost/x.risk).mean(),3)
                rows.append(dict(sym=sym,stop=sA,tgt=tg,hold='EOD' if hd is None else hd*5,cost=lab,**s.to_dict()))
    r=pd.DataFrame(rows); r.to_csv('s7_grid_2022_24.csv',index=False)
    pd.set_option('display.width',250)
    print(r[r.cost=='today'].pivot_table(index=['stop','tgt','hold'],columns='sym',values=['avgR','t','per_day','gross'],dropna=False).round(3).to_string())
