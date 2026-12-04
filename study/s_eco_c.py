"""C. Release surprise x pre-release VIX9D regime -> release-day delivery (Dec 2026).
Surprise: consensus (ForexFactory first prints 2018-2025, TradingView 2026; NFP 2026 is TradingView's latest vintage)
and market-implied (ZN's log return in the first 5 minutes after the release, standardised by its 2018-24 sd per event).
NFP z = (actual - forecast) / trailing robust scale of the previous 24 surprises (1.4826 x MAD); core CPI z = surprise / 0.1.
Regimes: VIX9D prior close >= 20; VIX9D above its trailing one-year median; VIX9D >= VIX3M (inverted).
Outcomes (NQ, ES): session range in Rikugan R, post-release range / R0, post-release return / R0, continuation.
OLS with day-clustered SEs, fitted 2018-24; the same model re-fitted on 2025-26 for the sign check."""
import numpy as np, pandas as pd, hydra, eco_cal
import statsmodels.formula.api as smf
pd.set_option('display.width', 250)
CB = {'NQ': 1.55, 'ES': 1.12}

X = pd.read_pickle('cache/eco_feats.pkl')
F = eco_cal.calendar(X.day.unique())
X = X.join(F, on='day')
X['per'] = hydra.period(X.day)
V = X[X.mk == 'NQ'].drop_duplicates('day').set_index('day')[['v9', 'v3']]
med = pd.Series(V.v9.values, index=V.index).rolling(252, min_periods=120).median().shift(1)

# consensus surprises
C = pd.read_csv('data/consensus.csv', parse_dates=['date'])
n = C[C.ind == 'NFP'].sort_values('date').copy()
mad = n.surp.rolling(24, min_periods=6).apply(lambda s: np.median(np.abs(s - np.median(s))), raw=True).shift(1) * 1.4826
mad = mad.fillna(1.4826 * np.median(np.abs(n.surp[:24] - n.surp[:24].median())))
n['z'] = (n.surp / mad).clip(-4, 4)
c = C[C.ind == 'CCPI'].copy(); c['z'] = c.surp / 0.1
h = C[C.ind == 'CPI'].set_index('date').surp.rename('hz') / 0.1
c = c.join(h, on='date')
u = C[C.ind == 'UR'].set_index('date').surp.rename('urz') / 0.1
n = n.join(u, on='date')
Z = pd.concat([n.assign(ev='NFP')[['date', 'ev', 'z', 'surp', 'vintage', 'urz']], c.assign(ev='CPI')[['date', 'ev', 'z', 'surp', 'vintage', 'hz']]])
Z = Z.rename(columns={'date': 'day'})

# ZN market-implied surprise (first 5 minutes; FOMC: 14:00-14:05 and the press conference 14:30-15:00)
zn = X[X.mk == 'ZN'].copy()
zq = pd.concat([zn[(zn.an == '0830')][['day', 'r5']].assign(ev_an='0830'),
                zn[(zn.an == '1400')][['day', 'r5', 'r30']].assign(ev_an='1400')])

rows = []
for ev, an in (('NFP', '0830'), ('CPI', '0830'), ('PPI', '0830'), ('FOMC', '1400')):
    e = X[(X.kind == ev) & (X.an == an) & X.mk.isin(['NQ', 'ES'])].copy()
    zz = zn[(zn.an == an)].set_index('day')[['r5', 'r30']].rename(columns={'r5': 'zn5', 'r30': 'zn30'})
    e = e.join(zz, on='day')
    sd = e[e.per == 'fish'].drop_duplicates('day').zn5.std()
    e['zz'] = e.zn5 / sd
    e = e.merge(Z[Z.ev == ev].drop(columns='ev'), on='day', how='left')
    e['ev'] = ev
    rows.append(e)
E = pd.concat(rows, ignore_index=True)
E['cb'] = E.mk.map(CB)
E['R'] = E.cb * E.R0
E['lsess'] = np.log((E.H - E.L) / E.R)
E['lpost'] = np.log((E.postH - E.postL) / E.R)
E['ret'] = (E.C - E.P0) / E.R                       # post-release return in R
E['hv'] = (E.v9 >= 20).astype(int)
E['hvr'] = (E.v9 >= E.day.map(med)).astype(int)
E['inv'] = (E.v9 >= E.v3).astype(int)
E['az'] = E.z.abs(); E['azz'] = E.zz.abs()
E['es'] = (E.mk == 'ES').astype(int)
E = E[np.isfinite(E.lsess)]
print('events (NQ+ES rows) by event and period'); print(E.groupby(['ev', 'per']).size().unstack())
print('\ncorrelation of consensus z with ZN 5-minute z (one row per event day):')
for ev in ('NFP', 'CPI'):
    d = E[(E.ev == ev) & (E.mk == 'NQ')].dropna(subset=['z', 'zz'])
    print(f'  {ev}: rho {np.corrcoef(d.z, d.zz)[0,1]:+.2f} (n {len(d)}); fish {np.corrcoef(d[d.per=="fish"].z, d[d.per=="fish"].zz)[0,1]:+.2f}, test {np.corrcoef(d[d.per=="test"].z, d[d.per=="test"].zz)[0,1]:+.2f}')


def fit(formula, d):
    import re
    tok = set(re.findall(r'[A-Za-z_][A-Za-z_0-9]*', formula))
    d = d.dropna(subset=[t for t in ('az', 'azz', 'z', 'zz', 'lsess', 'lpost', 'ret') if t in tok])
    if len(d) < 20:
        return None
    return smf.ols(formula, d).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d.day)[0]})


