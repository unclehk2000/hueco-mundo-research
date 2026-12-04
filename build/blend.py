"""Rikugan blend (Dec 2026): patch the four calendar models with the items chosen from the economic-calendar study.

  python3 blend.py src_dir out_dir

Every number below comes from ../study (eco_feats.py, s_eco_a..f.py, s_eco_tables.py): NQ + ES 1-minute,
fitted 2018-24, scored once on 2025-26."""
import re, sys, os

# ── shared numbers (eco/tables.json)
RBQ = [  # rows x p25 / p50 / p75 / p90, in R
    (0.302, 0.420, 0.572, 0.772),  # 0 NFP 08:30-08:59
    (0.791, 1.049, 1.335, 1.578),  # 1 NFP 08:30-16:59
    (0.232, 0.379, 0.647, 1.055),  # 2 CPI 08:30-08:59
    (0.774, 1.019, 1.412, 1.722),  # 3 CPI 08:30-16:59
    (0.139, 0.212, 0.336, 0.510),  # 4 PPI 08:30-08:59
    (0.714, 0.937, 1.120, 1.408),  # 5 PPI 08:30-16:59
    (0.325, 0.467, 0.712, 1.016),  # 6 FOMC press conference 14:30-14:59
    (0.668, 0.966, 1.334, 1.654),  # 7 FOMC 14:00-16:59
    (0.454, 0.591, 0.791, 1.113),  # 8 FOMC 18:00-13:59
]

MODELS = {
    'Gran_Rey_Cero': dict(ev='CPI', e=1, A=510, W0=510, W1=540, rw=2, rp=3, odds=(0.938, 0.903, 0.824, None, None),
                          base=(0.873, 0.894, 0.743, 0.728, 0.471), zsd=36.11, zb=0.359, zm=0.66,
                          cxf=(0.274, 0.261, 0.274, 0.280), cxt=(0.333, 0.333, 0.282, 0.308), sh=(0.248, 0.265, 0.293, 0.334),
                          cxn=(0.059, 0.076, 0.084, 0.098), ckty={0: 2, 1: 6}, isev='CP', wname='08:30–08:59',
                          note=' On CPI days the far side of the 08:00–08:29 range went first more often than distance implies (61% vs 74% in 2018–24, 72% vs 78% in 2025–26).'),
    'Desgarron': dict(ev='NFP', e=0, A=510, W0=510, W1=540, rw=0, rp=1, odds=None, base=None, zsd=31.04, zb=0.101, zm=0.71,
                      cxf=(0.228, 0.241, 0.253, 0.272), cxt=(0.314, 0.314, 0.314, 0.314), sh=(0.261, 0.285, 0.311, 0.337),
                      cxn=(0.059, 0.076, 0.084, 0.098), ckty={0: 1, 1: 6}, isev='NP', wname='08:30–08:59', note=''),
    'Vizard': dict(ev='FOMC', e=3, A=840, W0=870, W1=900, rw=6, rp=7, odds=(0.867, 0.960, 0.611, 0.615, None),
                   base=(0.432, 0.421, 0.293, 0.283, 0.307), zsd=19.78, zb=0.297, zm=0.72,
                   cxf=(0.200, 0.255, 0.282, 0.336), cxt=(0.179, 0.179, 0.250, 0.250), sh=(0.260, 0.309, 0.321, 0.364),
                   cxn=(0.107, 0.142, 0.168, 0.198), ckty={0: 0, 1: 4, 2: 6}, isev='FO', wname='14:30–14:59',
                   note=' On normal days the nearer session extreme is taken first more often than distance implies after 14:00 (+9 pt); on FOMC days that pull is gone (−11 pt in 2018–24, −5 pt in 2025–26).'),
    'Hollow': dict(ev=None, ckty={0: 5, 1: 3, 2: 6}),
}


def fl(v):
    return 'na' if v is None else ('%.3f' % v).rstrip('0').rstrip('.') if v != int(v) else '%.1f' % v


def mults_tip():
    return ('Sizes the event clock' + '{GR}' + ' by Rikugan\'s R instead of ADR20: R = c × the prior VIX9D close ÷ 100 ÷ √252 × the '
            '18:00 open (c: NQ 1.55, ES 1.12, RTY 1.72, YM 1.13), times the day\'s multiplier (median session range on these days ÷ '
            'all days, NQ + ES 2018–24 / 2025–26): NFP ×1.16 / 1.28, CPI ×1.14 / 1.08, FOMC eve ×0.91 / 0.75, day after FOMC '
            '×1.29 / 1.25, FOMC day ×1.00 (×1.20 in 2018–24 did not hold, 0.99), other days ×0.97. On 2025–26 event days its '
            'error was 0.18–0.32 against 0.23–0.43 for ADR20 × the event\'s median. Needs Day = Trading day (18:00); otherwise ADR20.')


