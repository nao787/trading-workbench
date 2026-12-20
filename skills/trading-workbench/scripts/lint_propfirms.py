#!/usr/bin/env python3
"""Validates propfirms/*.json (standard library only). Exit code 1 on errors.
  python lint_propfirms.py
Checks: valid JSON, required keys, slug == filename, sources with https URL, last_checked date format,
confidence value, drawdown types from the allowed set, no promo/referral language, 'high' confidence needs
drawdown + payout + automation info, fetched dates not after last_checked."""
import os, re, json, glob, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PF = os.path.join(HERE, "..", "propfirms")
REQ = ("name", "slug", "market", "website", "sources", "last_checked", "account_models", "confidence")
DD = {"static", "trailing-intraday", "trailing-eod", "other", None}
BAD = re.compile(r"promo|coupon|discount|referral|affiliate (link|code|program)|use code|% off|\bcode\s+[A-Z0-9]{3,}", re.I)
errs = []; warns = []; n = 0
for fp in sorted(glob.glob(os.path.join(PF, "*.json"))):
    base = os.path.basename(fp)
    if base.startswith("_"): continue
    n += 1
    try: r = json.load(open(fp, encoding="utf-8"))
    except Exception as e: errs.append(f"{base}: invalid JSON ({e})"); continue
    for k in REQ:
        if k not in r: errs.append(f"{base}: missing key {k}")
    if r.get("slug") != base[:-5]: errs.append(f"{base}: slug {r.get('slug')!r} != filename")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("last_checked", ""))): errs.append(f"{base}: last_checked must be YYYY-MM-DD")
    if r.get("confidence") not in ("high", "medium", "low"): errs.append(f"{base}: confidence must be high|medium|low")
    for s in r.get("sources", []):
        if not str(s.get("url", "")).startswith("https://"): errs.append(f"{base}: source URL not https: {s.get('url')}")
        if str(s.get("fetched", "")) > str(r.get("last_checked", "")): errs.append(f"{base}: fetched after last_checked")
    if not r.get("sources"): errs.append(f"{base}: no sources")
    types = set()
    for m in r.get("account_models", []):
        t = (m.get("drawdown") or {}).get("type")
        if t not in DD: errs.append(f"{base}: unknown drawdown.type {t!r} in {m.get('name')}")
        types.add(t)
    txt = json.dumps(r, ensure_ascii=False)
    for mt in BAD.finditer(txt):
        warns.append(f"{base}: promo/referral-like text: {txt[max(0,mt.start()-30):mt.end()+30]!r}")
    if r.get("confidence") == "high":
        fs = r.get("funded_stage") or {}; tr = r.get("trading_rules") or {}
        if not types - {None}: errs.append(f"{base}: confidence high but no drawdown type")
        if not fs.get("payout_conditions"): errs.append(f"{base}: confidence high but no payout_conditions")
        if not tr.get("bots_ea_policy"): errs.append(f"{base}: confidence high but no bots_ea_policy")
for w in warns: print("WARN ", w)
for e in errs: print("ERROR", e)
print(f"{n} files checked, {len(errs)} errors, {len(warns)} warnings")
sys.exit(1 if errs else 0)
