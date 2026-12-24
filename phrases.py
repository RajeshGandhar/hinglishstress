"""Exact match of the normaliser on a phrase list."""
from __future__ import annotations

import sys

import heldout
from normalizer import read_phrase


def score(rows):
    out = []
    for r in rows:
        got = read_phrase(r["kind"], r["phrase"], None if r["ctx"] in (None, "n") else r["ctx"])
        out.append({**r, "got": got, "ok": got == r["gold"]})
    return out


def load(path):
    keep, heldout.PATH = heldout.PATH, heldout.PATH.parent / path
    try:
        return heldout.load()
    finally:
        heldout.PATH = keep


if __name__ == "__main__":
    res = score(load(sys.argv[1]))
    for k in ("amount", "date", "time"):
        rs = [r for r in res if r["kind"] == k]
        print(k, sum(r["ok"] for r in rs), "/", len(rs))
    if "--show" in sys.argv:
        for r in res:
            if not r["ok"]:
                print("  ", r["kind"], r["ctx"], r["phrase"], "want", r["gold"], "got", r["got"])
