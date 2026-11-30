# Can we skip choppy DAYS using only info known before the NY open? (v2 trades, trailing+stall exit)
import pandas as pd, numpy as np, io, contextlib, warnings; warnings.filterwarnings('ignore')
with contextlib.redirect_stdout(io.StringIO()):
    from exits2 import build
    from dd import M
p=build('combo'); feat=[]
for sym in ['USTECm','US30m']:
    m=M[sym]; g=m.groupby('sday')
    pre=m[(m.nymin>=3*60)&(m.nymin<9*60+30)].groupby('sday').agg(h=('high','max'),l=('low','min'),o=('open','first'),c=('close','last'))
    d=g.agg(h=('high','max'),l=('low','min')); rng=(d.h-d.l); adr=rng.rolling(20).mean().shift(1)
    f=pd.DataFrame({'pre_rng':(pre.h-pre.l)/adr,'pre_eff':(pre.c-pre.o).abs()/(pre.h-pre.l),'yday':rng.shift(1)/adr})
    f.index.name='day'; f=f.reset_index(); f['sym']=sym; feat.append(f)
F=pd.concat(feat)
p['sym']=np.where(p.strat.str.contains('USTEC'),'USTECm','US30m'); p=p.merge(F,on=['day','sym'],how='left')
for c,lab in [('pre_rng','London range size (vs normal day)'),('pre_eff','London trendiness (0 chop - 1 trend)'),('yday','Yesterday range (vs normal)')]:
    p['b']=pd.qcut(p[c],3,labels=['low','mid','high'])
    print(lab); print(p.groupby(['b','oos'],observed=True).R.agg(['mean','size']).round(3).unstack('oos').to_string()); print()
