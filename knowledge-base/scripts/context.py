import pandas as pd, numpy as np
from lib import *
m5=load('USTECm'); h1=rs(m5,'1h'); m15=rs(m5,'15min'); h4=rs(m5,'4h'); d1=rs(m5,'1D')
h1['ema50']=h1.close.ewm(span=50).mean(); h4['ema20']=h4.close.ewm(span=20).mean()
t=trades()
out=[]
for s,g in t.groupby('setup'):
    r=g.iloc[0]; side=1 if r.type=='buy' else -1
    e=g.open.mean(); sl=g.sl.mean(); R=abs(e-sl); T=r.open_time
    if T>m5.index.max(): out.append(dict(setup=s,time=T,side=r.type,note='NO CANDLE DATA',pnl=g.profit.sum())); continue
    bar=m5.index[m5.index<=T][-1]
    day=T.normalize(); prevd=d1[d1.index<day].iloc[-1]
    asia=m5[(m5.index>=day)&(m5.index<day+pd.Timedelta('7h'))]
    h1c=h1[h1.index+pd.Timedelta('1h')<=T]; h4c=h4[h4.index+pd.Timedelta('4h')<=T]
    pre=m5[m5.index<bar].iloc[-12:]  # last hour
    pre3=m5[m5.index<bar].iloc[-36:]
    move1h=(pre.close.iloc[-1]-pre.open.iloc[0])
    eb=m5.loc[bar]; pb=m5[m5.index<bar].iloc[-1]
    # outcome path after entry
    post=m5[m5.index>bar].iloc[:60]
    hit=None; mfe=0; mae=0
    for ts,b in post.iterrows():
        adv=(b.high-e) if side>0 else (e-b.low); ad=(e-b.low) if side>0 else (b.high-e)
        if ad>=R: mae=R; hit='SL'; break
        mfe=max(mfe,adv); mae=max(mae,ad)
    # sweep: did the 1h before entry take out a M15 swing in the opposite direction?
    m15c=m15[m15.index+pd.Timedelta('15min')<=bar]
    sh,slw=swings(m15c.iloc[-40:-2],2)
    lows=m15c.iloc[-40:-2][slw].low; highs=m15c.iloc[-40:-2][sh].high
    if side>0:
        lvl=lows.iloc[-1] if len(lows) else np.nan; swept=pre3.low.min()<lvl
    else:
        lvl=highs.iloc[-1] if len(highs) else np.nan; swept=pre3.high.max()>lvl
    out.append(dict(setup=s,time=T,sast=(T+pd.Timedelta('2h')).strftime('%a %d %H:%M'),side=r.type,n=len(g),entry=round(e,1),R=round(R),
        pnl=round(g.profit.sum(),2),
        h4_trend='up' if h4c.close.iloc[-1]>h4c.ema20.iloc[-1] else 'down',
        h1_vs_ema50=round(h1c.close.iloc[-1]-h1c.ema50.iloc[-1]),
        dist_PDH=round(e-prevd.high),dist_PDL=round(e-prevd.low),
        asiaH=round(e-asia.high.max()) if len(asia) else None, asiaL=round(e-asia.low.min()) if len(asia) else None,
        move1h=round(move1h*side),  # positive = price already moving in trade direction
        swept_m15=bool(swept),
        prev_bar=('bull' if pb.close>pb.open else 'bear')+f" b{abs(pb.close-pb.open)/(pb.high-pb.low+1e-9):.2f}",
        mfe_R=round(mfe/R,2),first='SL' if hit=='SL' else 'open'))
df=pd.DataFrame(out); pd.set_option('display.width',250); pd.set_option('display.max_columns',30)
print(df.drop(columns=['time']).to_string()); df.to_csv('setups.csv',index=False)
