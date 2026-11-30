# Zone engine v2: major swings + in-between swings + base candle before a clean break candle; broken zones flip once.
import pandas as pd, numpy as np
from lib_rs import rs
def h1_atr(h1): return np.maximum(h1.high-h1.low,(h1.high-h1.close.shift()).abs()).rolling(24).mean().values
def build_zones(h1):
    O,H,L,C=[h1[k].values for k in ['open','high','low','close']]; A=h1_atr(h1); n=len(h1); Z=[]
    bt=np.minimum(O,C); tp=np.maximum(O,C)
    def add(i,kind,lo,hi,src,conf):
        if hi-lo<=0: return
        Z.append(dict(i=i,conf=conf,kind=kind,lo=lo,hi=hi,src=src))
    for w,mv,src in [(12,3.0,'major'),(3,2.0,'minor')]:
        for i in range(w,n-w):
            if np.isnan(A[i]): continue
            if L[i]==L[i-w:i+w+1].min() and H[i+1:i+w+1].max()-L[i]>=mv*A[i]: add(i,'buy',L[i],bt[i],src,i+w+1)
            if H[i]==H[i-w:i+w+1].max() and H[i]-L[i+1:i+w+1].min()>=mv*A[i]: add(i,'sell',tp[i],H[i],src,i+w+1)
    # clean break candle: big body (>=1.3 ATR) that closes beyond the highest high / lowest low of the previous 10 bars
    for i in range(11,n):
        if np.isnan(A[i]): continue
        body=C[i]-O[i]
        if body>=1.3*A[i] and C[i]>H[i-10:i].max():
            b=i-1; add(b,'buy',L[b],max(O[b],C[b]) if C[b]<O[b] else O[b] + 0.5*(C[b]-O[b]),'break',i+1)
        if -body>=1.3*A[i] and C[i]<L[i-10:i].min():
            b=i-1; add(b,'sell',min(O[b],C[b]) if C[b]>O[b] else O[b] - 0.5*(O[b]-C[b]),H[b],'break',i+1)
    # drop zones that are basically duplicates (same kind, overlapping, formed within 3 bars)
    Z.sort(key=lambda z:(z['conf'],z['i'])); keep=[]
    for z in Z:
        if any(k['kind']==z['kind'] and abs(k['i']-z['i'])<=3 and not (z['hi']<k['lo'] or z['lo']>k['hi']) for k in keep): continue
        keep.append(z)
    return keep
def structure_trend(h1,w=3):
    """+1 after an H1 close above the last swing high, -1 after a close below the last swing low (break of structure)."""
    H=h1.high.values; L=h1.low.values; C=h1.close.values; n=len(h1); tr=np.zeros(n); lastH=np.nan; lastL=np.nan; cur=0
    for i in range(n):
        j=i-w   # swing at j confirmed at i
        if j>=w:
            if H[j]==H[j-w:j+w+1].max(): lastH=H[j]
            if L[j]==L[j-w:j+w+1].min(): lastL=L[j]
        if not np.isnan(lastH) and C[i]>lastH: cur=1
        if not np.isnan(lastL) and C[i]<lastL: cur=-1
        tr[i]=cur
    return tr
def trades_on(h1,Z,trend,maxhold=12,fast=3.0):
    O,H,L,C=[h1[k].values for k in ['open','high','low','close']]; A=h1_atr(h1); n=len(h1); out=[]
    # zone life + flip: a zone broken by a close through its far edge becomes a fresh opposite zone
    live=[]
    for z in Z: live.append(dict(z,used=False,flipped=False))
    busy=-1
    for i in range(1,n):
        for z in live:
            if z['used'] or i<z['conf']: continue
            far=z['lo'] if z['kind']=='buy' else z['hi']; near=z['hi'] if z['kind']=='buy' else z['lo']
            # broken? (close beyond far edge) -> flip once
            if (z['kind']=='buy' and C[i-1]<far) or (z['kind']=='sell' and C[i-1]>far):
                if not z['flipped']: z['kind']='sell' if z['kind']=='buy' else 'buy'; z['flipped']=True; z['conf']=i; z['src']+='-flip'
                else: z['used']=True
                continue
            touched=(z['kind']=='buy' and L[i]<=near and O[i]>near) or (z['kind']=='sell' and H[i]>=near and O[i]<near)
            if not touched: continue
            z['used']=True                                   # fresh zones only: first touch
            s=1 if z['kind']=='buy' else -1
            if trend[i-1]!=s: continue                       # with the structure trend only
            if (C[i-1]-C[max(0,i-4)])*(-s)/A[i-1]>=fast: continue   # price crashing into the zone -> skip
            if i<=busy: continue
            e=near; sl=far-s*0.2*A[i-1]; R=abs(e-sl)
            if R<=0: continue
            best=0; st=sl; res=None
            for j in range(i,min(i+maxhold,n)):
                if (s>0 and L[j]<=st) or (s<0 and H[j]>=st): res=(st-e)*s/R; break
                if j==i: continue                                   # entry candle: only the stop can count (order inside the candle is unknown)
                fav=((H[j]-e) if s>0 else (e-L[j]))/R; best=max(best,fav)
                if best>=1: nst=e+s*(best-1.5)*R; st=max(st,nst) if s>0 else min(st,nst)
            if res is None: j=min(i+maxhold,n)-1; res=(C[j]-e)*s/R
            out.append(dict(i=i,j=j,side=s,e=e,sl=sl,R=res,src=z['src'],zlo=z['lo'],zhi=z['hi'])); busy=j
    return out

def h4_bias(h1,m5):
    h4=rs(m5[['open','high','low','close','vol']],'4h'); h4['ema']=h4.close.ewm(span=20).mean()
    b=np.sign(h4.close-h4.ema).shift(1)            # last COMPLETED H4 candle
    return b.reindex(h1.index,method='ffill').fillna(0).values
