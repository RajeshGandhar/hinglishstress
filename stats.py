"""Scores with intervals that respect pairing: versions of one request are not independent samples.

outcomes: {request id: {version name: (correct?, end-state fingerprint)}}
"""
from __future__ import annotations

import math
import random

DRAWS = 2000


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, mid - half), min(1.0, mid + half)]


def _table(outcomes):
    """Per request: versions right, versions, all right?, all the same end state?, some right?"""
    rows = {}
    for rid, vs in outcomes.items():
        right = [ok for ok, _ in vs.values()]
        rows[rid] = (sum(right), len(right), all(right), len({fp for _, fp in vs.values()}) == 1, any(right))
    return rows


METRICS = {
    "accuracy": lambda rows: sum(r[0] for r in rows) / sum(r[1] for r in rows),
    # The question in SPEC.md: do all versions reach the same correct end state?
    "consistency": lambda rows: sum(r[2] for r in rows) / len(rows),
    # Same end state, right or wrong. A bot that never acts gets 100% here, so never quote it alone.
    "same_outcome": lambda rows: sum(r[3] for r in rows) / len(rows),
    # Requests the bot can do in some wording but not in every wording.
    "wording_failures": lambda rows: sum(r[4] and not r[2] for r in rows) / len(rows),
}


def bootstrap(clusters: list[list], metric, seed: str) -> list[float]:
    rng = random.Random(seed)
    vals = sorted(metric([r for c in rng.choices(clusters, k=len(clusters)) for r in c]) for _ in range(DRAWS))
    return [vals[int(0.025 * DRAWS)], vals[int(0.975 * DRAWS) - 1]]


def summarise(outcomes: dict, family: dict) -> dict:
    rows = _table(outcomes)
    fams: dict[str, list] = {}
    for rid, r in rows.items():
        fams.setdefault(family[rid], []).append(r)
    out = {"requests": len(rows), "versions": sum(r[1] for r in rows.values()), "families": len(fams)}
    for name, metric in METRICS.items():
        value = metric(list(rows.values()))
        if value in (0.0, 1.0):  # nothing varies, so resampling says nothing; count requests instead
            ci = fam_ci = wilson(round(value * len(rows)), len(rows))
        else:
            ci = bootstrap([[r] for r in rows.values()], metric, f"{name}:request")
            fam_ci = bootstrap(list(fams.values()), metric, f"{name}:family")
        out[name] = {"value": value, "ci": ci, "ci_by_family": fam_ci}
    right = sum(r[0] for r in rows.values())
    out["accuracy"]["ci_if_wrongly_treated_as_independent"] = wilson(right, out["versions"])
    return out


def by_group(outcomes: dict, key) -> dict:
    """key(request id, version) -> group name. Counts only."""
    out: dict[str, list[int]] = {}
    for rid, vs in outcomes.items():
        for v, (ok, _) in vs.items():
            c = out.setdefault(key(rid, v), [0, 0])
            c[0] += ok
            c[1] += 1
    return {k: {"right": a, "total": n} for k, (a, n) in out.items()}


def paired_difference(before: dict, after: dict, metric: str) -> dict:
    """after - before on the same requests; whole requests are resampled, keeping each pair together."""
    a, b, f = _table(before), _table(after), METRICS[metric]
    ids = sorted(a)
    rng = random.Random(f"diff:{metric}")
    draws = []
    for _ in range(DRAWS):
        pick = rng.choices(ids, k=len(ids))
        draws.append(f([b[i] for i in pick]) - f([a[i] for i in pick]))
    draws.sort()
    return {"value": f(list(b.values())) - f(list(a.values())),
            "ci": [draws[int(0.025 * DRAWS)], draws[int(0.975 * DRAWS) - 1]]}
