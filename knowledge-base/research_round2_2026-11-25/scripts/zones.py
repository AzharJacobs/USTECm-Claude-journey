import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M
    import freq
    from exits2 import sim
from strats import cutoff_idx, mk
from lib_rs import rs
def zone_signals(m):
    h1=rs(m[['open','high','low','close','vol']],'1h'); h1['sday']=m.sday.resample('1h').first().reindex(h1.index).values
    H=h1.high.values; L=h1.low.values
    sh=(h1.high==h1.high.rolling(5,center=True).max()); sl=(h1.low==h1.low.rolling(5,center=True).min())
    h1['conf']=h1.index+pd.Timedelta('3h')   # fractal confirmed 2 bars later (+ bar length)
    days=sorted(m.sday.unique()); grp=m.groupby('sday').indices
    C=m.close.values; Hm=m.high.values; Lm=m.low.values; A=m.atr.values; nm=m.nymin.values; tr=freq.tr20(m)
    cut=cutoff_idx(m,15*60+55); out=[]
    for k,d in enumerate(days):
        if k<4: continue
        ii=grp[d]; start=m.index[ii[0]]
        src=h1[(h1.sday>=days[k-3])&(h1.sday<d)&(h1.conf<=start)]
        lv=[(p,'R') for p in src.high[sh.reindex(src.index).fillna(False)]]+[(p,'S') for p in src.low[sl.reindex(src.index).fillna(False)]]
        win=ii[(nm[ii]>=3*60)&(nm[ii]<15*60)]
        if len(win)==0: continue
        for p,_ in lv:
            side_from=-1 if C[win[0]-1]<p else 1        # -1: price below the zone -> touch from below -> sell
            touch=next((j for j in win if (side_from<0 and Hm[j]>=p) or (side_from>0 and Lm[j]<=p)),None)
            if touch is None: continue
            fade=side_from; ext=Hm[touch] if fade<0 else Lm[touch]
            for j in range(touch,min(touch+3,win[-1])):
                ext=max(ext,Hm[j]) if fade<0 else min(ext,Lm[j])
                if (fade<0 and C[j]<p) or (fade>0 and C[j]>p):
                    stop=max(abs(C[j]-(ext-fade*0.25*A[j])),1.5*A[j])
                    out.append((j,fade,stop,np.nan,cut[j],int(np.nan_to_num(tr.get(d,0)))*fade)); break
    s=pd.DataFrame(out,columns=['i','side','stop_dist','tgt_R','exit_i','withtrend'])
    return s
if __name__=='__main__':
    for sym in ['USTECm','US30m']:
        m=M[sym]; S=zone_signals(m)
        for lab,sel in [('Z-all',S),('Z-trend',S[S.withtrend==1]),('Z-counter',S[S.withtrend==-1])]:
            t=sim(m,sel,lab,'combo'); line=[]
            for o in (False,True):
                x=t[t.oos==o]; nd=m[(m.sday>='2025-01-01')==o].sday.nunique(); eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min(); se=x.R.std()/np.sqrt(len(x))
                line.append(f"{'25-26' if o else '22-24'}: n/day {len(x)/nd:.2f} win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} t {x.R.mean()/se:+.1f} DD {dd:6.1f}")
            print(f'{lab:9s} {sym:7s}',' | '.join(line))
            if lab=='Z-trend': t.to_pickle(f'zt_{sym}.pkl')
