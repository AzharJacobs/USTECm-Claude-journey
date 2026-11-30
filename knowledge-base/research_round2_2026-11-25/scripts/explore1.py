# E1 time-of-day drift & volatility, E2 segment-to-segment predictability, E3 short-horizon autocorrelation
import pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
for sym in ['USTECm','US30m']:
    m=pd.read_pickle(f'{sym}.pkl'); m['per']=np.where(m.sday>=pd.Timestamp('2025-01-01'),'25-26','22-24')
    m['lr']=np.log(m.close).diff()*1e4   # bps
    m.loc[m.sday!=m.sday.shift(),'lr']=np.nan
    print('\n################',sym)
    # E1: 30-min NY-time slots, mean bps and t-stat
    m['slot']=(m.nymin//30)*30
    g=m.groupby(['slot','sday','per']).lr.sum().reset_index()
    t=g.groupby(['slot','per']).lr.agg(['mean','std','count']); t['t']=t['mean']/(t['std']/np.sqrt(t['count']))
    tt=t[['mean','t','std']].unstack('per').round(2)
    tt.index=[f"{(s//60+7)%24:02d}:{s%60:02d}" for s in tt.index]  # NY+7 = SAST in NY winter (approx; NY summer -> +6)
    print('E1 30-min slot (label = SAST when US on winter time): mean bps, t, std'); print(tt.to_string())
    # E2 segments by NY time
    seg={'asia':(18*60,3*60),'london':(3*60,9*60+30),'open30':(9*60+30,10*60),'mid':(10*60,15*60+30),'last30':(15*60+30,16*60)}
    def segret(a,b):
        if a>b: msk=(m.nymin>=a)|(m.nymin<b)
        else: msk=(m.nymin>=a)&(m.nymin<b)
        return m[msk].groupby('sday').lr.sum()
    S=pd.DataFrame({k:segret(*v) for k,v in seg.items()}); S['per']=np.where(S.index>=pd.Timestamp('2025-01-01'),'25-26','22-24')
    S['to1530']=S[['asia','london','open30','mid']].sum(1); S['open_to1530']=S[['open30','mid']].sum(1)
    pairs=[('asia','london'),('london','open30'),('open30','mid'),('mid','last30'),('to1530','last30'),('open_to1530','last30'),('asia','open30'),('london','mid')]
    print('E2 does segment X predict segment Y? corr | mean Y(bps) when X up / X down')
    for a,b in pairs:
        line=[]
        for p,x in S.groupby('per'):
            x=x[[a,b]].dropna(); c=x[a].corr(x[b])
            line.append(f"{p}: corr {c:+.3f} | Yup {x[x[a]>0][b].mean():+.1f} Ydn {x[x[a]<0][b].mean():+.1f} n={len(x)}")
        print(f'  {a:>11}->{b:<7}', ' || '.join(line))
    # E3 short-horizon autocorrelation by session (lag-1 of k-min returns)
    print('E3 lag-1 autocorrelation of returns (neg = mean reversion, pos = momentum)')
    for k in (5,15,60):
        r=m.lr if k==5 else m.groupby(['sday',(m.index.floor(f'{k}min'))]).lr.sum().droplevel(0)
        if k!=5:
            idx=r.index; ny=pd.DatetimeIndex(idx).tz_localize('UTC').tz_convert('America/New_York'); nm=ny.hour*60+ny.minute
            per=np.where(idx>=pd.Timestamp('2025-01-01'),'25-26','22-24')
        else:
            nm=m.nymin.values; per=m.per.values
        df=pd.DataFrame({'r':r.values,'nm':nm,'per':per}); df['r1']=df.r.shift(1)
        df['sess']=pd.cut(df.nm,[-1,3*60,9*60+30,10*60+30,15*60,16*60,24*60],labels=['asia1','london','NYopen1h','NYmid','NYclose1h','evening'])
        out=df.dropna().groupby(['sess','per'],observed=True).apply(lambda x:x.r.corr(x.r1)).unstack('per').round(3)
        print(f'  {k}-min:'); print(out.to_string())
