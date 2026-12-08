# BACKTEST — agy candidate (burst + confirmed entry, wide circuit breaker)

Bot: `main.py` (stdlib-only, deterministic). All numbers below were produced
with the faithful simulator `~/workspace/make-fun/btc-ledger/sim.py`
(`python3 sim.py --kit <kit-dir> --bot python3 main.py`) and with in-process
runs of the same `main.py` module through `sim.Engine` (identical results;
the subprocess run is the authoritative one).

## Practice window (Dec 1–4, 2026, 288 steps, 864 lines)

| metric | value |
|---|---|
| Score | **1.056153 BTC** |
| Final BTC | 1.077448 BTC |
| Worst drawdown | 1.976% |
| Filled trades | 3 |
| Rejected orders | 0 |
| Fees paid | 0.006205 BTC |

Trades (decision step → fill at next step's open):
- Step 130: buy ETH 40% of equity — confirmed path (EMA regime + 32-bar
  Donchian breakout + 24-bar basket momentum +1.5%). Filled step 131.
- Step 230: buy SOL 35% and RAY 24% — burst path (basket +1.2% over 8 bars
  with all three assets up >1.2%). Filled step 231. RAY was capped 25% → 24%
  by the affordability rule (only that much BTC was left after the ETH/SOL
  buys); the cap is what keeps rejected orders at zero.
- No sells. The circuit breaker never fired in the practice window.

Equity (every 24 steps): 1.0000, 1.0000, 1.0000, 1.0000, 1.0000, 1.0000,
0.9979, 0.9985, 0.9972, 0.9959, 1.0224, 1.0658, 1.0807 (final 1.0774 after
end-of-window liquidation fees). Buy-and-hold-all-three for comparison:
final ≈ 1.0882, score ≈ 1.07 — the bot gives up ~1.1% of final BTC versus
buy-and-hold, in exchange for staying out of the flat first half and for a
hard exit rule if the final window turns down instead of up.

Context: house momentum baseline scores 0.620892 (440 trades, fees 0.232 BTC);
leaders' practice scores were ~1.052. This bot is above the leaders' practice
level but **just under the 1.06 aim** — see the note at the bottom.

## Split-half validation (bot run on each half separately)

| half | score | final | drawdown | trades | rejected | fees |
|---|---|---|---|---|---|---|
| 1st half, steps 0–143 (flat) | 0.993405 | 0.996697 | 0.330% | 1 | 0 | 0.002394 |
| 2nd half, steps 144–287 (rally) | 1.049187 | 1.070443 | 1.986% | 3 | 0 | 0.006221 |

- Flat half: the bot is almost entirely out (one small confirmed-path ETH
  entry at step 131, held to a −0.33% loss). Score 0.9934 means a flat final
  window costs ~0.7%, not a blow-up.
- Rally half run standalone: all three assets bought at step 87 of the half
  (= step 231 overall) via the burst path; score 1.0492. The bot does not
  depend on the flat first half to work.

## Parameter sensitivity (practice score; ± one step per parameter)

Baseline (practice 1.0562, boot-flat mean 0.9991 — see below):

| variation | practice | final | DD% | trades | boot-flat mean / min |
|---|---|---|---|---|---|
| baseline | 1.0562 | 1.0774 | 1.98 | 3 | 0.9991 / 0.9893 |
| BURST_N=6 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9988 / 0.9893 |
| BURST_N=10 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9989 / 0.9893 |
| BURST_MIN=0.010 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9947 / 0.9738 |
| BURST_MIN=0.014 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9991 / 0.9893 |
| BURST_COUNT=2 | 1.0593 | 1.0806 | 1.97 | 3 | 0.9900 / 0.9693 |
| BURST_TREND_MIN=+0.005 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9991 / 0.9893 |
| MOM_MIN=0.010 | 1.0542 | 1.0753 | 1.96 | 3 | 0.9933 / 0.9791 |
| MOM_MIN=0.020 | 1.0492 | 1.0704 | 1.99 | 3 | 1.0000 / 1.0000 |
| MOM_N=16 / 32 | 1.0492 | 1.0704 | 1.99 | 3 | 0.9972–0.9988 |
| BAND=0.0015 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9981 / 0.9848 |
| BAND=0.005 | 1.0492 | 1.0704 | 1.99 | 3 | 1.0000 / 1.0000 |
| EMA_FAST=6 / 12 | 1.0562 / 1.0492 | — | — | 3 | 0.9991 / 1.0000 |
| EMA_SLOW=24 / 48 | 1.0492 / 1.0562 | — | — | 3 | 0.9995 / 0.9991 |
| N_BREAK=24 / 48 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9991 / 0.9995 |
| DD_CB=0.02 / 0.04 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9991 / 0.9893 |
| COOLDOWN=6 / 24 | 1.0562 | 1.0774 | 1.98 | 3 | 0.9991 / 0.9893 |
| SIZE 33/33/33 | 1.0561 | 1.0771 | 1.95 | 3 | 0.9992 / 0.9899 |
| USE_BURST=False | 1.0512 | 1.0723 | 1.97 | 3 | 0.9991 / 0.9893 |
| USE_CONFIRMED=False | 1.0492 | 1.0704 | 1.99 | 3 | 1.0000 / 1.0000 |
| USE_TRAIL=True | 1.0281 | 1.0473 | 1.84 | 9 | 0.9992 / 0.9910 |
| USE_REGIME_EXIT=True | 1.0448 | 1.0660 | 1.99 | 5 | 0.9989 / 0.9878 |

Reading: the practice score is flat (1.049–1.059) across almost every
one-step change — the result is driven by *which* entries fire, not by fine
tuning. The two structural findings are robust: (a) per-asset trailing stops
and regime exits both *hurt* (they sell into mid-rally pullback troughs);
(b) the confirmed path's single flat-half entry is worth +0.007 of practice
score (MOM_MIN 0.015 vs 0.020) and costs at most −0.007 in flat conditions.
The breaker value (2–4%) never matters in practice — it is pure insurance
for the unseen window.

## Synthetic generalisation tests (unseen-regime checks)

Built from the practice candles with `sim.load_ratio_candles`:

| scenario | score | final | drawdown | trades | reading |
|---|---|---|---|---|---|
| Flat bootstrap ×20 (first-half steps resampled) | mean 0.9991, min 0.9893 | — | max 0.73% | mean 2.8 | stays ~breakeven in chop |
| Flat, real 1st half repeated ×2 | 0.9904 | 0.9967 | 0.63% | 1 | one small false entry |
| Bear mirror (all returns negated: −9% selloff) | 1.0000 | 1.0000 | 0.00% | 0 | stays out entirely |
| V-shape (selloff then rally) | 1.0477 | 1.0689 | 1.99% | 3 | stays out of the selloff, rides the rally |

Notes on the synthetics: the bootstrap destroys return autocorrelation, so it
is a *pessimistic* chop model (real chop mean-reverts more); the bear mirror
is a *harsh* model (a −9% selloff with −1.45% single bars). The bot scores
≥0.99 in every non-rally scenario and 1.048–1.056 in rally scenarios.

## Why it should generalise (and where it might not)

For generalisation:
- Few, coarse parameters (burst 8 bars / 1.2% / 3-of-3 breadth; EMA 8/32;
  Donchian 32; breaker 3%). The sensitivity table shows no parameter is
  knife-edge: ± one step moves practice by ≤0.007 and never flips a regime
  result.
- The entry requires *unanimity* (all three assets surging) plus a
  non-negative 24-bar trend, which is what keeps it out of single-asset
  pumps, dead-cat bounces, and selloffs in the synthetic tests.
- Only 3 trades in the practice window: fees are 0.62% of equity total, so
  the result is not a fee artefact, and there is no exit rule that can
  churn in the final window (the breaker is the only exit, at 3%).
- Split-half: the bot works standalone on the rally half and stays ~flat on
  the flat half; it does not depend on the specific Dec 1–4 shape.

Honest caveats:
- Practice score 1.0562 is just under the 1.06 aim. A looser burst
  (BURST_COUNT=2, BURST_MIN=1.1%) scores 1.0639 on practice but is worse
  out-of-sample (boot-flat mean 0.9845 vs 0.9991, min 0.9717 vs 0.9893).
  The stricter variant was chosen deliberately; the looser one is a
  one-line change if the parent prefers practice score over robustness.
- The 1.98% drawdown is the rally's own pullbacks (a −1.7% basket dip
  around step 254 and a −1.3% single bar at step 272). It is unavoidable
  for a holder: exits fill at the next open, so no close-based rule can
  dodge a 1-bar dip, and tested exits that try to do so sell the trough.
- The breaker (3%) is untested by the practice window — it never fired
  there. In a genuine crash it exits late by construction (next-open fills
  after a gap-down bar can realise more than the 3% trigger). The V-shape
  test is the only evidence about crash behaviour, and there the stricter
  burst kept the bot out of the selloff entirely, so the breaker itself
  remains unproven — it is insurance, not a tested feature.
- The burst threshold (1.2% over 8 bars) sits ~0.35pp above the flat
  half's max basket 8-bar return (+0.85%). In a livelier final window the
  chop max could exceed it; the 3-of-3 breadth requirement is the main
  defence, and the bootstrap tests suggest it holds (mean 0.9991).

## Determinism / protocol

- Two runs under `python3 -P -s main.py` over the full 864-line practice
  input produce byte-identical decision streams; stderr empty; 864 answers
  for 864 lines; exits promptly at EOF.
- Stdlib only (`json`, `sys`, `collections`); no network, files, env, time,
  or randomness. All decisions are integer/float-deterministic.
