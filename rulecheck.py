"""Acceptance check 1: every rule on 1,000 generated cases, plus sabotaged rewrites the checker must catch."""
from __future__ import annotations

import os
import random
from concurrent.futures import ProcessPoolExecutor

from intents import random_request
from rules import RULES, SABOTAGE, check, rewrite

CASES = 1000


def one_rule(name: str) -> dict:
    rng = random.Random(f"rulecheck:{name}")
    done = passed = n = changed = 0
    texts, first_fail = set(), None
    while done < CASES:
        n += 1
        req = random_request(rng, n)
        ms = rewrite(req, name, seed=11)
        if ms is None:
            continue
        done += 1
        texts.add(tuple(ms))
        changed += ms != rewrite(req, "roman", seed=11)
        why = check(req, name, ms, seed=11)
        passed += why is None
        first_fail = first_fail or (why and {"messages": ms, "why": why})
    return {"rule": name, "keeps": RULES[name].keeps, "cases": done, "passed": passed, "distinct_texts": len(texts),
            "differs_from_roman": changed, "first_failure": first_fail}


def sabotage(cases: int = 300) -> list[dict]:
    out = []
    for label, fn in SABOTAGE.items():
        rng = random.Random(f"sabotage:{label}")
        tried = caught = n = 0
        while tried < cases:
            n += 1
            req = random_request(rng, n)
            rule = rng.choice(["roman", "number_words"])
            bad = fn(rewrite(req, rule, seed=13))
            if not bad:
                continue
            tried += 1
            caught += check(req, rule, bad, seed=13) is not None
        out.append({"sabotage": label, "cases": tried, "caught": caught})
    return out


def run() -> dict:
    with ProcessPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
        sab = pool.submit(sabotage)
        rules = list(pool.map(one_rule, RULES))
        return {"rules": rules, "sabotage": sab.result()}


if __name__ == "__main__":
    res = run()
    for r in res["rules"]:
        print(f"{r['rule']:13s} {r['passed']}/{r['cases']} distinct={r['distinct_texts']} changed={r['differs_from_roman']}",
              r["first_failure"] or "")
    for s in res["sabotage"]:
        print(f"{s['sabotage']:24s} caught {s['caught']}/{s['cases']}")
