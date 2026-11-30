import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from lib_rs import rs
from majorzones import major_zones
m=pd.read_pickle('USTECm.pkl'); m=m[m.index>='2026-11-02']
h1=rs(m[['open','high','low','close','vol']],'1h'); Z=major_zones(h1); W=12
O,H,L,C=[h1[k].values for k in ['open','high','low','close']]; n=len(h1)
tr=np.maximum(h1.high-h1.low,(h1.high-h1.close.shift()).abs()).rolling(24).mean().values
trades=[]
for z in Z:
    s=1 if z['kind']=='buy' else -1; start=z['i']+W+1
    if start>=n: continue
    # first touch of the zone while it is alive
    t=next((k for k in range(start,z['end']) if (s>0 and L[k]<=z['near']) or (s<0 and H[k]>=z['near'])),None)
    if t is None: continue
    for k in range(t,min(t+2,n-1)):
        if (s>0 and C[k]<z['far']) or (s<0 and C[k]>z['far']): break
        if (s>0 and C[k]>z['near']) or (s<0 and C[k]<z['near']):
            e=O[k+1]; ext=min(L[t:k+1].min(),z['far']) if s>0 else max(H[t:k+1].max(),z['far'])
            sl=ext-s*0.25*tr[k]; R=abs(e-sl)
            # target = nearest opposite live zone edge in trade direction, else 3R
            opp=[q['near'] for q in Z if q['kind']!=z['kind'] and q['i']+W+1<=k and q['end']>k and (q['near']-e)*s>R]
            tp=(min(opp,key=lambda p:abs(p-e)) if opp else e+s*3*R)
            res=None
            for j in range(k+1,n):
                if (s>0 and L[j]<=sl) or (s<0 and H[j]>=sl): res=-1.0; break
                if j>k+1 and ((s>0 and H[j]>=tp) or (s<0 and L[j]<=tp)): res=abs(tp-e)/R; break
            if res is None: j=n-1; res=(C[j]-e)*s/R; out='open'
            else: out='done'
            trades.append(dict(k=k+1,j=j,side=s,e=e,sl=sl,tp=tp,R=res,status=out,zone=f"{min(z['near'],z['far']):.0f}-{max(z['near'],z['far']):.0f}"))
            break
fig,ax=plt.subplots(figsize=(22,10)); x=np.arange(n); bt=np.minimum(O,C); col=np.where(C>=O,'#2a9d4b','#d33')
ax.vlines(x,L,H,color=col,lw=1); ax.bar(x,np.abs(C-O).clip(1),bottom=bt,color=col,width=.6)
for z in Z:
    c='g' if z['kind']=='buy' else 'r'; lo,hi=sorted([z['far'],z['near']])
    ax.add_patch(plt.Rectangle((z['i']-.5,lo),z['end']-z['i'],hi-lo,color=c,alpha=.13))
for i,t in enumerate(trades,1):
    c='blue' if t['side']>0 else 'purple'
    ax.scatter(t['k'],t['e'],marker='^' if t['side']>0 else 'v',s=220,color=c,zorder=6,edgecolor='k')
    ax.hlines(t['sl'],t['k'],t['j'],color='red',lw=2); ax.hlines(t['tp'],t['k'],t['j'],color='lime',lw=2,ls='--')
    res='WIN' if t['R']>0 else 'LOSS'; lab=f"#{i} {'BUY' if t['side']>0 else 'SELL'} {t['e']:.0f}\nSL {t['sl']:.0f}  TP {t['tp']:.0f}\n{res} {t['R']:+.1f}R" + (' (still open)' if t['status']=='open' else '')
    ax.annotate(lab,(t['k'],t['e']),xytext=(t['k']+3,t['e']+(-260 if t['side']>0 else 160)),fontsize=10,fontweight='bold',color=c,
                bbox=dict(fc='white',ec=c,alpha=.9),arrowprops=dict(arrowstyle='->',color=c))
tk=x[::12]; ax.set_xticks(tk); ax.set_xticklabels([(h1.index[i]+pd.Timedelta('2h')).strftime('%d %b %H:%M') for i in tk],rotation=45,fontsize=8)
ax.set_title('USTECm H1 (SAST) — trades on MAJOR zones: first retest, H1 close back out of zone = entry, SL beyond zone, TP = next opposite zone'); ax.grid(alpha=.2)
plt.tight_layout(); plt.savefig('charts/zone_trades.png',dpi=70)
for i,t in enumerate(trades,1): print(i,(h1.index[t['k']]+pd.Timedelta('2h')).strftime('%d %b %H:%M'),'BUY' if t['side']>0 else 'SELL',t['zone'],round(t['e']),round(t['sl']),round(t['tp']),round(t['R'],2),t['status'])
