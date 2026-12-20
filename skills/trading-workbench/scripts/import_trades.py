#!/usr/bin/env python3
"""Converts trade exports from common platforms into the unified trade file used by all scripts.

  python import_trades.py export.csv --out trades.csv [--format auto|ninjatrader|mt5|tradingview|generic]
         [--subtract-commission] [--map pnl=Profit,entry_time=Open Time,...] [--market NQ] [--strategy name]

Output columns (';' separated): entry_time;exit_time;side;entry;exit;pnl;mfe;mae;market;strategy
Detected by header keywords (best effort: export layouts vary by platform version and language):
  ninjatrader : Strategy Analyzer / Performance 'Trades' export (Market pos., Entry time, Exit time, Profit, MAE, MFE ...)
  mt5         : history 'Positions' CSV (Open Time/Time, Close Time, Type, Profit, Commission, Swap)
  tradingview : 'List of trades' export (two rows per trade: Entry/Exit, Date/Time, Profit)
  generic     : any CSV; map columns yourself with --map (keys: entry_time, exit_time, side, entry, exit, pnl, mfe, mae, commission)
Commission: if the file has a commission column the script WARNS; whether 'Profit' already includes it differs by platform and
setting. Check one trade by hand, then add --subtract-commission if Profit is gross.
mfe/mae are written as positive money numbers when the export has them (NinjaTrader MAE/MFE columns)."""
import sys, os, csv, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tw_common import ptime, money, read_rows

ALIASES = {
    "entry_time": ("entry time", "open time", "opentime", "time open", "entry date", "open date", "opened", "entry_time", "date/time"),
    "exit_time": ("exit time", "close time", "closetime", "time close", "exit date", "close date", "closed", "exit_time"),
    "side": ("market pos.", "market position", "market pos", "direction", "side", "type", "action"),
    "entry": ("entry price", "open price", "price open", "entry", "entry_price"),
    "exit": ("exit price", "close price", "price close", "exit", "exit_price"),
    "pnl": ("profit", "net profit", "net p&l", "p&l", "pnl", "realized p&l", "profit usd", "gain/loss", "net_pnl"),
    "mfe": ("mfe", "max favorable excursion"), "mae": ("mae", "max adverse excursion"),
    "commission": ("commission", "commissions", "fees", "fee"), "swap": ("swap",),
}


def side_of(v):
    v = str(v).strip().lower()
    if any(k in v for k in ("long", "buy")): return 1
    if any(k in v for k in ("short", "sell")): return -1
    try: return 1 if float(v) > 0 else -1
    except ValueError: return 0


def find(head, key, used=()):
    for a in ALIASES[key]:
        for i, h in enumerate(head):
            if h == a and i not in used: return i
    return None


def detect(head, rows):
    j = " | ".join(head)
    if "trade #" in head and "signal" in head and any("date" in h for h in head): return "tradingview"
    if "market pos." in head or ("strategy" in head and "entry time" in head and "exit time" in head and "mae" in head): return "ninjatrader"
    if "position" in head or ("symbol" in head and "volume" in head and "swap" in head): return "mt5"
    return "generic"


def parse_tradingview(head, data):
    ti = head.index("trade #"); ty = head.index("type")
    dt = next((i for i, h in enumerate(head) if "date" in h and "time" in h or h == "date/time"), None)
    if dt is None: raise SystemExit(f"TradingView export: no date/time column found in {head}.")
    pr = next((i for i, h in enumerate(head) if h.startswith("price")), None)
    pf = next((i for i, h in enumerate(head) if (h.startswith("profit") or h.startswith("net p&l") or h.startswith("pnl")) and "%" not in h and "cum" not in h), None)
    if pf is None: raise SystemExit(f"TradingView export: no profit column found in {head}. Use --format generic --map pnl=<column>.")
    ru = next((i for i, h in enumerate(head) if (h.startswith("run-up") or h.startswith("favorable")) and "%" not in h), None)
    dd = next((i for i, h in enumerate(head) if (h.startswith("drawdown") or h.startswith("adverse")) and "%" not in h), None)
    by = {}
    for r in data:
        if len(r) <= max(ti, ty, dt, pf): continue
        by.setdefault(r[ti].strip(), []).append(r)
    out = []
    for k, rs in by.items():
        ent = next((r for r in rs if r[ty].strip().lower().startswith("entry")), None)
        ex = next((r for r in rs if r[ty].strip().lower().startswith("exit")), None)
        if not ent or not ex: continue
        t = dict(entry_time=ptime(ent[dt]), exit_time=ptime(ex[dt]), side=side_of(ent[ty]), pnl=money(ex[pf]))
        if pr is not None: t["entry"] = money(ent[pr]); t["exit"] = money(ex[pr])
        if ru is not None and ex[ru].strip(): t["mfe"] = abs(money(ex[ru]))
        if dd is not None and ex[dd].strip(): t["mae"] = abs(money(ex[dd]))
        out.append(t)
    return out, False


