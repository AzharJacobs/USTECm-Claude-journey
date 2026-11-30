import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    exec(open('zone_trades_img.py').read().split("fig,ax=plt.subplots")[0])
los=[(i,t) for i,t in enumerate(trades,1) if t['R']<0]
fig,axs=plt.subplots(2,3,figsize=(24,12))
for ax,(no,t) in zip(axs.flat,los):
    a=max(0,t['k']-30); b=min(n,t['j']+8); xs=np.arange(a,b)
    col=np.where(C[a:b]>=O[a:b],'#2a9d4b','#d33')
    ax.vlines(xs,L[a:b],H[a:b],color=col,lw=1.2); ax.bar(xs,np.abs(C[a:b]-O[a:b]).clip(1),bottom=np.minimum(O[a:b],C[a:b]),color=col,width=.6)
    zl,zh=[float(v) for v in t['zone'].split('-')]
    ax.axhspan(zl,zh,color='g',alpha=.18); ax.text(a,zh+5,f'zone {t["zone"]}',color='g',fontsize=10,fontweight='bold')
    ax.scatter(t['k'],t['e'],marker='^',s=200,color='b',zorder=5,edgecolor='k'); ax.hlines(t['sl'],t['k'],t['j'],color='r',lw=2)
    ax.axvline(t['j'],color='k',ls=':'); 
    tk=xs[::8]; ax.set_xticks(tk); ax.set_xticklabels([(h1.index[i]+pd.Timedelta('2h')).strftime('%d %b %H:%M') for i in tk],rotation=35,fontsize=8)
    ax.set_title(f"#{no} BUY {t['e']:.0f}  SL {t['sl']:.0f}  ({(h1.index[t['k']]+pd.Timedelta('2h')).strftime('%d %b %H:%M')} SAST)",fontsize=11)
plt.tight_layout(); plt.savefig('charts/losers_zoom.png',dpi=65)
# facts per loser
for no,t in los:
    k=t['k']-1; zl,zh=[float(v) for v in t['zone'].split('-')]
    appr=(C[k-6]-C[k-1]) / tr[k]          # drop over the 6 H1 bars before the reaction candle, in H1 ATR
    touches=sum(1 for q in range(k-200 if k>200 else 0,k-1) if L[q]<=zh and H[q]>=zl)
    print(f"#{no}: drop into zone {appr:+.1f} H1-ATR | prior H1 bars inside zone {touches} | entry {t['e']-zh:+.0f} pts above zone | stop hit after {t['j']-t['k']+1} H1 bars")
