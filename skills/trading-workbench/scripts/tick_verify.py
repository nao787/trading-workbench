#!/usr/bin/env python3
"""Re-checks bar-based backtest trades against real ticks (standard library only).
Question: inside the bar, was the stop or the target touched first? Bar tests guess; ticks know.

  python tick_verify.py trades.csv ticks.csv [--tick 0.25] [--tickvalue 5] [--fee 1] [--slip 0.5]

trades.csv = output of mtf_backtest.py --out (entry_time;exit_time;side;sl_ticks;tp_ticks;pnl;reason ...)
ticks.csv  = time,price[,...] sorted by time (header-less NinjaTrader tick files work). Streams the file.
Entry = first tick at/after entry_time (market order) plus slippage; SL/TP are measured from the tick price
(without slippage); time exits (reason time/end) = first tick at/after exit_time; SL/TP trades run until a hit
or the end of the day. Bar timestamps mark the bar START, so exits are not forced to the bar's exit_time."""
import sys, os, csv, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import ptime, read_rows, price_table
from audit import report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("trades"); p.add_argument("ticks")
    p.add_argument("--tick", type=float, default=0.25); p.add_argument("--tickvalue", type=float, default=5.0)
    p.add_argument("--fee", type=float, default=1.0); p.add_argument("--slip", type=float, default=0.5)
    a = p.parse_args()
    rows = read_rows(a.trades); hd = [c.strip().lower() for c in rows[0]]
    for need in ("entry_time", "exit_time", "side", "sl_ticks", "tp_ticks", "pnl"):
        if need not in hd: raise SystemExit(f"{a.trades}: column {need} missing. tick_verify needs the file written by mtf_backtest.py --out.")
    T = []
    for r in rows[1:]:
        d = dict(zip(hd, r)); z = ("", "None", "0", "0.0")
        T.append(dict(et=ptime(d["entry_time"]), xt=ptime(d["exit_time"]), s=int(float(d["side"])),
                      sl=float(d["sl_ticks"]) if d["sl_ticks"] not in z else 0, tp=float(d["tp_ticks"]) if d["tp_ticks"] not in z else 0,
                      bar=float(d["pnl"]), why=d.get("reason", "time"), e=None, res=None))
    if not T: raise SystemExit("No trades in the trades file.")
    T.sort(key=lambda t: t["et"]); nxt = 0; active = []
    head, it = price_table(a.ticks)
    ti = head.index("time") if "time" in head else 0
    pi = head.index("price") if "price" in head else 1
    slip = a.slip * a.tick; last = None; used = 0
    cost_exit = a.fee + a.slip * a.tickvalue
    for r in it:
        if nxt >= len(T) and not active: break
        try: t = ptime(r[ti]); px = float(r[pi].replace(",", "."))
        except (ValueError, IndexError): continue
        used += 1
        if last is not None and last[0].date() != t.date():
            for x in active[:]:  # day change: flat at the last tick of the previous day
                x["res"] = "day"; x["pnl"] = (last[1] - x["e"]) * x["s"] / a.tick * a.tickvalue - cost_exit; active.remove(x)
        last = (t, px)
        while nxt < len(T) and T[nxt]["et"] <= t:
            x = T[nxt]; x["e"] = px + x["s"] * slip
            x["slp"] = px - x["s"] * x["sl"] * a.tick if x["sl"] else None
            x["tpp"] = px + x["s"] * x["tp"] * a.tick if x["tp"] else None
            active.append(x); nxt += 1
        for x in active[:]:
            s = x["s"]; out = None
            if x["slp"] is not None and (px - x["slp"]) * s <= 0: out = (px if (px - x["slp"]) * s < 0 else x["slp"], "sl")
            elif x["tpp"] is not None and (px - x["tpp"]) * s >= 0: out = (x["tpp"], "tp")
            elif x["why"] in ("time", "end") and t >= x["xt"]: out = (px, "time")
            if out:
                x["res"] = out[1]; x["pnl"] = (out[0] - x["e"]) * s / a.tick * a.tickvalue - cost_exit  # entry slippage is inside e
                active.remove(x)
    if last is not None:
        for x in active:  # file ended while open: close at the last tick, flag it
            x["res"] = "eof"; x["pnl"] = (last[1] - x["e"]) * x["s"] / a.tick * a.tickvalue - cost_exit
    done = [x for x in T if x["res"]]
    print(f"{len(done)} of {len(T)} trades found in the ticks ({len(T)-len(done)} without tick data in range)")
    if not done: return
    b = sum(x["bar"] for x in done); k = sum(x["pnl"] for x in done)
    flips = sum(1 for x in done if (x["bar"] > 0) != (x["pnl"] > 0))
    print(f"Net per bar test: {b:.0f} | net per ticks: {k:.0f} | difference {k-b:+.0f}")
    print(f"Trades flipping between win and loss: {flips} ({100*flips/len(done):.0f}%)")
    report([x["pnl"] for x in done], 1, label="[Tick result] ")


if __name__ == "__main__":
    main()
