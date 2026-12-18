"""Builds data/cards.js from tools/cards_src/*.json.

Card: {id, s: subject id, t: topic label, u: plan task id that unlocks it (null = unlocked from the start), q, a}
A card shows up in reviews once its task `u` is ticked on the dashboard (you studied it).
To add cards: drop a new JSON list into cards_src/ (e.g. math_authored.json) and run this script.
Ids must stay stable (they key the review history in the browser), so never re-id an existing card.
"""
import json
from pathlib import Path
SRC = Path(__file__).resolve().parent / "cards_src"
cards, ids = [], set()
for f in sorted(SRC.glob("*.json")):
    for c in json.loads(f.read_text()):
        assert {"id", "s", "t", "u", "q", "a"} <= c.keys(), (f.name, c)
        assert c["id"] not in ids, ("duplicate id", c["id"])
        ids.add(c["id"]); cards.append(c)
out = Path(__file__).resolve().parent.parent / "data" / "cards.js"
out.write_text("window.CARDS = " + json.dumps(cards, ensure_ascii=False, separators=(",", ":")) + ";\n")
by = {}
for c in cards: by[c["s"]] = by.get(c["s"], 0) + 1
print(len(cards), "cards", by, f"{out.stat().st_size // 1024} KB")
