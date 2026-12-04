"""Rikugan constants per market (1 Dec 2026).
c = median of the session range / VIX9D's implied one-session move, x = ((H - L) / O) / (VIX9D_prev / 100 / sqrt(252)).
NQ, ES: 1-minute full sessions (18:00-17:00 ET) from the panel. RTY, YM: Barchart daily continuous (full session).
Fit 2018-24, score once on 2025-26. Daily markets also reported for 2013-17 (VIX9D starts Oct 2013)."""
import os
import numpy as np, pandas as pd, lib, hydra
pd.set_option('display.width', 220)
V = lib.vix_daily()['VIX9D'].dropna()
V = V[V > 0]

def prior_vix(idx):
    s = pd.DataFrame({'d': idx}).sort_values('d')
    v = V.reset_index().rename(columns={'Date': 'vd', 'VIX9D': 'v9'}).sort_values('vd')
    m = pd.merge_asof(s, v, left_on='d', right_on='vd', allow_exact_matches=False, direction='backward')
    m = m[(m.d - m.vd).dt.days <= 5]
    return m.set_index('d')['v9']

def frame(mk):
    if mk in ('NQ', 'ES'):
        P = pd.read_pickle('cache/panel.pkl')
        d = pd.DataFrame({'rng': P[f'{mk}_rng'], 'O': P[f'{mk}_O']}).dropna()
        src = '1-minute'
    else:
        if mk == 'YM':
            r = pd.read_csv(os.path.join(lib.UP, 'YM_daily_2016-2026', 'YM_continuous.csv'), parse_dates=['Date']).set_index('Date')
        else:
            r = pd.read_csv(f'{lib.RAW}/{mk}_daily_continuous.csv', parse_dates=['Date']).set_index('Date')
        r = r[(r.High > r.Low) & (r.Volume > 5000)]
        d = pd.DataFrame({'rng': (r.High - r.Low) / r.Open, 'O': r.Open})
        src = 'daily'
    d = d[d.index.dayofweek < 5]
    d['v9'] = prior_vix(d.index)
    d = d.dropna()
    d['m'] = d.v9 / 100 / np.sqrt(252)
    d['x'] = d.rng / d.m
    d['per'] = np.where(d.index < '2018-01-01', 'pre', np.where(d.index < '2025-01-01', 'fish', 'test'))
    d['mk'] = mk; d['src'] = src
    return d

D = {mk: frame(mk) for mk in ('NQ', 'ES', 'RTY', 'YM')}
# the daily source against the 1-minute sessions, same days (is a Barchart daily bar the full 18:00-17:00 session?)
P = pd.read_pickle('cache/panel.pkl')
for mk in ('NQ', 'ES'):
    b = pd.read_csv(f'{lib.RAW}/{mk}_daily_continuous.csv', parse_dates=['Date']).set_index('Date')
    br = ((b.High - b.Low) / b.Open).rename('bc')
    j = pd.concat([P[f'{mk}_rng'].rename('m1'), br], axis=1).dropna()
    j = j[j.index >= '2018-01-01']
    print(f'{mk}: Barchart daily range / 1-minute session range, median {np.median(j.bc / j.m1):.3f}, within 2%: {(abs(j.bc / j.m1 - 1) < .02).mean()*100:.0f}% of {len(j)} days')

Q = [0.10, 0.25, 0.50, 0.75, 0.90]
rows = []
for mk, d in D.items():
    for p in ('pre', 'fish', 'test'):
        g = d[d.per == p]
        if len(g) < 50: continue
        q = g.x.quantile(Q).values
        rows.append(dict(mk=mk, per=p, n=len(g), c=q[2], p10=q[0] / q[2], p25=q[1] / q[2], p75=q[3] / q[2], p90=q[4] / q[2],
                         start=g.index.min().date(), end=g.index.max().date()))
T = pd.DataFrame(rows)
print('\n=== c (median x) and band multiples (quantile / median) ===')
print(T.round(3).to_string(index=False))

print('\n=== scored on 2025-26 with each c: share of sessions with range >= R (target 50%), mean abs log error, p25 / p75 / p90 coverage ===')
cfit = {r.mk: r.c for r in T[T.per == 'fish'].itertuples()}
for mk, d in D.items():
    t = d[d.per == 'test']; f = d[d.per == 'fish']
    for lab, c in (('own fit', cfit[mk]), ('flat 1.13', 1.13), ('old', {'NQ': 1.54, 'ES': 1.13, 'RTY': 1.72, 'YM': 1.13}[mk])):
        R = c * t.m
        ge = (t.x >= c).mean(); male = np.mean(abs(np.log(t.x / c)))
        cov = [(t.x >= c * k).mean() for k in (0.77, 1.31, 1.64)]
        print(f'{mk:3s} {lab:9s} c {c:.3f}: range >= R {ge*100:5.1f}%  MALE {male:.3f}  beyond 0.77R {cov[0]*100:.0f}%  1.31R {cov[1]*100:.0f}%  1.64R {cov[2]*100:.0f}%')

print('\n=== c by calendar year ===')
Y = pd.concat(D.values())
Y['yr'] = Y.index.year
print(Y.groupby(['yr', 'mk']).x.median().unstack().round(2).to_string())

print('\n=== c by VIX9D level (2018-26) ===')
Y2 = Y[Y.per != 'pre'].copy()
Y2['vb'] = pd.cut(Y2.v9, [0, 12, 15, 18, 22, 28, 200], labels=['<12', '12-15', '15-18', '18-22', '22-28', '28+'])
print(Y2.groupby(['vb', 'mk'], observed=True).x.median().unstack().round(2).to_string())
print(Y2.groupby(['vb', 'mk'], observed=True).x.size().unstack().to_string())

print('\n=== c by weekday (2018-26) ===')
Y2['wd'] = Y2.index.dayofweek.map({0: 'Mon', 1: 'Tue', 2: 'Wed', 3: 'Thu', 4: 'Fri'})
print(Y2.groupby(['wd', 'mk']).x.median().unstack().round(2).reindex(['Mon', 'Tue', 'Wed', 'Thu', 'Fri']).to_string())

print('\n=== power model: log(range) = a + b log(move), fit 2018-24 (median regression via quantile 0.5), scored 2025-26 ===')
import statsmodels.formula.api as smf
for mk, d in D.items():
    f = d[d.per == 'fish'].copy(); t = d[d.per == 'test'].copy()
    f['ly'] = np.log(f.rng); f['lm'] = np.log(f.m); t['ly'] = np.log(t.rng); t['lm'] = np.log(t.m)
    r = smf.quantreg('ly ~ lm', f).fit(q=0.5)
    a, b = r.params['Intercept'], r.params['lm']
    pred = a + b * t.lm
    male_pow = np.mean(abs(t.ly - pred)); male_c = np.mean(abs(np.log(t.x / cfit[mk])))
    ge = (t.ly >= pred).mean()
    lo, hi = r.conf_int().loc['lm']
    print(f'{mk}: b {b:.3f} (95% {lo:.3f}-{hi:.3f}); test MALE power {male_pow:.4f} vs fixed c {male_c:.4f} (gain {(1 - male_pow / male_c)*100:+.1f}%), range >= forecast {ge*100:.1f}%')
