"""Test the normaliser on text somebody else wrote: Hinglish ToolBench (Rehan Chouhan, CC BY 4.0).

    python external_check.py path/to/test.jsonl [--save results/external.json] [--show]

The file is not copied into this repository. Get it from
https://huggingface.co/datasets/Rehan2424/hinglish-toolbench (data/test.jsonl).
Only one-message, one-call examples with a plain date or amount argument are used. A value counts as found when the
labelled date or amount is among the values the normaliser writes; past readings are dropped for these tools, because
all of them look forward.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json

from normalizer import normalize

DATE_TOOLS = {"search_trains", "search_flights", "get_weather"}
AMOUNT_TOOLS = {"transfer_money", "recharge_mobile", "pay_bill", "convert_currency"}


def run(path: str) -> dict:
    raw = open(path, "rb").read()
    out = {}
    misses = []
    for line in raw.decode("utf-8").splitlines():
        ex = json.loads(line)
        calls = json.loads(ex["tool_calls"] or "[]")
        if len(ex["messages"]) != 1 or len(calls) != 1:
            continue
        name, args = calls[0]["name"], calls[0]["arguments"]
        today = dt.date.fromisoformat(ex["now"][:10])
        text = ex["messages"][0]["content"]
        if name in DATE_TOOLS and "date" in args and "return_date" not in args:
            kind, gold = "date", args["date"]
        elif name in AMOUNT_TOOLS and "amount" in args:
            kind, gold = "amount", args["amount"]
        else:
            continue
        spans = normalize(text, today=today).spans
        if kind == "date":
            got = [v for s in spans if s.kind == "date" for v in s.value if v >= today.isoformat()]
        else:
            got = [s.value for s in spans if s.kind in ("amount", "number")]
        for key in (kind, f"{kind}/{ex['script']}"):
            c = out.setdefault(key, {"found": 0, "total": 0})
            c["total"] += 1
            c["found"] += gold in got
        if gold not in got:
            misses.append((kind, text, gold, got))
    return {"dataset": "Rehan2424/hinglish-toolbench", "sha256": hashlib.sha256(raw).hexdigest(),
            "scores": dict(sorted(out.items())), "_misses": misses}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--save")
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args()
    res = run(a.path)
    misses = res.pop("_misses")
    print(json.dumps(res["scores"], indent=1))
    for m in misses[: a.show]:
        print(*m, sep=" | ")
    if a.save:
        with open(a.save, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1)
