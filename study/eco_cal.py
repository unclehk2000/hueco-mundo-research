"""Event flags per trading day (2018 - Oct 2026)."""
import pandas as pd, numpy as np
HM = 'data/Hueco_Mundo_event_dates_2018_2027.csv'

def calendar(days):
    ev = pd.read_csv(HM, parse_dates=['date'])
    days = pd.DatetimeIndex(sorted(set(days)))
    F = pd.DataFrame(index=days)
    for k in ('NFP', 'CPI', 'FOMC'):
        F[k] = days.isin(ev[ev.event == k].date)
    F['PPI'] = days.isin(pd.to_datetime(pd.read_csv('data/ppi_dates.csv').date))
    pos = {d: i for i, d in enumerate(days)}
    f1 = np.zeros(len(days), bool); fa = np.zeros(len(days), bool); nw = np.zeros(len(days), bool)
    for d in ev[ev.event == 'FOMC'].date:
        if d in pos:
            i = pos[d]
            if i > 0: f1[i - 1] = True
            if i + 1 < len(days): fa[i + 1] = True
    for d in ev[ev.event == 'NFP'].date:
        if d.dayofweek == 4:
            mon = d - pd.Timedelta(days=4)
            nw |= (days >= mon) & (days < d)
    F['FOMC_d1'] = f1; F['FOMC_next'] = fa; F['NFPwk'] = nw
    # one exclusive label (priority FOMC > CPI > NFP > PPI > FOMC_d1 > FOMC_next > NFPwk)
    kind = np.array(['none'] * len(days), dtype=object)
    for k in ('NFPwk', 'FOMC_next', 'FOMC_d1', 'PPI', 'NFP', 'CPI', 'FOMC'):
        kind[F[k].values] = k
    F['kind'] = kind
    F['any'] = F[['NFP', 'CPI', 'FOMC', 'PPI', 'FOMC_d1', 'FOMC_next']].any(axis=1)
    return F