def inputs(m, P):
    o = ['', 'grpB = "Rikugan blend"']
    gr = ' and the model candle' if m == 'Gran_Rey_Cero' else ''
    o.append('rbSize  = input.bool(true, "Size by Rikugan R", group = grpB, tooltip = "%s", display = display.none)' % mults_tip().replace('{GR}', gr))
    if P['ev'] is None:
        return o
    w = P['wname']
    opts = '["Window + post-release", "Window only", "Post-release only", "Off"]'
    wt = 'the press conference (14:30–14:59)' if P['ev'] == 'FOMC' else 'the release half hour (%s)' % w
    pt = '14:00–16:59' if P['ev'] == 'FOMC' else '08:30–16:59'
    q = RBQ
    o.append('rbBand  = input.string("Window + post-release", "Release bands", options = %s, group = grpB, inline = "b1", tooltip = "Completion bands, as Rikugan\'s: from the range\'s low up and from its high down, at the p25 / p50 / p75 / p90 of that range on %s days, in R (NQ + ES 2018–24). Window: %s, %s. Post-release: %s, %s. A band hides once the range passes it. Share of 2025–26 days beyond each band (target 75 / 50 / 25 / 10): window %s, post-release %s.", display = display.none)'
             % (opts, P['ev'], wt, ' / '.join('%.2f' % x for x in q[P['rw']]) + 'R', pt, ' / '.join('%.2f' % x for x in q[P['rp']]) + 'R',
                {'NFP': '80 / 51 / 11 / 6', 'CPI': '95 / 67 / 18 / 5', 'FOMC': '82 / 57 / 18 / 0'}[P['ev']],
                {'NFP': '71 / 57 / 37 / 20', 'CPI': '67 / 39 / 10 / 8', 'FOMC': '75 / 36 / 11 / 7'}[P['ev']]))
    o.append('cRB     = input.color(#26c6da, "", group = grpB, inline = "b1", display = display.none)')
    if P['ev'] == 'FOMC':
        o.append('rbAm    = input.bool(true, "FOMC morning bands (to 14:00)", group = grpB, tooltip = "The decision day is compressed until 14:00: its 18:00–13:59 range ran 0.66× a normal day\'s in 2018–24 and 0.65× in 2025–26 (only 20% and 14% of FOMC days beat the normal median). The bands are that range\'s p25 / p50 / p75 / p90 on FOMC days: 0.45 / 0.59 / 0.79 / 1.11R (2025–26: 71 / 54 / 21 / 7% beyond), from the session\'s low up and its high down.", display = display.none)')
    o.append('rbTag   = input.bool(true, "Release tag", group = grpB, tooltip = "At the release bar: the nearer side of the session (since 18:00) and the odds a random walk gives it of being taken first%s, and the bar\'s far end, which is the post-release extreme about one day in four (1–5 minute charts).", display = display.none)'
             % ('' if P['odds'] is None else ', with the odds of reaching the next Rikugan band by 17:00 from the band reached before the release'))
    o.append('rbRx    = input.bool(false, "Rescale at +5 min from ZN", group = grpB, inline = "b3", display = display.none)')
    o.append('znSym   = input.symbol("CBOT:ZN1!", "", group = grpB, inline = "b3", tooltip = "Five minutes after the release, the post-release bands are scaled by ZN\'s move: × exp(%s × (|move| ÷ %s bp − %s)). Fitted 2018–24 on %s days; 2025–26 error of the post-release median %s. 1-minute or 5-minute chart.", display = display.none)'
             % (fl(P['zb']), fl(P['zsd']), fl(P['zm']), P['ev'],
                {'NFP': '0.368 → 0.352 (b p 0.09)', 'CPI': '0.324 → 0.261', 'FOMC': '0.302 → 0.275'}[P['ev']]))
    return o


