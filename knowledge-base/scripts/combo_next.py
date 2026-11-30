import pandas as pd, numpy as np
def st(g): return pd.Series({'n':len(g),'win%':round((g.R>0).mean()*100,1),'avgR':round(g.R.mean(),3),'totR':round(g.R.sum(),1)})
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
for sym in ['USTECm','US30m']:
    df=pd.read_pickle(f'events_next_{sym}.pkl'); df['oos']=df.day>=pd.Timestamp('2025-01-01')
    print('\n########',sym)
    for v in ['break_atr_2.0R','break_atr_3.0R','fade_atr_1.0R','fade_atr_2.0R']:
        d=df[df['var']==v]
        print('\n--',v,'slope thresholds (move into level, in ATRs over 30min)')
        for lo,hi in [(-99,0),(0,2),(2,4),(4,6),(6,99)]:
            g=d[(d.slope>=lo)&(d.slope<hi)]
            print(f'  slope {lo:>3}..{hi:<3}', ' | '.join(f"{'OOS' if o else 'IS '} n={len(x):4d} win={100*(x.R>0).mean():5.1f}% avgR={x.R.mean():+.3f}" for o,x in g.groupby('oos')))
