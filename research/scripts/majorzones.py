# Major zones only: H1 swing with 12 bars each side AND price moved >= 3 H1-ATR away from it. Zone dies when an H1 candle closes through its far edge.
import pandas as pd, numpy as np
from lib_rs import rs
def major_zones(h1,w=12,mv=3.0):
    tr=np.maximum(h1.high-h1.low,(h1.high-h1.close.shift()).abs()); atr=tr.rolling(24).mean()
    sh=(h1.high==h1.high.rolling(2*w+1,center=True).max()); sl=(h1.low==h1.low.rolling(2*w+1,center=True).min())
    bt=np.minimum(h1.open,h1.close); tp=np.maximum(h1.open,h1.close); Z=[]
    for i in range(len(h1)):
        if sl.iloc[i]:
            after=h1.high.iloc[i:i+w+1].max()-h1.low.iloc[i]
            if after>=mv*atr.iloc[i]: Z.append(dict(i=i,kind='buy',far=h1.low.iloc[i],near=bt.iloc[i]))
        if sh.iloc[i]:
            after=h1.high.iloc[i]-h1.low.iloc[i:i+w+1].min()
            if after>=mv*atr.iloc[i]: Z.append(dict(i=i,kind='sell',far=h1.high.iloc[i],near=tp.iloc[i]))
    for z in Z:   # life of the zone: until an H1 close beyond the far edge
        j=z['i']+w+1; end=len(h1)
        for k in range(j,len(h1)):
            c=h1.close.iloc[k]
            if (z['kind']=='buy' and c<z['far']) or (z['kind']=='sell' and c>z['far']): end=k; break
        z['end']=end
    return Z
if __name__=='__main__':
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    m=pd.read_pickle('USTECm.pkl'); m=m[m.index>='2026-11-02']
    h1=rs(m[['open','high','low','close','vol']],'1h'); Z=major_zones(h1)
    fig,ax=plt.subplots(figsize=(22,10)); x=np.arange(len(h1)); bt=np.minimum(h1.open,h1.close); col=np.where(h1.close>=h1.open,'#2a9d4b','#d33')
    ax.vlines(x,h1.low,h1.high,color=col,lw=1); ax.bar(x,(h1.close-h1.open).abs().clip(lower=1),bottom=bt,color=col,width=.6)
    for z in Z:
        c='g' if z['kind']=='buy' else 'r'; lo,hi=sorted([z['far'],z['near']])
        ax.add_patch(plt.Rectangle((z['i']-.5,lo),z['end']-z['i'],hi-lo,color=c,alpha=.18))
        ax.text(z['i'],(lo-35) if z['kind']=='buy' else (hi+12),f"{lo:.0f}-{hi:.0f}",color=c,fontsize=9,ha='center',fontweight='bold')
    tk=x[::12]; ax.set_xticks(tk); ax.set_xticklabels([(h1.index[i]+pd.Timedelta('2h')).strftime('%d %b %H:%M') for i in tk],rotation=45,fontsize=8)
    ax.set_title('USTECm H1 (SAST) — MAJOR zones only (12-bar swings that moved >=3 ATR); a zone ends when an H1 candle closes through it'); ax.grid(alpha=.2)
    plt.tight_layout(); plt.savefig('charts/zones_major.png',dpi=70)
    for z in Z: print(z['kind'],round(z['near']),round(z['far']),(h1.index[z['i']]+pd.Timedelta('2h')).strftime('%d %b %H:%M'),'alive' if z['end']==len(h1) else 'broken')