def requests(P):
    o = ['// VIX9D for Rikugan\'s R (its completed daily close, as done() reads VIX); ZN on the chart\'s timeframe for the reaction rescale',
         '[r9TC, r9C0, r9C1] = request.security("CBOE:VIX9D", "D", [time_close, close, close[1]], lookahead = barmerge.lookahead_on, ignore_invalid_symbol = true)']
    if P['ev'] is not None:
        o.append('float znL = rbRx ? request.security(znSym, timeframe.period, close, ignore_invalid_symbol = true) : na   // loaded only with the rescale on')
    return o


def core(m, P):
    ck = ' : '.join('i == %d ? %d' % (k, v) for k, v in sorted(P['ckty'].items()) if k < max(P['ckty'])) + ' : %d' % P['ckty'][max(P['ckty'])]
    o = ['// ═══════════════════════════════════════════════════════════════ Rikugan blend (Dec 2026)',
         '// R = c × the prior VIX9D close ÷ 100 ÷ √252 × the 18:00 open, fixed for the trading day (Rikugan, c per market). The day\'s',
         '// multiplier = median session range on these days ÷ all days, in R (NQ + ES 1-minute, fitted 2018–24, scored 2025–26).',
         'float RB_C = syminfo.root == "NQ" or syminfo.root == "MNQ" ? 1.55 : syminfo.root == "RTY" or syminfo.root == "M2K" ? 1.72 : syminfo.root == "YM" or syminfo.root == "MYM" ? 1.13 : 1.12',
         'var float rbR = na',
         'if tdSt',
         '    float v9_ = not na(r9TC) and r9TC <= time ? r9C0 : r9C1',
         '    rbR := v9_ > 0 ? RB_C * v9_ / 100.0 / math.sqrt(252.0) * open : na',
         '// day type 0 FOMC · 1 NFP · 2 CPI · 3 day after FOMC · 4 FOMC day 1 · 5 NFP week Mon–Thu · 6 normal',
         'rbMult(int ty) => ty == 1 ? 1.16 : ty == 2 ? 1.14 : ty == 3 ? 1.29 : ty == 4 ? 0.91 : ty == 6 ? 0.97 : 1.0',
         'ckTy(int i) => ' + ck,
         '// points per ADR20 unit of clock row i: the row\'s median day range set to multiplier × R (ADR20 when R sizing is off)',
         'rbSc(int i) => rbSize and AN == 0 and rbR > 0 and ck(i, 0, 2, 45) > 0 ? rbMult(ckTy(i)) * rbR / ck(i, 0, 2, 45) : tdO * ADRtd',
         '']
    if P['ev'] is None:
        return o
    rows = ','.join(fl(x) for r in RBQ for x in r)
    od = '' if P['odds'] is None else ','.join(fl(x) for x in P['odds']) + ',' + ','.join(fl(x) for x in P['base'])
    o += ['var array<float> RBQ = array.from(%s)' % rows]
    if od:
        o += ['var array<float> RBO = array.from(%s)' % od]
    o += ['var array<float> RBX = array.from(%s)' % ','.join(fl(x) for x in P['cxf'] + P['cxt'] + P['sh'] + P['cxn']),
          'RB_A  = %d' % P['A'],
          'RB_W0 = %d' % P['W0'],
          'RB_W1 = %d' % P['W1'],
          'bool rbTF = timeframe.isintraday and timeframe.in_seconds() <= 1800',
          'bool rbEv = rbTF and %s.binary_search(calK) >= 0' % P['isev'],
          '// the release: the minute before (close, the session\'s high and low), the first bar, the window and the range after it',
          'var int   rbK  = na',
          'var int   rbT0 = na',
          'var float rbP0 = na',
          'var float rbPH = na',
          'var float rbPL = na',
          'var float rbFX = na',
          'var float rbH  = na',
          'var float rbL  = na',
          'var float rbWH = na',
          'var float rbWL = na',
          'var float rbRd = na',
          'var float rbZ0 = na',
          'var float rbSx = 1.0',
          'var bool  rbZd = false',
          'var bool  rbUp = false',
          'if rbEv and mod >= RB_A and mod < 1020 and (mod[1] < RB_A or calK[1] != calK)',
          '    rbK  := calK',
          '    rbT0 := time',
          '    rbP0 := close[1]',
          '    rbPH := tdH[1]',
          '    rbPL := tdL[1]',
          '    rbUp := close > close[1]',
          '    rbFX := rbUp ? low : high',
          '    rbH  := high',
          '    rbL  := low',
          '    rbWH := na',
          '    rbWL := na',
          '    rbRd := rbR',
          '    rbZ0 := znL[1]',
          '    rbSx := 1.0',
          '    rbZd := false',
          'else if rbK == calK and mod >= RB_A and mod < 1020',
          '    rbH := math.max(rbH, high)',
          '    rbL := math.min(rbL, low)',
          'if rbK == calK and mod >= RB_W0 and mod < RB_W1',
          '    rbWH := na(rbWH) ? high : math.max(rbWH, high)',
          '    rbWL := na(rbWL) ? low : math.min(rbWL, low)',
          '// ZN\'s move over the first five minutes rescales the post-release bands',
          'if rbK == calK and not rbZd and mod >= RB_A and mod + tfM >= RB_A + 5',
          '    rbZd := true',
          '    float z_ = rbZ0 > 0 and znL > 0 ? math.abs(math.log(znL / rbZ0)) * 1e4 / %s : na' % fl(P['zsd']),
          '    rbSx := na(z_) ? 1.0 : math.exp(%s * (z_ - %s))' % (fl(P['zb']), fl(P['zm'])),
          'var array<line>  RBL = array.new<line>()',
          'var array<label> RBT = array.new<label>()',
          '// completion bands for a range hi / lo: from lo up and hi down at row r\'s quantiles × R × sx, the ones not yet reached',
          'rbBands(float hi, float lo, float R, float sx, int r, int t0, int t1, string nm, string tip) =>',
          '    if R > 0 and hi > lo and t1 > t0',
          '        for i = 0 to 3',
          '            float d = RBQ.get(r * 4 + i) * sx * R',
          '            if hi - lo < d',
          '                color c = color.new(cRB, 15 + 15 * i)',
          '                string s = nm + (i == 0 ? " p25" : i == 1 ? " p50" : i == 2 ? " p75" : " p90")',
          '                RBL.push(line.new(t0, lo + d, t1, lo + d, xloc = xloc.bar_time, color = c, style = i == 1 ? line.style_solid : line.style_dashed, force_overlay = true))',
          '                RBL.push(line.new(t0, hi - d, t1, hi - d, xloc = xloc.bar_time, color = c, style = i == 1 ? line.style_solid : line.style_dashed, force_overlay = true))',
          '                RBT.push(label.new(t1, lo + d, s + " ↑", xloc = xloc.bar_time, color = #00000000, textcolor = c, style = label.style_label_left, size = size.tiny, tooltip = tip, force_overlay = true))',
          '                RBT.push(label.new(t1, hi - d, s + " ↓", xloc = xloc.bar_time, color = #00000000, textcolor = c, style = label.style_label_left, size = size.tiny, tooltip = tip, force_overlay = true))',
          '    true',
          ]
    # last-bar drawing
    ev = P['ev']
    o += ['if barstate.islast',
          '    for l in RBL',
          '        l.delete()',
          '    for t in RBT',
          '        t.delete()',
          '    RBL.clear()',
          '    RBT.clear()',
          '    bool sh_ = not na(rbK) and keyTime(rbK) > timenow - markD * 86400000',
          '    string mw = rbBand == "Window + post-release" or rbBand == "Window only" ? "w" : ""',
          '    string mp = rbBand == "Window + post-release" or rbBand == "Post-release only" ? "p" : ""',
          '    int tEnd = keyAt(rbK, 1020)',
          '    if sh_ and mw == "w" and not na(rbWH)',
          '        rbBands(rbWH, rbWL, rbRd, 1.0, %d, keyAt(rbK, RB_W0), math.min(keyAt(rbK, RB_W1), time), "%s", "Completion bands of the %s range: p25 / p50 / p75 / p90 of it on %s days, %s R (NQ + ES 2018–24). R = " + pf(rbRd) + " pts.")'
          % (P['rw'], 'pc' if ev == 'FOMC' else 'win', P['wname'], ev, '/'.join('%.2f' % x for x in RBQ[P['rw']])),
          '    if sh_ and mp == "p" and not na(rbH)',
          '        rbBands(rbH, rbL, rbRd, rbRx ? rbSx : 1.0, %d, keyAt(rbK, %s), math.min(tEnd, time), "post", "Completion bands of the range since %s: p25 / p50 / p75 / p90 on %s days, %s R (NQ + ES 2018–24)" + (rbRx and rbZd ? ", × " + str.tostring(rbSx, "0.00") + " from ZN\'s first five minutes" : "") + ". R = " + pf(rbRd) + " pts.")'
          % (P['rp'], 'RB_W1' if ev != 'FOMC' else 'RB_A', '14:00' if ev == 'FOMC' else '08:30', ev, '/'.join('%.2f' % x for x in RBQ[P['rp']]))]
    if ev == 'FOMC':
        o += ['    if rbAm and FO.binary_search(calK) >= 0 and mod < RB_A and rbR > 0',
              '        rbBands(tdH, tdL, rbR, 1.0, 8, keyAt(addDays(tdK, -1), 1080), time, "am", "FOMC days are compressed until 14:00 (18:00–13:59 range 0.66× a normal day\'s in 2018–24, 0.65× in 2025–26). Bands: that range\'s p25 / p50 / p75 / p90 on FOMC days, 0.45/0.59/0.79/1.11 R. R = " + pf(rbR) + " pts.")',
              '    else if rbAm and sh_ and not na(rbPH) and rbK == calK',
              '        rbBands(rbPH, rbPL, rbRd, 1.0, 8, keyAt(addDays(rbK, -1), 1080), rbT0, "am", "FOMC 18:00–13:59 bands (as of 13:59).")']
    # the release tag
    tf = 'tfM == 1 ? 0 : tfM == 2 ? 1 : tfM == 3 ? 2 : tfM == 5 ? 3 : -1'
    oddsTxt = ''
    if P['odds'] is not None:
        oddsTxt = ('        float u_  = rbRd > 0 ? (rbPH - rbPL) / rbRd : na\n'
                   '        int   b_  = na(u_) ? -1 : u_ < 0.61 ? 0 : u_ < 0.77 ? 1 : u_ < 1.0 ? 2 : u_ < 1.31 ? 3 : u_ < 1.64 ? 4 : -1\n'
                   '        float oE  = b_ >= 0 ? RBO.get(b_) : na\n'
                   '        float oN  = b_ >= 0 ? RBO.get(5 + b_) : na\n'
                   '        string nb = b_ == 0 ? "0.61" : b_ == 1 ? "0.77" : b_ == 2 ? "1.00" : b_ == 3 ? "1.31" : "1.64"\n'
                   '        tg += na(oE) ? "" : "\\nnext band " + nb + "R by 17:00 · " + str.tostring(oE * 100, "0") + "%"\n'
                   '        tt += na(oE) ? "" : "\\nAt the minute before, the session had reached " + str.tostring(u_, "0.00") + "R. %s days from there reached the next band (" + nb + "R) by 17:00 " + str.tostring(oE * 100, "0") + "% of the time; normal days at the same minute " + str.tostring(oN * 100, "0") + "% (2018–26, NQ + ES). Bands with under 10 event days show no odds."\n').replace('%s days', ev + ' days')
    o += ['    if rbTag and sh_ and not na(rbP0)',
          '        float dU = rbPH - rbP0',
          '        float dD = rbP0 - rbPL',
          '        float pN = dU + dD > 0 ? math.max(dU, dD) / (dU + dD) : na',
          '        string tg = na(pN) ? "" : (dU < dD ? "high" : "low") + " first · " + str.tostring(pN * 100, "0") + "%"',
          '        string tt = "The session\'s nearer side at the minute before the release (" + (dU < dD ? "its high, " + pf(dU) : "its low, " + pf(dD)) + " pts away) and the odds a random walk gives it of going first, d_far ÷ (d_near + d_far). On 2025–26 {EV} days these odds beat a flat rate by {BR} (Brier); distance is all they are: release days showed no pull to the nearer side.{NOTE}"'.replace('{NOTE}', P['note']).replace('{EV}', ev).replace('{BR}', {'NFP': '30%', 'CPI': '20%', 'FOMC': '8%'}[ev])]
    if oddsTxt:
        o += [oddsTxt.rstrip('\n')]
    o += ['        RBT.push(label.new(rbT0, rbP0, tg, xloc = xloc.bar_time, color = #00000000, textcolor = cRB, style = label.style_label_right, size = size.tiny, tooltip = tt, force_overlay = true))',
          '        int kI = %s' % tf,
          '        if kI >= 0',
          '            bool lo_ = rbUp',
          '            RBT.push(label.new(rbT0, rbFX, "◆ " + (lo_ ? "release low" : "release high"), xloc = xloc.bar_time, color = #00000000, textcolor = cRB, style = lo_ ? label.style_label_upper_left : label.style_label_lower_left, size = size.tiny, tooltip = "The first bar\'s far end (" + str.tostring(tfM) + " min): the post-release " + (lo_ ? "low" : "high") + " was already in by then on " + str.tostring(RBX.get(kI) * 100, "0") + "% of {EV} days in 2018–24 and " + str.tostring(RBX.get(4 + kI) * 100, "0") + "% in 2025–26 (normal days " + str.tostring(RBX.get(12 + kI) * 100, "0") + "%). That first bar did a median " + str.tostring(RBX.get(8 + kI) * 100, "0") + "% of the range from the release to 17:00, so most of the move is still to come.", force_overlay = true))'.replace('{EV}', ev),
          '']
    return o


