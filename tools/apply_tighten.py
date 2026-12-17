#!/usr/bin/env python3
"""Tighten 13 slightly verbose lines across 7 ELS files so ELS.BIN fits 100% in-place at LBA 14984."""

import json

PATH = "work/translation/en/els_strings_work.json"
EDITS = {
    # Saves 1+ B in ELS/0136 & ELS/0143
    "U1092": "[Filtz]\nDamn! My suit can't take any more!!\nI'm falling back for now!!",
    # Saves 1+ B in ELS/0264
    "U1873": "[Tatsuya]\nWe made it to the Invader supply\nbase, sure, but...",
    # Saves 21+ B in ELS/0493
    "U3046": "Fortress Cannon: Anti-ship gun",
    "U2984": "Tatsuya Uraga: GSDF WO",
    "U2765": "Cures all except OVERHEAT",
    "U3038": "Folk: Invader air fighter",
    # Saves 24+ B in ELS/0228
    "U1763": "[Hozumi]\nWatch your tongue, Lieutenant.\nThe other units are gearing up\nto march on the forward base.▼",
    "U1757": "[Ayase]\nSeriously. Instead of avoiding\nlosses, they treat their troops\nlike cannon fodder.",
    # Saves 24+ B in ELS/0410
    "U2273": "[Hozumi]\nImpossible...\nSomething that huge is appearing\nright in front of us?!▼",
    "U2274": "[Hozumi]\nAll nearby ships, emergency\nevasion! Move!!",
    # Saves 31+ B in ELS/0208
    "U1706": "[Kleingert]\nW-Wait, Lance! I planned to join\nthe government and secure an\napology for you...",
    "U1697": "[Kleingert]\nI got caught in the battle. I'll\nfall to Earth at this rate.\nRescue me now!",
    "U1699": "[Kleingert]\n...Didn't expect to run into you\nhere.",
}

rows = json.load(open(PATH, encoding="utf-8"))
by_id = {r["id"]: r for r in rows}
for uid, new_en in EDITS.items():
    by_id[uid]["en"] = new_en
json.dump(rows, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"Tightened {len(EDITS)} rows.")
