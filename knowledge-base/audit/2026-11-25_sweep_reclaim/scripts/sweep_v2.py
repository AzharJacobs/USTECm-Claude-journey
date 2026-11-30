# AUDITED sweep & reclaim engine (v2). Original sweep.py is left untouched.
# Switches let us reproduce the original exactly and then apply each correction one at a time.
import pandas as pd, numpy as np
from lib import rs
R='/home/claude/data/1_Raw_Market_Data/'
PT={'USTECm':0.01,'US30m':0.1}
def load_full(sym):
    a=pd.read_csv(R+f'{sym}/{sym}_M5.csv',parse_dates=['time']).set_index('time')
    a['spr']=a.spread*PT[sym]
    a=a[['open','high','low','close','tick_volume','spr']].rename(columns={'tick_volume':'vol'})
    try:
        b=pd.read_csv(R+f'{sym}/{sym}_M5_last30.csv',parse_dates=['time_utc']).set_index('time_utc')
        b.index.name='time'; b=b.rename(columns={'volume':'vol','spread':'spr'})[['open','high','low','close','vol','spr']]
        a=pd.concat([a,b[b.index>a.index.max()]])
    except FileNotFoundError: pass
    return a.sort_index()
class Data:
    def __init__(s,sym,clock):
        m=load_full(sym); s.sym=sym
        if clock=='orig':  m['sday']=(m.index+pd.Timedelta('1h')).normalize()          # assumes session opens 23:00 UTC all year (WRONG in US summer)
        else:              m['sday']=(m.index.tz_localize('UTC').tz_convert('America/New_York')+pd.Timedelta('6h')).tz_localize(None).normalize()  # session opens 18:00 New York = 22:00/23:00 UTC
        tr=np.maximum(m.high-m.low,np.maximum((m.high-m.close.shift()).abs(),(m.low-m.close.shift()).abs()))
        s.O,s.H,s.L,s.C,s.SP=[m[k].values for k in ['open','high','low','close','spr']]; s.A=tr.rolling(50).mean().values
        h4=rs(m[['open','high','low','close','vol']],'4h'); h4['ema']=h4.close.ewm(span=20).mean()
        s.T4=np.sign(h4.close-h4.ema).shift(1).reindex(m.index,method='ffill').values
        s.idx=m.index; s.grp=m.groupby('sday').indices; s.days=sorted(s.grp)
def events(D,clock,Ns=(1,3)):
    H,L,C,O,A,idx=D.H,D.L,D.C,D.O,D.A,D.idx; ev=[]; prev=None; short_prev=0
    for d in D.days:
        ii=D.grp[d]
        if prev is None: prev=ii; continue
        mins=(idx[ii].hour*60+idx[ii].minute).values
        if clock=='orig': asia=ii[(mins<7*60)|(mins>=23*60)]
        else:             asia=ii[:np.searchsorted(idx[ii],idx[ii][0].normalize()+pd.Timedelta('7h') if idx[ii][0].hour<7 else idx[ii][0].normalize()+pd.Timedelta('1D 7h'))]
        win=ii[(mins>=7*60)&(mins<19*60)]
        if len(asia)<50 or len(win)<100: prev=ii; continue
        if len(prev)<200: short_prev+=1
        end=win[-1]+1
        for name,lvl in {'AsiaH':H[asia].max(),'AsiaL':L[asia].min(),'PDH':H[prev].max(),'PDL':L[prev].min()}.items():
            side=1 if C[win[0]-1]>lvl else -1
            sw=next((k for k in win if (side>0 and L[k]<lvl) or (side<0 and H[k]>lvl)),None)
            if sw is None or sw<8 or not A[sw-1]>0: continue
            atr=A[sw-1]
            for N in Ns:
                ext=L[sw] if side>0 else H[sw]; rec=None
                for k in range(sw,min(sw+N,end-1)):
                    ext=min(ext,L[k]) if side>0 else max(ext,H[k])
                    if (side>0 and C[k]>lvl) or (side<0 and C[k]<lvl): rec=k; break
                if rec is None or rec+1>=end: continue
                hh=idx[sw].hour*60+idx[sw].minute
                ev.append(dict(day=d,sw=sw,rec=rec,ent=rec+1,end=end,level=name,lvl=lvl,N=N,side=side,ext=ext,atr=atr,
                    depth=abs(ext-lvl)/atr,speed=(C[sw-1]-C[sw-7])/atr*(-side),
                    sess='London' if hh<12*60+30 else ('NYopen' if hh<15*60 else 'NYlate'),h4=D.T4[rec+1]*side,
                    above_start=C[win[0]-1]>lvl))
        prev=ii
    return pd.DataFrame(ev), short_prev
def simulate(D,ev,tm=2,entry_tp='allow',cost='fixed',fixed=1.2,slip=0.0,buffer=0.1,min_stop_atr=0.0,dedupe='none'):
    H,L,C,O,SP=D.H,D.L,D.C,D.O,D.SP; out=[]; busy_until={}
    for r in ev.sort_values('ent').itertuples():
        if dedupe=='one_at_a_time' and busy_until.get(r.day,-1)>=r.ent: continue
        side=r.side; e=O[r.ent]
        st=r.ext-side*buffer*r.atr
        if min_stop_atr>0 and abs(e-st)<min_stop_atr*r.atr: st=e-side*min_stop_atr*r.atr
        Rp=abs(e-st)
        if Rp<=0 or (side>0 and e<=st) or (side<0 and e>=st): continue   # open already past stop -> setup invalid (known at entry, not look-ahead)
        tg=e+side*tm*Rp; res=None; j=r.ent
        for j in range(r.ent,r.end):
            if (side>0 and L[j]<=st) or (side<0 and H[j]>=st): res=-1.0; break
            if entry_tp=='deny' and j==r.ent: continue
            if (side>0 and H[j]>=tg) or (side<0 and L[j]<=tg): res=float(tm); break
        if res is None: res=(C[r.end-1]-e)*side/Rp; j=r.end-1
        c=(fixed if cost=='fixed' else SP[r.ent]) + 2*slip    # spread once + slippage on entry and exit
        busy_until[r.day]=j
        out.append(dict(day=r.day,ent_time=D.idx[r.ent],level=r.level,N=r.N,depth=r.depth,sess=r.sess,speed=r.speed,h4=r.h4,
                        R_atr=Rp/r.atr,risk_pts=Rp,cost_pts=c,R=res-c/Rp,exit_bar=j,ent=r.ent,side=side))
    d=pd.DataFrame(out); d['oos']=d.day>=pd.Timestamp('2025-01-01'); return d
