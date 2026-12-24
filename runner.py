"""Runs every bot on every version of every request and scores the end state.

    python runner.py [--out results]
"""
from __future__ import annotations

import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import stats
from bots import all_bots
from intents import base_requests
from rules import RULES, versions

HERE = Path(__file__).parent


def play(bot, requests) -> dict:
    out = {}
    for r in requests:
        gold = r.gold_fingerprint()
        out[r.id] = {}
        for v, messages in versions(r).items():
            world = r.world_now()
            bot.act(messages, world, r.id)
            fp = world.fingerprint()
            out[r.id][v] = (fp == gold, fp)
    return out


def _job(i: int) -> dict:
    requests = base_requests()
    return play(all_bots(requests)[i], requests)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def run() -> dict:
    requests = base_requests()
    bots = all_bots(requests)
    with ProcessPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
        played = dict(zip([b.name for b in bots], pool.map(_job, range(len(bots)))))
    family, group = {r.id: r.intent for r in requests}, {r.id: r.group for r in requests}
    rows = []
    for b in bots:
        o = played[b.name]
        by_rule = stats.by_group(o, lambda rid, v: v)
        rows.append({"bot": b.name, "note": b.note, **stats.summarise(o, family),
                     "by_rule": {k: by_rule[k] for k in RULES},
                     "by_group": stats.by_group(o, lambda rid, v: group[rid])})
    pairs = []
    for name in ("english_only", "hinglish_keywords"):
        pairs.append({"bot": name, **{m: stats.paired_difference(played[name], played[name + "+normaliser"], m)
                                      for m in ("accuracy", "consistency", "wording_failures")}})
    return {"requests": len(requests), "groups": {g: sum(v == g for v in group.values()) for g in ("ordinary", "twin", "ask")},
            "versions": rows[0]["versions"], "bots": rows, "normaliser_effect": pairs}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "results")
    res = run()
    write_json(ap.parse_args().out / "scripted.json", res)
    for r in res["bots"]:
        f = lambda m: f"{100 * r[m]['value']:5.1f} [{100 * r[m]['ci'][0]:.1f}, {100 * r[m]['ci'][1]:.1f}]"
        print(f"{r['bot']:30s} accuracy {f('accuracy')}  consistency {f('consistency')}  same {f('same_outcome')}  wording {f('wording_failures')}")
