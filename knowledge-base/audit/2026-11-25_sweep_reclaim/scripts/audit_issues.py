# Size of each issue found in the code review
import pandas as pd, numpy as np
from sweep_v2 import *
for sym,sp in [('USTECm',1.2),('US30m',1.5)]:
    print('########',sym)
    Do=Data(sym,'orig'); evo,sh_o=events(Do,'orig'); Dn=Data(sym,'ny'); evn,sh_n=events(Dn,'ny')
    # B1 clock: compare Asia/PD levels per day
    lo=evo[evo.N==3].set_index(['day','level']).lvl; ln=evn[evn.N==3].set_index(['day','level']).lvl
    j=pd.concat([lo,ln],axis=1,keys=['o','n']).dropna()
    diff=(j.o-j.n).abs()>0.01
    summer=j.index.get_level_values(0).month.isin(range(4,11))
    print(f' clock: level value differs on {diff.mean()*100:.1f}% of matched day-levels (summer {diff[summer].mean()*100:.1f}%, winter {diff[~summer].mean()*100:.1f}%)')
    print(f'        events orig={len(evo[evo.N==3])}  ny-clock={len(evn[evn.N==3])} ; short previous days used: orig {sh_o}, ny {sh_n}')
    # B2 entry-candle target
    t=simulate(Do,evo[evo.N==3],tm=2,fixed=sp)
    H,L=Do.H,Do.L
    hit_on_entry=((t.R>0)&(t.exit_bar==t.ent)).sum()
    print(f' entry candle: {hit_on_entry} of {len(t)} trades ({hit_on_entry/len(t)*100:.1f}%) hit 2R target ON the entry candle; = {hit_on_entry/(t.R>0).sum()*100:.1f}% of all winners')
    # B3 overlap
    t=t.sort_values('ent'); ov=0; same_sw=0
    for d,g in t.groupby('day'):
        g=g.sort_values('ent'); last_exit=-1
        for r in g.itertuples():
            if r.ent<=last_exit: ov+=1
            last_exit=max(last_exit,r.exit_bar)
    e3=evo[evo.N==3]; dup=e3.duplicated(['day','sw','side'],keep='first').sum()
    print(f' overlap: {ov} of {len(t)} trades ({ov/len(t)*100:.1f}%) opened while another sweep trade was still open; {dup} events share the exact same sweep candle as another level')
    print(f' PDH/PDL "from above/below" (price already past level at 09:00 SAST): {(~e3.level.str.startswith("Asia") & (((e3.level=="PDH")&e3.above_start)|((e3.level=="PDL")&~e3.above_start))).sum()} events')
    # B4 costs
    print(f' cost: assumed {sp}; recorded spread at entry median IS {t[~t.oos].cost_pts.median() if False else Do.SP[t[~t.oos].ent].mean():.2f}, OOS {Do.SP[t[t.oos].ent].mean():.2f} (price units)')
    print(f' risk size: median stop {t.risk_pts.median():.1f} pts; {((t.risk_pts<10)).mean()*100:.1f}% of trades have stop < 10 pts')
