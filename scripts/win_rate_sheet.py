#!/usr/bin/env python3
"""Add ads from the SyncWith Win_rate sheet to data/meta_created.json.

The sheet has one row per ad per ad set: Account name, Ad Name, Ad set creation
time, Amount spent. Ads already in meta_created.json keep their Meta "Date
created" and spend. New ads use the earliest ad set creation time, because
SyncWith does not expose the ad's own creation date.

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


def money(v):
    return round(float(str(v or "0").replace("$", "").replace(",", "") or 0), 2)


def main(path):
    dest = ROOT / "data" / "meta_created.json"
    mc = json.loads(dest.read_text())
    known = {(a["a"], a["n"].strip()) for a in mc["ads"]}
    fresh = {}
    sheet_end = mc["export_end"]
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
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
    mc["ads"].extend(fresh.values())
    mc["sheet_end"] = sheet_end
    mc["sheet_source"] = "SyncWith Win_rate, ad set creation time"
    dest.write_text(json.dumps(mc, separators=(",", ":")))
    print(f"kept {len(known)} ads through {mc['export_end']}; added {len(fresh)} ads from the sheet through {sheet_end}")


if __name__ == "__main__":
    main(sys.argv[1])
