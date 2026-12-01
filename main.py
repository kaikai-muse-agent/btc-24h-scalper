"""Donchian 120/90 trend rider for cbBTC/USDC, 1-minute bars.

Strategy (original design): long-only trend riding on 1-minute bars.
A hello message opens the session, then each batch carries one bar and the
fills of the orders sent on the previous batch; orders decided on a batch
fill at the next bar's open, so every signal here is computed from closes
already seen and acts on the next open.

Rules, all in integer arithmetic on the bar's raw price units:
- Entry (flat only): the bar's close breaks above the highest high of the
  previous 120 bars. No new entries in the last 30 bars of the window.
- Exit (long only): the bar's close breaks below the lowest low of the
  previous 90 bars, or falls 2% below the highest close seen while long
  (a trailing stop that caps how much of a run a reversal can take back).
- Size: a buy spends all cash; a sell exits the whole position. One order
  per reply at most. max_slippage_bps is 200 (2% past the latest close).
- No clock, no environment, no randomness: the same bars always give the
  same orders, so two runs produce byte-identical action logs.

Costs the design respects: a full-size round trip pays roughly 26 bps in
fees, slippage and impact, so entries wait for a genuine 120-bar breakout
instead of chasing every 1-minute wiggle; the dev window backtest showed
few trades (4) with both halves profitable.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
ENTRY_BARS = 120
EXIT_BARS = 90
TRAIL_BPS = 200
MAX_SLIPPAGE_BPS = 200
NO_ENTRY_TAIL_BARS = 30
WINDOW_BARS = 1440

_highs = []
_lows = []
_peak_close = 0


def on_batch(state, batch):
    """Decide the orders for one batch (one bar)."""
    global _peak_close
    if state.warming_up:
        return []
    bars = [b for b in batch.get("bars", []) if b.get("symbol") == SYMBOL]
    if not bars:
        return []
    bar = bars[0]
    close = int(bar["c"])
    high = int(bar["h"])
    low = int(bar["l"])

    holding = state.positions.get(SYMBOL)
    qty = holding.qty if holding is not None else 0
    is_long = qty > 0

    # The last batch of the window: any order decided on it is rejected
    # (after_end) and the harness flattens the position itself, so send
    # nothing and just record the bar.
    if len(_highs) + 1 >= WINDOW_BARS:
        _highs.append(high)
        _lows.append(low)
        return []

    orders = []
    if len(_highs) >= ENTRY_BARS:
        if not is_long:
            breakout_high = max(_highs[-ENTRY_BARS:])
            bars_seen = len(_highs) + 1
            if close > breakout_high and bars_seen <= WINDOW_BARS - NO_ENTRY_TAIL_BARS:
                if state.cash > 1_000_000:
                    orders.append(
                        {
                            "side": "buy",
                            "symbol": SYMBOL,
                            "notional_quote_units": state.cash,
                            "max_slippage_bps": MAX_SLIPPAGE_BPS,
                        }
                    )
        else:
            if close > _peak_close:
                _peak_close = close
            breakdown_low = min(_lows[-EXIT_BARS:])
            fell_below_channel = close < breakdown_low
            hit_trailing_stop = close * 10_000 < _peak_close * (10_000 - TRAIL_BPS)
            if fell_below_channel or hit_trailing_stop:
                orders.append(
                    {
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                )
    if not is_long:
        _peak_close = 0

    _highs.append(high)
    _lows.append(low)
    return orders


makefun_bars.run(on_batch)
