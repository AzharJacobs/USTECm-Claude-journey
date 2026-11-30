import pandas as pd
R='./1_Raw_Market_Data/'  # point at your raw data folder
def load(sym):
    a=pd.read_csv(R+f'{sym}/{sym}_M5.csv',parse_dates=['time']).set_index('time')[['open','high','low','close','tick_volume']].rename(columns={'tick_volume':'vol'})
    try:
        b=pd.read_csv(R+f'{sym}/{sym}_M5_last30.csv',parse_dates=['time_utc']).set_index('time_utc')[['open','high','low','close','volume']].rename(columns={'volume':'vol'})
        b.index.name='time'
        a=pd.concat([a,b[b.index>a.index.max()]])
    except FileNotFoundError: pass
    return a.sort_index()
for sym in ['USTECm','US30m']:
    m5=load(sym); m5.to_pickle(f"{sym}_M5.pkl")
    print(sym,m5.index.min(),m5.index.max(),len(m5))
