import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from lib import *
m5=load('USTECm'); d1=rs(m5,'1D'); t=trades()
def candles(ax,df,w):
    x=np.arange(len(df))
    up=df.close>=df.open
    ax.vlines(x,df.low,df.high,color=np.where(up,'#2a9d4b','#d33'),lw=0.8)
    ax.bar(x,(df.close-df.open).abs().clip(lower=0.5),bottom=np.minimum(df.open,df.close),width=w,color=np.where(up,'#2a9d4b','#d33'))
    return x
for s,g in t.groupby('setup'):
    T=g.open_time.min()
    if T>m5.index.max(): continue
    day=T.normalize(); pd_=d1[d1.index<day].iloc[-1]
    asia=m5[(m5.index>=day)&(m5.index<day+pd.Timedelta('7h'))]
    fig,axs=plt.subplots(1,2,figsize=(18,7),gridspec_kw={'width_ratios':[1,1.4]})
    # left: M15 last 2 days
    m15=rs(m5[(m5.index>=T-pd.Timedelta('40h'))&(m5.index<=T+pd.Timedelta('4h'))],'15min')
    for ax,df,title in [(axs[0],m15,'M15 (40h before -> 4h after)'),(axs[1],m5[(m5.index>=T-pd.Timedelta('5h'))&(m5.index<=T+pd.Timedelta('3h'))],'M5 (5h before -> 3h after)')]:
        x=candles(ax,df,0.6)
        for v,c,lab in [(pd_.high,'purple','PDH'),(pd_.low,'purple','PDL'),(asia.high.max(),'orange','AsiaH'),(asia.low.min(),'orange','AsiaL')]:
            if len(asia) or 'Asia' not in lab:
                ax.axhline(v,color=c,ls=':',lw=1); ax.text(x[0],v,lab,color=c,fontsize=8)
        for _,r in g.iterrows():
            i=np.searchsorted(df.index,r.open_time)-1
            j=np.searchsorted(df.index,r.close_time)-1
            col='g' if r.type=='buy' else 'r'
            ax.scatter(i,r.open,marker='^' if r.type=='buy' else 'v',s=90,color=col,zorder=5,edgecolor='k')
            ax.scatter(j,r.close,marker='x',s=70,color='k',zorder=5)
            ax.hlines([r.sl],i,i+12,color='r',lw=1); ax.hlines([r.tp],i,i+12,color='g',lw=1)
        ticks=x[::max(1,len(x)//10)]; ax.set_xticks(ticks); ax.set_xticklabels([(df.index[k]+pd.Timedelta('2h')).strftime('%d %H:%M') for k in ticks],rotation=45,fontsize=8)
        ax.set_title(title+' | times SAST'); ax.grid(alpha=.2)
    fig.suptitle(f"Setup {s}: {g.type.iloc[0].upper()} {(T+pd.Timedelta('2h')).strftime('%a %d %b %H:%M')} SAST | positions {len(g)} | P/L ${g.profit.sum():.2f}")
    plt.tight_layout(); plt.savefig(f'charts/setup_{s:02d}.png',dpi=80); plt.close()
print('ok')
