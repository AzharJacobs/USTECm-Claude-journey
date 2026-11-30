# Strategy v0 backtest — rules exactly as in 05_strategy_draft.md
# Window 09:00-14:30 SAST (07:00-12:30 UTC). Levels: Asia H/L, PDH/PDL (first touch only).
# Fast approach (speed>=6 ATR/30min): wait break + retest, trade the break, stop 2.5 ATR, 2R.
# Steady (0..6): fade only on pin bar (wick>=60%), stop past wick +3, 2R.
# Drift (<0): fade at level, stop 2.5 ATR, 1R.
# One trade at a time, stop for the day after 3 losses, flat by 21:00 SAST.
import pandas as pd, numpy as np, sys
from lib import load, rs
sym=sys.argv[1]; SPREAD=float(sys.argv[2]); EXIT_UTC=int(sys.argv[3]) if len(sys.argv)>3 else 19*60
m5=load(sym); m5['sday']=(m5.index+pd.Timedelta('1h')).normalize()
tr=np.maximum(m5.high-m5.low,np.maximum((m5.high-m5.close.shift()).abs(),(m5.low-m5.close.shift()).abs()))
O,H,L,C=[m5[k].values for k in ['open','high','low','close']]; A=tr.rolling(50).mean().values
idx=m5.index; grp=m5.groupby('sday').indices; days=sorted(grp)
def walk(i0,side,e,st,tg,end):
    for j in range(i0,end):
        if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): return -1.0,j
        if (side>0 and H[j]>=tg) or (side<0 and L[j]<=tg): return abs(tg-e)/abs(e-st),j
    return (C[end-1]-e)*side/abs(e-st),end-1
trades=[]; prev=None
for d in days:
    ii=grp[d]
    if prev is None: prev=ii; continue
    t=idx[ii]; mins=(t.hour*60+t.minute).values
    asia=ii[(mins<7*60)|(mins>=23*60)]; win=ii[(mins>=7*60)&(mins<12*60+30)]
    day_end=ii[(mins>=7*60)&(mins<EXIT_UTC)]
    if len(asia)<50 or len(win)<50: prev=ii; continue
    end=day_end[-1]+1; wend=win[-1]+1
    lv={'AsiaH':H[asia].max(),'AsiaL':L[asia].min(),'PDH':H[prev].max(),'PDL':L[prev].min()}
    sigs=[]
    for name,lvl in lv.items():
        side_from=-1 if C[win[0]-1]<lvl else 1; fade=side_from
        touch=next((k for k in win if (side_from<0 and H[k]>=lvl) or (side_from>0 and L[k]<=lvl)),None)
        if touch is None or not A[touch-1]>0: continue
        atr=A[touch-1]; speed=(C[touch-1]-C[touch-7])/atr*(-side_from)
        if speed>=6:   # break + retest
            brk=next((k for k in range(touch,min(touch+12,wend)) if (fade<0 and C[k]>lvl+0.3*atr) or (fade>0 and C[k]<lvl-0.3*atr)),None)
            if brk is None: continue
            rt=next((k for k in range(brk+1,min(brk+25,wend)) if (fade<0 and L[k]<=lvl) or (fade>0 and H[k]>=lvl)),None)
            if rt is None: continue
            S=2.5*atr; sigs.append(dict(i=rt,typ='fast_break_retest',side=-fade,e=lvl,st=lvl+fade*S,tm=2,lvl=name))
        elif speed>=0: # pin bar fade
            for k in range(touch,min(touch+6,wend)):
                rng=H[k]-L[k]+1e-9
                pin=((H[k]-max(O[k],C[k]))/rng>=0.6) if fade<0 else ((min(O[k],C[k])-L[k])/rng>=0.6)
                if pin:
                    ext=H[touch:k+1].max() if fade<0 else L[touch:k+1].min(); st=ext-fade*3; R=abs(C[k]-st)
                    if 10<=R<=200: sigs.append(dict(i=k+1,typ='pin_fade',side=fade,e=C[k],st=st,tm=2,lvl=name))
                    break
        else:          # drift then poke -> quick fade
            S=2.5*atr; sigs.append(dict(i=touch,typ='drift_fade',side=fade,e=lvl,st=lvl-fade*S,tm=1,lvl=name))
    busy=-1; losses=0
    for s in sorted(sigs,key=lambda x:x['i']):
        if s['i']<=busy or losses>=3 or s['i']>=end: continue
        R=abs(s['e']-s['st']); tg=s['e']+s['side']*s['tm']*R
        r,j=walk(s['i'],s['side'],s['e'],s['st'],tg,end); r-=SPREAD/R
        trades.append(dict(day=d,time=idx[s['i']],typ=s['typ'],lvl=s['lvl'],side=s['side'],R=r,risk_pts=R)); busy=j
        if r<0: losses+=1
    prev=ii
df=pd.DataFrame(trades); df['oos']=df.day>=pd.Timestamp('2025-01-01'); df['year']=df.day.dt.year
df.to_csv(f'bt_v0_{sym}.csv',index=False)
def st(g):
    eq=g.R.cumsum(); dd=(eq-eq.cummax()).min()
    months=max(1,(g.day.max()-g.day.min()).days/30.4)
    return pd.Series({'trades':len(g),'per_month':round(len(g)/months,1),'win%':round((g.R>0).mean()*100,1),'avgR':round(g.R.mean(),3),'totalR':round(g.R.sum(),1),'maxDD_R':round(dd,1)})
pd.set_option('display.width',200)
print(f'##### {sym}  (flat at {EXIT_UTC//60+2:02d}:{EXIT_UTC%60:02d} SAST)')
print('ALL'); print(st(df).to_frame().T.to_string())
print('\nIS vs OOS'); print(df.groupby('oos').apply(st).to_string())
print('\nBy setup type'); print(df.groupby(['typ','oos']).apply(st).to_string())
print('\nBy year'); print(df.groupby('year').apply(st).to_string())
