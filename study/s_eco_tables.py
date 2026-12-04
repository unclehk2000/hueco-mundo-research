"""Tables the upgraded models read (Dec 2026). All fitted on 2018-24 (NQ + ES pooled, in Rikugan R), scored on 2025-26.
1. release-window and post-release band quantiles (p25 / p50 / p75 / p90) per event, and FOMC pre-14:00 (V2)
2. next-band odds by band reached at the minute before the release, event vs no-event, 2018-26 pooled with n
3. counter extreme in by minute k and the first-k share, chart timeframes 1 / 2 / 3 / 5 minutes
4. N1 shrink: p = 0.5 + s (d_far / (d_near + d_far) - 0.5), session high / low, fitted 2018-24, Brier on 2025-26
5. D6: log(post range / R) = a + b |ZN 5-minute z|, fitted 2018-24, scored 2025-26 against the plain median"""
import numpy as np, pandas as pd, hydra, eco_cal, json
CB = {'NQ': 1.55, 'ES': 1.12}
BND = np.array([0.61, 0.77, 1.00, 1.31, 1.64])
X = pd.read_pickle('cache/eco_feats.pkl')
F = eco_cal.calendar(X.day.unique())
X = X.join(F, on='day'); X['per'] = hydra.period(X.day)
Z = X[X.mk == 'ZN']
X = X[X.mk.isin(['NQ', 'ES']) & np.isfinite(X.R0)].copy()
X['R'] = X.mk.map(CB) * X.R0
EV = {'NFP': '0830', 'CPI': '0830', 'PPI': '0830', 'FOMC': '1400'}
OUT = {}
Q = [0.25, 0.5, 0.75, 0.9]

def qcov(s_f, s_t):
    q = s_f.quantile(Q).values
    return [round(float(v), 3) for v in q], [round(float((s_t >= v).mean()), 3) for v in q], len(s_f), len(s_t)

print('=== 1. band quantiles in R (fish) and 2025-26 share beyond each (target 75 / 50 / 25 / 10) ===')
for ev, an in list(EV.items()) + [('FOMC', '1430')]:
    g = X[(X.kind == ev) & (X.an == an)]
    for w, col in (('win', g.rng30 / g.R), ('post', (g.postH - g.postL) / g.R)):
        q, cov, nf, nt = qcov(col[g.per == 'fish'].dropna(), col[g.per == 'test'].dropna())
        OUT[f'{ev}_{an}_{w}'] = q
        print(f'{ev:4s} {an} {w:4s} q {q}  test beyond {cov}  n {nf}/{nt}')
g = X[(X.kind == 'FOMC') & (X.an == '1400')]
pre = (g.preH - g.preL) / g.R
q, cov, nf, nt = qcov(pre[g.per == 'fish'], pre[g.per == 'test'])
OUT['FOMC_pre'] = q
nb = X[(X.kind == 'none') & (X.an == '1400')]
print(f'FOMC 18:00-13:59 q {q}  test beyond {cov}  n {nf}/{nt};  no-event median {((nb.preH - nb.preL) / nb.R).median():.3f}R')

print('\n=== 2. next band by 17:00 from the band reached at the minute before the release (2018-26 pooled) ===')
for ev in ('CPI', 'PPI', 'FOMC', 'NFP'):
    an = EV[ev]
    rows = []
    for kind in (ev, 'none'):
        g = X[(X.kind == kind) & (X.an == an)]
        used = ((g.preH - g.preL) / g.R).values; fin = ((g.H - g.L) / g.R).values
        bi = np.searchsorted(BND, used, side='right') - 1
        r = []
        for b in range(-1, 4):
            m = bi == b
            r.append((round(float((fin[m] >= BND[b + 1]).mean()), 3) if m.sum() else None, int(m.sum())))
        rows.append(r)
    OUT[f'odds_{ev}'] = rows
    print(ev, 'event', rows[0], '\n     normal', rows[1])

