import pandas as pd, numpy as np
DATA='./'  # folder holding *_M5.pkl (from build.py) and trades.csv (from parse.py)
def load(sym): return pd.read_pickle(DATA+f'{sym}_M5.pkl')
def rs(m5,rule,offset=None):
    return m5.resample(rule,offset=offset).agg({'open':'first','high':'max','low':'min','close':'last','vol':'sum'}).dropna()
def swings(df,k=2):
    h,l=df.high,df.low
    sh=(h==h.rolling(2*k+1,center=True).max())
    sl=(l==l.rolling(2*k+1,center=True).min())
    return sh,sl
def trades():
    t=pd.read_csv(DATA+'trades.csv')
    for c in ['open_time','close_time']: t[c]=pd.to_datetime(t[c],format='%Y.%m.%d %H:%M:%S')
    t=t.sort_values('open_time').reset_index(drop=True)
    # group: same direction within 15 min = one decision
    g=0; gid=[]; last=None
    for i,r in t.iterrows():
        if last is not None and r.type==last.type and (r.open_time-last.open_time)<=pd.Timedelta('15min'): pass
        else: g+=1
        gid.append(g); last=r
    t['setup']=gid
    return t
