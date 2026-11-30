# E4: what happens AFTER big moves? (conditional forward returns, in units of the move's own ATR)
# E5: compression -> expansion (does a quiet period predict a big move? needed for breakout trades)
# E6: USTEC vs US30 relative moves
import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width',250)
def sess(nm):
    return pd.cut(nm,[-1,3*60,9*60+30,10*60+30,15*60,16*60,24*60],labels=['asia','london','NYopen1h','NYmid','NYclose1h','evening'])
D={}
for sym in ['USTECm','US30m']:
    m=pd.read_pickle(f'{sym}.pkl'); D[sym]=m
    C=m.close.values; A=m.atr.values; sd=m.sday.values
    per=np.where(m.sday>=pd.Timestamp('2025-01-01'),'25-26','22-24')
    print('\n################',sym)
    for look in (3,6,12):   # move over last 15/30/60 min
        mv=(C-np.roll(C,look))/A
        same=(sd==np.roll(sd,look))
        rows=[]
        for fwd in (6,12,24):
            f=(np.roll(C,-fwd)-C)/A; okf=(sd==np.roll(sd,-fwd))
            df=pd.DataFrame({'mv':mv,'f':f,'per':per,'s':sess(m.nymin.values)})[same&okf]
            df['b']=pd.cut(df.mv,[-99,-6,-4,-2,2,4,6,99])
            # forward return in direction of the move (positive = continuation)
            df['cont']=np.sign(df.mv)*df.f
            t=df[df.b.astype(str)!='(-2, 2]'].assign(big=lambda x:np.where(x.mv.abs()>=4,'>=4ATR','2-4ATR')).groupby(['big','per']).cont.agg(['mean','count'])
            rows.append(t.rename(columns={'mean':f'fwd{fwd*5}m'})[[f'fwd{fwd*5}m']])
        print(f' after a {look*5}-min move: forward return in the move direction (ATR units; + = continues, - = reverses)')
        print(pd.concat(rows,axis=1).round(3).to_string())
    # by session for 30-min move >=4 ATR, fwd 60m
    mv=(C-np.roll(C,6))/A; f=(np.roll(C,-12)-C)/A; ok=(sd==np.roll(sd,6))&(sd==np.roll(sd,-12))
    df=pd.DataFrame({'mv':mv,'f':f,'per':per,'s':sess(m.nymin.values)})[ok]; df=df[df.mv.abs()>=4]; df['cont']=np.sign(df.mv)*df.f
    print(' 30-min move >=4 ATR -> next 60 min, by session:'); print(df.groupby(['s','per'],observed=True).cont.agg(['mean','count']).unstack('per').round(3).to_string())
    # E5 compression: ratio of last 12-bar range to ATR(50) -> next 12-bar range / ATR
    rng12=pd.Series(m.high).rolling(12).max().values-pd.Series(m.low).rolling(12).min().values
    nxt=pd.Series(rng12).shift(-12).values
    df=pd.DataFrame({'comp':rng12/A,'nxt':nxt/A,'per':per})[(sd==np.roll(sd,-12))&(sd==np.roll(sd,12))].dropna()
    df['q']=pd.qcut(df.comp,5,labels=['tightest','q2','q3','q4','widest'])
    print(' E5 last-hour range (in ATR) quintile -> next-hour range / last-hour range:')
    print(df.groupby(['q','per'],observed=True).apply(lambda x:(x.nxt/x.comp).median()).unstack('per').round(2).to_string())
# E6 relative moves
a=D['USTECm'][['close','sday','atr']].join(D['US30m'][['close','atr']],rsuffix='_30',how='inner')
for look in (6,12):
    ra=np.log(a.close).diff(look); rb=np.log(a.close_30).diff(look)
    spread=(ra-rb); fwd=(np.log(a.close).shift(-12)-np.log(a.close))-(np.log(a.close_30).shift(-12)-np.log(a.close_30))
    ok=(a.sday==a.sday.shift(look))&(a.sday==a.sday.shift(-12))
    df=pd.DataFrame({'s':spread,'f':fwd,'per':np.where(a.sday>=pd.Timestamp('2025-01-01'),'25-26','22-24')})[ok].dropna()
    z=df.s/df.s.rolling(2000,min_periods=200).std(); df['z']=z
    df=df[df.z.abs()>2]
    print(f'\nE6 USTEC-US30 relative move over {look*5}m beyond 2 std -> next 60m relative move in same direction (bps; - = gap closes):')
    print(df.groupby('per').apply(lambda x:pd.Series({'mean_bps':(np.sign(x.z)*x.f).mean()*1e4,'n':len(x)})).round(2).to_string())
