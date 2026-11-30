import pandas as pd, numpy as np
f=lambda g:pd.Series({'n':len(g),'win':round((g.R>0).mean()*100,1),'avgR':round(g.R.mean(),3)})
pd.set_option('display.width',220)
for sym in ['USTECm','US30m']:
    d=pd.read_pickle(f'sweep_{sym}.pkl'); d=d[(d.N==3)&(d.tm==2)].copy()
    d['depth_b']=pd.cut(d.depth,[0,0.3,1,2,99]); d['stop_b']=pd.cut(d.R_atr,[0,1,2,4,99])
    d['speed_b']=pd.cut(d.speed,[-99,0,4,99],labels=['away','steady','fast']); d['h4b']=d.h4.map({1:'with',-1:'against'})
    print('\n########',sym,'(reclaim within 3 candles, 2R)')
    for c in ['sess','level','depth_b','stop_b','speed_b','h4b']:
        print(d.groupby([c,'oos'],observed=True).apply(f).unstack('oos').to_string()); print()
