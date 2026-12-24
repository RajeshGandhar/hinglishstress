"""Human review of 150 sampled rewrites.

    python review.py                    build review/index.html (open it in any browser, no network needed)
    python review.py import FILE        check a saved file and store it as results/human_review.json
    python review.py status
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import random
import sys
from pathlib import Path

from intents import base_requests
from rules import RULES, rewrite, versions
from runner import HERE, write_json

SAMPLE = 150
SAVED = HERE / "results" / "human_review.json"


def meaning(req) -> str:
    """The correct outcome in plain English, so the reviewer can judge the meaning."""
    if req.gold is None:
        return "Not clear if past or future: the bot should ask which date."
    tool, args = req.gold
    rec = req.records.get(args.get("record_id"), {})
    bits = [tool.replace("_", " ")]
    if rec:
        day = lambda iso: dt.date.fromisoformat(iso).strftime("%d %b")
        when = f"ordered {day(rec['placed'])}, arriving {day(rec['date'])}" if "placed" in rec else day(rec["date"])
        bits.append(f"{rec['who']}" + (f" ({when})" if req.group == "twin" else ""))
    for k, v in args.items():
        if k == "date":
            v = dt.date.fromisoformat(v).strftime("%a %d %b %Y")
        if k != "record_id":
            bits.append(f"{k}: {v}")
    return ", ".join(bits)


def sample() -> list[dict]:
    """Every rule except the two starting texts, in equal shares."""
    rng, reqs = random.Random("human-review"), base_requests()
    names = [r for r in RULES if r not in ("english", "roman")]
    items = []
    for i, rule in enumerate(names):
        have = [r for r in reqs if rule in versions(r)]
        for r in rng.sample(have, SAMPLE // len(names) + (i < SAMPLE % len(names))):
            items.append({"id": f"{r.id}:{rule}", "rule": rule, "keeps": RULES[rule].keeps, "world": r.world,
                          "from": rewrite(r, "roman")[0], "to": rewrite(r, rule), "meaning": meaning(r)})
    rng.shuffle(items)
    return items


def sample_sha(items) -> str:
    return hashlib.sha256(json.dumps(items, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def build(out: Path) -> Path:
    items = sample()
    data = json.dumps({"sha": sample_sha(items), "items": items}, ensure_ascii=False).replace("<", "\\u003c")
    html = (HERE / "web" / "review.html").read_text(encoding="utf-8").replace("/*DATA*/null", data)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8", newline="\n")
    return out / "index.html"


def validate(data: dict) -> str | None:
    items = sample()
    if data.get("sample_sha256") != sample_sha(items):
        return "this file is for a different sample of rewrites"
    got = data.get("decisions", {})
    if set(got) - {i["id"] for i in items} or set(got.values()) - {"approve", "reject"}:
        return "unknown items or answers"
    return None if len(got) == SAMPLE else f"{len(got)} of {SAMPLE} answered"


def status() -> dict:
    if not SAVED.exists():
        return {"status": "awaiting human review", "approved": None, "rejected": None}
    data = json.loads(SAVED.read_text(encoding="utf-8"))
    why = validate(data)
    if why:
        return {"status": f"awaiting human review ({why})", "approved": None, "rejected": None}
    v = list(data["decisions"].values())
    return {"status": "reviewed", "approved": v.count("approve"), "rejected": v.count("reject")}


if __name__ == "__main__":
    if sys.argv[1:2] == ["import"]:
        data = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        problem = validate(data)
        if problem:
            sys.exit(f"Not stored: {problem}")
        write_json(SAVED, data)
        print(status())
    elif sys.argv[1:2] == ["status"]:
        print(status())
    else:
        print("Open", build(HERE / "review"))
