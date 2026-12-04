"""Mock of the Rikugan-blend layer on one release day (Dec 2026): python3 mock_blend.py yyyymmdd EVENT now_hhmm out.png
Draws NQ 1-minute candles around the release with what the upgraded model draws: the session's pre-release high / low,
the release tag (nearer side odds, next-band odds), the release bar's far end, the window and post-release completion
bands (FOMC: press-conference window, morning bands to 14:00), and a small card with R and the day's multiplier."""
import sys, numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), '..', 'study')); import lib

day, EV, NOW, OUT = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
nowm = int(NOW[:2]) * 60 + int(NOW[2:])
Q = {'NFP': ((0.302, 0.420, 0.572, 0.772), (0.791, 1.049, 1.335, 1.578)), 'CPI': ((0.232, 0.379, 0.647, 1.055), (0.774, 1.019, 1.412, 1.722)),
     'FOMC': ((0.325, 0.467, 0.712, 1.016), (0.668, 0.966, 1.334, 1.654))}
QPRE = (0.454, 0.591, 0.791, 1.113)
MULT = {'NFP': 1.16, 'CPI': 1.14, 'FOMC': 1.00}
ODDS = {'CPI': (0.938, 0.903, 0.824, None, None), 'FOMC': (0.867, 0.960, 0.611, 0.615, None)}
BASE = {'CPI': (0.873, 0.894, 0.743, 0.728, 0.471), 'FOMC': (0.432, 0.421, 0.293, 0.283, 0.307)}
CX = {'NFP': (0.228, 0.314, 0.261), 'CPI': (0.274, 0.333, 0.248), 'FOMC': (0.200, 0.179, 0.260)}
A, W0, W1 = (840, 870, 900) if EV == 'FOMC' else (510, 510, 540)
MODEL = {'NFP': 'DESGARRÓN', 'CPI': 'GRAN REY CERO', 'FOMC': 'VIZARD'}[EV]

m = lib.load('NQ')
ts, O, H, L, C, td = m['ts'], m['O'], m['H'], m['L'], m['C'], m['td']
k = td == day
ts, O, H, L, C = ts[k], O[k], H[k], L[k], C[k]
mod = ts % 1440
O18 = O[0]
V = lib.vix_daily()['VIX9D'].dropna()
dd = pd.Timestamp(str(day))
v9 = V[V.index < dd].iloc[-1]
R = 1.55 * v9 / 100 / np.sqrt(252) * O18
pre = (mod < A) | (mod >= 1080)
preH, preL = H[pre].max(), L[pre].min()
ip = np.flatnonzero(pre)[-1]
P0 = C[ip]
post = (mod >= A) & (mod < 1020) & (mod <= nowm)
iF = np.flatnonzero((mod >= A) & (mod < 1020))[0]
up = C[iF] > P0
FX = L[iF] if up else H[iF]
pH, pL = H[post].max(), L[post].min()
win = (mod >= W0) & (mod < W1) & (mod <= nowm)
wH, wL = H[win].max(), L[win].min()

# view window
v0, v1 = (720, nowm + 30) if EV == 'FOMC' else (420, nowm + 30)
vw = (mod >= v0) & (mod <= nowm)
x = np.arange(vw.sum()); mv = mod[vw]
o, h, l, c = O[vw], H[vw], L[vw], C[vw]
xi = lambda mm: int(np.searchsorted(mv, mm))
INK, MUTE, BAND, ACC = '#131722', '#9aa1b2', '#00acc1', '#e53935'
fig = plt.figure(figsize=(15.5, 8.6), dpi=100); fig.patch.set_facecolor('white')
ax = fig.add_axes([0.04, 0.07, 0.755, 0.86])
for i in range(len(x)):
    u = c[i] >= o[i]
    ax.plot([i, i], [l[i], h[i]], color=INK, lw=.6, zorder=2)
    ax.add_patch(Rectangle((i - .35, min(o[i], c[i])), .7, max(abs(c[i] - o[i]), .25), facecolor='#a5d6a7' if u else INK, edgecolor=INK, lw=.5, zorder=3))
xe = len(x) + 12
YS = []
def bands(hi, lo, q, xa, xb, nm, sx=1.0):
    for j, qq in enumerate(q):
        d = qq * sx * R
        if hi - lo < d:
            st = '-' if j == 1 else '--'
            a = 1 - 0.18 * j
            for y, arr in ((lo + d, '↑'), (hi - d, '↓')):
                YS.append(y)
                ax.plot([xa, xb], [y, y], color=BAND, lw=1.1 if j == 1 else .9, ls=st, alpha=a, zorder=4)
                ax.text(xb + .6, y, '%s %s %s' % (nm, ('p25', 'p50', 'p75', 'p90')[j], arr), color=BAND, fontsize=7, va='center', alpha=a)
# morning bands (FOMC, as of 13:59)
if EV == 'FOMC':
    bands(preH, preL, QPRE, 0, xi(A), 'am')
