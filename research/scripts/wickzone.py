import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M
    import freq
    from exits2 import sim
from strats import cutoff_idx, mk
from lib_rs import rs
def signals(m,engulf=False):
    h1=rs(m[['open','high','low','close','vol']],'1h'); h1['sday']=m.sday.resample('1h').first().reindex(h1.index).values
    sh=(h1.high==h1.high.rolling(5,center=True).max()); sl=(h1.low==h1.low.rolling(5,center=True).min())
    h1['conf']=h1.index+pd.Timedelta('3h'); h1['bt']=np.minimum(h1.open,h1.close); h1['tp']=np.maximum(h1.open,h1.close)
    days=sorted(m.sday.unique()); grp=m.groupby('sday').indices
    O=m.open.values; C=m.close.values; H=m.high.values; L=m.low.values; A=m.atr.values; nm=m.nymin.values; tr=freq.tr20(m)
    cut=cutoff_idx(m,15*60+55); out=[]
    for k,d in enumerate(days):
        if k<6: continue
        ii=grp[d]; start=m.index[ii[0]]
        src=h1[(h1.sday>=days[k-5])&(h1.sday<d)&(h1.conf<=start)]
        zones=[(r.low,r.bt,1) for r in src[sl.reindex(src.index).fillna(False)].itertuples()]+\
              [(r.high,r.tp,-1) for r in src[sh.reindex(src.index).fillna(False)].itertuples()]
        win=ii[(nm[ii]>=3*60)&(nm[ii]<15*60)]
        if len(win)==0: continue
        T=tr.get(d,np.nan)
        for far,near,side in zones:
            if abs(near-far)<1e-9: continue
            # price must start the session outside the zone on the near side
            if (side>0 and C[win[0]-1]<=near) or (side<0 and C[win[0]-1]>=near): continue
            touch=next((j for j in win if (side>0 and L[j]<=near) or (side<0 and H[j]>=near)),None)
            if touch is None: continue
            for j in range(touch,min(touch+6,win[-1])):
                if (side>0 and C[j]<far) or (side<0 and C[j]>far): break      # closed through the zone -> dead
                back=(side>0 and C[j]>near) or (side<0 and C[j]<near)
                if engulf: back=back and ((side>0 and C[j]>O[j] and C[j]>H[j-1]) or (side<0 and C[j]<O[j] and C[j]<L[j-1]))
                if back:
                    ext=min(L[touch:j+1].min(),far) if side>0 else max(H[touch:j+1].max(),far)
                    stop=max(abs(C[j]-(ext-side*0.25*A[j])),1.5*A[j])
                    w=0 if np.isnan(T) else int(T)*side
                    out.append((j,side,stop,np.nan,cut[j],w)); break
    return pd.DataFrame(out,columns=['i','side','stop_dist','tgt_R','exit_i','withtrend'])
if __name__=='__main__':
    for eng in (False,True):
        for sym in ['USTECm','US30m']:
            m=M[sym]; S=signals(m,eng)
            for lab,sel in [('all',S),('with trend',S[S.withtrend==1]),('against',S[S.withtrend==-1])]:
                t=sim(m,sel,lab,'combo'); line=[]
                for o in (False,True):
                    x=t[t.oos==o]; nd=m[(m.sday>='2025-01-01')==o].sday.nunique(); eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min(); se=x.R.std()/np.sqrt(max(len(x),2))
                    line.append(f"{'25-26' if o else '22-24'}: {len(x)/nd:.2f}/day win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} t {x.R.mean()/se:+.1f} DD {dd:6.1f}")
                print(f"{'engulf' if eng else 'close '} {lab:10s} {sym:7s}",' | '.join(line))
                if eng==False and lab=='all': t.to_pickle(f'wz_{sym}.pkl')
