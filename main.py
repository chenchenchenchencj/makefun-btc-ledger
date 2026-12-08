#!/usr/bin/env python3
"""BTC Ledger bot — broad-burst entry with a wide drawdown circuit breaker.

Design (see STRATEGY.md):
  * One normalised basket index (inverse-vol weights 40/35/25) is tracked
    with a fast/slow EMA pair.
  * Entry path A (burst): the basket surges >1.2% over 8 bars with ALL THREE
    assets individually up >1.2% over the same 8 bars, and the basket's
    24-bar return is not negative (no dead-cat bounce in a downtrend).
  * Entry path B (confirmed fallback): basket EMA_fast > EMA_slow*(1+BAND)
    AND per-asset close above its 32-bar high AND basket 24-bar return
    >1.5%. Catches slow-grinding rallies that never print a sharp burst.
  * Exits: NO trailing stop and NO regime exit (both tested: they sell into
    mid-rally pullback troughs and destroy score). The only exit is a
    portfolio circuit breaker: equity >3% below its running peak flattens
    everything to BTC. The peak reference rebases once fully flat, and after
    a breaker trip only path B may re-enter (never the fast burst path).
  * Full internal ledger (BTC balance, per-asset qty, pending orders)
    mirrors the engine so buys are never unaffordable and sells never
    exceed holdings. Buy sizes are capped at what the BTC balance affords.

Stdlib only, deterministic, stdin/stdout lockstep per protocol
agent-fun/btc-ledger/v1.
"""
import json
import sys
from collections import deque

STEP_MS = 15 * 60_000
PBTC_PER_BTC = 10 ** 12
QTY_PER_UNIT = 10 ** 12
BPS = 10_000
FEE_BPS = 30
HOLD = {"action": "hold"}
ASSETS = ("ETH", "SOL", "RAY")

# --- Strategy parameters (tuned on the practice window, see BACKTEST.md) ---
PARAMS = {
    "N_BREAK": 32,        # Donchian lookback (bars) for per-asset breakout
    "EMA_FAST": 8,         # basket fast EMA length
    "EMA_SLOW": 32,        # basket slow EMA length
    "BAND": 0.003,         # hysteresis band on the basket EMA regime (fraction)
    "TRAIL_K": 4.0,        # trailing-stop width in ATR units
    "TRAIL_FLOOR": 0.015,  # minimum trailing-stop width (fraction)
    "DD_CB": 0.03,         # portfolio peak-drawdown circuit breaker (fraction)
    "COOLDOWN": 12,        # bars after an exit before re-entry
    "MOM_N": 24,           # basket momentum lookback (bars) for entry confirmation
    "MOM_MIN": 0.015,      # min basket return over MOM_N bars to enter (fraction)
    "BURST_N": 8,          # short-window burst lookback (bars)
    "BURST_MIN": 0.012,    # min basket return over BURST_N bars for a burst entry
    "BURST_COUNT": 3,      # min number of assets also up > BURST_MIN over BURST_N
    "BURST_TREND_MIN": 0.0,  # burst also needs basket 24-bar return above this (not a downtrend)
    "SIZE": {"ETH": 40, "SOL": 35, "RAY": 25},  # buy pct of equity per asset
    "USE_DONCHIAN": True,  # require per-asset breakout on top of regime
    "USE_TRAIL": False,    # per-asset trailing stop (off: proven to sell troughs)
    "USE_REGIME_EXIT": False,  # exit when basket regime turns bearish (off: same reason)
    "USE_BURST": True,     # fast burst entry path
    "USE_CONFIRMED": True,  # slow regime+breakout entry path (fallback)
}


def after_fee(x):
    return (x * (BPS - FEE_BPS)) // BPS


def value(qty, price):
    return (qty * price) // QTY_PER_UNIT


class AssetState:
    __slots__ = ("closes", "rets", "base", "qty", "pending", "highest",
                 "cooldown_until", "atr")

    def __init__(self):
        self.closes = deque(maxlen=128)  # closes, oldest first (excl. current)
        self.rets = deque(maxlen=20)     # |close-to-close return| fractions
        self.base = None                 # first close seen (basket normalisation)
        self.qty = 0                     # units held (qty units, 1e12 per unit)
        self.pending = None              # (side, t_decided, amount) amount: spend pBTC for buy, qty for sell
        self.highest = None              # highest close since entry (int pBTC)
        self.cooldown_until = -1         # step index; re-entry allowed at >= this
        self.atr = None                  # SMA of |ret| over last <=20 bars (fraction)


