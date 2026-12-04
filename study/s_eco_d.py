"""D. Fibonacci clock after the release (Dec 2026).
k = 1, 2, 3, 5, 8, 13, 21, 34, 55, 89 minutes after the release (08:30; FOMC 14:00 and 14:30).
r_k = return from the minute before the release to minute k (in R0); rest_k = minute k to 16:59.
1. continuation slope: rest_k = a + b r_k (day clusters); sign agreement of rest_k with r_k.
2. the counter extreme: with r_k up, the post-release low was already in by minute k (r_k down: the high).
3. share of the post-release range done by minute k.
Event days against no-event days at the same minute; fitted 2018-24, scored on 2025-26; NQ+ES pooled, ZN reported."""
import numpy as np, pandas as pd, hydra, eco_cal
import statsmodels.formula.api as smf
pd.set_option('display.width', 250)
FIB = [1, 2, 3, 5, 8, 13, 21, 34, 55, 89]

X = pd.read_pickle('cache/eco_feats.pkl')
F = eco_cal.calendar(X.day.unique())
X = X.join(F, on='day')
X['per'] = hydra.period(X.day)
X['hv'] = (X.v9 >= 20).astype(int)
SC = {'NQ': 'R0', 'ES': 'R0'}


def prep(d):
    d = d.copy()
    # scale: R0 for NQ / ES; ZN has no implied vol here, use its 20-day median session range
    for k in FIB:
        d[f'x{k}'] = np.expm1(d[f'r{k}']) * d.P0 / d.R0
        d[f'y{k}'] = (np.exp(d[f'rest{k}']) - 1) * np.exp(d[f'r{k}']) * d.P0 / d.R0
    d['post'] = (d.postH - d.postL) / d.R0
    return d


def slope(d, k):
    d = d.dropna(subset=[f'x{k}', f'y{k}'])
    d = d[np.isfinite(d[f'x{k}']) & np.isfinite(d[f'y{k}'])]
    if len(d) < 15:
        return np.nan, np.nan, len(d)
    r = smf.ols(f'y{k} ~ x{k}', d).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(d.day)[0]})
    return r.params[f'x{k}'], r.pvalues[f'x{k}'], len(d)


EVS = (('NFP', '0830'), ('CPI', '0830'), ('PPI', '0830'), ('FOMC', '1400'), ('FOMC', '1430'))
rows = []
for mkset in (('NQ', 'ES'), ('ZN',)):
    D = X[X.mk.isin(mkset)]
    if mkset == ('ZN',):
        # ZN: scale by the 20-day median session range (no implied vol in this study)
        D = D.copy()
        rr = D[D.an == '0830'].set_index('day').eval('H - L').rolling(20, min_periods=10).median().shift(1)
        D['R0'] = D.day.map(rr)
    D = prep(D[np.isfinite(D.R0)])
    for ev, an in EVS + (('none', '0830'), ('none', '1400'), ('none', '1430')):
        g = D[(D.kind == ev) & (D.an == an)]
        for per in ('fish', 'test'):
            q = g[g.per == per]
            for k in FIB:
                b, p, n = slope(q, k)
                xs, ys = np.sign(q[f'x{k}']), np.sign(q[f'y{k}'])
                ok = (xs != 0) & (ys != 0)
                agree = hydra.rate((xs[ok] == ys[ok]).astype(float), q.day[ok])
                up = q[f'x{k}'] > 0
                cx = np.where(up, q[f'loin{k}'], q[f'hiin{k}']).astype(float)
                share = (q[f'rng{k}'] / q.R0 / q.post).median()
                rows.append(dict(mk='+'.join(mkset), ev=ev, an=an, per=per, k=k, n=n, beta=b, p=p, agree=agree['r'], agree_p=agree['p'],
                                 counter_in=np.nanmean(cx), share=share, absx=q[f'x{k}'].abs().median()))
T = pd.DataFrame(rows)
T.to_pickle('cache/eco_D.pkl')
for mk in ('NQ+ES', 'ZN'):
    print(f'\n=================== {mk} ===================')
    for ev, an in EVS + (('none', '0830'), ('none', '1400'), ('none', '1430')):
        t = T[(T.mk == mk) & (T.ev == ev) & (T.an == an)]
        w = t.pivot(index='k', columns='per', values=['beta', 'p', 'agree', 'agree_p', 'counter_in', 'share', 'absx'])
        w.columns = [f'{a}_{b}' for a, b in w.columns]
        print(f'--- {ev} {an}  (n fish {t[t.per=="fish"].n.max()}, test {t[t.per=="test"].n.max()})')
        print(w[['beta_fish', 'p_fish', 'beta_test', 'p_test', 'agree_fish', 'agree_p_fish', 'agree_test', 'agree_p_test',
                 'counter_in_fish', 'counter_in_test', 'share_fish', 'share_test', 'absx_fish']].round(3).to_string())