print('\n=== 3. counter extreme in by minute k, and the first-k share of the post-release range ===')
for ev, an in (('NFP', '0830'), ('CPI', '0830'), ('PPI', '0830'), ('FOMC', '1400'), ('none', '0830'), ('none', '1400')):
    g = X[(X.kind == ev) & (X.an == an)]
    row = {}
    for k in (1, 2, 3, 5):
        up = g[f'r{k}'] > 0
        cx = np.where(up, g[f'loin{k}'], g[f'hiin{k}']).astype(float)
        sh = (g[f'rng{k}'] / (g.postH - g.postL))
        row[k] = [round(float(np.nanmean(cx[g.per.values == p])), 3) for p in ('fish', 'test')] + \
                 [round(float(sh[g.per == p].median()), 3) for p in ('fish', 'test')]
    OUT[f'cx_{ev}_{an}'] = row
    print(ev, an, row)

print('\n=== 4. N1 shrink (session high / low) ===')
import s_eco_b as B
S = []
for an, evs in (('0830', ['NFP', 'CPI', 'PPI']), ('1400', ['FOMC'])):
    g = B.stack(B.X[B.X.mk.isin(['NQ', 'ES'])], an, 'sess').dropna(subset=['hit'])
    S.append(g[g.kind.isin(evs)])
S = pd.concat(S)
f = S[S.per == 'fish']; t = S[S.per == 'test']
s = float(((f.hit - 0.5) * (f.exp - 0.5)).sum() / ((f.exp - 0.5) ** 2).sum())
pt = 0.5 + s * (t.exp - 0.5)
br = lambda p, h: float(np.mean((p - h) ** 2))
print(f's = {s:.3f};  test Brier shrunk {br(pt, t.hit):.4f}, raw {br(t.exp, t.hit):.4f}, constant {br(f.hit.mean(), t.hit):.4f}  (n test {len(t)})')
for evs in (['NFP'], ['CPI'], ['PPI'], ['FOMC']):
    tt = t[t.kind.isin(evs)]
    print(f'   {evs[0]:4s} test Brier shrunk {br(0.5 + s * (tt.exp - 0.5), tt.hit):.4f} raw {br(tt.exp, tt.hit):.4f} constant {br(f.hit.mean(), tt.hit):.4f} n {len(tt)}')
OUT['n1_s'] = round(s, 3)

print('\n=== 5. D6: log(post range / R) on |ZN 5-minute z| ===')
import statsmodels.formula.api as smf
for ev, an in (('NFP', '0830'), ('CPI', '0830'), ('FOMC', '1400')):
    g = X[(X.kind == ev) & (X.an == an)].copy()
    zz = Z[Z.an == an].set_index('day').r5.rename('zn5')
    g = g.join(zz, on='day').dropna(subset=['zn5'])
    sd = float(g[g.per == 'fish'].drop_duplicates('day').zn5.std())
    g['az'] = (g.zn5 / sd).abs(); g['lp'] = np.log((g.postH - g.postL) / g.R)
    f = g[g.per == 'fish']; t = g[g.per == 'test']
    r = smf.ols('lp ~ az', f).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(f.day)[0]})
    a, b = r.params['Intercept'], r.params['az']; m = float(f.az.mean())
    med = float(f.lp.median())
    male_plain = float(np.mean(np.abs(t.lp - med)))
    male_rx = float(np.mean(np.abs(t.lp - (med + b * (t.az - m)))))
    OUT[f'd6_{ev}'] = dict(sd=round(sd * 1e4, 3), b=round(float(b), 3), m=round(m, 3))
    print(f'{ev:4s} sd {sd*1e4:.2f} bp  b {b:+.3f} (p {r.pvalues["az"]:.3f})  mean|z| {m:.2f}  test MALE plain {male_plain:.3f} -> rescaled {male_rx:.3f}  n {len(f)}/{len(t)}')
json.dump(OUT, open('data/tables.json', 'w'), indent=1)
