import pandas as pd, numpy as np, sys
df=pd.read_pickle(f'events_{sys.argv[1]}.pkl'); df['oos']=df.day>=pd.Timestamp('2025-01-01')
df['approach']=pd.cut(df.maxr,[0,1.2,2.0,99],labels=['calm','normal','impulsive'])
df['slopeb']=pd.cut(df.slope,[-99,1,4,99],labels=['flat','steady','fast'])
df['h4']=df.h4_align_fade.map({1:'with',-1:'against'}).fillna('na')
def st(g): return pd.Series({'n':len(g),'win%':round((g.R>0).mean()*100,1),'avgR':round(g.R.mean(),3)})
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
for col in ['sess','level','approach','slopeb','h4']:
    t=df.groupby(['var',col,'oos'],observed=True).apply(st).unstack('oos')
    print('\n=== by',col); print(t)