def patch(src, m):
    P = MODELS[m]
    s = open(src, encoding='utf-8').read()
    L = s.split('\n')
    # 1. inputs before the card-corner rule
    i = next(k for k, l in enumerate(L) if l.startswith('// ── card corners'))
    L[i:i] = inputs(m, P) + ['']
    # 2. requests before the Today, live section
    i = next(k for k, l in enumerate(L) if re.match(r'^// ═+ Today, live', l))
    L[i:i] = requests(P) + ['']
    # 3. core + bands before the event clock section
    i = next(k for k, l in enumerate(L) if re.match(r'^// ═+ Event clock', l))
    L[i:i] = core(m, P)
    s = '\n'.join(L)
    # 4. the clock: rows scaled by R
    s = s.replace('float scP  = tdO * ADRtd\n', 'float scP  = rbSc(ckI)\n', 1)
    s = s.replace('math.max(ck(ckI, mSel, 4, 45), ck(NCK - 1, mSel, 4, 45)) * scP', 'math.max(ck(ckI, mSel, 4, 45) * scP, ck(NCK - 1, mSel, 4, 45) * rbSc(NCK - 1))', 1)
    s = s.replace('kPath(iR, mSel, 2, t0, scP, cR, 1, line.style_dashed)', 'kPath(iR, mSel, 2, t0, rbSc(iR), cR, 1, line.style_dashed)', 1)
    s = s.replace('ck(iR, mSel, 2, 45) * scP, ckName(iR) + (ckEv ? "" : " (next)") + " " + pf(ck(iR, mSel, 2, 45) * scP)',
                  'ck(iR, mSel, 2, 45) * rbSc(iR), ckName(iR) + (ckEv ? "" : " (next)") + " " + pf(ck(iR, mSel, 2, 45) * rbSc(iR))', 1)
    assert 'rbSc(iR)' in s and 'rbSc(ckI)' in s, m
    # 5. date lookups by binary search (the date arrays are sorted)
    s = binsearch(s)
    s = patch_common(s)
    if m == 'Gran_Rey_Cero':
        s = patch_gr(s)
    if m == 'Vizard':
        s = patch_viz(s)
    return s


