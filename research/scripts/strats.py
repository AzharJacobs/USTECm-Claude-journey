# Pre-registered strategies S1-S6 (see PREREG_2026-11-25.md). Signals decided at bar CLOSE i.
import pandas as pd, numpy as np
from eng import simulate, metrics
def prep(m):
    m=m.copy(); m['sm']=(m.nymin-18*60)%1440          # minutes since session open (18:00 NY)
    m['bi']=np.arange(len(m))
    last=m.groupby('sday').bi.transform('max').values; m['last']=last
    return m
def cutoff_idx(m,cut_nymin):
    """index of last bar in same session with nymin < cut (cut is a NY clock time after 18:00 session start ordering)"""
    cut_sm=(cut_nymin-18*60)%1440
    ok=m.sm.values<cut_sm
    s=pd.Series(np.where(ok,m.bi.values,-1),index=m.index).groupby(m.sday.values).transform('max').values
    return s
def mk(i,side,stop,tgt,exit_i):
    return pd.DataFrame({'i':i,'side':side,'stop_dist':stop,'tgt_R':tgt,'exit_i':exit_i})
def S1(m,X):
    C=m.close.values; A=m.atr.values; mv=(C-np.roll(C,6))/A
    same=m.sday.values==np.roll(m.sday.values,6)
    w=(m.nymin.values>=9*60+45)&(m.nymin.values<=15*60)&same&(np.abs(mv)>=X)
    i=np.where(w)[0]; cut=cutoff_idx(m,15*60+55)
    return mk(i,np.sign(mv[i]),2*A[i],2.0,np.minimum(i+12,cut[i]))
def S2(m,X):
    C=m.close.values; A=m.atr.values; mv=(C-np.roll(C,6))/A
    same=m.sday.values==np.roll(m.sday.values,6); nm=m.nymin.values
    w=((nm>=20*60)|(nm<9*60))&same&(np.abs(mv)>=X)
    i=np.where(w)[0]
    return mk(i,-np.sign(mv[i]),2*A[i],1.0,np.minimum(i+12,m['last'].values[i]))
def S3(m,pct):
    H=m.high.values; L=m.low.values; C=m.close.values; A=m.atr.values
    hi=pd.Series(H).rolling(12).max().values; lo=pd.Series(L).rolling(12).min().values; rng=hi-lo
    slot=m.nymin.values//5*5
    df=pd.DataFrame({'r':rng,'slot':slot,'day':m.sday.values})
    # 20-day rolling percentile of range at the same time of day, using PREVIOUS days only
    thr=df.groupby('slot').r.transform(lambda s:s.shift(1).rolling(20,min_periods=10).quantile(pct/100)).values
    nm=m.nymin.values; win=(nm>=3*60)&(nm<15*60)&(rng<=thr)&(m.sday.values==np.roll(m.sday.values,12))
    sig=[]; i=0; n=len(m); cut=cutoff_idx(m,15*60+55); lastb=m['last'].values
    cand=np.where(win)[0]; k=0; used_until=-1
    for i in cand:
        if i<=used_until: continue
        h,l,w_=hi[i],lo[i],rng[i]
        for j in range(i+1,min(i+13,lastb[i])):
            if C[j]>h or C[j]<l:
                side=1 if C[j]>h else -1
                sig.append((j,side,max(w_,0.5*A[j]),2.0,min(j+24,lastb[j]))); used_until=j; break
        else: used_until=i+12
    return mk(*map(np.array,zip(*sig))) if sig else mk([],[],[],[],[])
def S4(m,tgt):
    out=[]; C=m.close.values; A=m.atr.values; cut=cutoff_idx(m,15*60+55)
    for d,g in m.groupby('sday'):
        orr=g[(g.nymin>=9*60+30)&(g.nymin<10*60)]
        if len(orr)<5: continue
        h,l=orr.high.max(),orr.low.min(); w_=h-l
        after=g[(g.nymin>=10*60)&(g.nymin<12*60)]
        for b in after.itertuples():
            if b.close>h or b.close<l:
                i=b.bi; out.append((i,1 if b.close>h else -1,max(w_,A[i]),tgt,cut[i])); break
    return mk(*map(np.array,zip(*out)))
def S5(m):
    out=[]; A=m.atr.values; cut=cutoff_idx(m,15*60+30)
    for d,g in m.groupby('sday'):
        orr=g[(g.nymin>=9*60+30)&(g.nymin<10*60)]
        if len(orr)<5: continue
        mv=orr.close.iloc[-1]-orr.open.iloc[0]; i=orr.bi.iloc[-1]
        if abs(mv)>=A[i]: out.append((i,np.sign(mv),1.5*(orr.high.max()-orr.low.min()),np.nan,cut[i]))
    return mk(*map(np.array,zip(*out)))
def S6(m,X):
    C=m.close.values; A=m.atr.values; ema=pd.Series(C).ewm(span=24).mean().values; dev=(C-ema)/A
    nm=m.nymin.values; w=((nm>=19*60)|(nm<2*60))&(np.abs(dev)>=X)
    i=np.where(w)[0]; stop=2*A[i]; tgt=np.minimum(np.abs(C[i]-ema[i])/stop,1.0)
    return mk(i,-np.sign(dev[i]),stop,tgt,np.minimum(i+12,m['last'].values[i]))
SPECS=[('S1 NYMO X=3',S1,3),('S1 NYMO X=4',S1,4),('S1 NYMO X=5',S1,5),
       ('S2 LDNFADE X=3',S2,3),('S2 LDNFADE X=4',S2,4),('S2 LDNFADE X=5',S2,5),
       ('S3 SQZ p20',S3,20),('S3 SQZ p30',S3,30),('S4 ORB 1R',S4,1.0),('S4 ORB 2R',S4,2.0),
       ('S5 DRIVE',S5,None),('S6 ASIAMR X=2.5',S6,2.5),('S6 ASIAMR X=3.5',S6,3.5)]
if __name__=='__main__':
    pd.set_option('display.width',250); rows=[]; allt=[]
    for sym in ['USTECm','US30m']:
        m=prep(pd.read_pickle(f'{sym}.pkl')); nd={False:m[m.sday<'2025-01-01'].sday.nunique(),True:m[m.sday>='2025-01-01'].sday.nunique()}
        for name,f,p in SPECS:
            sig=f(m,p) if p is not None else f(m)
            t=simulate(m,sig,name); t['sym']=sym; allt.append(t)
            for o in (False,True):
                x=t[t.oos==o]; s=metrics(x,nd[o]); s['sym']=sym; s['strat']=name; s['period']='25-26' if o else '22-24'; rows.append(s)
    r=pd.DataFrame(rows); r.to_csv('prereg_results.csv',index=False); pd.concat(allt).to_pickle('prereg_trades.pkl')
    print(r.set_index(['strat','sym','period'])[['trades','per_day','win%','avgR','t','PF','totR','maxDD_R','pos_months%']].to_string())