def show(tag, formula, d, terms):
    out = []
    for per in ('fish', 'test'):
        r = fit(formula, d[d.per == per])
        if r is None:
            out.append('n/a'); continue
        out.append('  '.join(f"{t} {r.params.get(t, np.nan):+.3f} (p {r.pvalues.get(t, np.nan):.3f})" for t in terms) + f"  n {int(r.nobs)}")
    print(f'{tag:58s} FISH {out[0]}\n{"":58s} TEST {out[1]}')


print('\n=== C1. range: log(session range / Rikugan R) and log(post-release range / R) on |surprise|, regime, interaction ===')
for ev in ('NFP', 'CPI', 'PPI', 'FOMC'):
    d = E[E.ev == ev]
    for y in ('lsess', 'lpost'):
        if ev in ('NFP', 'CPI'):
            show(f'{ev} {y} ~ |consensus z| * VIX9D>=20', f'{y} ~ az * hv + es', d, ['az', 'hv', 'az:hv'])
        show(f'{ev} {y} ~ |ZN z| * VIX9D>=20', f'{y} ~ azz * hv + es', d, ['azz', 'hv', 'azz:hv'])
        show(f'{ev} {y} ~ |ZN z| * inverted', f'{y} ~ azz * inv + es', d, ['azz', 'inv', 'azz:inv'])
        show(f'{ev} {y} ~ VIX9D above 1y median', f'{y} ~ hvr + es', d, ['hvr'])

print('\n=== C2. direction: post-release return in R on signed surprise, by regime ===')
for ev in ('NFP', 'CPI'):
    d = E[E.ev == ev]
    show(f'{ev} ret ~ consensus z * VIX9D>=20', 'ret ~ z * hv + es', d, ['z', 'hv', 'z:hv'])
    show(f'{ev} ret ~ consensus z (by year block: 2018-21 vs 2022-26)', 'ret ~ z * I(day.dt.year >= 2022) + es', d,
         ['z', 'z:I(day.dt.year >= 2022)[T.True]'])
for ev in ('NFP', 'CPI', 'PPI', 'FOMC'):
    d = E[E.ev == ev]
    show(f'{ev} ret ~ ZN z * VIX9D>=20', 'ret ~ zz * hv + es', d, ['zz', 'hv', 'zz:hv'])

print('\n=== C3. surprise-free: event-day session range in R by regime (median, NQ+ES), fish / test ===')
for reg in ('hv', 'hvr', 'inv'):
    t = E.groupby(['ev', reg, 'per']).lsess.median().apply(np.exp).unstack(['per'])
    t['n'] = E.groupby(['ev', reg]).size()
    print(f'-- {reg}'); print(t.round(3).to_string())
# same split on no-event days for reference
nb = X[(X.kind == 'none') & (X.an == '0830') & X.mk.isin(['NQ', 'ES'])].copy()
nb['ls'] = (nb.H - nb.L) / (nb.mk.map(CB) * nb.R0)
nb['hv'] = (nb.v9 >= 20).astype(int); nb['inv'] = (nb.v9 >= nb.v3).astype(int); nb['hvr'] = (nb.v9 >= nb.day.map(med)).astype(int)
for reg in ('hv', 'hvr', 'inv'):
    print(f'no-event days by {reg}:', nb.groupby([reg, 'per']).ls.median().unstack().round(3).to_dict('index'))

# |surprise| terciles: session range in R
print('\n=== session range in R by |consensus z| tercile and VIX9D regime (pooled 2018-26, NQ+ES) ===')
for ev in ('NFP', 'CPI'):
    d = E[(E.ev == ev)].dropna(subset=['az']).copy()
    d['q'] = pd.qcut(d.az.rank(method='first'), 3, labels=['small', 'mid', 'large'])
    t = d.groupby(['q', 'hv'], observed=True).lsess.agg(['median', 'size']); t['median'] = np.exp(t['median'])
    print(f'-- {ev}'); print(t.round(3).unstack().to_string())
E.to_pickle('cache/eco_E.pkl')

print('\n=== C4. does the event uplift change with the regime? all days, log(session range / R) ~ event * regime (NQ+ES, day clusters) ===')
A = X[(X.an == '0830') & X.mk.isin(['NQ', 'ES'])].copy()
A['lsess'] = np.log((A.H - A.L) / (A.mk.map(CB) * A.R0))
A = A[np.isfinite(A.lsess)]
A['hv'] = (A.v9 >= 20).astype(int); A['inv'] = (A.v9 >= A.v3).astype(int); A['hvr'] = (A.v9 >= A.day.map(med)).astype(int)
A['es'] = (A.mk == 'ES').astype(int)
for ev in ('NFP', 'CPI', 'PPI', 'FOMC', 'FOMC_d1', 'FOMC_next'):
    d = A[A.kind.isin([ev, 'none'])].copy(); d['e'] = (d.kind == ev).astype(int)
    for reg in ('hv', 'inv', 'hvr'):
        res = []
        for per in ('fish', 'test'):
            g = d[d.per == per]
            r = smf.ols(f'lsess ~ e * {reg} + es', g).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(g.day)[0]})
            res.append((r.params['e'], r.pvalues['e'], r.params[f'e:{reg}'], r.pvalues[f'e:{reg}'], int(g.e.sum() / 2), int((g.e * g[reg]).sum() / 2)))
        f, t = res
        print(f'{ev:9s} {reg:3s}  event fish {f[0]:+.3f} (p {f[1]:.3f})  event x regime fish {f[2]:+.3f} (p {f[3]:.3f}) [events {f[4]}, in regime {f[5]}]'
              f'   | test event {t[0]:+.3f} (p {t[1]:.3f}) x regime {t[2]:+.3f} (p {t[3]:.3f}) [events {t[4]}, in regime {t[5]}]')
