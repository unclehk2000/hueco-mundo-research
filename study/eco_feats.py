"""Economic-calendar study, stage 1 (Dec 2026): one row per market x trading day x anchor time.

Session clock s = minutes since 18:00 ET (08:30 -> 870, 14:00 -> 1200, 14:30 -> 1230, 16:59 -> 1379).
For each anchor a (08:30, 14:00, 14:30) the row holds the price at a-1, the levels around it, which side was taken first
from a to 16:59, and the Fibonacci-minute path (k = 1 ... 89 minutes after a).
"""
import numpy as np, pandas as pd, lib

FIB = [1, 2, 3, 5, 8, 13, 21, 34, 55, 89]
BND = np.array([0.61, 0.77, 1.00, 1.31, 1.64])
CBASE = {'NQ': 1.55, 'ES': 1.12}
ANCH = {'0830': 870, '1400': 1200, '1430': 1230}
END = 1380                                         # 17:00, exclusive
# dealing-range windows per anchor: name -> (start, end) on the session clock, end exclusive (= anchor)
DR = {'0830': {'dr60': (810, 870), 'dr90': (780, 870), 'dr30': (840, 870)},
      '1400': {'dr60': (1140, 1200), 'rth': (930, 1200), 'dr30': (1170, 1200)},
      '1430': {'stmt': (1200, 1230), 'dr60': (1170, 1230)}}


def first_hit(Hp, Lp, Op, Cp, U, D):
    """index of the first post bar touching U (up) and D (down); returns (side, bar, ambiguous)
    side 1 = up first, -1 = down first, 0 = neither by 16:59. A bar touching both is split by its body (C>O: low first)."""
    iu = np.flatnonzero(Hp >= U); idn = np.flatnonzero(Lp <= D)
    a = iu[0] if len(iu) else 10 ** 9
    b = idn[0] if len(idn) else 10 ** 9
    if a == b == 10 ** 9:
        return 0, -1, False
    if a < b:
        return 1, a, False
    if b < a:
        return -1, b, False
    return (-1 if Cp[a] >= Op[a] else 1), a, True


def feats(mk):
    m = lib.load(mk)
    s_all = ((m['ts'] % 1440) - 1080) % 1440
    td = m['td']
    st = np.r_[0, np.flatnonzero(np.diff(td)) + 1]; en = np.r_[st[1:], len(td)]
    V = lib.vix_daily()
    V = V[V.VIX9D > 0]
    vd = V.index.values
    rows = []
    for i0, i1 in zip(st, en):
        s = s_all[i0:i1]; O = m['O'][i0:i1]; H = m['H'][i0:i1]; L = m['L'][i0:i1]; C = m['C'][i0:i1]
        day = pd.Timestamp(str(td[i0]))
        if day.dayofweek >= 5:
            continue
        ok_sess = s < END
        if ok_sess.sum() < 600 or s[0] > 30 or s[ok_sess].max() < 1370:
            continue                                 # half days, holidays, gaps
        O18 = O[0]
        sH, sL = H[ok_sess].max(), L[ok_sess].min()
        Cend = C[ok_sess][-1]
        # prior VIX9D / VIX3M close (the last close before this trading day, at most 5 days back)
        j = np.searchsorted(vd, np.datetime64(day), side='left') - 1
        if j < 0 or (day - pd.Timestamp(vd[j])).days > 5:
            v9 = v3 = np.nan
        else:
            v9, v3 = V.VIX9D.iloc[j], V.VIX3M.iloc[j]
        R0 = v9 / 100 / np.sqrt(252) * O18           # implied one-session move, c = 1
        base = dict(mk=mk, day=day, O18=O18, H=sH, L=sL, C=Cend, v9=v9, v3=v3, R0=R0)
        rth = (s >= 930) & (s < 1320)
        base['rthH'] = H[rth].max() if rth.any() else np.nan
        base['rthL'] = L[rth].min() if rth.any() else np.nan
        for an, a in ANCH.items():
            pre = s < a; post = (s >= a) & ok_sess
            if pre.sum() < 300 or post.sum() < 60:
                continue
            ip = np.flatnonzero(pre)[-1]
            if a - s[ip] > 5 or s[post][0] - a > 2:
                continue
            P0 = C[ip]
            pH, pL = H[pre].max(), L[pre].min()
            Op, Hp, Lp, Cp, sp = O[post], H[post], L[post], C[post], s[post]
            r = dict(base, an=an, P0=P0, preH=pH, preL=pL, postH=Hp.max(), postL=Lp.min())
            # level sets: (U, D)
            lv = {'sess': (pH, pL)}
            for nm, (w0, w1) in DR[an].items():
                w = (s >= w0) & (s < w1)
                if w.sum() >= (w1 - w0) * 0.6:
                    lv[nm] = (H[w].max(), L[w].min())
            if mk in CBASE and np.isfinite(R0):
                R = CBASE[mk] * R0
                used = (pH - pL) / R
                kk = BND[BND > used]
                r['used'] = used
                if len(kk):
                    k = kk[0]
                    lv['rik'] = (pL + k * R, pH - k * R)
                    r['rik_k'] = k
            for nm, (U, D) in lv.items():
                side, bar, amb = first_hit(Hp, Lp, Op, Cp, U, D)
                du, dd = U - P0, P0 - D
                if du < 0 or dd < 0:
                    continue                          # price already outside (can happen only for windows not ending at a)
                r[f'{nm}_U'] = U; r[f'{nm}_D'] = D
                r[f'{nm}_side'] = side; r[f'{nm}_amb'] = amb
                r[f'{nm}_t'] = (sp[bar] - a + 1) if bar >= 0 else np.nan
                near = 1 if du < dd else -1 if dd < du else 0
                r[f'{nm}_near'] = near
                r[f'{nm}_exp'] = max(du, dd) / (du + dd) if du + dd > 0 else np.nan   # driftless random walk: P(near first)
                r[f'{nm}_dn'] = min(du, dd)
            # Fibonacci minutes
            for k in FIB + [30, 60, 90]:
                w = sp < a + k
                if not w.any():
                    continue
                ik = np.flatnonzero(w)[-1]
                Ck = Cp[ik]
                r[f'r{k}'] = np.log(Ck / P0)
                r[f'rest{k}'] = np.log(Cend / Ck)
                r[f'rng{k}'] = Hp[:ik + 1].max() - Lp[:ik + 1].min()
                r[f'hiin{k}'] = Hp[:ik + 1].max() >= Hp.max()
                r[f'loin{k}'] = Lp[:ik + 1].min() <= Lp.min()
            r['rpost'] = np.log(Cend / P0)
            rows.append(r)
    return pd.DataFrame(rows)


if __name__ == '__main__':
    out = pd.concat([feats(mk) for mk in ('NQ', 'ES', 'ZN')], ignore_index=True)
    out.to_pickle('cache/eco_feats.pkl')
    print(out.groupby(['mk', 'an']).size().unstack(), out.shape)
