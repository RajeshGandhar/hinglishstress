"""Sentences as typed pieces, slot phrases, and the reverse tables that read a phrase back to its value."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, replace
from functools import lru_cache

from lexicon import MONTHS, MONTHS_EN, NUM, WEEKDAYS
from worlds import CATALOG, TODAY

DAY_WORDS = {1: "kal", 2: "parso", 3: "narso"}
DAY_EN = {-1: "yesterday's", 1: "tomorrow's", -2: "the day before yesterday's", 2: "the day after tomorrow's",
          -3: "the 12 July", 3: "the 18 July"}


@dataclass(frozen=True)
class Piece:
    kind: str           # "word", "slot", "added" (carries no meaning) or "break" (new message)
    tokens: tuple = ()
    slot: str = ""


@dataclass(frozen=True)
class Utterance:
    pieces: tuple

    def messages(self) -> list[str]:
        out, cur = [], []
        for p in self.pieces:
            if p.kind == "break":
                out.append(" ".join(cur))
                cur = []
            else:
                cur.extend(p.tokens)
        out.append(" ".join(cur))
        return [re.sub(r" (?=[.?]$)", "", m) for m in out if m]

    def swap(self, i: int, **kw) -> "Utterance":
        ps = list(self.pieces)
        ps[i] = replace(ps[i], **kw)
        return Utterance(tuple(ps))


# ---- phrases for one value -------------------------------------------------
def amount_words(n: int) -> str | None:
    """250 -> dhai sau, 1500 -> dedh hazaar, 2250 -> sava do hazaar. None if no natural phrase."""
    for unit, word in ((1000, "hazaar"), (100, "sau")):
        if n < unit:
            continue
        if n * 4 % unit:
            continue
        k, q = divmod(n * 4 // unit, 4)  # k whole units and q quarters
        if unit == 100 and k > 19:       # "barah sau" is normal, "teis sau" is not
            continue
        if q == 0 and k in NUM:
            return f"{NUM[k]} {word}"
        if q == 2:
            if k in (1, 2):
                return f"{ {1: 'dedh', 2: 'dhai'}[k]} {word}"
            if k in NUM:
                return f"saadhe {NUM[k]} {word}"
        if q == 1 and k in NUM:
            return f"sava {word}" if k == 1 else f"sava {NUM[k]} {word}"
        if q == 3 and k + 1 in NUM:
            return f"paune {NUM[k + 1]} {word}"
    thousands, rest = divmod(n, 1000)
    hundreds, tail = divmod(rest, 100)
    if tail not in (0, 50) or (thousands and thousands not in NUM):
        return None
    parts = [f"{NUM[thousands]} hazaar"] if thousands else []
    parts += [f"{NUM[hundreds]} sau"] if hundreds else []
    parts += ["pachaas"] if tail else []
    return " ".join(parts) or None


def time_words(hhmm: str) -> str:
    h, m = int(hhmm[:2]), int(hhmm[3:])
    h12 = (h - 1) % 12 + 1
    if m == 0:
        s = NUM[h12]
    elif m == 15:
        s = f"sava {NUM[h12]}"
    elif m == 30:
        s = {1: "dedh", 2: "dhai"}.get(h12) or f"saadhe {NUM[h12]}"
    else:
        s = f"paune {NUM[h12 % 12 + 1]}"
    return s + " baje"


def phrases(kind: str, value, style: str) -> list[str]:
    """All phrases a style may use for a value. style: en, plain (digits) or words."""
    if kind == "who":
        return [value if style == "en" else value.lower()]
    if kind == "count":
        return [str(value)] if style != "words" else [NUM[value]]
    if kind == "amount":
        if style == "en":
            return [f"{value:,} rupees"]
        w = amount_words(value) if style == "words" else None
        return [f"{w} rupaye"] if w else [f"{value} rupaye"]
    if kind == "time":
        h, m = int(value[:2]), int(value[3:])
        clock = f"{(h - 1) % 12 + 1}:{m:02d}" if m else f"{(h - 1) % 12 + 1}"
        if style == "en":
            return [f"{clock} {'am' if h < 12 else 'pm'}"]
        return [time_words(value)] if style == "words" else [f"{clock} baje"]
    if kind == "date":
        d = dt.date.fromisoformat(value)
        off = (d - TODAY).days
        if style == "en":
            return [f"{d.day} {MONTHS_EN[d.month]}"]
        if style == "plain":
            return [f"{d.day} {MONTHS[d.month]} ko"]
        out = [f"{NUM[d.day]} {MONTHS[d.month]} ko"]
        if off in (1, 2):
            out = [DAY_WORDS[off]]
        elif 3 <= off <= 6:
            out = [f"{WEEKDAYS[d.weekday()]} ko", f"{NUM[off]} din baad"]
        return out
    if kind == "day":  # signed offset; the Hindi word is the same for both signs
        return [DAY_EN[value]] if style == "en" else [DAY_WORDS[abs(value)]]
    raise KeyError(kind)


DOMAIN = {
    "count": list(range(1, 13)),
    "amount": list(range(50, 20001, 50)),
    "time": [f"{h:02d}:{m:02d}" for h in range(9, 21) for m in (0, 15, 30, 45)],
    "date": [(TODAY + dt.timedelta(days=i)).isoformat() for i in range(1, 31)],
    "day": [-3, -2, -1, 1, 2, 3],
}


@lru_cache(maxsize=None)
def reverse(kind: str, english: bool) -> dict:
    """phrase -> value, built by listing every value. Fails loudly if two values share a phrase."""
    table: dict[str, object] = {}
    values = [n for names in CATALOG.values() for n in names] if kind == "who" else DOMAIN[kind]
    for v in values:
        for style in (("en",) if english else ("plain", "words")):
            for p in phrases(kind, v, style):
                key = p.lower()
                val = abs(v) if kind == "day" and not english else v
                if table.setdefault(key, val) != val:
                    raise AssertionError(f"{kind}: {key!r} means both {table[key]} and {val}")
    return table


@lru_cache(maxsize=None)
def _pattern(frame: str, kinds: tuple, english: bool) -> re.Pattern:
    pattern = re.escape(frame.lower())
    for name, kind in kinds:
        options = "|".join(sorted(map(re.escape, reverse(kind, english)), key=len, reverse=True))
        pattern = pattern.replace(re.escape("{%s}" % name), f"(?P<{name}>{options})")
    return re.compile(pattern)


def read_back(text: str, frame: str, kinds: dict, english: bool) -> dict | None:
    """Match text against its sentence frame and return slot values, or None if anything differs."""
    m = _pattern(frame, tuple(kinds.items()), english).fullmatch(text.lower())
    return m and {name: reverse(kind, english)[m[name]] for name, kind in kinds.items()}
