# Hueco Mundo research

**The economic-calendar study behind the Rikugan blend (Dec 2026)**

The tests, data and build scripts behind the release-day additions in [Desgarrón](https://github.com/unclehk2000/desgarron) (NFP), [Gran Rey Cero](https://github.com/unclehk2000/gran-rey-cero) (CPI), [Vizard](https://github.com/unclehk2000/vizard) (FOMC), [Hollow](https://github.com/unclehk2000/hollow) (NFP week, day after FOMC), [Hueco Mundo](https://github.com/unclehk2000/hueco-mundo), and, in [twelfth-division](https://github.com/unclehk2000/twelfth-division), Benihime v3 (CPI / PPI) and Rikugan. Python 3, MPL 2.0.

*Status (8 Dec 2026): the additions studied here ship in the published modules and in [Hueco Mundo](https://github.com/unclehk2000/hueco-mundo), the macro event terminal that runs all four on one TradingView chart.*

![Gran Rey Cero with the Rikugan blend](mocks/GranRey_CPI_2018-02-14.png)

## Question

Rikugan's implied range is R = c × the prior VIX9D close ÷ 100 ÷ √252 × the 18:00 open (c: NQ 1.55, ES 1.12, RTY 1.72, YM 1.13). Does a release day need its own coefficient on R? Does price take the nearer side at release time? Do the consensus surprise and the pre-release VIX9D regime change how the day delivers? And does the move in the first Fibonacci minutes after the release say anything about the rest of the day?

## Data and method

- **Markets:** NQ and ES 1-minute, Jan 2018 – Oct 2026 (18:00–16:59 ET sessions); ZN 1-minute as a cross-check and as the market-implied surprise; RTY and YM daily bars.
- **Events:** 102 NFP, 104 CPI, 105 PPI and 70 FOMC days with data, plus FOMC eves, days after FOMC and NFP-week Mon–Thu, from `study/data/Hueco_Mundo_event_dates_2018_2027.csv`.
- **Consensus:** first prints from two public ForexFactory scrapes ([spoluan/forex-factory-scraper](https://github.com/spoluan/forex-factory-scraper) for 2018–19, [ehsanrs2/forexfactory-scraper](https://github.com/ehsanrs2/forexfactory-scraper) for 2020 – Jan 2026; they agreed on 336 of 336 overlapping actuals), then TradingView's calendar for Feb–Nov 2026. TradingView stores NFP as revised values (Dec 2018 shows 192K; the first print was 312K), so the 2026 NFP surprises use revised actuals. `study/data/consensus.csv`.
- **Rule:** fitted on 2018–24, scored once on 2025–26; a finding counts only if its sign holds in both periods. NQ and ES pooled with each market's sign checked separately; standard errors clustered by day.

## What held (adopted in the indicators)

| Finding | 2018–24 | 2025–26 | Where |
| --- | --- | --- | --- |
| NFP-day session multiplier on R | ×1.16 (95% CI 1.07–1.26) | ×1.28; error 0.400 → 0.319 | Desgarrón |
| CPI-day multiplier | ×1.14 (0.99–1.28) | ×1.08 | Gran Rey Cero, Benihime |
| PPI-day multiplier | ×1.05 (1.01–1.12) | ×1.03 | Benihime, Rikugan |
| FOMC eve (meeting day 1) | ×0.91 (0.78–1.01) | ×0.75; error 0.358 → 0.317 | Vizard |
| Day after FOMC | ×1.29 (1.10–1.43) | ×1.25; error 0.291 → 0.254 | Hollow |
| FOMC day, 18:00–13:59 range vs a normal day | ×0.66 (p < 0.001) | ×0.65 (p < 0.001) | Vizard (morning bands) |
| Release half hour 08:30–08:59, median | NFP 0.42R, CPI 0.38R, PPI 0.21R | 0.43R, 0.42R, 0.26R | release bands |
| Press conference 14:30–14:59, median | 0.47R | 0.55R | Vizard |
| Next band by 17:00 from the band at the release, event − normal | CPI +6.0 pt, PPI +5.7, FOMC +41.6 | +4.3, +10.3, +48.9 | release tags, Rikugan |
| First bar's far end already the post-release extreme (1 min) | NFP 23%, CPI 27%, FOMC 20% (normal 6% / 11%) | 31%, 33%, 18% | ◆ marks |
| NFP range vs ZN's first-5-minute move | +0.19 log pts per σ (p < 0.001) | +0.13 (p 0.09) | ZN rescale, off by default (per-event slopes: `d6_*` in `tables.json`) |

R × the day's multiplier beat ADR20 × the event's median on every event in 2025–26 (mean absolute log error 0.18–0.32 against 0.23–0.43); adding ADR20 to VIX9D did not help.

## What did not

- **Nearest side at release:** taken first about as often as distance alone predicts, d_far ÷ (d_near + d_far): excess −15 to +4 pt in 2018–24, −11 to +17 pt in 2025–26, mixed signs. Two exceptions run the other way and are kept as notes: on CPI the near side of 08:00–08:29 went first 61% of the time against 74% from distance (p 0.004; 72% vs 78% in 2025–26), and after the FOMC statement the near session extreme went first 11 pt less often than on normal days (−5.4 pt). The distance odds still beat a flat rate in 2025–26 (Brier: NFP 30%, CPI 20%, FOMC 8%); a 20% shrink fitted on 2018–24 scored worse (Brier 0.153 vs 0.148), so the indicators show the raw odds.
- **Fibonacci clock:** the move in the first k = 1, 2, 3, 5, 8, 13, 21, 34, 55, 89 minutes does not predict the rest of the day (no significant slope, sign agreement 43–59%) on any event, NQ, ES or ZN.
- **VIX9D regime:** no event × regime interaction (VIX9D ≥ 20, above its 1-year median, VIX9D ≥ VIX3M) for any event in either period; R already carries the regime.
- **Consensus surprise:** the NFP headline miss does not size the day (−0.05 per σ, p 0.30) or set its direction stably; a big core CPI miss widens the day only when VIX9D ≥ 20 (+0.15 per σ, p 0.025), and Pine cannot read the consensus.
- **FOMC day multiplier** (×1.20 → ×0.99), the 14:00 statement-half-hour bands (0.44R → 0.28R), NFP-week Mon–Thu (×0.96 → ×1.10), NFP next-band odds (+4.9 pt, p 0.058).

## Layout

| Path | What it is |
| --- | --- |
| `study/eco_feats.py` | One row per market × day × release minute: levels, first side taken, Fibonacci-minute path |
| `study/eco_cal.py` | Event flags per trading day |
| `study/s_eco_a.py` … `s_eco_f.py` | A event coefficients, B nearest side, C surprise × VIX9D regime, D Fibonacci clock, E release bands and next-band odds, F pooled multipliers and the out-of-sample score |
| `study/s_eco_tables.py` | The tables the indicators read (`study/data/tables.json`) |
| `study/build_cons.py` | Builds `consensus.csv` from the two scrapes and the TradingView exports |
| `study/lib.py`, `hydra.py`, `s_rik_c.py` | Data loader, test helpers ([hydra](https://github.com/unclehk2000/hydra)), Rikugan's prior-VIX9D join |
| `build/blend.py` | Patches the four models with the chosen items; `rebuild.sh` runs the whole build with [pinetools](https://github.com/unclehk2000/pinetools) |
| `build/fix_inline.py`, `seal.py` | TradingView's Oct 2026 input alignment (CW10026); hoisted functions ending on `true` (CE10235) |
| `build/calendar_switch.py` | Points the scripts at the `HM_Calendar` library once it is published |
| `build/patches/` | The exact changes to each script (unified diffs against the 5 Nov 2026 versions; Rikugan against v2) |
| `mocks/mock_blend.py` | The mock-ups, on random high-range release days from the tested data |

No market data is included. Point `lib.py` at your own files with `HM_UPLOADS`, `HM_ATTACH`, `HM_RAW` and `HM_CACHE`, then run `eco_feats.py` before the `s_eco_*` scripts.

## Credits

ICT concepts (*Michael J. Huddleston*). Consensus figures from ForexFactory (via the two scrapes above) and TradingView's economic calendar. VIX9D and VIX3M are Cboe's indices.

## License

Mozilla Public License 2.0, see [LICENSE](LICENSE). © Unclehk2000. *Historical frequencies, not guarantees. Nothing here is financial advice.*
