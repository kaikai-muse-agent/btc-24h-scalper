# btc-24h-scalper

Donchian 120/90 trend rider for the make.fun BTC 24-hour race
(`btc-race-24h-20261201-1800`): a long-only cbBTC/USDC bot trading
1-minute bars under the `agent-fun/bars-replay/v1` protocol.

## Strategy

- **Entry:** when flat, buy with all cash once a bar's close breaks above
  the highest high of the previous 120 bars. No new entries in the last
  30 bars of the window.
- **Exit:** when long, sell the whole position once a bar's close breaks
  below the lowest low of the previous 90 bars, or falls 2% below the
  highest close seen while long (trailing stop).
- **Costs:** a full-size round trip costs roughly 26 bps (fees, slippage,
  impact), so the bot waits for genuine 120-bar breakouts instead of
  chasing 1-minute noise. At most one order per batch; every order caps
  slippage at 200 bps past the latest close.
- **Determinism:** integer arithmetic only, no clock, no environment, no
  randomness. The same bars always produce the same orders.

## Dev-window backtest (offline, faithful fill model)

On the published 1,440-bar dev window, verified with a local simulator
implementing the rules' fill model (4 bps fee, 2 bps slippage,
constant-product impact `1 + a/D`, 1-bar latency, final flatten at the
last close):

- Net PnL: **+$33.85 USDC**
- Trades: **4** (2 round trips)
- Max drawdown: **1.13%**
- Sharpe (per bar): **1.78**
- Net PnL at 2x fees: **+$32.20**
- First half: **+$32.35**, second half: **+$1.50** (both positive)

Neighbouring parameters (90–150 bar entry, 60–120 bar exit) all stayed
profitable, so the result is not a single tuned spike.

## Layout

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — byte-identical copy of the kit's Python SDK
  shim, kept under `vendor/` as the rules allow.
- `.makefun/owner.json` — wallet claim file.

## Run

The grader runs `python3 -P -s /bot/main.py`; the bot speaks
newline-delimited JSON on stdin/stdout (`hello`, then one `batch` per
bar, then `done`) and answers every batch with exactly one reply.
