#!/usr/bin/env python3
"""Rebuild the post-export ads in data/meta_created.json from the SyncWith Win_rate sheet.

The sheet has one row per ad per ad set: Account name, Ad Name, Ad set creation
time, Amount spent. SyncWith puts a title row above those headers. Ads already in
the Meta seed keep their "Date created" and spend. Every other ad is replaced
from the sheet, using the earliest ad set creation time, because SyncWith does
not expose the ad's own creation date.

    python3 scripts/win_rate_sheet.py raw/win_rate.csv
"""
import csv
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ACCOUNTS = {
    "AD ACC 6 (-5)": "act_1431743774796886",
    "SLD Ad Acc 1 (-5)": "act_2138674693666259",
    "5099 - V3 - PIN 1816 MUSA CC 01 - Pinnacle": "act_805669362399011",
}
COLUMNS = ("Account name", "Ad Name", "Ad set creation time", "Amount spent")


def money(v):
    return round(float(str(v or "0").replace("$", "").replace(",", "") or 0), 2)


def sheet_rows(path):
    """Yield dict rows. The SyncWith title row, if present, sits above the header."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        raw = list(csv.reader(fh))
    header_at = next((i for i, row in enumerate(raw) if row and row[0].strip() == "Account name"), None)
    if header_at is None:
        raise ValueError("Win_rate sheet is missing the Account name header")
    header = [c.strip() for c in raw[header_at]]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise ValueError("Win_rate sheet is missing columns: " + ", ".join(missing))
    for row in raw[header_at + 1:]:
        if not any(cell.strip() for cell in row):
            continue
        yield {header[i]: (row[i] if i < len(row) else "") for i in range(len(header))}


def merge(path):
    dest = ROOT / "data" / "meta_created.json"
    mc = json.loads(dest.read_text())
    seed = [a for a in mc["ads"] if a.get("src") != "adset"]
    known = {(a["a"], a["n"].strip()) for a in seed}
    fresh = {}
    sheet_end = mc["export_end"]
    for r in sheet_rows(path):
        acct = ACCOUNTS.get((r.get("Account name") or "").strip())
        name = (r.get("Ad Name") or "").strip()
        created = (r.get("Ad set creation time") or "")[:10]
        if not (acct and name and created):
            continue
        sheet_end = max(sheet_end, created)
        key = (acct, name)
        if key in known:
            continue
        row = fresh.get(key)
        if row is None:
            fresh[key] = {"n": name, "a": acct, "c": created, "s": money(r.get("Amount spent")), "src": "adset"}
        else:
            row["c"] = min(row["c"], created)
            row["s"] = round(row["s"] + money(r.get("Amount spent")), 2)
    if not fresh:
        raise ValueError("Win_rate sheet produced no ads that are missing from the Meta seed")
    mc["ads"] = seed + list(fresh.values())
    mc["sheet_end"] = sheet_end
    mc["sheet_source"] = "SyncWith Win_rate, ad set creation time"
    dest.write_text(json.dumps(mc, separators=(",", ":")))
    print(f"kept {len(seed)} seed ads through {mc['export_end']}; rebuilt {len(fresh)} ads from the sheet through {sheet_end}")
    return len(fresh)


def main(path):
    merge(path)


if __name__ == "__main__":
    main(sys.argv[1])
