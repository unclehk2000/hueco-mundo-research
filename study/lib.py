"""Data layer for the ZN / index / volatility study (Nov 2026).

1-minute bars in New York time for NQ, ES and ZN, front contract by volume per trading day (18:00 ET start), with
the contract label kept on each bar so daily returns can be taken within one contract across rolls. Barchart exports
are in Chicago time; New York is one hour later all year (both cities change clocks on the same dates).
Daily NQ / ES / RTY 2009–2026 come from Barchart's daily continuous files; VIX9D / VIX3M from Cboe daily history.
"""
import os, glob, re, numpy as np, pandas as pd

UP = os.environ.get('HM_UPLOADS', 'data/uploads')        # 1-minute and daily CSVs (NQ, ES, ZN, RTY, YM)
AT = os.environ.get('HM_ATTACH', 'data/attachments')     # VIX9D / VIX3M daily
RAW = os.environ.get('HM_RAW', 'data/raw')               # Barchart daily continuous files
CACHE = os.environ.get('HM_CACHE', 'cache')             # parsed arrays and panels
os.makedirs(CACHE, exist_ok=True)
EPOCH = pd.Timestamp('1970-01-01')

def _read_barchart(path, label=None):
    """any Barchart 1-minute export -> DataFrame t (CT, naive), O H L C V, lab"""
    d = pd.read_csv(path, dtype=str, on_bad_lines='skip')
    d = d[~d.iloc[:, 0].astype(str).str.startswith('Downloaded')]
    if 'Date' in d.columns and 'Time' in d.columns:
        t = pd.to_datetime(d['Date'] + ' ' + d['Time'], errors='coerce')
        cmap = dict(Open='O', High='H', Low='L', Close='C', Volume='V')
    else:
        t = pd.to_datetime(d['Time'].str.strip('"'), errors='coerce')
        cmap = dict(Open='O', High='H', Low='L', Latest='C', Volume='V')
    o = pd.DataFrame({'t': t})
    for k, v in cmap.items():
        o[v] = pd.to_numeric(d[k].astype(str).str.replace(',', ''), errors='coerce').values
    o['lab'] = d['Contract'].str.upper().values if 'Contract' in d.columns else (label or 'CONT')
    o = o.dropna(subset=['t', 'O', 'H', 'L', 'C'])
    o['V'] = o['V'].fillna(0)
    return o

def _sources(mkt):
    if mkt == 'NQ':
        fs = [(p, None) for p in [UP + '/NQ_2018_1min_continuous.csv', AT + '/915edf9f-NQ_2019_1min_continuous_1.csv',
                                  AT + '/80d6b23d-NQ_2020_1min_continuous_1.csv', AT + '/09be1ae5-NQ_2021_1min_continuous_1.csv']
              + sorted(glob.glob(UP + '/NQ_202[2-5]_1min_continuous.csv'))]
        for p in sorted(glob.glob(UP + '/Downloads/nq[hmuz][12][0-9]_intraday-1min_*.csv')):   # contract files fill the continuous files' late-December gaps and 2026
            fs.append((p, os.path.basename(p)[:5].upper()))
        fs.append((RAW + '/NQ_Sep2026_to_date_1min_continuous.csv', None))
        return fs
    if mkt == 'ES':
        fs = [(p, os.path.basename(p)[:5].upper()) for p in sorted(glob.glob(UP + '/ES_1min_2018-2022/ES*.csv'))]
        fs.append((UP + '/ES_2023_2026_1min_continuous.csv', None))
        fs.append((RAW + '/ES_Sep2026_to_date_1min_continuous.csv', None))
        return fs
    if mkt == 'ZN':
        return [(p, os.path.basename(p)[:5].upper()) for p in sorted(glob.glob(UP + '/ZN_1min_2018-2026/ZN*.csv'))]
    raise ValueError(mkt)

