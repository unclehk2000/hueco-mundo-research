"""B. Nearest side at release (Dec 2026).
At the minute before the release (08:29 for NFP / CPI / PPI, 13:59 and 14:29 for FOMC) price sits between an upper and a
lower level. Which is taken first by 16:59? A driftless random walk takes the near side first with probability
d_far / (d_near + d_far); the test is the excess over that, on event days and on no-event days at the same clock time.
Level sets: session high / low since 18:00, the model dealing ranges (last 30 / 60 / 90 minutes; FOMC: RTH to 13:59, the
14:00-14:29 statement range), and Rikugan's next completion band (from the session low up, from the high down)."""
import numpy as np, pandas as pd, hydra, eco_cal
pd.set_option('display.width', 250)

X = pd.read_pickle('cache/eco_feats.pkl')
F = eco_cal.calendar(X.day.unique())
X = X.join(F, on='day')
X['per'] = hydra.period(X.day)
SETS = {'0830': ['sess', 'dr90', 'dr60', 'dr30', 'rik'], '1400': ['sess', 'rth', 'dr60', 'dr30', 'rik'],
        '1430': ['stmt', 'dr60', 'sess', 'rik']}
EV = {'0830': ['NFP', 'CPI', 'PPI'], '1400': ['FOMC'], '1430': ['FOMC']}


def stack(d, an, nm):
    g = d[(d.an == an) & d[f'{nm}_side'].notna()].copy()
    g = g[(g[f'{nm}_near'] != 0)]
    g['hit'] = (g[f'{nm}_side'] == g[f'{nm}_near']).astype(float)
    g.loc[g[f'{nm}_side'] == 0, 'hit'] = np.nan                  # neither side by 16:59
    g['exp'] = g[f'{nm}_exp']
    g['x'] = g.hit - g.exp
    g['amb'] = g[f'{nm}_amb']
    g['t'] = g[f'{nm}_t']
    g['dnR'] = g[f'{nm}_dn'] / g.R0
    return g


rows = []
for an, sets in SETS.items():
    for nm in sets:
        for mkset in (('NQ', 'ES'), ('ZN',)):
            g = stack(X[X.mk.isin(mkset)], an, nm)
            nb = g[g.kind == 'none']
            for ev in EV[an]:
                e = g[g.kind == ev]
                for per in ('fish', 'test'):
                    a = e[e.per == per].dropna(subset=['hit']); b = nb[nb.per == per].dropna(subset=['hit'])
                    if len(a) < 8:
                        continue
                    r_e = hydra.rate(a.x, a.day, null=0); r_b = hydra.rate(b.x, b.day, null=0)
                    dd = hydra.diff(a.x, a.day, b.x, b.day)
                    rows.append(dict(an=an, set=nm, mk='+'.join(mkset), ev=ev, per=per, n=len(a),
                                     neither=(e[e.per == per].hit.isna()).mean(), hit=a.hit.mean(), exp=a.exp.mean(),
                                     excess=r_e['r'], p=r_e['p'], base_excess=r_b['r'], base_p=r_b['p'], did=dd['d'], did_p=dd['p'],
                                     amb=a.amb.mean(), t_med=a.t.median(), t_base=b.t.median()))
B = pd.DataFrame(rows)
print('=== near side taken first: event days (hit vs random-walk expectation) and no-event days at the same minute ===')
print(B.round(3).to_string(index=False))
B.to_pickle('cache/eco_B.pkl')

# verdicts for the event excess and for event minus baseline (pooled NQ+ES; the sign must hold on NQ and ES separately)
print('\n=== verdicts (NQ+ES pooled; per-market signs) ===')
for an, sets in SETS.items():
    for nm in sets:
        for ev in EV[an]:
            res = {}
            for per in ('fish', 'test'):
                g = stack(X[X.mk.isin(['NQ', 'ES'])], an, nm).dropna(subset=['hit'])
                a = g[(g.kind == ev) & (g.per == per)]; b = g[(g.kind == 'none') & (g.per == per)]
                res[per] = (hydra.rate(a.x, a.day, null=0), hydra.diff(a.x, a.day, b.x, b.day))
            pm = []
            for mk in ('NQ', 'ES'):
                for per in ('fish', 'test'):
                    g = stack(X[X.mk == mk], an, nm).dropna(subset=['hit'])
                    pm.append(g[(g.kind == ev) & (g.per == per)].x.mean())
            f, t = res['fish'][0], res['test'][0]
            v1 = hydra.verdict(dict(d=f['r'], p=f['p']), dict(d=t['r'], p=t['p']), pm)
            v2 = hydra.verdict(res['fish'][1], res['test'][1])
            print(f"{an} {nm:5s} {ev:4s}  excess fish {f['r']*100:+5.1f}pt (p {f['p']:.3f}) test {t['r']*100:+5.1f}pt (p {t['p']:.3f}) -> {v1:32s}"
                  f" | vs no-event fish {res['fish'][1]['d']*100:+5.1f}pt (p {res['fish'][1]['p']:.3f}) test {res['test'][1]['d']*100:+5.1f}pt -> {v2}")

# does the excess depend on how near the near side is (in R0) and on the VIX9D regime? (event days pooled, 2018-26)
print('\n=== excess by near distance (in R0 units) and VIX9D regime, event days, NQ+ES, session and 60-minute levels ===')
for an, nm in (('0830', 'sess'), ('0830', 'dr60'), ('1400', 'sess'), ('1400', 'dr60'), ('0830', 'rik')):
    g = stack(X[X.mk.isin(['NQ', 'ES'])], an, nm).dropna(subset=['hit'])
    g = g[g.kind.isin(EV[an])]
    g['db'] = pd.qcut(g.dnR, 3, labels=['near-close', 'mid', 'near-far'])
    g['hv'] = np.where(g.v9 >= 20, 'VIX9D>=20', 'VIX9D<20')
    t = g.groupby(['db', 'hv'], observed=True).agg(n=('x', 'size'), hit=('hit', 'mean'), exp=('exp', 'mean'), excess=('x', 'mean'))
    print(f'-- {an} {nm}'); print(t.round(3).to_string())
