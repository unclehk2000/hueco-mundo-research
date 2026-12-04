"""Consensus vs actual (first print) for NFP / CPI / PPI / FOMC, 2018 – Oct 2026.
2018–2019: spoluan ForexFactory yearly files (times UTC+8, so 08:30 ET releases keep the ET date).
2020–Jan 2026: ehsanrs2 ForexFactory high-impact file (cross-checked with spoluan for 2020–2023).
Feb–Nov 2026: TradingView calendar (CPI as released; NFP is TradingView's latest vintage -> flagged).
"""
import sys, re, pandas as pd, numpy as np
SP, EH, OUT = sys.argv[1], sys.argv[2], sys.argv[3]

def num(s):
    if pd.isna(s) or str(s).strip() == '':
        return np.nan
    s = str(s).replace('%', '').replace(',', '').strip()
    mult = 1.0
    if s[-1:] in 'KMB':
        s = s[:-1]
    try:
        return float(s) * mult
    except ValueError:
        return np.nan

KEEP = {'Non-Farm Employment Change': 'NFP', 'Unemployment Rate': 'UR', 'Average Hourly Earnings m/m': 'AHE',
        'Core CPI m/m': 'CCPI', 'CPI m/m': 'CPI', 'CPI y/y': 'CPIY', 'Core PPI m/m': 'CPPI', 'PPI m/m': 'PPI',
        'Federal Funds Rate': 'FFR'}

rows = []
for y in (2018, 2019, 2020, 2021, 2022, 2023):
    d = pd.read_csv(f'{SP}/forex_factory_calendar_{y}.csv', dtype=str)
    mo = pd.to_datetime(d.Date, errors='coerce').dt.month.values
    wrap = np.flatnonzero((mo[1:] == 1) & (mo[:-1] == 12))
    if len(wrap):                                                                   # each file ends with the next January's first week, mislabelled with this year
        d = d.iloc[:wrap[0] + 1]
    d = d[(d.Currency == 'USD') & d.Event.isin(KEEP)]
    for _, r in d.iterrows():
        tm = str(r.Time)
        if not re.match(r'^\d{1,2}:\d{2}[ap]m$', tm):
            continue
        dt = pd.Timestamp(r.Date + ' ' + tm) - pd.Timedelta(hours=8)                  # the Date column (UTC+8) is reliable; Combined DateTime has year slips

        rows.append(dict(src='sp', utc=dt, ind=KEEP[r.Event], actual=num(r.Actual), forecast=num(r.Forecast), previous=num(r.Previous)))
d = pd.read_csv(EH, dtype=str)
d = d[(d.Currency == 'USD') & d.Event.isin(KEEP)]
for _, r in d.iterrows():
    dt = pd.Timestamp(r.DateTime).tz_convert('UTC').tz_localize(None)
    rows.append(dict(src='eh', utc=dt, ind=KEEP[r.Event], actual=num(r.Actual), forecast=num(r.Forecast), previous=num(r.Previous)))
A = pd.DataFrame(rows)
A['et'] = A.utc.dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.tz_localize(None)
A['date'] = A.et.dt.normalize()
# cross-check the two scrapes where they overlap
m = A[A.src == 'sp'].merge(A[A.src == 'eh'], on=['date', 'ind'], suffixes=('_sp', '_eh'))
m = m.dropna(subset=['actual_sp', 'actual_eh'])
print('overlap rows', len(m), ' actual agree', (np.isclose(m.actual_sp, m.actual_eh)).mean().round(3),
      ' forecast agree', (np.isclose(m.forecast_sp, m.forecast_eh)).mean().round(3))
bad = m[~np.isclose(m.actual_sp, m.actual_eh) | ~np.isclose(m.forecast_sp, m.forecast_eh)]
print(bad[['date', 'ind', 'actual_sp', 'actual_eh', 'forecast_sp', 'forecast_eh']].head(12).to_string())
# priority: spoluan for 2018-2019, ehsanrs2 from 2020
# ehsanrs2 from 2020, spoluan for 2018-2019 and for any 2020-2023 (date, indicator) the high-impact file lacks
A['pri'] = np.where(A.src == 'eh', 0, 1)
A = A[(A.src == 'eh') | (A.date.dt.year <= 2023)].dropna(subset=['actual'])
A = A.sort_values('pri').drop_duplicates(subset=['date', 'ind']).drop(columns='pri')
A['vintage'] = 'first'
# TradingView 2026 (after the last ehsanrs2 actual)
tv = []
for f, mp in (('tv_labor_2026.csv', {'NFP': 'NFP', 'UR': 'UR'}),
              ('tv_prices_2026.csv', {'Core CPI MM, SA': 'CCPI', 'CPI MM, SA': 'CPI', 'CPI YY, NSA': 'CPIY'})):
    t = pd.read_csv(f'data/{f}')
    t = t[t.indicator.isin(mp)]
    for _, r in t.iterrows():
        utc = pd.Timestamp(r.date_utc)
        tv.append(dict(src='tv', utc=utc, ind=mp[r.indicator], actual=r.actual, forecast=r.forecast, previous=r.previous,
                       vintage='latest' if mp[r.indicator] in ('NFP',) else 'first'))
T = pd.DataFrame(tv)
T['et'] = T.utc.dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.tz_localize(None)
T['date'] = T.et.dt.normalize()
last_eh = A.dropna(subset=['actual']).date.max()
T = T[T.date > last_eh]
A = pd.concat([A, T], ignore_index=True).dropna(subset=['actual'])
A = A.drop_duplicates(subset=['date', 'ind']).sort_values(['date', 'ind'])
A['surp'] = A.actual - A.forecast
A.to_csv(OUT, index=False)
print(A.groupby('ind').date.agg(['count', 'min', 'max']).to_string())
print('last first-print date', last_eh.date())