def binsearch(s):
    """X.includes(arg) -> (X.binary_search(arg) >= 0) for the sorted date arrays"""
    out, i = [], 0
    pat = re.compile(r'\b(FO|CP|NP|PP)\.includes\(')
    while True:
        mm = pat.search(s, i)
        if not mm:
            out.append(s[i:]); break
        out.append(s[i:mm.start()])
        j = mm.end(); d = 1
        while d:
            if s[j] == '(':
                d += 1
            elif s[j] == ')':
                d -= 1
            j += 1
        arg = s[mm.end():j - 1]
        out.append('(%s.binary_search(%s) >= 0)' % (mm.group(1), arg))
        i = j
    return ''.join(out)


def patch_common(s):
    """wording that follows the new clock scale"""
    s = s.replace(', half-hour steps, scaled by today\'s ADR20" + (scP > 0 ? " (" + pf(scP) + " pts)." : ".")',
                  ', half-hour steps, scaled by " + (rbSize and AN == 0 and rbR > 0 ? "R × the day\'s multiplier (R " + pf(rbR) + " pts)." : "today\'s ADR20" + (scP > 0 ? " (" + pf(scP) + " pts)." : "."))', 1)
    s = s.replace('scaled to today\'s ADR20 of the trading day.', 'scaled to Rikugan\'s R × the day\'s multiplier (Rikugan blend), or to today\'s ADR20 of the trading day with that off.', 1)
    return s


