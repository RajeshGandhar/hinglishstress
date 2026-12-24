"""Loads the held-out phrases. Kept apart from the normaliser so it cannot share its logic."""
from __future__ import annotations

import datetime as dt
import hashlib
from pathlib import Path

PATH = Path(__file__).parent / "data" / "heldout.txt"
TODAY = dt.date(2026, 7, 15)


def sha256() -> str:
    return hashlib.sha256(PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def gold_date(raw: str) -> list[str]:
    if raw.startswith("+-"):
        n = int(raw[2:])
        return [(TODAY + dt.timedelta(days=d)).isoformat() for d in (-n, n)]
    if len(raw) == 5 and raw[2] == "-":
        return [f"2026-{raw}"]
    return [(TODAY + dt.timedelta(days=int(raw))).isoformat()]


def load() -> list[dict]:
    rows, kind = [], None
    for line in PATH.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            kind = line.strip("[]")
            continue
        left, gold = line.rsplit(" = ", 1)
        ctx = None
        if kind == "date":
            ctx, left = left.split("|", 1)
        value = {"amount": int, "date": gold_date, "time": str}[kind](gold)
        rows.append({"kind": kind, "ctx": ctx, "phrase": left, "gold": value})
    return rows


if __name__ == "__main__":
    from collections import Counter

    rows = load()
    print(Counter(r["kind"] for r in rows), sha256())
    seen = Counter((r["kind"], r["ctx"], r["phrase"]) for r in rows)
    print("duplicates:", [k for k, n in seen.items() if n > 1])
