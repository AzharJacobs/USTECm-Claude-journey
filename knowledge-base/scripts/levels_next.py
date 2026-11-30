# Event study: what happens when price first touches Asia H/L and PDH/PDL during London/NY?
import pandas as pd, numpy as np, sys
from lib import load, rs
sym=sys.argv[1]; SPREAD=float(sys.argv[2]) if len(sys.argv)>2 else 1.2
m5=load(sym)
m5['sday']=(m5.index+pd.Timedelta('1h')).normalize()   # session day starts 23:00 UTC
tr=np.maximum(m5.high-m5.low,np.maximum((m5.high-m5.close.shift()).abs(),(m5.low-m5.close.shift()).abs()))
m5['atr']=tr.rolling(50).mean()
h4=rs(m5[['open','high','low','close','vol']],'4h'); h4['ema']=h4.close.ewm(span=20).mean()
h4['trend']=np.sign(h4.close-h4.ema); h4t=h4.trend.shift(1).reindex(m5.index,method='ffill')  # last COMPLETED H4
m5['h4']=h4t
days=sorted(m5.sday.unique())
O,H,L,C,A,T4=[m5[k].values for k in ['open','high','low','close','atr','h4']]
idx=m5.index; pos=pd.Series(np.arange(len(m5)),index=idx)
daygrp=m5.groupby('sday').indices
def walk(i0,side,entry,stop,tgt,end):
    for j in range(i0,end):
        if side>0:
            if L[j]<=stop: return -1.0, j
            if H[j]>=tgt: return (tgt-entry)/(entry-stop), j
        else:
            if H[j]>=stop: return -1.0, j
            if L[j]<=tgt: return (entry-tgt)/(stop-entry), j
    return (C[end-1]-entry)*side/abs(entry-stop), end-1
rows=[]
prev=None
for d in days:
    ii=daygrp[d]; 
    if prev is None: prev=ii; continue
    t=idx[ii]; mins=t.hour*60+t.minute
    asia=ii[(mins>=0)&(mins<7*60) | (mins>=23*60)]
    trade=ii[(mins>=7*60)&(mins<19*60)]; endi=ii[(mins<20*60)&(mins>=7*60)]
    if len(asia)<50 or len(trade)<100: prev=ii; continue
    end=endi[-1]+1
    lv={'AsiaH':H[asia].max(),'AsiaL':L[asia].min(),'PDH':H[prev].max(),'PDL':L[prev].min()}
    for name,lvl in lv.items():
        # skip if price already beyond the level when London opens
        k0=trade[0]
        side_from= -1 if C[k0-1]<lvl else 1   # -1: price below level (touch from below)
        touch=None
        for k in trade:
            if (side_from<0 and H[k]>=lvl) or (side_from>0 and L[k]<=lvl): touch=k; break
        if touch is None or touch<7 or touch+1>=end: continue
        atr=A[touch-1]
        if not atr>0: continue
        slope=(C[touch-1]-C[touch-7])/atr*(-side_from)     # + = moving toward level
        maxr=(H[touch-3:touch]-L[touch-3:touch]).max()/atr
        hh=t[touch-ii[0]].hour; sess='London' if hh<12 or (hh==12 and t[touch-ii[0]].minute<30) else ('NYopen' if hh<15 else 'NYlate')
        fade=side_from  # fade direction: touched from below -> sell (-1)... side_from=-1 => fade=-1
        base=dict(day=d,level=name,fade=fade,lvl=lvl,sess=sess,slope=slope,maxr=maxr,h4_align_fade=T4[touch]*fade,time=idx[touch])
        # V0 fade limit at level, fixed 75 stop, 2R
        S=75; e=lvl-SPREAD*fade*-1 if False else lvl
        e=O[touch+1]; r,_=walk(touch+1,fade,e,e-fade*S,e+fade*2*S,end); rows.append({**base,'var':'fade_next75','R':r-SPREAD/S})
        # V0b break continuation at level, fixed 75 stop
        e=O[touch+1]; r,_=walk(touch+1,-fade,e,e+fade*S,e-fade*2*S,end); rows.append({**base,'var':'break_next75','R':r-SPREAD/S})
        Sa=2.5*atr
        for tm in (1.0,2.0,3.0):
            e=O[touch+1]
            r,_=walk(touch+1,-fade,e,e+fade*Sa,e-fade*tm*Sa,end); rows.append({**base,'var':f'break_atr_{tm}R','R':r-SPREAD/Sa})
            r,_=walk(touch+1,fade,e,e-fade*Sa,e+fade*tm*Sa,end); rows.append({**base,'var':f'fade_atr_{tm}R','R':r-SPREAD/Sa})
        # V1 fade with M5 rejection confirmation
        ext=H[touch] if fade<0 else L[touch]
        for k in range(touch,min(touch+6,end-1)):
            ext=max(ext,H[k]) if fade<0 else min(ext,L[k])
            closed_back=(C[k]<lvl and C[k]<O[k]) if fade<0 else (C[k]>lvl and C[k]>O[k])
            if closed_back:
                e=C[k]; st=ext-fade*5; R=abs(e-st)
                if R<15: st=e-fade*15; R=15
                if R>150: break
                r,_=walk(k+1,fade,e,st,e+fade*2*R,end); rows.append({**base,'var':'fade_confirm','R':r-SPREAD/R,'Rpts':R}); break
        # V2 break & retest: M5 close beyond level, then first return to level within 24 bars, enter at level, stop 75 beyond
        brk=None
        for k in range(touch,min(touch+12,end-1)):
            if (fade<0 and C[k]>lvl+0.3*atr) or (fade>0 and C[k]<lvl-0.3*atr): brk=k; break
        if brk:
            for k in range(brk+1,min(brk+25,end-2)):
                if (fade<0 and L[k]<=lvl) or (fade>0 and H[k]>=lvl):
                    e=O[k+1]; r,_=walk(k+1,-fade,e,e+fade*S,e-fade*2*S,end) ; rows.append({**base,'var':'break_retest_next75','R':r-SPREAD/S}); break
    prev=ii
df=pd.DataFrame(rows); df.to_pickle(f'events_next_{sym}.pkl')
df['oos']=df.day>=pd.Timestamp('2025-01-01')
def st(g): return pd.Series({'n':len(g),'win%':(g.R>0).mean()*100,'avgR':g.R.mean()})
pd.set_option('display.width',200)
print(df.groupby(['var','oos']).apply(st).round(3))
