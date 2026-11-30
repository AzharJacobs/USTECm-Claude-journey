# Fail-safe exits on portfolio v2 signals. Picked on 2022-24, checked on 2025-26.
import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from dd import M, ALLD
    import freq
from s7 import S7; from s8 import S8
def sim(m,sig,name,mode):
    O,H,L,C,SP=[m[k].values for k in ['open','high','low','close','spr']]; sday=m.sday.values; idx=m.index
    out=[]; busy=-1
    for r in sig.sort_values('i').itertuples():
        e_i=r.i+1
        if e_i<=busy or e_i>=len(m) or e_i>r.exit_i: continue
        lastnew=e_i; s=r.side; e=O[e_i]; S=r.stop_dist; st=e-s*S; best=0.0; part=0.0; w=1.0; res=None
        for j in range(e_i,r.exit_i+1):
            if (s>0 and L[j]<=st) or (s<0 and H[j]>=st): res=part+w*(st-e)*s/S; break
            if j>e_i or True:
                fav=((H[j]-e) if s>0 else (e-L[j]))/S; best=max(best,fav)
                if mode=='be1' and best>=1: st=e if (s*(e-st)>0) else st
                if mode=='be2' and best>=2: st=e if (s*(e-st)>0) else st
                if mode=='half1' and w==1.0 and best>=1 and j>e_i: part=0.5; w=0.5; st=e
                if mode=='half2' and w==1.0 and best>=2 and j>e_i: part=1.0; w=0.5; st=e
                if mode in('trail','combo') and best>=1: st_new=(e+s*(best-1.5)*S); st=max(st,st_new) if s>0 else min(st,st_new)
                if mode in('az2','az4','combo'):
                    lim=4 if mode=='az4' else 2
                    if fav>=best-1e-9: lastnew=j
                    if best>=lim and j-lastnew>=6: res=part+w*(C[j]-e)*s/S; break
                if mode=='tp2' and j>e_i and best>=2: res=2.0; break
                if mode=='timestop' and j-e_i==6 and best<0.5: res=part+w*(C[j]-e)*s/S; break
        if res is None: j=r.exit_i; res=part+w*(C[j]-e)*s/S
        out.append(dict(strat=name,day=sday[e_i],t=idx[e_i],side=s,R=res-(SP[e_i]+1.0)/S,exit_t=idx[j],bars=j-e_i+1)); busy=j
    d=pd.DataFrame(out); d['oos']=d.day>=np.datetime64('2025-01-01'); return d
def build(mode):
    L=[]
    for sym,kind,kw in [('USTECm','S7',{}),('US30m','S7',{}),('US30m','S8',{'trendA':3}),('USTECm','S8',{'trendA':3})]:
        m=M[sym]; sig=S7(m,2,np.nan,24) if kind=='S7' else S8(m,**kw)
        t=sim(m,sig,f'{kind} {sym}',mode); t=t[freq.tr20(m).reindex(t.day).values==t.side]; L.append(t)
    return freq.F4(pd.concat(L).reset_index(drop=True))
if __name__=='__main__':
    names={'base':'Current (no fail-safe)','trail':'Trailing stop','tp2':'Fixed TP at 2R','az2':'Your way: once +2R, exit if 30 min no new high','az4':'Your way: once +4R, exit if 30 min no new high'}
    for k,v in names.items():
        p=build(k); line=[]
        for o in (False,True):
            x=p[p.oos==o]; eq=x.R.cumsum().values; dd=(eq-np.maximum.accumulate(eq)).min()
            line.append(f"{'25-26' if o else '22-24'}: win {100*(x.R>0).mean():4.1f}% avgR {x.R.mean():+.3f} DD {dd:6.1f}")
        print(f'{v:48s}',' | '.join(line))
