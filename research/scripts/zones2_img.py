import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, sys
from lib_rs import rs; from zones2 import *
sym=sys.argv[1] if len(sys.argv)>1 else 'USTECm'
m=pd.read_pickle(f'{sym}.pkl'); m=m[m.index>='2026-10-20']
h1=rs(m[['open','high','low','close','vol']],'1h'); Z=build_zones(h1); tr=h4_bias(h1,m); T=trades_on(h1,Z,tr)
st=h1.index.get_indexer([pd.Timestamp('2026-11-02')],method='bfill')[0]
O,H,L,C=[h1[k].values for k in ['open','high','low','close']]; n=len(h1)
fig,ax=plt.subplots(figsize=(24,11)); xs=np.arange(st,n); col=np.where(C[st:]>=O[st:],'#2a9d4b','#d33')
ax.vlines(xs,L[st:],H[st:],color=col,lw=1); ax.bar(xs,np.abs(C[st:]-O[st:]).clip(1),bottom=np.minimum(O[st:],C[st:]),color=col,width=.6)
for k in range(st,n):
    if tr[k]!=tr[k-1]: ax.axvline(k,color='orange' if tr[k]<0 else 'cyan',lw=1,ls='--')
tt=[t for t in T if t['i']>=st]
for no,t in enumerate(tt,1):
    c='blue' if t['side']>0 else 'purple'
    ax.add_patch(plt.Rectangle((t['i']-6,t['zlo']),7,t['zhi']-t['zlo'],color='g' if t['side']>0 else 'r',alpha=.25))
    ax.scatter(t['i'],t['e'],marker='^' if t['side']>0 else 'v',s=200,color=c,zorder=6,edgecolor='k'); ax.hlines(t['sl'],t['i'],t['j'],color='red',lw=2)
    ax.annotate(f"#{no} {'BUY' if t['side']>0 else 'SELL'} {t['R']:+.1f}R\n{t['src']}",(t['i'],t['e']),xytext=(t['i']+1,t['e']+(-230 if t['side']>0 else 120)),fontsize=9,fontweight='bold',color='green' if t['R']>0 else 'red',bbox=dict(fc='white',ec=c,alpha=.85),arrowprops=dict(arrowstyle='->',color=c))
tk=xs[::12]; ax.set_xticks(tk); ax.set_xticklabels([(h1.index[i]+pd.Timedelta('2h')).strftime('%d %b %H:%M') for i in tk],rotation=45,fontsize=8)
w=sum(t['R']>0 for t in tt); ax.set_title(f"{sym} H1 (SAST) — zones v2 (major + in-between + break-candle base + flips), fresh only, with structure trend (H4 bias: cyan line = turns up, orange = turns down), entry at zone, trailing exit | {len(tt)} trades, {w} wins, total {sum(t['R'] for t in tt):+.1f}R"); ax.grid(alpha=.2)
plt.tight_layout(); plt.savefig(f'charts/zones2_{sym}.png',dpi=65)
for no,t in enumerate(tt,1): print(no,(h1.index[t['i']]+pd.Timedelta('2h')).strftime('%d %b %H:%M'),'BUY' if t['side']>0 else 'SELL',t['src'],round(t['e']),round(t['R'],2))
