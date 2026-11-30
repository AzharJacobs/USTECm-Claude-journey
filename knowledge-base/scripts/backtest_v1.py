# Strategy v1 — drift-then-poke fade ONLY, with realistic fills.
# Window 09:00-14:30 SAST. Levels Asia H/L, PDH/PDL, first touch.
# Signal: price moved AWAY from the level over last 30 min (speed<0), then touches it.
# Fill: limit at level fills only if price trades THROUGH it by FILL pts (same bar or later, inside window).
# On the fill bar only the stop can count (target ignored = conservative). Target 1R. Spread charged.
import pandas as pd, numpy as np, sys
from lib import load
sym=sys.argv[1]; SPREAD=float(sys.argv[2]); K=float(sys.argv[3]); FILL=float(sys.argv[4])
m5=load(sym); m5['sday']=(m5.index+pd.Timedelta('1h')).normalize()
tr=np.maximum(m5.high-m5.low,np.maximum((m5.high-m5.close.shift()).abs(),(m5.low-m5.close.shift()).abs()))
O,H,L,C=[m5[k].values for k in ['open','high','low','close']]; A=tr.rolling(50).mean().values
idx=m5.index; grp=m5.groupby('sday').indices; days=sorted(grp)
def walk(i0,side,e,st,tg,end):
    j=i0
    if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): return -1.0,j
    for j in range(i0+1,end):
        if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): return -1.0,j
        if (side>0 and H[j]>=tg) or (side<0 and L[j]<=tg): return 1.0,j
    return (C[end-1]-e)*side/abs(e-st),end-1
trades=[]; prev=None; missed=0
for d in days:
    ii=grp[d]
    if prev is None: prev=ii; continue
    mins=(idx[ii].hour*60+idx[ii].minute).values
    asia=ii[(mins<7*60)|(mins>=23*60)]; win=ii[(mins>=7*60)&(mins<12*60+30)]; dayi=ii[(mins>=7*60)&(mins<19*60)]
    if len(asia)<50 or len(win)<50: prev=ii; continue
    end=dayi[-1]+1; wend=win[-1]+1
    lv={'AsiaH':H[asia].max(),'AsiaL':L[asia].min(),'PDH':H[prev].max(),'PDL':L[prev].min()}
    sigs=[]
    for name,lvl in lv.items():
        f=-1 if C[win[0]-1]<lvl else 1     # fade direction
        touch=next((k for k in win if (f<0 and H[k]>=lvl) or (f>0 and L[k]<=lvl)),None)
        if touch is None or not A[touch-1]>0: continue
        atr=A[touch-1]; speed=(C[touch-1]-C[touch-7])/atr*(-f)   # >0 = moving toward the level (same as v0)
        if speed>=0: continue
        S=K*atr; st=lvl-f*S
        fill=next((k for k in range(touch,wend) if (f<0 and H[k]>=lvl+FILL) or (f>0 and L[k]<=lvl-FILL)),None)
        if fill is None: missed+=1; continue
        # if stop already blown before the fill bar is reached it is just a loss on the fill bar (walk handles)
        sigs.append(dict(i=fill,side=f,e=lvl,st=st,lvl=name,R=S))
    busy=-1; losses=0
    for s in sorted(sigs,key=lambda x:x['i']):
        if s['i']<=busy or losses>=3: continue
        r,j=walk(s['i'],s['side'],s['e'],s['st'],s['e']+s['side']*s['R'],end); r-=SPREAD/s['R']
        trades.append(dict(day=d,time=idx[s['i']],lvl=s['lvl'],side=s['side'],R=r,risk_pts=s['R'])); busy=j
        if r<0: losses+=1
    prev=ii
df=pd.DataFrame(trades); df['oos']=df.day>=pd.Timestamp('2025-01-01'); df['year']=df.day.dt.year
df.to_csv(f'bt_v1_{sym}_K{K}_F{FILL}.csv',index=False)
def st(g):
    eq=g.R.cumsum(); m=max(1,(g.day.max()-g.day.min()).days/30.4)
    return pd.Series({'trades':len(g),'per_month':round(len(g)/m,1),'win%':round((g.R>0).mean()*100,1),'avgR':round(g.R.mean(),3),'totalR':round(g.R.sum(),1),'maxDD_R':round((eq-eq.cummax()).min(),1),'avg_risk_pts':round(g.risk_pts.mean())})
print(f'##### {sym} stop={K}ATR fill-through={FILL}pt  (touches not filled: {missed})')
print(df.groupby('oos').apply(st).to_string()); print(df.groupby('year').apply(st)[['trades','win%','avgR','totalR']].to_string()); print(df.groupby('lvl').apply(st)[['trades','win%','avgR']].to_string()); print()
