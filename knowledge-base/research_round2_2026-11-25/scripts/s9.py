import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M
    import freq
from strats import cutoff_idx
from lib_rs import rs
def signals(m):
    h1=rs(m[['open','high','low','close','vol']],'1h'); h1['sday']=m.sday.resample('1h').first().reindex(h1.index).values
    sh=(h1.high==h1.high.rolling(5,center=True).max()); sl=(h1.low==h1.low.rolling(5,center=True).min())
    days=sorted(m.sday.unique()); grp=m.groupby('sday').indices
    daily=m.groupby('sday').agg(h=('high','max'),l=('low','min'),c=('close','last'))
    lo5=daily.l.rolling(5).min().shift(1); hi5=daily.h.rolling(5).max().shift(1)
    C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values; nm=m.nymin.values; tr=freq.tr20(m)
    cut=cutoff_idx(m,15*60+55); out=[]
    for k,d in enumerate(days):
        if k<6 or np.isnan(tr.get(d,np.nan)) or tr[d]==0: continue
        T=int(tr[d]); ii=grp[d]; prevc=daily.c.iloc[k-1]
        src=h1[(h1.sday>=days[k-3])&(h1.sday<d)]
        if T<0: lv=[p for p in src.low[sl.reindex(src.index).fillna(False)] if prevc<p]     # broken support -> resistance
        else:   lv=[p for p in src.high[sh.reindex(src.index).fillna(False)] if prevc>p]    # broken resistance -> support
        win=ii[(nm[ii]>=3*60)&(nm[ii]<15*60)]
        if len(win)==0: continue
        for p in lv:
            touch=next((j for j in win if (T<0 and H[j]>=p) or (T>0 and L[j]<=p)),None)
            if touch is None: continue
            ext=H[touch] if T<0 else L[touch]
            for j in range(touch,min(touch+3,win[-1])):
                ext=max(ext,H[j]) if T<0 else min(ext,L[j])
                if (T<0 and C[j]<p) or (T>0 and C[j]>p):
                    stop=max(abs(C[j]-(ext-T*0.25*A[j])),2*A[j])
                    tgt=(lo5[d]+0.1*A[j]) if T<0 else (hi5[d]-0.1*A[j])
                    room=(C[j]-tgt)*(-T)/stop
                    out.append(dict(i=j,side=T,stop=stop,tgt=tgt,room=room,exit_i=cut[j])); break
    return pd.DataFrame(out)
def sim(m,sig):
    O,H,L,C,SP=[m[k].values for k in ['open','high','low','close','spr']]; out=[]; busy=-1
    for r in sig.sort_values('i').itertuples():
        e_i=r.i+1
        if e_i<=busy or e_i>r.exit_i: continue
        s=r.side; e=O[e_i]; S=r.stop; st=e-s*S; best=0; res=None
        if (r.tgt-e)*s<=0: continue
        for j in range(e_i,r.exit_i+1):
            if (s>0 and L[j]<=st) or (s<0 and H[j]>=st): res=(st-e)*s/S; break
            if j>e_i and ((s>0 and H[j]>=r.tgt) or (s<0 and L[j]<=r.tgt)): res=(r.tgt-e)*s/S; break
            best=max(best,((H[j]-e) if s>0 else (e-L[j]))/S)
            if best>=1: nst=e+s*(best-1.5)*S; st=max(st,nst) if s>0 else min(st,nst)
        if res is None: j=r.exit_i; res=(C[j]-e)*s/S
        out.append(dict(day=m.sday.values[e_i],t=m.index[e_i],side=s,R=res-(SP[e_i]+1.0)/S,room=r.room)); busy=j
    d=pd.DataFrame(out); d['oos']=d.day>=np.datetime64('2025-01-01'); return d
if __name__=='__main__':
    for sym in ['USTECm','US30m']:
        m=M[sym]; S=signals(m)
        for K in (0,2,3):
            t=sim(m,S[S.room>=K]); line=[]
            for o in (False,True):
                x=t[t.oos==o]; nd=m[(m.sday>='2025-01-01')==o].sday.nunique(); eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min(); se=x.R.std()/np.sqrt(max(len(x),2))
                line.append(f"{'25-26' if o else '22-24'}: {len(x)/nd*21:4.1f}/mo win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} t {x.R.mean()/se:+.1f} DD {dd:5.1f}")
            print(f'S9 room>={K} {sym:7s}',' | '.join(line))
            if K==3: t.to_pickle(f's9_{sym}.pkl')