def patch_gr(s):
    L = s.split('\n')
    L = [l for l in L if not l.startswith('vixSize = input.bool(') and not l.startswith('IVRV_NQ =') and not l.startswith('IVRV_ES =')]
    s = '\n'.join(L)
    old = s[s.index('    // optional VIX sizing'):s.index('    mR := hasS ? sv(mTy, 10) * a * O * vFac : na')]
    new = ('    // R sizing (Rikugan blend): the event\'s median range set to its multiplier × R, the trading day only\n'
           '    vFac := 1.0\n'
           '    if rbSize and AN == 0 and rbR > 0 and a > 0 and O > 0 and sv(mTy, 10) > 0\n'
           '        vFac := rbMult(mTy) * rbR / (sv(mTy, 10) * a * O)\n')
    s = s.replace(old, new, 1)
    s = s.replace('(vFac != 1.0 ? " (VIX ×" + str.tostring(vFac, "0.00") + ")" : "")', '(vFac != 1.0 ? " (R ×" + str.tostring(rbMult(mTy), "0.00") + ")" : "")', 1)
    s = s.replace('" of these days closed up. ADR20 = " + pf(a * O) + " pts."',
                  '" of these days closed up. ADR20 = " + pf(a * O) + " pts." + (vFac != 1.0 ? " Sized by Rikugan\'s R instead: " + pf(mR) + " pts = ×" + str.tostring(rbMult(mTy), "0.00") + " × R (" + pf(rbR) + ")." : "")', 1)
    s = s.replace("// event's days since 2018, scaled to today's ADR20 and anchored at today's open) with today's live candle filling it",
                  "// event's days since 2018, sized by Rikugan's R × the event's multiplier, or today's ADR20, and anchored at today's open) with today's live candle filling it", 1)
    assert 'vixSize' not in s and 'IVRV' not in s, 'gr'
    return s


