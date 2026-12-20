#!/usr/bin/env python3
"""Multi-timeframe grid backtest with out-of-sample split and cost model (standard library only).

Examples:
  python mtf_backtest.py data.csv --strat breakout --tf 1,5,15,60 --grid "n=10,20,40;sl=20,40;tp=40,80" --split 0.7
  python mtf_backtest.py ticks.csv --strat orb --open 09:30 --tf 1,5 --grid "m=15,30;sl=40;tp=80" --out trades.csv

Data: CSV, with or without header. Bars: time,open,high,low,close[,volume]. Ticks: time,price[,...].
Header-less NinjaTrader exports (yyyyMMdd HHmmss;o;h;l;c;v and tick files) are recognised.
Time formats: 'YYYY-MM-DD HH:MM:SS', 'YYYYMMDD HHMMSS', ISO, 'DD.MM.YYYY HH:MM', 'MM/DD/YYYY hh:mm:ss AM'.
Time is NOT converted: --open/--flat are in the timezone of the file.
BAR TIMESTAMPS: this script assumes each bar is labelled with its START time. Some platforms (NinjaTrader bar
exports) label bars with the END time: pass --bar-time end so timestamps are shifted back by one base bar.
Strategies: breakout(n), macross(f,s), rsirev(n,lo,hi), orb(m). Common: sl, tp (ticks, 0 = off).
Timeframes: 1..240 minutes (intraday only). Daily bars are not supported by this engine.
Rules: signal at bar close, entry at the next bar's open, never in a bar where a position was already open at the
open (no same-bar re-entry), SL before TP when both are inside one bar (pessimistic), gap through a stop fills at
the open, flat before --flat (a bar that would run past the flat time is not entered and open positions are closed
at its open). MFE/MAE are approximated from bar extremes. Then run tick_verify.py."""
import sys, os, csv, argparse, itertools, statistics
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import ptime, price_table
from audit import report


def load(path, bar_end=False):
    head, rows = price_table(path)
    tick = "price" in head or "open" not in head
    out = []
    ti = head.index("time") if "time" in head else (head.index("datetime") if "datetime" in head else 0)
    if tick:
        pi = head.index("price") if "price" in head else 1
        cur = None; key = None
        for r in rows:
            try: t = ptime(r[ti]); pr = float(r[pi].replace(",", "."))
            except (ValueError, IndexError): continue
            k = t.replace(second=0, microsecond=0)
            if k != key:
                if cur: out.append(tuple(cur))
                cur = [k, pr, pr, pr, pr]; key = k
            else:
                cur[2] = max(cur[2], pr); cur[3] = min(cur[3], pr); cur[4] = pr
        if cur: out.append(tuple(cur))
    else:
        try: ix = [head.index(c) for c in ("open", "high", "low", "close")]
        except ValueError: raise SystemExit(f"{path}: need columns open,high,low,close (found {head})")
        for r in rows:
            try: out.append((ptime(r[ti]), *[float(r[i].replace(",", ".")) for i in ix]))
            except (ValueError, IndexError): continue
    if not out: raise SystemExit(f"{path}: no usable rows (check delimiter, header and time format)")
    out.sort(key=lambda b: b[0])
    if bar_end and not tick:
        steps = [(out[i][0] - out[i - 1][0]).total_seconds() for i in range(1, min(len(out), 2000)) if out[i][0].date() == out[i - 1][0].date()]
        step = timedelta(seconds=statistics.median(steps)) if steps else timedelta(minutes=1)
        out = [(b[0] - step, *b[1:]) for b in out]
    return out


