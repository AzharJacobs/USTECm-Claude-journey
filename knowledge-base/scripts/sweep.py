# Sweep & reclaim: price trades past a level, then an M5 candle CLOSES back inside within N candles.
# Entry = NEXT candle open. Stop = sweep extreme + 0.1 ATR. Stop checked before target on every candle.
# Levels: Asia H/L (01:00-09:00 SAST), PDH/PDL. First sweep of each level per day, 09:00-21:00 SAST. Flat 21:00 SAST.
import pandas as pd, numpy as np, sys
from lib import load, rs
sym=sys.argv[1]; SPREAD=float(sys.argv[2])
m5=load(sym); m5['sday']=(m5.index+pd.Timedelta('1h')).normalize()
tr=np.maximum(m5.high-m5.low,np.maximum((m5.high-m5.close.shift()).abs(),(m5.low-m5.close.shift()).abs()))
O,H,L,C=[m5[k].values for k in ['open','high','low','close']]; A=tr.rolling(50).mean().values
h4=rs(m5[['open','high','low','close','vol']],'4h'); h4['ema']=h4.close.ewm(span=20).mean()
T4=np.sign(h4.close-h4.ema).shift(1).reindex(m5.index,method='ffill').values
idx=m5.index; grp=m5.groupby('sday').indices; days=sorted(grp)
def walk(i0,side,e,st,tg,end):
    for j in range(i0,end):
        if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): return -1.0
        if (side>0 and H[j]>=tg) or (side<0 and L[j]<=tg): return abs(tg-e)/abs(e-st)
    return (C[end-1]-e)*side/abs(e-st)
rows=[]; prev=None
for d in days:
    ii=grp[d]
    if prev is None: prev=ii; continue
    mins=(idx[ii].hour*60+idx[ii].minute).values
    asia=ii[(mins<7*60)|(mins>=23*60)]; win=ii[(mins>=7*60)&(mins<19*60)]
    if len(asia)<50 or len(win)<100: prev=ii; continue
    end=win[-1]+1
    for name,lvl in {'AsiaH':H[asia].max(),'AsiaL':L[asia].min(),'PDH':H[prev].max(),'PDL':L[prev].min()}.items():
        above=C[win[0]-1]>lvl       # price above level -> a sweep goes BELOW it -> buy back up
        side=1 if above else -1     # trade direction after reclaim
        sw=next((k for k in win if (side>0 and L[k]<lvl) or (side<0 and H[k]>lvl)),None)
        if sw is None or sw<8 or not A[sw-1]>0: continue
        atr=A[sw-1]
        for N in (1,3):
            ext=L[sw] if side>0 else H[sw]; rec=None
            for k in range(sw,min(sw+N,end-1)):
                ext=min(ext,L[k]) if side>0 else max(ext,H[k])
                if (side>0 and C[k]>lvl) or (side<0 and C[k]<lvl): rec=k; break
            if rec is None or rec+1>=end: continue
            depth=abs(ext-lvl)/atr
            e=O[rec+1]; st=ext-side*0.1*atr; R=abs(e-st)
            if R<=0 or (side>0 and e<=st) or (side<0 and e>=st): continue
            speed=(C[sw-1]-C[sw-7])/atr*(-side)   # >0 = moving toward the level before the sweep
            hh=idx[sw].hour*60+idx[sw].minute
            sess='London' if hh<12*60+30 else ('NYopen' if hh<15*60 else 'NYlate')
            for tm in (1,2,3):
                rows.append(dict(day=d,time=idx[rec+1],level=name,N=N,tm=tm,side=side,sess=sess,depth=depth,speed=speed,
                                 h4=T4[rec+1]*side,R_atr=R/atr,R=walk(rec+1,side,e,st,e+side*tm*R,end)-SPREAD/R))
    prev=ii
df=pd.DataFrame(rows); df['oos']=df.day>=pd.Timestamp('2025-01-01'); df.to_pickle(f'sweep_{sym}.pkl')
f=lambda g:pd.Series({'n':len(g),'win%':round((g.R>0).mean()*100,1),'avgR':round(g.R.mean(),3)})
pd.set_option('display.width',220); pd.set_option('display.max_rows',300)
print('#####',sym); print(df.groupby(['N','tm','oos']).apply(f).unstack('oos').to_string())