def patch_viz(s):
    s = s.replace('sepAs   = input.string("16 Sep 2026", "Fed dots as of", group = grpF, inline = "f1", display = display.none)',
                  'sepT    = input.time(timestamp("2026-09-16T14:00:00-04:00"), "Fed dots as of", group = grpF, inline = "f1", display = display.none)', 1)
    s = s.replace('sepY    = input.int(2026, "from", minval', 'sepY    = input.int(2026, "", minval', 1)
    s = s.replace('Update after each SEP (March, June, September, December)', 'Update after each SEP (March, June, September, December): the Fed map flags dots older than the last SEP meeting. Fed dots as of: the date of the projections; the year after it is the first of the three', 1)
    # a derived text for the old string input, and the staleness test
    i = s.index('grpV    = "FOMC stages card"')
    s = s[:i] + s[i:]
    j = s.index('// ═', s.index('grpV    = "FOMC stages card"'))
    add = ('string sepAs = str.format_time(sepT, "dd MMM yyyy", "America/New_York")\n')
    s = s[:j] + add + s[j:]
    s = s.replace('mapCell(0, r0, "FED MAP · " + fdDate(KY.get(up.get(0)))',
                  'int sepL = na\n            for d in FO\n                if d <= calK and int(d / 100) % 100 % 3 == 0\n                    sepL := d\n'
                  '            bool sepOld = not na(sepL) and keyAt(sepL, 840) > sepT + 86400000\n'
                  '            mapCell(0, r0, (sepOld ? "⚠ DOTS OLD · " : "") + "FED MAP · " + fdDate(KY.get(up.get(0)))', 1)
    s = s.replace('dt ? "Fed dot plot (SEP " + sepAs + "): median end-"', 'dt ? (sepOld ? "Out of date: a newer dot plot came out on " + fmtDay(sepL) + ". " : "") + "Fed dot plot (SEP " + sepAs + "): median end-"', 1)
    return s


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    os.makedirs(dst, exist_ok=True)
    for m in MODELS:
        t = patch(os.path.join(src, m + '.pine'), m)
        import fix_inline
        t, log = fix_inline.fix(t)
        t, _ = fix_inline.drop_lone(t)
        sys.path.insert(0, os.environ.get('PINETOOLS', '../pinetools'))
        import pine_hoist, pine_tips
        t = pine_hoist.hoist(t, 1500, verbose=False)
        if 'txAdd(' not in t:                      # already converted (Desgarrón, Hollow): a second pass would define txAdd twice
            t = pine_tips.convert(t, 300, verbose=False)
        import seal
        t = seal.seal(t)
        open(os.path.join(dst, m + '.pine'), 'w', encoding='utf-8').write(t)
        print(m, len(t))
