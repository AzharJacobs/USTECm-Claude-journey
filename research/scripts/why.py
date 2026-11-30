import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
p=pd.read_pickle('portfolio_trades.pkl')
rows=[]
for sym,legkey in [('USTECm','USTEC'),('US30m','US30')]:
    m=pd.read_pickle(f'{sym}.pkl')
    d=m[(m.nymin>=9*60+30)&(m.nymin<16*60)].groupby('sday').agg(o=('open','first'),c=('close','last'),h=('high','max'),l=('low','min'),atr=('atr','median'))
    d['eff']=(d.c-d.o).abs()/(d.h-d.l)           # 1 = clean trend day, 0 = chop (hindsight)
    d['rng_atr']=(d.h-d.l)/d.atr
    dd=m.groupby('sday').agg(dc=('close','last'),dh=('high','max'),dl=('low','min'))
    dd['ma20']=dd.dc.rolling(20).mean().shift(1); dd['dr']=(dd.dh-dd.dl); dd['dr_pct']=dd.dr.shift(1).rolling(60).rank(pct=True)  # yesterday's range vs last 60 days
    dd['trend20']=np.sign(dd.dc.shift(1)-dd.ma20)
    co=m[m.nymin==9*60+30].set_index('sday').open
    x=p[p.leg.str.contains(legkey)].copy()
    x=x.join(d[['eff','rng_atr']],on='day').join(dd[['dr_pct','trend20']],on='day')
    ent=m.loc[x.t]
    x['min_after_open']=ent.nymin.values-(9*60+30)
    x['ext_open']=(ent.open.values-co.reindex(x.day).values)/ent.atr.values*x.side.values   # how far price already ran in trade direction
    x['with_daily_trend']=x.trend20==x.side
    rows.append(x)
X=pd.concat(rows); X['win']=X.R>0
s7=X[X.leg.str.startswith('S7')]
def show(col,bins=None,labels=None):
    c=pd.cut(s7[col],bins,labels=labels) if bins else s7[col]
    print(f'-- {col}'); print(s7.groupby(c,observed=True).agg(n=('R','size'),win=('win','mean'),avgR=('R','mean')).round(2).T.to_string())
show('eff',[0,.25,.5,.75,1],['chop','weak','trend','strong trend'])
show('min_after_open',[-1,30,90,180,400],['first 30m','30-90m','90-180m','after 3h'])
show('ext_open',[-99,2,5,8,99],['<2ATR','2-5','5-8','>8 ATR'])
show('dr_pct',[0,.33,.66,1],['quiet yday','normal','wild yday'])
show('with_daily_trend')
X.to_pickle('why.pkl')
