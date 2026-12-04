"""E. Release-window bands in Rikugan R and event-day "next band" odds (Dec 2026).
1. Release window (first 30 / 60 minutes) and post-release range (to 16:59) in Rikugan R (R = c x R0, NQ 1.55, ES 1.12):
   quantiles p25 / p50 / p75 / p90 fitted 2018-24; coverage of those bands on 2025-26.
2. Odds the session's range reaches the next Rikugan band by 17:00, from the band already reached at the minute before
   the release, on event days against the same minute on no-event days."""
import numpy as np, pandas as pd, hydra, eco_cal
pd.set_option('display.width', 250)
CB = {'NQ': 1.55, 'ES': 1.12}
BND = np.array([0.61, 0.77, 1.00, 1.31, 1.64])

X = pd.read_pickle('cache/eco_feats.pkl')
F = eco_cal.calendar(X.day.unique())
X = X.join(F, on='day')
X['per'] = hydra.period(X.day)
X = X[X.mk.isin(['NQ', 'ES']) & np.isfinite(X.R0)].copy()
X['R'] = X.mk.map(CB) * X.R0
Q = [0.25, 0.5, 0.75, 0.9]
print('=== 1. release-window and post-release ranges in Rikugan R: fish quantiles, test coverage (target 75 / 50 / 25 / 10% beyond) ===')
rows = []
for ev, an in (('NFP', '0830'), ('CPI', '0830'), ('PPI', '0830'), ('FOMC', '1400'), ('FOMC', '1430'), ('none', '0830'), ('none', '1400')):
    g = X[(X.kind == ev) & (X.an == an)]
    for w, col in (('w30', g.rng30 / g.R), ('w60', g.rng60 / g.R), ('post', (g.postH - g.postL) / g.R)):
        f = col[g.per == 'fish'].dropna(); t = col[g.per == 'test'].dropna()
        q = f.quantile(Q).values
        cov = [(t >= v).mean() for v in q]
        rows.append(dict(ev=ev, an=an, win=w, n_f=len(f), n_t=len(t), p25=q[0], p50=q[1], p75=q[2], p90=q[3],
                         t_p50=t.median(), beyond25=cov[0], beyond50=cov[1], beyond75=cov[2], beyond90=cov[3]))
print(pd.DataFrame(rows).round(3).to_string(index=False))

print('\n=== 2. reaching the next band by 17:00, from the band reached at the minute before the release ===')
rows = []
for ev, an in (('NFP', '0830'), ('CPI', '0830'), ('PPI', '0830'), ('FOMC', '1400')):
    for kind in (ev, 'none'):
        g = X[(X.kind == kind) & (X.an == an)].copy()
        used = (g.preH - g.preL) / g.R
        fin = (g.H - g.L) / g.R
        bi = np.searchsorted(BND, used.values, side='right') - 1          # index of the band reached (-1: under 0.61R)
        for b in range(-1, 4):
            nxt = BND[b + 1]
            m = bi == b
            for per in ('fish', 'test'):
                mm = m & (g.per == per).values
                if mm.sum() < 5:
                    continue
                rows.append(dict(ev=ev, kind='event' if kind == ev else 'no-event', reached=('<0.61' if b < 0 else f'{BND[b]:.2f}'),
                                 nxt=nxt, per=per, n=int(mm.sum()), odds=(fin.values[mm] >= nxt).mean(),
                                 odds_100=(fin.values[mm] >= 1.0).mean(), odds_131=(fin.values[mm] >= 1.31).mean()))
T = pd.DataFrame(rows)
w = T.pivot_table(index=['ev', 'reached'], columns=['kind', 'per'], values=['odds', 'n'])
print(w.round(3).to_string())
# pooled check: event minus no-event odds, with day clusters, by period
print('\n=== event minus no-event, reaching the next band (pooled over bands, weights = event mix) ===')
for ev, an in (('NFP', '0830'), ('CPI', '0830'), ('PPI', '0830'), ('FOMC', '1400')):
    g = X[X.kind.isin([ev, 'none']) & (X.an == an)].copy()
    used = (g.preH - g.preL) / g.R; fin = (g.H - g.L) / g.R
    bi = np.searchsorted(BND, used.values, side='right') - 1
    g['hit'] = np.where(bi < 4, (fin.values >= BND[np.minimum(bi + 1, 4)]), np.nan)
    g['bi'] = bi
    g = g[g.bi < 4]
    # baseline odds by band (no-event, same period) -> excess for each event day
    out = []
    for per in ('fish', 'test'):
        q = g[g.per == per]
        base = q[q.kind == 'none'].groupby('bi').hit.mean()
        e = q[q.kind == ev].copy(); e['x'] = e.hit - e.bi.map(base)
        r = hydra.rate(e.x, e.day, null=0)
        out.append(r)
    v = hydra.verdict(dict(d=out[0]['r'], p=out[0]['p']), dict(d=out[1]['r'], p=out[1]['p']))
    print(f"{ev:4s} excess fish {out[0]['r']*100:+5.1f}pt (p {out[0]['p']:.3f}, n {out[0]['n']})  test {out[1]['r']*100:+5.1f}pt (p {out[1]['p']:.3f}, n {out[1]['n']})  -> {v}")
