# Test H3: is the 14:30-17:00 SAST window more dangerous for a ~75pt stop?
import pandas as pd, numpy as np, sys
from lib import load
sym=sys.argv[1]; stop=float(sys.argv[2])
m5=load(sym); m5=m5[m5.index>='2024-01-01']
h=m5.high.values; l=m5.low.values; c=m5.close.values; idx=m5.index
N=12  # next 60 minutes
res=[]
for i in range(0,len(m5)-N):
    hh=h[i+1:i+1+N].max()-c[i]; ll=c[i]-l[i+1:i+1+N].min()
    res.append((idx[i],hh>=stop and ll>=stop, max(hh,ll)))
d=pd.DataFrame(res,columns=['t','both','maxmove']).set_index('t')
d['sast']=((d.index.hour*60+d.index.minute+120)//30*30)%1440
g=d.groupby('sast').agg(both_sides_hit=('both','mean'),avg_max_move=('maxmove','mean'),n=('both','size'))
g.index=[f"{x//60:02d}:{x%60:02d}" for x in g.index]
print(g[(g.index>='08:00')&(g.index<='21:30')].round(3).to_string())