def parse_columns(head, data, mapping):
    ix = {}
    for key in ALIASES:
        if key in mapping:
            m = mapping[key].strip().lower()
            if m not in head: raise SystemExit(f"--map {key}={m}: column not found in {head}")
            ix[key] = head.index(m)
    used = set(ix.values())
    # MT5 has two columns named 'time' and two named 'price': first = open, second = close
    if "time" in head and "entry_time" not in ix:
        idx = [i for i, h in enumerate(head) if h == "time"]
        if len(idx) >= 2: ix["entry_time"], ix["exit_time"] = idx[0], idx[1]; used |= set(idx[:2])
    if "price" in head and "entry" not in ix:
        idx = [i for i, h in enumerate(head) if h == "price"]
        if len(idx) >= 2: ix["entry"], ix["exit"] = idx[0], idx[1]; used |= set(idx[:2])
    for key in ALIASES:
        if key in ix: continue
        i = find(head, key, used)
        if i is not None: ix[key] = i; used.add(i)
    for need in ("entry_time", "pnl"):
        if need not in ix: raise SystemExit(f"Could not find a '{need}' column in {head}. Use --map {need}=<column name>.")
    out = []; has_comm = "commission" in ix; skipped = 0
    NON_TRADE = ("balance", "credit", "deposit", "withdraw", "correction", "charge", "bonus", "dividend", "interest", "rebate")
    for r in data:
        if len(r) <= max(ix.values()) or not r[ix["pnl"]].strip(): continue
        if "side" in ix and any(w in r[ix["side"]].strip().lower() for w in NON_TRADE): skipped += 1; continue   # MT5 balance/deposit rows
        try:
            t = dict(entry_time=ptime(r[ix["entry_time"]]), pnl=money(r[ix["pnl"]]))
            t["exit_time"] = ptime(r[ix["exit_time"]]) if "exit_time" in ix and r[ix["exit_time"]].strip() else t["entry_time"]
        except ValueError: continue  # balance rows, deposits, totals
        t["side"] = side_of(r[ix["side"]]) if "side" in ix else 0
        if "side" in ix and t["side"] == 0: skipped += 1; continue
        for k in ("entry", "exit", "mfe", "mae", "commission", "swap"):
            if k in ix and r[ix[k]].strip():
                try: t[k] = abs(money(r[ix[k]])) if k in ("mfe", "mae") else money(r[ix[k]])
                except ValueError: pass
        out.append(t)
    if skipped: print(f"NOTE: skipped {skipped} non-trade row(s) (balance/deposit/unknown direction).")
    return out, has_comm


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file"); p.add_argument("--out", required=True)
    p.add_argument("--format", default="auto", choices=["auto", "ninjatrader", "mt5", "tradingview", "generic"])
    p.add_argument("--subtract-commission", action="store_true"); p.add_argument("--map", default="")
    p.add_argument("--market", default=""); p.add_argument("--strategy", default="")
    a = p.parse_args()
    rows = read_rows(a.file)
    # some exports start with title lines: use the first row that has >= 4 cells and contains a known header word
    hi = next((i for i, r in enumerate(rows) if len(r) >= 4 and any(c.strip().lower() in ("profit", "net profit", "p&l", "trade #", "pnl", "type", "entry time", "open time") for c in r)), 0)
    head = [c.strip().lower() for c in rows[hi]]; data = rows[hi + 1:]
    fmt = detect(head, data) if a.format == "auto" else a.format
    mapping = dict(kv.split("=", 1) for kv in a.map.split(",") if "=" in kv) if a.map else {}
    bad_keys = [k for k in mapping if k not in ALIASES]
    if bad_keys: raise SystemExit(f"--map: unknown key(s) {bad_keys}. Valid: {', '.join(ALIASES)}")
    if fmt == "tradingview" and not mapping: trades, has_comm = parse_tradingview(head, data)
    else: trades, has_comm = parse_columns(head, data, mapping)
    if not trades: raise SystemExit("No trades found. Check the header or use --format generic --map pnl=...,entry_time=...")
    if has_comm and not a.subtract_commission:
        print("NOTE: the file has a commission column. If 'Profit' is GROSS, re-run with --subtract-commission. Check one trade by hand.")
    for t in trades:
        if a.subtract_commission: t["pnl"] -= abs(t.get("commission", 0.0)); t["pnl"] += t.get("swap", 0.0)   # swap is signed (negative = cost)
    trades.sort(key=lambda t: t["entry_time"])
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(["entry_time", "exit_time", "side", "entry", "exit", "pnl", "mfe", "mae", "market", "strategy"])
        for t in trades:
            w.writerow([t["entry_time"], t["exit_time"], t["side"], t.get("entry", ""), t.get("exit", ""), round(t["pnl"], 2),
                        t.get("mfe", ""), t.get("mae", ""), a.market, a.strategy])
    net = sum(t["pnl"] for t in trades)
    print(f"Format: {fmt} | {len(trades)} trades | {trades[0]['entry_time']} to {trades[-1]['entry_time']} | net {net:.2f} -> {a.out}")
    if all(t["side"] == 0 for t in trades): print("NOTE: side not found; side-dependent tests (robustness perm) need --map side=<column>.")


if __name__ == "__main__":
    main()
