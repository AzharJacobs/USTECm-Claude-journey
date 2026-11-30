def rs(m5,rule):
    return m5.resample(rule).agg({'open':'first','high':'max','low':'min','close':'last','vol':'sum'}).dropna()