def load(mkt, rebuild=False):
    """front-by-volume 1-minute series: dict of arrays ts (minutes since 1970, ET), O H L C V, lab (contract), td (yyyymmdd)"""
    cp = f'{CACHE}/{mkt}_1m.npz'
    if os.path.exists(cp) and not rebuild:
        z = np.load(cp, allow_pickle=True)
        return {k: z[k] for k in z.files}
    parts = [_read_barchart(p, lab) for p, lab in _sources(mkt)]
    d = pd.concat(parts, ignore_index=True)
    d['t'] = d['t'] + pd.Timedelta(hours=1)                         # Chicago -> New York
    d = d.drop_duplicates(subset=['t', 'lab']).sort_values('t')
    # trading day: 18:00 ET opens the next day's session
    tt = d['t'] + pd.Timedelta(hours=6)
    d['td'] = (tt.dt.year * 10000 + tt.dt.month * 100 + tt.dt.day).astype(int)
    d = d[tt.dt.dayofweek < 5]                                       # drop stray Saturday-session rows
    # the contract with the most volume each day is that day's front (labelled continuous files count as one contract)
    vol = d.groupby(['td', 'lab'])['V'].sum().reset_index()
    nrow = d.groupby(['td', 'lab']).size().reset_index(name='n')
    vol = vol.merge(nrow, on=['td', 'lab'])
    vol['score'] = vol['V'] + vol['n'] * 1e-6                       # rows break ties where volume is missing
    front = vol.sort_values('score').groupby('td').tail(1)[['td', 'lab']]
    d = d.merge(front, on=['td', 'lab'])
    d = d.drop_duplicates(subset=['t']).sort_values('t')
    out = dict(ts=((d['t'] - EPOCH).dt.total_seconds() // 60).astype(np.int64).values,
               O=d['O'].values.astype(float), H=d['H'].values.astype(float), L=d['L'].values.astype(float),
               C=d['C'].values.astype(float), V=d['V'].values.astype(float), lab=d['lab'].values.astype(str),
               td=d['td'].values.astype(np.int64))
    # per contract daily close (all contracts, for within-contract daily returns)
    allc = pd.concat(parts, ignore_index=True)
    allc['t'] = allc['t'] + pd.Timedelta(hours=1)
    tt2 = allc['t'] + pd.Timedelta(hours=6)
    allc['td'] = (tt2.dt.year * 10000 + tt2.dt.month * 100 + tt2.dt.day).astype(int)
    last = allc.sort_values('t').groupby(['lab', 'td'])['C'].last().reset_index()
    out['cc_lab'] = last['lab'].values.astype(str); out['cc_td'] = last['td'].values.astype(np.int64); out['cc_C'] = last['C'].values
    np.savez(cp, **out)
    return out

def daily(m):
    """daily bars from a 1-minute series, with the within-contract return to the prior trading day"""
    d = pd.DataFrame({k: m[k] for k in ('ts', 'O', 'H', 'L', 'C', 'V', 'lab', 'td')})
    g = d.groupby('td')
    D = pd.DataFrame({'O': g['O'].first(), 'H': g['H'].max(), 'L': g['L'].min(), 'C': g['C'].last(), 'V': g['V'].sum(),
                      'lab': g['lab'].last(), 'n': g.size(), 'last': g['ts'].max() % 1440})
    cc = pd.DataFrame({'lab': m['cc_lab'], 'td': m['cc_td'], 'C': m['cc_C']}).set_index(['lab', 'td'])['C']
    tds = list(D.index); prevC = []
    for i, td in enumerate(tds):
        if i == 0:
            prevC.append(np.nan); continue
        p = tds[i - 1]
        prevC.append(cc.get((D['lab'].iloc[i], p), np.nan))
    D['prevC'] = prevC
    D['ret'] = D['C'] / D['prevC'] - 1
    D.index = pd.to_datetime(D.index.astype(str))
    return D

def daily_bc(mkt):
    """Barchart daily continuous 2009–2026 (NQ, ES, RTY): within-contract returns (roll days use the adjusted series)"""
    d = pd.read_csv(f'{RAW}/{mkt}_daily_continuous.csv', parse_dates=['Date']).set_index('Date')
    d['ret'] = d['AdjClose'].pct_change()
    return d

def vix_daily():
    a = pd.read_csv(f'{UP}/VIX3M_VIX9D_daily/VIX9D.csv', parse_dates=['Date']).set_index('Date')['Close'].rename('VIX9D')
    b = pd.read_csv(f'{UP}/VIX3M_VIX9D_daily/VIX3M.csv', parse_dates=['Date']).set_index('Date')['Close'].rename('VIX3M')
    return pd.concat([a, b], axis=1)

def bars(m, k):
    """k-minute bars (clock-aligned in ET) from a 1-minute series"""
    key = m['ts'] // k
    st = np.r_[0, np.flatnonzero(np.diff(key)) + 1]
    en = np.r_[st[1:] - 1, len(key) - 1]
    return dict(ts=key[st] * k, O=m['O'][st], H=np.maximum.reduceat(m['H'], st), L=np.minimum.reduceat(m['L'], st),
                C=m['C'][en], V=np.add.reduceat(m['V'], st), td=m['td'][st], lab=m['lab'][st])
