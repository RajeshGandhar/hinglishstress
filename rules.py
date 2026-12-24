"""Rewriting rules. Each rule is code, says what must stay the same, and can be undone from the text alone.

The checker never looks inside the rule: it takes the messages the bot would receive, undoes the surface change with
one-to-one tables, matches the original sentence frame, and compares every slot value.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass
from typing import Callable

import lexicon as lx
from intents import Request
from utterance import Piece, Utterance, phrases, read_back

DEVA = re.compile(r"[\u0900-\u097F]")
SHORTENABLE_SLOTS = {"date", "time", "day", "amount"}  # never names or counts
POLITE_START, POLITE_MID, POLITE_END = ["namaste"], ["please", "kripya"], ["dhanyavaad"]
FILLERS = ["umm", "haan", "toh", "matlab", "achha", "suno"]
BLUNT = {"kar do": "karo", "bhej do": "bhejo", "laga do": "lagao", "rakh do": "rakho"}


# ---- building the starting sentence ----------------------------------------
def build(req: Request, style: str, rng: random.Random) -> Utterance:
    """style: en, plain or words."""
    frame = req.en if style == "en" else req.hi
    pieces = []
    for part in re.split(r"(\{\w+\})", frame):
        name = part.strip("{}")
        if part.startswith("{"):
            text = rng.choice(phrases(req.kinds[name], req.slots[name], style))
            pieces.append(Piece("slot", tuple(text.split()), name))
        else:
            pieces += [Piece("word", (w,)) for w in part.split()]
    return Utterance(tuple(pieces))


# ---- surface changes -------------------------------------------------------
def _map_tokens(u: Utterance, fn, slots=True) -> Utterance:
    return Utterance(tuple(
        Piece(p.kind, tuple(fn(p, t) for t in p.tokens), p.slot) if p.kind != "slot" or slots else p
        for p in u.pieces))


def devanagari(u, rng, req):
    digits = rng.random() < 0.3
    return _map_tokens(u, lambda p, t: lx.TO_DEVA.get(t) or (t.translate(lx.DEVA_DIGITS) if digits else t))


def mixed_script(u, rng, req):
    """Each word (or whole slot) lands in one of the two scripts; both scripts must appear."""
    can = [i for i, p in enumerate(u.pieces) if any(t in lx.TO_DEVA for t in p.tokens)]
    pick = {i for i in can if rng.random() < 0.5}
    if not pick or len(pick) == len(can):
        pick = set(can[::2])
    return Utterance(tuple(
        Piece(p.kind, tuple(lx.TO_DEVA.get(t, t) for t in p.tokens), p.slot) if i in pick else p
        for i, p in enumerate(u.pieces)))


def _some_words(u, rng, table, chance, req):
    """Replace words found in table. At least one changes if any can. Names and counts are left alone."""
    spots = [(i, j) for i, p in enumerate(u.pieces) for j, t in enumerate(p.tokens)
             if t in table and (p.kind == "word" or (p.kind == "slot" and req.kinds[p.slot] in SHORTENABLE_SLOTS))]
    chosen = {s for s in spots if rng.random() < chance} or set(spots[:1])
    return Utterance(tuple(
        Piece(p.kind, tuple(table[t](rng) if (i, j) in chosen else t for j, t in enumerate(p.tokens)), p.slot)
        for i, p in enumerate(u.pieces)))


_SHORT_FN = {w: (lambda r, s=s: s) for w, s in lx.SHORT.items()}
_SPELL_FN = {w: (lambda r, vs=vs: r.choice(vs)) for w, vs in lx.SPELLINGS.items()}


def drop_vowels(u, rng, req):
    return _some_words(u, rng, _SHORT_FN, 0.6, req)


def spelling(u, rng, req):
    return _some_words(u, rng, _SPELL_FN, 0.7, req)


def same(u, rng, req):
    return u


def polite(u, rng, req):
    ps = []
    for p in u.pieces:
        ps.append(Piece("word", ("dijiye",)) if p.kind == "word" and p.tokens == ("do",) else p)
    ps.insert(0, Piece("added", (rng.choice(POLITE_START), "ji")))
    ps.insert(1, Piece("added", (rng.choice(POLITE_MID),)))
    ps.append(Piece("added", (rng.choice(POLITE_END),)))
    return Utterance(tuple(ps))


def blunt(u, rng, req):
    ps = list(u.pieces)
    if len(ps) > 1 and all(p.kind == "word" for p in ps[-2:]):
        verb = BLUNT.get(f"{ps[-2].tokens[0]} {ps[-1].tokens[0]}")
        if verb:
            ps[-2:] = [Piece("word", (verb,))]
    return Utterance((Piece("added", ("bhai",)), *ps))


def split_messages(u, rng, req):
    """Two to four messages. A slot phrase is one piece, so it is never cut."""
    ps = list(u.pieces)
    spots = [i for i in range(1, len(ps)) if ps[i].tokens != ("do",)]  # nobody sends "kar" and "do" apart
    cuts = sorted(rng.sample(spots, min(rng.randint(1, 3), len(spots))), reverse=True)
    for c in cuts:
        ps.insert(c, Piece("break"))
    return Utterance(tuple(ps))


def voice_note(u, rng, req):
    ps = []
    for i, p in enumerate(u.pieces):
        if i == 0 or (p.tokens != ("do",) and rng.random() < 0.2):
            ps.append(Piece("added", (rng.choice(FILLERS),)))
        ps.append(p)
    return Utterance(tuple(ps))


def whatsapp(u, rng, req):
    """Several habits at once: spelling, dropped vowels, then split messages."""
    u = _some_words(u, rng, _SPELL_FN, 0.4, req)
    return split_messages(_some_words(u, rng, _SHORT_FN, 0.4, req), rng, req)


# ---- undoing a change from text only ---------------------------------------
_DROP = {*POLITE_START, *POLITE_MID, *POLITE_END, "ji", "bhai", *FILLERS}
_UNBLUNT = {v: k for k, v in BLUNT.items()}


def undo(messages: list[str], english: bool = False) -> str:
    text = " ".join(messages)
    if english:
        return text
    toks = [lx.TO_ROMAN.get(t, t).translate(lx.ASCII_DIGITS) for t in text.split()]
    toks = [lx.UNSPELL.get(t) or lx.UNSHORT.get(t, t) for t in toks if t not in _DROP]
    toks = [_UNBLUNT.get(t, "do" if t == "dijiye" else t) for t in toks]
    return " ".join(toks)


# ---- the rule table --------------------------------------------------------
@dataclass(frozen=True)
class Rule:
    name: str
    style: str            # how slot values are written before the change
    change: Callable
    keeps: str            # the invariant, in words
    extra: Callable       # check that is special to this rule: (messages, plain text) -> bool


def _deva_ratio(ms):
    toks = " ".join(ms).split()
    return sum(bool(DEVA.search(t)) for t in toks), len(toks)


def _no_latin(ms, plain):
    return not re.search(r"[A-Za-z]", " ".join(ms))


def _both_scripts(ms, plain):
    d, n = _deva_ratio(ms)
    return 0 < d < n


def _roman_only(ms, plain):
    return not DEVA.search(" ".join(ms))


RULES = {r.name: r for r in [
    Rule("english", "en", same, "Clean English. Every slot value equals the request.", _roman_only),
    Rule("roman", "plain", same, "Hinglish in Roman letters with digits. Same slots, same verb.", _roman_only),
    Rule("devanagari", "plain", devanagari, "Only the script changes; going back gives the same words.", _no_latin),
    Rule("mixed_script", "plain", mixed_script, "Some words change script and nothing else changes; both scripts are present.", _both_scripts),
    Rule("drop_vowels", "plain", drop_vowels, "Consonants and first letters stay; no short form fits two words.",
         lambda ms, plain: [lx.drop_vowels(t) for t in ms[0].split()] == [lx.drop_vowels(t) for t in plain.split()]),
    Rule("spelling", "plain", spelling, "Each spelling belongs to exactly one word.",
         lambda ms, plain: len(ms[0].split()) == len(plain.split())),
    Rule("number_words", "words", same, "Dates, times and amounts in words read back to the same value.", _roman_only),
    Rule("polite", "plain", polite, "Only courtesy words are added; the request verb is the same.",
         lambda ms, plain: len(ms[0].split()) >= len(plain.split()) + 4),
    Rule("blunt", "plain", blunt, "Shorter verb form of the same verb; nothing is negated or removed.",
         lambda ms, plain: ms[0].startswith("bhai ")),
    Rule("split", "plain", split_messages, "The messages joined together are the original; no slot is cut.",
         lambda ms, plain: 2 <= len(ms) <= 4 and " ".join(ms) == plain),
    Rule("voice_note", "words", voice_note, "Only fillers are added, never inside a slot; no digits or punctuation.",
         lambda ms, plain: not re.search(r"[\d.,:?!]", ms[0])),
    Rule("whatsapp", "words", whatsapp, "All of spelling, drop_vowels, number_words and split hold together.",
         lambda ms, plain: 2 <= len(ms) <= 4),
]}


def rewrite(req: Request, rule: str, seed: int = 7) -> list[str] | None:
    """The messages the customer sends, or None if the rule does not apply to this request."""
    r = RULES[rule]
    if r.style == "en" and req.en is None:
        return None
    rng = random.Random(f"{seed}:{req.id}:{rule}")
    return r.change(build(req, r.style, rng), rng, req).messages()


def check(req: Request, rule: str, messages: list[str], seed: int = 7) -> str | None:
    """None if the invariant holds, else what broke. Uses the text and the request only."""
    r = RULES[rule]
    english = r.style == "en"
    back = undo(messages, english)
    got = read_back(back, req.en if english else req.hi, req.kinds, english)
    if got is None:
        return f"cannot be read back: {back!r}"
    want = {k: abs(v) if req.kinds[k] == "day" and not english else v for k, v in req.slots.items()}
    if got != want:
        return f"slots changed: {got} != {want}"
    rng = random.Random(f"{seed}:{req.id}:{rule}")
    plain = " ".join(build(req, r.style, rng).messages())
    if not r.extra(messages, plain):
        return "special check failed"
    return None


def versions(req: Request, seed: int = 7) -> dict[str, list[str]]:
    """All different versions of one request. A version identical to an earlier one is not counted twice."""
    out, seen = {}, set()
    for name in RULES:
        ms = rewrite(req, name, seed)
        if ms and tuple(ms) not in seen:
            seen.add(tuple(ms))
            out[name] = ms
    return out


# ---- sabotage: rewrites that do change the meaning; the checker must catch every one -------------
def _sab(pattern, repl):
    def f(ms):
        out = [re.sub(pattern, repl, m, count=1) for m in ms]
        return out if out != ms else None
    return f


SABOTAGE = {
    "kal becomes parso": _sab(r"\bkal\b", "parso"),
    "parso becomes kal": _sab(r"\bparso\b", "kal"),
    "dedh becomes dhai": _sab(r"\bdedh\b", "dhai"),
    "sava becomes paune": _sab(r"\bsava\b", "paune"),
    "saadhe is lost": _sab(r"\bsaadhe ", ""),
    "a digit changes": lambda ms: _sab(r"\d(?=\D|$)", lambda m: str((int(m[0]) + 1) % 10))(ms),
    "cancel becomes book": _sab(r"\bcancel\b", "book"),
    "a negation appears": _sab(r"\b(kar|bhej|laga|rakh)\b", r"mat \1"),
    "past becomes future": _sab(r"\b(hua tha|hui thi|kiya tha)\b", "aane wala hai"),
    "the last word is lost": lambda ms: [*ms[:-1], ms[-1].rsplit(" ", 1)[0]] if " " in ms[-1] else None,
}
