import pandas as pd, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
p=pd.read_pickle('portfolio_trades.pkl'); p=p[p.day>='2026-09-01']
data={s:pd.read_pickle(f'{s}.pkl') for s in ['USTECm','US30m']}
for leg,g in p.groupby('leg'):
    sym='USTECm' if 'USTEC' in leg else 'US30m'; m=data[sym]
    pick=pd.concat([g.nlargest(2,'R'),g.nsmallest(2,'R')])
    fig,axs=plt.subplots(2,2,figsize=(18,10)); 
    for ax,(_,r) in zip(axs.flat,pick.iterrows()):
        d=m[(m.sday==r.day)&(m.nymin>=8*60)&(m.nymin<16*60)]
        x=np.arange(len(d)); up=d.close>=d.open; col=np.where(up,'#2a9d4b','#d33')
        ax.vlines(x,d.low,d.high,color=col,lw=.8); ax.bar(x,(d.close-d.open).abs().clip(lower=.3),bottom=np.minimum(d.open,d.close),color=col,width=.6)
        ax.plot(x,d.close.ewm(span=20).mean(),color='gray',lw=.8)
        k=d.index.get_indexer([r.t])[0]; e=d.open.iloc[k]
        ax.scatter(k,e,marker='^' if r.side>0 else 'v',s=120,color='b',zorder=5)
        ax.hlines(e-r.side*r.risk,k,k+r.bars,color='r'); kx=min(k+r.bars-1,len(d)-1); ax.axvline(kx,color='k',ls=':')
        co=d[d.nymin==9*60+30]
        if len(co): ax.axvline(d.index.get_indexer([co.index[0]])[0],color='orange',ls='--',lw=.8)
        tk=x[::12]; ax.set_xticks(tk); ax.set_xticklabels([(d.sast.iloc[i]).strftime('%H:%M') for i in tk],fontsize=8)
        ax.set_title(f"{r.day:%a %d %b} {'BUY' if r.side>0 else 'SELL'}  R={r.R:+.2f}  (SAST times; orange=NY cash open)",fontsize=10)
    fig.suptitle(leg); plt.tight_layout(); fn=f"charts/{leg.split()[0]}_{sym}.png"; plt.savefig(fn,dpi=70); plt.close(); print(fn)
    print(pick[['day','side','R','bars']].to_string())
