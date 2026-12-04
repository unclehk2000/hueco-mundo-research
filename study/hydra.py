"""HYDRA test helpers: fish 2018-2024, score once on 2025-2026; cluster-robust inference.

rate(hit, cl, null)       share of hits with a cluster-robust standard error (clusters = trading days, or blocks of days
                          when outcomes overlap) and a two-sided p against a fixed null (0.5 for the 1R race)
diff(a, cla, b, clb)      difference of two shares (conditional minus baseline) with cluster-robust se and p
"""
import numpy as np, pandas as pd
from math import erf, sqrt

FISH_END = 2024

def pnorm2(z):
    return 2 * (1 - 0.5 * (1 + erf(abs(z) / sqrt(2))))

def _cr_se(x, cl):
    """cluster-robust se of a mean"""
    x = np.asarray(x, float); cl = np.asarray(cl)
    m = x.mean(); n = len(x)
    s = pd.Series(x - m).groupby(cl).sum().values
    g = len(s)
    if g < 2:
        return np.nan
    return sqrt((s ** 2).sum() * g / (g - 1)) / n

def rate(hit, cl, null=0.5):
    hit = np.asarray(hit, float); ok = ~np.isnan(hit); hit = hit[ok]; cl = np.asarray(cl)[ok]
    if len(hit) < 5:
        return dict(n=len(hit), r=np.nan, se=np.nan, p=np.nan, clusters=len(set(cl)))
    r = hit.mean(); se = _cr_se(hit, cl)
    z = (r - null) / se if se > 0 else 0
    return dict(n=len(hit), r=r, se=se, p=pnorm2(z), clusters=len(set(cl)))

def diff(a, cla, b, clb):
    """mean(a) - mean(b), clusters may overlap (same days in both): se from the stacked cluster sums"""
    a = np.asarray(a, float); b = np.asarray(b, float)
    ka, kb = ~np.isnan(a), ~np.isnan(b)
    a, cla, b, clb = a[ka], np.asarray(cla)[ka], b[kb], np.asarray(clb)[kb]
    if len(a) < 5 or len(b) < 5:
        return dict(na=len(a), nb=len(b), d=np.nan, se=np.nan, p=np.nan)
    ma, mb = a.mean(), b.mean()
    sa = pd.Series((a - ma) / len(a)).groupby(cla).sum()
    sb = pd.Series((b - mb) / len(b)).groupby(clb).sum()
    s = sa.sub(sb, fill_value=0)
    g = len(s)
    se = sqrt((s ** 2).sum() * g / (g - 1))
    d = ma - mb
    return dict(na=len(a), nb=len(b), ra=ma, rb=mb, d=d, se=se, p=pnorm2(d / se) if se > 0 else np.nan)

def period(idx):
    y = pd.DatetimeIndex(idx).year
    return np.where(y <= FISH_END, 'fish', 'test')

def fmt(d, pct=True):
    if d is None or not d or np.isnan(d.get('r', d.get('d', np.nan))):
        return 'n/a'
    if 'r' in d:
        return f"{d['r']*100:5.1f}% n={d['n']:<5d} p={d['p']:.3f}" if pct else f"{d['r']:.3f} n={d['n']} p={d['p']:.3f}"
    return f"{d['ra']*100:5.1f}% vs {d['rb']*100:5.1f}% (Δ {d['d']*100:+5.1f}pt, p={d['p']:.3f}, n={d['na']}/{d['nb']})"

def verdict(fish, test, per_mkt=None, key='d'):
    """SURVIVES: fish p<0.05, test same sign; CONFIRMED: also test p<0.05; and the sign holds on each market in both periods"""
    f, t = fish.get(key), test.get(key)
    if key == 'r':
        f, t = f - 0.5, t - 0.5
    if fish['p'] >= 0.05 or np.isnan(t):
        return 'fails (fish)'
    if np.sign(f) != np.sign(t):
        return 'fails (test flips)'
    if per_mkt and any(np.sign(v) != np.sign(f) for v in per_mkt):
        return 'fails (a market flips)'
    return 'CONFIRMED' if test['p'] < 0.05 else 'survives (test same sign, p≥0.05)'