def resample(b, m):
    if m <= 1: return b
    out = []; cur = None; key = None
    for t, o, h, l, c in b:
        mins = t.hour * 60 + t.minute; k = (t.date(), mins // m)
        if k != key:
            if cur: out.append(tuple(cur))
            cur = [datetime.combine(t.date(), datetime.min.time()) + timedelta(minutes=(mins // m) * m), o, h, l, c]; key = k
        else:
            cur[2] = max(cur[2], h); cur[3] = min(cur[3], l); cur[4] = c
    if cur: out.append(tuple(cur))
    return out


def sma(v, n, i):
    return sum(v[i - n + 1:i + 1]) / n if i >= n - 1 else None


def validate(strat, P, tf, open_t):
    if tf < 1 or tf > 240: raise SystemExit(f"--tf {tf}: this engine supports 1..240 minute bars (intraday). Daily bars are not supported.")
    if strat == "macross" and int(P.get("f", 10)) >= int(P.get("s", 30)): raise SystemExit("macross: fast period f must be smaller than slow period s.")
    if strat == "orb":
        m = int(P.get("m", 15))
        if tf > m or m % tf: raise SystemExit(f"orb: range length m={m} must be a multiple of the bar size ({tf} min), otherwise the range silently changes.")
        if (open_t.hour * 60 + open_t.minute) % tf: raise SystemExit(f"orb: --open {open_t:%H:%M} is not aligned to {tf}-minute bars.")


def signals(name, b, P, open_t):
    n = len(b); sig = [0] * n; C = [x[4] for x in b]
    if name == "breakout":
        k = int(P.get("n", 20))
        for i in range(k, n):
            if C[i] > max(x[2] for x in b[i - k:i]): sig[i] = 1
            elif C[i] < min(x[3] for x in b[i - k:i]): sig[i] = -1
    elif name == "macross":
        f, s = int(P.get("f", 10)), int(P.get("s", 30))
        for i in range(s, n):
            a, bb, a0, b0 = sma(C, f, i), sma(C, s, i), sma(C, f, i - 1), sma(C, s, i - 1)
            if a > bb and a0 <= b0: sig[i] = 1
            elif a < bb and a0 >= b0: sig[i] = -1
    elif name == "rsirev":
        k = int(P.get("n", 14)); lo, hi = P.get("lo", 30), P.get("hi", 70)
        ag = al = 0.0
        for i in range(1, n):
            d = C[i] - C[i - 1]; g, l = max(d, 0), max(-d, 0)
            if i <= k:
                ag += g / k; al += l / k
                if i < k: continue
            else:
                ag = (ag * (k - 1) + g) / k; al = (al * (k - 1) + l) / k
            rsi = 100 if al == 0 else 100 - 100 / (1 + ag / al)
            if rsi < lo: sig[i] = 1
            elif rsi > hi: sig[i] = -1
    elif name == "orb":
        m = int(P.get("m", 15)); day = None; done = False; hi = lo = None
        for i, x in enumerate(b):
            t = x[0]
            if t.date() != day: day = t.date(); done = False; hi = lo = None
            st = datetime.combine(t.date(), open_t); en = st + timedelta(minutes=m)
            if st <= t < en:
                hi = x[2] if hi is None else max(hi, x[2]); lo = x[3] if lo is None else min(lo, x[3])
            elif t >= en and hi is not None and not done:
                if x[4] > hi: sig[i] = 1; done = True
                elif x[4] < lo: sig[i] = -1; done = True
    else:
        raise SystemExit(f"Unknown strategy: {name}")
    return sig


def _hit(pos, o, h, l):
    s, sl_, tp_ = pos["s"], pos["sl"], pos["tp"]
    if s == 1:
        if sl_ is not None and l <= sl_: return ("sl", min(o, sl_))
        if tp_ is not None and h >= tp_: return ("tp", max(o, tp_))
    else:
        if sl_ is not None and h >= sl_: return ("sl", max(o, sl_))
        if tp_ is not None and l <= tp_: return ("tp", min(o, tp_))
    return None


def _adverse(pos, h, l):
    """On an exit bar the adverse extreme of the bar (it did not reach the stop) still counts for MAE; the favorable extreme does not (exit price caps it)."""
    if pos["s"] == 1: pos["lo"] = min(pos["lo"], l)
    else: pos["hi"] = max(pos["hi"], h)


def close(pos, px, xt, why, tick, tv, fee, slip):
    hi = max(pos["hi"], px); lo = min(pos["lo"], px); e = pos["e"]
    mfe = ((hi - e) if pos["s"] == 1 else (e - lo)) / tick * tv
    mae = ((e - lo) if pos["s"] == 1 else (hi - e)) / tick * tv
    pnl = (px - e) * pos["s"] / tick * tv - fee - 2 * slip * tv
    return dict(entry_time=pos["t"], exit_time=xt, side=pos["s"], entry=e, exit=px, sl_ticks=pos["slt"], tp_ticks=pos["tpt"],
                pnl=pnl, mfe=max(mfe, 0.0), mae=max(mae, 0.0), reason=why)


def run(b, sig, sl, tp, tick, tv, fee, slip, flat_t, tf=1):
    trades = []; pos = None; step = timedelta(minutes=tf)
    for i in range(1, len(b)):
        t, o, h, l, c = b[i]
        over = t + step > datetime.combine(t.date(), flat_t)
        if pos and (t.date() != pos["d"] or over):
            if t.date() != pos["d"]: px, xt = b[i - 1][4], b[i - 1][0] + step
            else: px, xt = o, t
            trades.append(close(pos, px, xt, "time", tick, tv, fee, slip)); pos = None
        had = pos is not None
        if pos:
            hit = _hit(pos, o, h, l)
            if hit: _adverse(pos, h, l); trades.append(close(pos, hit[1], t, hit[0], tick, tv, fee, slip)); pos = None
            else: pos["hi"] = max(pos["hi"], h); pos["lo"] = min(pos["lo"], l)
        if not pos and not had and sig[i - 1] != 0 and not over and t.date() == b[i - 1][0].date():
            s = sig[i - 1]
            pos = dict(s=s, e=o, t=t, d=t.date(), sl=(o - s * sl * tick if sl else None), tp=(o + s * tp * tick if tp else None),
                       slt=sl, tpt=tp, hi=o, lo=o)
            hit = _hit(pos, o, h, l)
            if hit: _adverse(pos, h, l); trades.append(close(pos, hit[1], t, hit[0], tick, tv, fee, slip)); pos = None
            else: pos["hi"] = h; pos["lo"] = l
    if pos: trades.append(close(pos, b[-1][4], b[-1][0] + step, "end", tick, tv, fee, slip))
    return trades


def parse_grid(g, strat):
    d = {}
    for part in (g or "").split(";"):
        if "=" in part:
            k, v = part.split("="); d[k.strip()] = [float(x) for x in v.split(",")]
    d.setdefault("sl", [0]); d.setdefault("tp", [0])
    keys = list(d); return [dict(zip(keys, c)) for c in itertools.product(*[d[k] for k in keys])]


def write_trades(path, trades):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["entry_time", "exit_time", "side", "entry", "exit", "sl_ticks", "tp_ticks", "pnl", "mfe", "mae", "reason"])
        for t in trades:
            w.writerow([t["entry_time"], t["exit_time"], t["side"], t["entry"], t["exit"], t["sl_ticks"], t["tp_ticks"],
                        round(t["pnl"], 2), round(t["mfe"], 2), round(t["mae"], 2), t["reason"]])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("--strat", required=True)
    p.add_argument("--tf", default="1,5,15,60"); p.add_argument("--grid", default="")
    p.add_argument("--split", type=float, default=0.7, help="in-sample share, chronological (0 = no split)")
    p.add_argument("--tick", type=float, default=0.25); p.add_argument("--tickvalue", type=float, default=5.0)
    p.add_argument("--fee", type=float, default=1.0, help="round-turn cost per trade (money)")
    p.add_argument("--slip", type=float, default=0.5, help="slippage in ticks per side")
    p.add_argument("--open", default="09:30"); p.add_argument("--flat", default="15:55")
    p.add_argument("--bar-time", choices=["start", "end"], default="start", help="what the bar timestamps in the file mean")
    p.add_argument("--dd", type=float, default=2000); p.add_argument("--target", type=float, default=3000)
    p.add_argument("--out"); a = p.parse_args()
    hm = lambda s: datetime.strptime(s, "%H:%M").time()
    base = load(a.file, a.bar_time == "end")
    steps = sorted((base[i][0] - base[i - 1][0]).total_seconds() for i in range(1, min(len(base), 5000)))
    if steps and steps[len(steps) // 2] >= 20 * 3600: raise SystemExit("The file looks like DAILY bars. This engine is intraday-only (1..240 minute bars from minute or tick data).")
    print(f"{len(base)} base bars, {base[0][0]} to {base[-1][0]}")
    combos = parse_grid(a.grid, a.strat); tfs = [int(x) for x in a.tf.split(",")]
    for m in tfs:
        for P in combos: validate(a.strat, P, m, hm(a.open))
    k_all = len(combos) * len(tfs)
    print(f"Variants in total: {len(combos)} parameter sets x {len(tfs)} timeframes = {k_all}  (feeds the significance bar)\n")
    res = []
    for m in tfs:
        b = resample(base, m)
        cut = int(len(b) * a.split) if 0 < a.split < 1 else len(b)
        for P in combos:
            sp = {k: v for k, v in P.items() if k not in ("sl", "tp")}
            sg = signals(a.strat, b, sp, hm(a.open))
            tr = run(b, sg, P["sl"], P["tp"], a.tick, a.tickvalue, a.fee, a.slip, hm(a.flat), m)
            tin = [t for t in tr if t["entry_time"] <= b[cut - 1][0]]; tout = [t for t in tr if t["entry_time"] > b[cut - 1][0]]
            res.append((sum(t["pnl"] for t in tin), m, P, tin, tout, tr))
    res.sort(key=lambda r: -r[0])
    print("Top 5 in-sample (timeframe | params | net IS | trades IS | net OOS | trades OOS):")
    for net, m, P, tin, tout, tr in res[:5]:
        print(f"  {m:>4}m | {P} | {net:9.0f} | {len(tin):4d} | {sum(t['pnl'] for t in tout):9.0f} | {len(tout):4d}")
    pos_is = sum(1 for r in res if r[0] > 0)
    print(f"\n{pos_is} of {len(res)} variants are profitable in-sample (pure noise would give roughly half).")
    net, m, P, tin, tout, tr = res[0]
    print(f"\n=== Best variant: {m} min, {P} ===")
    pn = lambda ts: [t["pnl"] for t in ts]
    if a.split and 0 < a.split < 1:
        report(pn(tin), k_all, a.dd, a.target, label="[In-sample] ")
        print()
        report(pn(tout), 1, a.dd, a.target, label="[Out-of-sample, the honest part] ")
    else:
        report(pn(tr), k_all, a.dd, a.target)
    if a.out:
        write_trades(a.out, tr)
        print(f"\nTrades of the best variant: {a.out}  (next: tick_verify.py, prop_sim.py)")


if __name__ == "__main__":
    main()
