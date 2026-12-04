"""A. Rikugan blend: event-day range coefficients (Dec 2026).
x = window range / R0, R0 = prior VIX9D / 100 / sqrt(252) x the 18:00 open (c = 1). c = median x.
Windows: session 18:00-16:59; pre-release (18:00 to release-1); release +30 / +60 min; post-release to 16:59.
Event c against the same window on days with no model event; fitted 2018-24, scored on 2025-26 (MALE, share >= c).
RTY / YM: session only, from daily bars."""
import os
import numpy as np, pandas as pd, lib, hydra, eco_cal
from s_rik_c import prior_vix
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)

X = pd.read_pickle('cache/eco_feats.pkl')
F = eco_cal.calendar(X.day.unique())
X = X.join(F, on='day')
X['per'] = hydra.period(X.day)
X = X[X.mk.isin(['NQ', 'ES']) & np.isfinite(X.R0)]
ANC = {'NFP': '0830', 'CPI': '0830', 'PPI': '0830', 'FOMC': '1400'}
KINDS = ['NFP', 'CPI', 'PPI', 'FOMC', 'FOMC_d1', 'FOMC_next', 'NFPwk']


def winx(d, an):
    """window ranges in R0 for anchor an"""
    g = d[d.an == an]
    return pd.DataFrame({'mk': g.mk, 'day': g.day, 'per': g.per, 'kind': g.kind, 'v9': g.v9, 'v3': g.v3,
                         'sess': (g.H - g.L) / g.R0, 'pre': (g.preH - g.preL) / g.R0,
                         'w30': g.rng30 / g.R0, 'w60': g.rng60 / g.R0, 'post': (g.postH - g.postL) / g.R0})


rows = []
for kind in KINDS:
    an = ANC.get(kind, '0830')
    W = winx(X, an)
    for mk in ('NQ', 'ES'):
        for w in ('sess', 'pre', 'w30', 'w60', 'post'):
            ev = W[(W.mk == mk) & (W.kind == kind)]
            nb = W[(W.mk == mk) & (W.kind == 'none')]
            if kind not in ANC and w != 'sess':
                continue
            cf = ev[ev.per == 'fish'][w].median(); cb = nb[nb.per == 'fish'][w].median()
            ct = ev[ev.per == 'test'][w].median(); cbt = nb[nb.per == 'test'][w].median()
            t = ev[ev.per == 'test'][w].dropna()
            male_ev = np.mean(abs(np.log(t / cf))); male_b = np.mean(abs(np.log(t / cb)))
            # Mann-Whitney style: share of event days above the non-event median (fish), cluster-robust vs 0.5
            hf = hydra.rate((ev[ev.per == 'fish'][w] > cb).astype(float), ev[ev.per == 'fish'].day)
            ht = hydra.rate((t > cb).astype(float), ev[ev.per == 'test'].day)
            rows.append(dict(kind=kind, mk=mk, win=w, n_f=len(ev[ev.per == 'fish']), n_t=len(t), c_ev=cf, c_none=cb,
                             ratio=cf / cb, ratio_t=ct / cbt, above_f=hf['r'], p_f=hf['p'], above_t=ht['r'], p_t=ht['p'],
                             male_ev=male_ev, male_base=male_b, ge_t=(t >= cf).mean()))
A = pd.DataFrame(rows)
print('=== event c (median range / R0, c=1) vs no-event days; ratio fish / test; share of event days above the no-event median ===')
print(A.round(3).to_string(index=False))

# session c in Rikugan units: event c / base c (all days), to be used as a multiplier on Rikugan's per-market c
print('\n=== session multiplier on Rikugan c: median(session x on event days) / median(session x on all days), fish and test ===')
W = winx(X, '0830')
out = []
for kind in KINDS + ['none']:
    for mk in ('NQ', 'ES'):
        e = W[(W.mk == mk) & (W.kind == kind)]; a = W[W.mk == mk]
        mf = e[e.per == 'fish'].sess.median() / a[a.per == 'fish'].sess.median()
        mt = e[e.per == 'test'].sess.median() / a[a.per == 'test'].sess.median()
        out.append(dict(kind=kind, mk=mk, mult_f=mf, mult_t=mt, n_f=(e.per == 'fish').sum(), n_t=(e.per == 'test').sum()))
print(pd.DataFrame(out).pivot(index='kind', columns='mk').round(3).to_string())

# daily markets: RTY / YM session x on event days
print('\n=== daily RTY / YM (and NQ / ES daily for reference): session multiplier on event days ===')
F2 = None
res = []
for mk in ('NQ', 'ES', 'RTY', 'YM'):
    if mk == 'YM':
        r = pd.read_csv(os.path.join(lib.UP, 'YM_daily_2016-2026', 'YM_continuous.csv'), parse_dates=['Date']).set_index('Date')
    else:
        r = pd.read_csv(f'{lib.RAW}/{mk}_daily_continuous.csv', parse_dates=['Date']).set_index('Date')
    r = r[(r.High > r.Low) & (r.Volume > 5000) & (r.index >= '2018-01-01') & (r.index <= '2026-10-31')]
    r = r[r.index.dayofweek < 5]
    d = pd.DataFrame({'x': (r.High - r.Low) / r.Open})
    d['v9'] = prior_vix(d.index); d = d.dropna()
    d['x'] = d.x / (d.v9 / 100 / np.sqrt(252))
    Fd = eco_cal.calendar(d.index)
    d = d.join(Fd[['kind']]); d['per'] = hydra.period(d.index)
    for kind in KINDS:
        e = d[d.kind == kind]
        mf = e[e.per == 'fish'].x.median() / d[d.per == 'fish'].x.median()
        mt = e[e.per == 'test'].x.median() / d[d.per == 'test'].x.median()
        res.append(dict(mk=mk, kind=kind, mult_f=mf, mult_t=mt, n=len(e)))
print(pd.DataFrame(res).pivot(index='kind', columns='mk', values=['mult_f', 'mult_t']).round(3).to_string())

# does the event uplift depend on the VIX9D regime? (pre-release implied already pricing the event)
print('\n=== event / no-event session ratio by prior VIX9D regime (2018-26 pooled, NQ+ES) ===')
W['hv'] = np.where(W.v9 >= 20, 'VIX9D>=20', 'VIX9D<20')
W['inv'] = np.where(W.v9 >= W.v3, 'inverted', 'contango')
for reg in ('hv', 'inv'):
    t = W.groupby(['kind', reg]).sess.median().unstack()
    t = t.div(t.loc['none'])
    n = W.groupby(['kind', reg]).size().unstack()
    print(pd.concat([t.round(3), n.add_prefix('n ')], axis=1).to_string())
A.to_pickle('cache/eco_A.pkl')