class Bot:
    def __init__(self, params=None):
        self.p = dict(PARAMS)
        if params:
            self.p.update(params)
        self.assets = {a: AssetState() for a in ASSETS}
        self.btc = PBTC_PER_BTC         # modelled BTC balance (pBTC)
        self.latest = {}                 # asset -> latest close (int pBTC)
        self.step = -1                   # step index (distinct t values seen)
        self.last_t = None
        self.peak = PBTC_PER_BTC        # running peak equity (pBTC)
        self.ema_fast = None
        self.ema_slow = None
        self.breaker_hit = False  # once the breaker has fired, the fast burst
        # path stays disabled; only the slow confirmed path may re-enter
        self.trace = []  # filled only when PARAMS["TRACE"] is set (debugging)
        self.alpha_fast = 2.0 / (self.p["EMA_FAST"] + 1)
        self.alpha_slow = 2.0 / (self.p["EMA_SLOW"] + 1)

    # ---- ledger helpers (mirror the engine exactly) ----
    def equity(self):
        e = self.btc
        for a, st in self.assets.items():
            if st.qty > 0 and a in self.latest:
                e += value(st.qty, self.latest[a])
        return e

    def _apply_fill(self, asset, t, open_):
        """A pending order decided at t-STEP_MS fills at this candle's open."""
        st = self.assets[asset]
        pend = st.pending
        if pend is None:
            return
        side, t_dec, amount = pend
        st.pending = None
        if t != t_dec + STEP_MS:
            return  # missed step / no candle: order was rejected, nothing changes
        if side == "buy":
            q = (after_fee(amount) * QTY_PER_UNIT) // open_
            if q == 0:
                return
            self.btc -= amount
            st.qty += q
            st.highest = open_
        else:  # sell
            q = amount
            gross = value(q, open_)
            self.btc += after_fee(gross)
            st.qty -= q
            if st.qty <= 0:
                st.qty = 0
                st.highest = None

    def _pending_buy_spend(self):
        return sum(st.pending[2] for st in self.assets.values()
                   if st.pending is not None and st.pending[0] == "buy")

    # ---- indicators ----
    def _basket(self):
        """Weighted normalised basket level from latest closes."""
        tot = 0.0
        wsum = 0.0
        for a, w in (("ETH", 0.40), ("SOL", 0.35), ("RAY", 0.25)):
            st = self.assets[a]
            if st.base is None or a not in self.latest:
                continue
            tot += w * (self.latest[a] / st.base)
            wsum += w
        if wsum == 0:
            return None
        return tot / wsum

    def _update_indicators(self, asset, close):
        st = self.assets[asset]
        if st.closes:
            prev = st.closes[-1]
            if prev > 0:
                st.rets.append(abs(close - prev) / prev)
        st.closes.append(close)
        st.atr = (sum(st.rets) / len(st.rets)) if st.rets else None
        b = self._basket()
        if b is not None:
            if self.ema_fast is None:
                self.ema_fast = b
                self.ema_slow = b
            else:
                self.ema_fast += self.alpha_fast * (b - self.ema_fast)
                self.ema_slow += self.alpha_slow * (b - self.ema_slow)

    def _basket_return(self, n):
        """Basket return over the last n bars (fraction), or None."""
        now = 0.0
        old = 0.0
        for a, w in (("ETH", 0.40), ("SOL", 0.35), ("RAY", 0.25)):
            st = self.assets[a]
            if st.base is None or len(st.closes) <= n:
                return None
            now += w * (st.closes[-1] / st.base)
            old += w * (st.closes[-1 - n] / st.base)
        if old <= 0:
            return None
        return now / old - 1.0

    def _basket_momentum(self):
        return self._basket_return(self.p["MOM_N"])

    def _burst(self):
        """True when the basket has just surged: short-window basket return
        above BURST_MIN with at least BURST_COUNT assets surging too."""
        n = self.p["BURST_N"]
        b = self._basket_return(n)
        if b is None or b < self.p["BURST_MIN"]:
            return False
        # Not a dead-cat bounce: the basket must not be in a downtrend over
        # the last 24 bars (this is what keeps us out of selloffs, where
        # short surges are bounces inside a falling market).
        trend = self._basket_return(24)
        if trend is None or trend < self.p["BURST_TREND_MIN"]:
            return False
        cnt = 0
        for a in ASSETS:
            st = self.assets[a]
            if len(st.closes) > n and st.closes[-1] > st.closes[-1 - n] * (1.0 + self.p["BURST_MIN"]):
                cnt += 1
        return cnt >= self.p["BURST_COUNT"]

    def _regime_bullish(self):
        if self.ema_fast is None or self.ema_slow is None:
            return False
        return self.ema_fast > self.ema_slow * (1.0 + self.p["BAND"])

    def _regime_bearish(self):
        if self.ema_fast is None or self.ema_slow is None:
            return False
        return self.ema_fast < self.ema_slow * (1.0 - self.p["BAND"])

    # ---- decision ----
    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if asset not in self.assets or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)
        st = self.assets[asset]

        if self.last_t is None or t > self.last_t:
            self.step += 1
            self.last_t = t
        # A pending order decided on this asset's previous line fills at this
        # candle's open (only when this is the very next step).
        self._apply_fill(asset, t, o)
        self.latest[asset] = k
        if st.base is None:
            st.base = k
        self._update_indicators(asset, k)

        # Track peak equity; circuit breaker flattens everything.
        eq = self.equity()
        if eq > self.peak:
            self.peak = eq
        # Rebase the drawdown reference whenever fully flat (nothing held,
        # nothing in flight): the breaker then measures drawdown within the
        # current invested episode, and a stale peak can never lock the bot
        # out of re-entering forever after a stop-out.
        if not any(s2.qty > 0 or s2.pending is not None for s2 in self.assets.values()):
            self.peak = eq
        if self.p.get("TRACE"):
            prev_high = None
            if len(st.closes) >= 2:
                prev_high = max(list(st.closes)[:-1][-self.p["N_BREAK"]:])
            self.trace.append({
                "step": self.step, "asset": asset, "close": k,
                "prev_high": prev_high, "fast": self.ema_fast,
                "slow": self.ema_slow, "bull": self._regime_bullish(),
                "bear": self._regime_bearish(), "qty": st.qty,
                "pending": st.pending, "btc": self.btc, "eq": eq,
                "peak": self.peak, "highest": st.highest, "atr": st.atr,
            })
        if self.peak > 0 and eq < self.peak * (1.0 - self.p["DD_CB"]):
            # Breaker active: sell this asset if held, otherwise do nothing
            # (never enter while the breaker is active). The peak rebases
            # once fully flat, so entries can resume after the cooldown.
            if st.qty > 0 and st.pending is None:
                st.pending = ("sell", t, st.qty)
                st.cooldown_until = self.step + self.p["COOLDOWN"]
                self.breaker_hit = True
                return {"action": "sell", "pct": 100}
            return HOLD

        holding = st.qty > 0
        if holding:
            if st.highest is None or k > st.highest:
                st.highest = k
            # Trailing stop from the highest close since entry.
            if self.p["USE_TRAIL"] and st.highest is not None and st.atr:
                width = max(self.p["TRAIL_K"] * st.atr, self.p["TRAIL_FLOOR"])
                if k < st.highest * (1.0 - width):
                    if st.pending is None:
                        st.pending = ("sell", t, st.qty)
                        st.cooldown_until = self.step + self.p["COOLDOWN"]
                        return {"action": "sell", "pct": 100}
                    return HOLD
            # Basket regime turned bearish.
            if self.p["USE_REGIME_EXIT"] and self._regime_bearish():
                if st.pending is None:
                    st.pending = ("sell", t, st.qty)
                    st.cooldown_until = self.step + self.p["COOLDOWN"]
                    return {"action": "sell", "pct": 100}
                return HOLD
            return HOLD

        # Not holding: consider entry. Two paths:
        #  A) burst: a broad short-window surge (catches a jump as it starts);
        #  B) confirmed: basket regime bullish + per-asset Donchian breakout
        #     + 24-bar basket momentum (catches a slow-grinding rally).
        if st.pending is not None:
            return HOLD  # a buy is already in flight
        if self.step < st.cooldown_until:
            return HOLD
        if len(st.closes) < self.p["N_BREAK"] + 1:
            return HOLD  # not enough history for a breakout read
        burst = self.p["USE_BURST"] and not self.breaker_hit and self._burst()
        confirmed = False
        if not burst and self.p["USE_CONFIRMED"]:
            if self._regime_bullish():
                mom = self._basket_momentum()
                if mom is not None and mom >= self.p["MOM_MIN"]:
                    confirmed = True
                    if self.p["USE_DONCHIAN"]:
                        prev_high = max(list(st.closes)[:-1][-self.p["N_BREAK"]:])
                        if k <= prev_high:
                            confirmed = False
        if not burst and not confirmed:
            return HOLD
        pct = self.p["SIZE"][asset]
        # Cap the buy at what the BTC balance can actually afford (buys are
        # sized on equity, but the balance only holds the undeployed part).
        afford = ((self.btc - self._pending_buy_spend()) * 100) // eq
        if afford < pct:
            pct = afford
        if pct < 20:
            return HOLD
        want = (eq * pct) // 100
        if want <= 0:
            return HOLD
        st.pending = ("buy", t, want)
        return {"action": "buy", "pct": pct}


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
