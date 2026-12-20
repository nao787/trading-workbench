# Platforms: idioms, fill models, traps

Facts here are general and version-dependent. Verify against your platform's current docs before relying on a detail.

| | NinjaTrader 8 | Sierra Chart | ATAS | MetaTrader 5 | TradingView (Pine) | TradeStation | Quantower / Tradovate | Python |
|---|---|---|---|---|---|---|---|---|
| Language | C# (NinjaScript) | C++ (ACSIL) | C# (.NET) | MQL5 | Pine | EasyLanguage | C# / REST+WebSocket | any |
| Tick-accurate backtest | Tick Replay / tick series | Replay with tick data | limited, use external | "Every tick based on real ticks" | Bar Magnifier (limited depth) | intrabar order generation, limited | depends on feed | own engine |
| Footprint/order flow in strategies | live or with Tick Replay | yes | yes (native) | no | no strategy access | no | Quantower yes | depends on data |

## NinjaTrader 8
- `Calculate`: OnBarClose is the safe match for backtests; OnEachTick/OnPriceChange only exact with a tick series in the backtest.
- Add a tick series (`AddDataSeries(BarsPeriodType.Tick, 1)`) to settle SL/TP order inside a bar. Check `BarsInProgress`, and `CurrentBars[i] < BarsRequiredToTrade`.
- Avoid order logic that behaves differently in Historical and Realtime state, otherwise live differs from the backtest.
- Intraday-only: use session-close exit settings. Set stop/target before/with the entry (state traps).
- Multi-bot accounts: use unique order/signal names and cancel only your own orders.
- Optimizer results are in-sample: validate with walk-forward.
- Compile/runtime issues users have reported (check against your NinjaTrader version): the generated-code block can be duplicated when a file has non-Windows line endings; enum types used by generated code may need to be declared at namespace/global level; other add-ons that load System.Linq.Async can make LINQ calls ambiguous (CS0012); flattening inside an execution event may not take effect because the position is not yet booked, so send an explicit order and verify.
- NinjaTrader labels bars with their END time; this skill's scripts assume START time unless you pass `--bar-time end`.

## Sierra Chart (ACSIL)
- Guard against multiple triggers per bar (`GetBarHasClosedStatus`, `sc.Index` vs `UpdateStartIndex`). Use Trade Simulation mode for forward tests; tick logic via time-and-sales arrays.

## ATAS
- Changing a setting recalculates the whole history: protect order placement from recalculation passes. Bar time may be exchange time, not display time. Strong order-flow data; backtest tick logic externally.

## MetaTrader 5 (MQL5)
- Strategy Tester: only "Every tick based on real ticks" is honest for SL/TP order. Spread is variable; CFD index/commodity symbols have rollover and session quirks. Use a magic number per EA.

## TradingView (Pine)
- Default strategy settings have zero commission and zero slippage: set them. Orders fill at the NEXT bar open unless `process_orders_on_close`/`calc_on_every_tick` changes that.
- Repainting is the main error source: `request.security` with lookahead, unconfirmed higher-timeframe bars. Use confirmed bars (`barstate.isconfirmed`, offsets).
- Live execution needs a webhook/bridge: latency, duplicate alerts and disconnects are extra failure modes.

## TradeStation (EasyLanguage)
- Enable look-inside-bar / intrabar order generation or the order of fills is guessed. Set `MaxBarsBack`. Enter commissions or the report ignores them.

## Quantower / Tradovate / Rithmic
- Tradovate API: token expiry, rate limits, reconnect logic must be tested. Rithmic API data/licence terms apply.

## Python (vectorbt, backtrader, own engine)
- Vectorised engines assume intrabar order; book a stop inside the fill bar explicitly. Spot-check ten random trades by hand against the real platform.

## Porting a strategy between platforms (equality test)
1. Write rules in plain text/pseudocode: signal, entry, SL, TP, flat time, sizing.
2. Rebuild on the target platform with the SAME data and period.
3. Compare trade lists (count, timestamps, prices). A deviation above ~2% in count or net means a cause must be found before developing further.
4. Typical causes: timezone/DST, session template (ETH vs RTH), bar timestamp (start vs end), contract roll, tick rounding, fees.
