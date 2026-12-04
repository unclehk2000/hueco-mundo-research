"""F. Event multipliers on Rikugan's c, pooled NQ+ES, with day-block bootstrap CI (fish) and the 2025-26 score."""
import numpy as np, pandas as pd, hydra, eco_cal
CB = {'NQ': 1.55, 'ES': 1.12}
X = pd.read_pickle('cache/eco_feats.pkl')
X = X[(X.an == '0830') & X.mk.isin(['NQ', 'ES']) & np.isfinite(X.R0)].copy()
F = eco_cal.calendar(X.day.unique()); X = X.join(F, on='day'); X['per'] = hydra.period(X.day)
X['x'] = (X.H - X.L) / (X.mk.map(CB) * X.R0)          # session range in Rikugan R (median ~1 on all days)
rng = np.random.default_rng(7)
print(f"{'event':10s} {'mult fish':>9s} {'95% CI':>14s} {'mult test':>9s}  test: >=R base / event   MALE base / event  n test")
for ev in ('NFP', 'CPI', 'PPI', 'FOMC', 'FOMC_d1', 'FOMC_next', 'NFPwk'):
    f = X[X.per == 'fish']; t = X[X.per == 'test']
    def mult(d):
        return np.exp(np.mean([np.log(d[(d.mk == m) & (d.kind == ev)].x.median() / d[d.mk == m].x.median()) for m in ('NQ', 'ES')]))
    mf = mult(f); mt = mult(t)
    days = f.day.unique(); bs = []
    for _ in range(400):
        pick = pd.Index(rng.choice(days, len(days)))
        cnt = pick.value_counts()
        b = f.set_index('day').loc[cnt.index].reset_index()
        b = b.loc[b.index.repeat(b.day.map(cnt).values)] if False else b
        w = f[f.day.isin(cnt.index)].copy(); w['w'] = w.day.map(cnt)
        w = w.loc[w.index.repeat(w.w)]
        bs.append(mult(w))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    e = t[t.kind == ev]
    base_ge = (e.x >= 1).mean(); ev_ge = (e.x >= mf).mean()
    male_b = np.mean(np.abs(np.log(e.x))); male_e = np.mean(np.abs(np.log(e.x / mf)))
    print(f'{ev:10s} {mf:9.3f} {lo:6.3f}-{hi:6.3f} {mt:9.3f}   {base_ge*100:5.1f}% / {ev_ge*100:5.1f}%        {male_b:.3f} / {male_e:.3f}   {len(e)}')
