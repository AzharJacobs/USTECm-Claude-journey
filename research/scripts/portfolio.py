import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
from eng import metrics
legs={'S7 NYMB USTEC':'s7_trades_USTECm.pkl','S7 NYMB US30':'s7_trades_US30m.pkl','S8 NYPB US30':'s8_trades_US30m.pkl','S8 NYPB USTEC (failed 25-26, excluded)':'s8_trades_USTECm.pkl'}
T={k:pd.read_pickle(v).assign(leg=k) for k,v in legs.items()}
port=pd.concat([T[k] for k in list(legs)[:3]]).sort_values('t')
alldays=pd.read_pickle('USTECm.pkl').sday.unique(); alldays=pd.DatetimeIndex(alldays)
pd.set_option('display.width',220)
for o in (False,True):
    nd=((alldays>='2025-01-01')==o).sum(); x=port[port.oos==o]
    print('PORTFOLIO','2025-26' if o else '2022-24'); print(metrics(x,nd).to_frame().T.to_string())
    daily=x.groupby('day').R.sum().reindex(alldays[(alldays>='2025-01-01')==o],fill_value=0)
    print(f"  days with >=1 trade: {(x.groupby('day').size()>0).sum()/nd*100:.0f}%  | trades/day distribution: {x.groupby('day').size().reindex(daily.index,fill_value=0).value_counts().sort_index().to_dict()}")
    print(f"  worst day {daily.min():.1f}R, best day {daily.max():.1f}R, losing-day streak max {max((len(list(g)) for k,g in __import__('itertools').groupby(daily<0) if k),default=0)}")
    # correlation of daily R between legs
    D=pd.DataFrame({k:T[k][T[k].oos==o].groupby('day').R.sum() for k in list(legs)[:3]}).fillna(0)
    print('  daily-R correlation between legs:'); print(D.corr().round(2).to_string())
    print()
by=port.groupby([port.day.dt.year,'leg']).R.sum().unstack().round(1); by['TOTAL']=by.sum(1); print('R by year:'); print(by.to_string())
port.to_pickle('portfolio_trades.pkl')
