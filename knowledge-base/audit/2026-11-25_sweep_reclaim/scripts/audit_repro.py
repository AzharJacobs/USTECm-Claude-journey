# Step A: v2 with original settings must reproduce the original numbers exactly.
import pandas as pd, sys
from sweep_v2 import *
for sym,sp in [('USTECm',1.2),('US30m',1.5)]:
    D=Data(sym,'orig'); ev,_=events(D,'orig')
    parts=[]
    for tm in (1,2,3):
        x=simulate(D,ev,tm=tm,fixed=sp); x['tm']=tm; parts.append(x)
    df=pd.concat(parts)
    orig=pd.read_pickle(f'sweep_{sym}.pkl')
    a=df.groupby(['N','tm','oos']).R.agg(['size','mean']).round(4); b=orig.groupby(['N','tm','oos']).R.agg(['size','mean']).round(4)
    print(sym,'REPRODUCES ORIGINAL EXACTLY:', a.equals(b))