# window bands to the end of the window, post-release bands from the window end (FOMC: from 14:00)
bands(wH, wL, Q[EV][0], xi(W0), xi(min(W1, nowm + 1)), 'pc' if EV == 'FOMC' else 'win')
bands(pH, pL, Q[EV][1], xi(A if EV == 'FOMC' else W1), len(x) - 1, 'post')
# pre-release session high / low
for y, t in ((preH, 'session high at %s' % ('13:59' if EV == 'FOMC' else '08:29')), (preL, 'session low')):
    ax.plot([0, xi(A)], [y, y], color=MUTE, lw=.8, ls=':', zorder=3)
    ax.text(1, y, t, color=MUTE, fontsize=7, va='bottom')
# release line and tag
xr = xi(A)
ax.axvline(xr, color=ACC, lw=.8, ls=':', zorder=1)
dU, dD = preH - P0, P0 - preL
pN = max(dU, dD) / (dU + dD)
used = (preH - preL) / R
b = 0 if used < .61 else 1 if used < .77 else 2 if used < 1 else 3 if used < 1.31 else 4
tag = '%s first · %.0f%%' % ('high' if dU < dD else 'low', pN * 100)
if EV in ODDS and ODDS[EV][b] is not None:
    tag += '\nnext band %sR by 17:00 · %.0f%%' % (('0.61', '0.77', '1.00', '1.31', '1.64')[b], ODDS[EV][b] * 100)
ax.annotate(tag, xy=(xr, P0), xytext=(xr - 6, P0 + 0.22 * R), color=BAND, fontsize=7.5, ha='right', va='bottom', zorder=6, arrowprops=dict(arrowstyle='-', color=BAND, lw=.6), bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='none', alpha=.9))
ax.text(xr + 1, FX, '◆ release %s' % ('low' if up else 'high'), color=BAND, fontsize=7.5, va='top' if up else 'bottom', zorder=6)
# axes
tk = [i for i in range(len(x)) if mv[i] % 30 == 0]
ax.set_xticks(tk); ax.set_xticklabels(['%02d:%02d' % (mv[i] // 60, mv[i] % 60) for i in tk], fontsize=8)
ax.set_xlim(-2, xe + 8)
ys = [y for y in YS if l.min() - 0.8 * R <= y <= h.max() + 0.8 * R]
lo_ = min([l.min(), preL - 0.1 * R] + [y - 0.05 * R for y in ys]); hi_ = max([h.max(), preH + 0.3 * R] + [y + 0.05 * R for y in ys])
ax.set_ylim(lo_, hi_)
ax.yaxis.tick_right(); ax.tick_params(axis='y', labelsize=8)
for s in ('top', 'left'): ax.spines[s].set_visible(False)
ax.grid(axis='y', color='#eef0f3', lw=.6)
ax.set_title('NQ1! · 1m · %s · %s %s — %s with the Rikugan blend (mock, as of %s ET)' % (dd.strftime('%a %d %b %Y'), EV, '14:00' if EV == 'FOMC' else '08:30', MODEL.title(), NOW[:2] + ':' + NOW[2:]), fontsize=10.5, loc='left', color=INK)
# card
cx = fig.add_axes([0.85, 0.55, 0.14, 0.38]); cx.axis('off')
cx.add_patch(Rectangle((0, 0), 1, 1, facecolor='#f4f6f9', edgecolor=BAND, lw=1.2))
cx.add_patch(Rectangle((0, .86), 1, .14, facecolor=BAND, edgecolor=BAND))
cx.text(.05, .93, 'RIKUGAN BLEND · %s' % EV, color='white', fontsize=8.5, va='center', weight='bold')
rows = [('VIX9D prior', '%.2f' % v9), ('R', '%.0f pts' % R), ('× day', '%.2f → %.0f' % (MULT[EV], MULT[EV] * R)),
        ('used at release', '%.2fR' % used), ('near side', tag.split('\n')[0]),
        ('range since %s' % ('14:00' if EV == 'FOMC' else '08:30'), '%.2fR' % ((pH - pL) / R)),
        ('◆ holds', '%.0f / %.0f%%' % (CX[EV][0] * 100, CX[EV][1] * 100))]
for i, (a, v) in enumerate(rows):
    y = .78 - i * .11
    cx.text(.05, y, a, fontsize=7.6, color='#4a5163', va='center'); cx.text(.95, y, v, fontsize=7.6, color=INK, va='center', ha='right', family='monospace')
fig.text(0.85, 0.50, 'Bands: completion bands from the range\'s\nlow up and high down at its p25/p50/p75/p90\non %s days, in R (NQ + ES 2018–24).\nOnly bands not yet reached are drawn.\n◆ holds: share of %s days whose post-\nrelease extreme was in by minute 1\n(2018–24 / 2025–26).' % (EV, EV), fontsize=7, color='#4a5163', va='top')
fig.savefig(OUT, dpi=100); print('saved', OUT, 'R %.1f used %.2f near %.2f' % (R, used, pN))
