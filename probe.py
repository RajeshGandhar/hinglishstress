"""Run the normaliser on sentences that a reviewer wrote (data/probe.txt) and count how many come out right.

    python probe.py [--save results/probe.json] [--show]

A sentence is right when its cleaned text contains every text in the third column and none in the fourth, as whole
words. Groups A, B and C were used to fix the normaliser, so only their first run (results/probe_first_run.json) says
anything about new text. Group D was written after that fix; its first run is results/probe_d_first_run.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from normalizer import normalize

HERE = Path(__file__).parent


def _within(words: str, text: str) -> bool:
    """Whole words only: 1200 is not within 12000000000."""
    return f" {words} " in f" {text} "


def run(path: Path = HERE / "data" / "probe.txt") -> dict:
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    groups: dict[str, dict] = {}
    misses = []
    for line in raw.decode("utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        group, sentence, has, has_not = (line.split("\t") + ["", ""])[:4]
        text = normalize(sentence).text
        missing = [h for h in has.split("|") if h and not _within(h, text)]
        unwanted = [h for h in has_not.split("|") if h and _within(h, text)]
        count = groups.setdefault(group, {"right": 0, "total": 0})
        count["total"] += 1
        count["right"] += not missing and not unwanted
        if missing or unwanted:
            misses.append({"group": group, "sentence": sentence, "cleaned": text, "missing": missing, "unwanted": unwanted})
    total = {k: sum(g[k] for g in groups.values()) for k in ("right", "total")}
    return {"sha256": hashlib.sha256(raw).hexdigest(), "groups": dict(sorted(groups.items())), "all": total, "misses": misses}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--save")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    result = run()
    for group, count in result["groups"].items():
        print(f"group {group}: {count['right']} of {count['total']} right")
    if args.show:
        for miss in result["misses"]:
            print(f"  {miss['sentence']!r} -> {miss['cleaned']!r}  missing {miss['missing']} unwanted {miss['unwanted']}")
    if args.save:
        Path(args.save).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
