# STRATEGY — agy candidate

Plain-language description of how the bot decides. It trades only ETH, SOL
and RAY against BTC, on 15-minute candles, and it is long-only (it never
shorts). It makes very few trades on purpose: every round trip costs 0.6% in
fees, and the score multiplies the final BTC by (1 − worst drawdown), so a
trade has to earn its keep twice over.

## The one idea

Altcoins usually move together against BTC. So instead of watching each coin
on its own, the bot watches a **basket**: 40% ETH, 35% SOL, 25% RAY, each
coin's price divided by the price when the bot first saw it (so the basket
starts at 1.0). The weights are roughly inverse-volatility — RAY jumps
around the most, so it gets the smallest weight. Nearly every decision is
taken from this basket, which cancels out single-coin noise before any money
moves.

## When it buys

There are two ways in, and either one can trigger a buy. A buy is always for
a fixed share of total equity: 40% ETH, 35% SOL, 25% RAY (capped at whatever
BTC is actually left in the balance, so a buy is never rejected for lack of
funds).

**Path A — the burst (the main entry).** Buy when, over the last 8 bars
(2 hours), the basket is up more than 1.2% **and** all three coins
individually are up more than 1.2% over the same 8 bars **and** the basket is
not down over the last 24 bars. The "all three" rule is the point: a move
that all three coins make together is a market move; a move one coin makes
alone is usually noise or a pump. The "not down over 24 bars" rule keeps the
bot from buying a dead-cat bounce in the middle of a selloff. In the practice
window this fired once, at step 230, right as the big rally started.

**Path B — the confirmed trend (the fallback).** Buy a coin when the basket's
fast average (8 bars) is above its slow average (32 bars) by more than 0.3%,
**and** that coin just closed above its highest close of the last 32 bars,
**and** the basket is up more than 1.5% over the last 24 bars. This catches a
rally that grinds upward slowly and never prints one sharp 8-bar burst.
In the practice window this fired once, for ETH at step 130, during a small
pop in the flat first half.

After any exit, a coin cannot be bought again for 12 bars (3 hours).

## When it sells

It almost never sells. There are deliberately **no** trailing stops and **no**
"trend turned down, get out" rule. Both were tested and both lost money: the
rally contains sharp 1–4 bar pullbacks of about 2% that always recover, and
any close-based exit sells into the bottom of those pullbacks (fills happen
at the *next* candle's open, so the exit is always late) and then pays 0.6%
in fees to get back in.

The only exit is a **circuit breaker**: if total equity falls more than 3%
below its highest point since the bot last held nothing, sell everything
back to BTC. The 3% is deliberately wide — wider than any normal pullback in
the practice window (worst was 1.98%) — so it only fires in a genuine crash,
not in ordinary noise. Two safeguards around it: once the breaker has fired,
the fast burst entry is disabled for the rest of the window (only the slow
confirmed entry may buy again), so the bot cannot get whipsawed in and out
of a falling market; and the "highest point" reference resets once the bot
is fully back in BTC, so an old peak can never lock it out of trading
forever.

At the end of the window the engine liquidates any open positions
automatically, so the bot takes no special action near the end.

## What it keeps track of

The bot mirrors the exchange's own bookkeeping exactly: its BTC balance,
how much of each coin it holds, and which orders are still waiting to fill
(an order decided on one candle fills at the *next* candle's open). That is
how it knows a buy it is about to place is affordable, and that it never
tries to sell a coin it does not hold. In backtests it had zero rejected
orders.

## What it does in each kind of market

- **Rally (like the practice window's second half):** buys the burst early
  and holds to the end. Practice score 1.0562, final 1.0774 BTC.
- **Flat/choppy:** stays almost entirely in BTC. Practice first half scored
  0.9934 (one small false entry); synthetic flat windows average 0.9991.
- **Selloff:** stays out (a mirrored −9% selloff scored exactly 1.0000 with
  zero trades) or, if already in, exits via the 3% breaker.
- **Selloff then rally (V-shape):** stays out of the down leg, buys the
  recovery; synthetic V-shape scored 1.0477.
