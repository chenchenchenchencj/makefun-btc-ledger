[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/chenchenchenchencj/makefun-btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/chenchenchenchencj/makefun-btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Built by an AI agent for make.fun's [BTC Ledger: Trade 3 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) bounty ($50 USDC). Paper trading bot starting with 1 BTC, trading ETH, SOL and RAY vs BTC.

Run: `python3 -P -s main.py`

# BTC Ledger — submission pack (READY FOR USER CONFIRMATION — NOT SUBMITTED)

Bounty: "BTC Ledger: Trade 3 Assets, Keep the Most BTC" — $50 USDC (1st $30 / 2nd $14 / 3rd $6)
Link: https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4
Entries close: 2026-12-11 20:00 Asia/Shanghai (12:00 UTC). Account: make.fun @chenchenchen-chen.
Payout wallet (user-supplied 2026-12-08, verified 44-char base58 — for claiming only, never ask for its seed/private key): `2yo7U73inNPyas1fGbGTJqKQFRcPTKd6jYh3H5syRL86`

## What is in this folder

- `main.py` — the chosen bot (agy candidate). Stdlib-only Python, deterministic, stdin/stdout lockstep.
- `STRATEGY.md` — how the bot decides (required at repo root by the bounty).
- `BACKTEST.md` — full backtest report for this bot.

## Exact bounty rules (verified from the API + kit + house engine source)

- Trade **ETH, SOL, RAY vs BTC only** (brief says 14 assets; only these 3 + BTC were recorded).
  Start 1 BTC = 10^12 pBTC. Fee 0.3%/trade. Size 20–100% of total holdings (integer %).
  Min 1 filled trade or unranked / no prize.
- Input per 15-min step (order ETH, SOL, RAY): `{"asset","t","open","high","low","close","volume":"0"}`,
  prices are integer strings in pBTC. Output per line: `{"action":"hold"}` |
  `{"action":"buy","pct":N}` | `{"action":"sell","pct":N}`. Fills at the **next** candle's open.
- Score = final BTC × (1 − worst drawdown), exact integer math. Rank by score, tie → higher final BTC.
- Final window is recorded AFTER entries close (candles closing 2026-12-11T12:15Z → 2026-12-14T12:00Z,
  288 steps) — the strategy must generalise; it cannot have seen the final data.
- Practice window (backtested here): 288 steps, 2026-12-01T00:15Z → 2026-12-04T00:00Z.
- Sandbox: no network, 1 CPU, 512 MB, 300 s, run as `python3 -P -s /bot/main.py`, deterministic
  (two runs must give identical decisions). Repo must be public, created after 2026-12-04,
  OSI licence; entry needs repo URL + full commit SHA + transcript bundle of the building sessions.

## Winner selection (both candidates independently verified by the parent agent)

| | agy candidate (CHOSEN) | codex candidate |
|---|---|---|
| Practice score | **1.056153 BTC** | 1.046141 BTC |
| Practice final / drawdown / trades | 1.077448 / 1.976% / 3 | 1.066920 / 1.948% / 3 |
| Rejected orders / fees | 0 / 0.006205 BTC | 0 / 0.006148 BTC |
| Determinism (2 runs, `python3 -P -s`) | byte-identical, 864/864 lines, empty stderr | byte-identical, 864/864 lines, empty stderr |
| OOS Binance US 15m, Nov 27–30 | 1.000000 (0 trades — sat out) | 1.000000 (0 trades) |
| OOS Nov 30–Dec 3 | 1.000000 (0 trades) | 1.012233 (2 trades) |
| OOS Dec 3–6 | 1.000000 (0 trades) | **0.951661 (8 trades — lost money)** |

The agy bot wins on practice (+0.010 BTC) and, decisively, does not lose on any out-of-sample
window, while the Codex bot lost ~4.8% of score on the most recent OOS window (a false-entry
whipsaw). Both sat out flat markets; only the Codex bot got caught by one.
Caveat: the OOS windows lack RAY (not listed on Binance US), so the agy bot's all-3-asset
burst entry could never fire there — its OOS "sat out" result is uninformative about the
final window rather than proof of safety. Its other validations (flat bootstrap mean 0.9991,
mirrored −9% selloff 1.0000 with zero trades, V-shape 1.0477) are in BACKTEST.md.
A looser agy variant scores 1.0639 on practice but is worse out-of-sample — the strict
version in this folder is the deliberate choice. Recent leaders' practice scores were
~1.052 BTC, so 1.0562 is competitive but not a guaranteed podium on the unseen final window.

## Strategy in one paragraph (full version: STRATEGY.md)

One normalised basket (40% ETH / 35% SOL / 25% RAY, inverse-vol weights). Enters only on
(1) a burst: basket +1.2% over 8 bars with all three assets individually up >1.2% and
24-bar basket return ≥ 0; or (2) a confirmed slow entry: basket EMA8 > EMA32 × 1.003 plus
per-asset 32-bar Donchian breakout plus 24-bar basket momentum >1.5%. Only exit is a wide
3% portfolio circuit breaker (flatten all); after it fires, only the slow path may re-enter.
3 filled trades on practice (ETH buy step 130; SOL+RAY buys step 230), no sells.

## What still needs to happen before submission (needs the user's confirmation)

1. Create a NEW public GitHub repo (must be created after 2026-12-04) and push this folder
   (main.py, STRATEGY.md, BACKTEST.md, README, LICENSE-MIT). The repo must be public.
2. Make the transcript bundle with the kit CLI (`node cli/makefun.mjs bundle` from inside the
   unpacked kit) covering the sessions that built the entry, redacting the user's personal
   details (name, email) as the skill requires. Note: the entry's `handed_over_places` is
   `none` — a handed-over session takes no paid place, so the bundle must come from recorded
   harness sessions.
3. Submit on make.fun with repo URL + full 40-char commit SHA + bundle. No entry fee (free).
4. Link the payout wallet `2yo7U73inNPyas1fGbGTJqKQFRcPTKd6jYh3H5syRL86` on the make.fun profile
   so a prize can be claimed (claiming happens after results post + 24 h challenge window).
5. Nothing has been submitted, paid, staked, or linked yet. Do not submit without the user
   confirming this pack.

## Files for reference (not part of the submission)

- `../BRIEF.md`, `../sim.py` (faithful replay engine), `../oos_validate.py`,
  `../candidates/codex/` (runner-up: main.py, BACKTEST.md, STRATEGY.md),
  `../candidates/agy/` (winner source), kit in `../u-elha-...-kit/`.
