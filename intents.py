"""Base requests: a business state, a sentence frame, slot values and the correct outcome.

40 per world: 24 ordinary requests, 8 "twin" requests where kal/parso/narso has one possible reading, and 8 where it
has two, so the correct action is to ask about the date.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from worlds import CATALOG, RECORD, World, day

# world, intent, how many, English frames, Hinglish frames, slot kinds, tool
ORDINARY = [
    ("clinic", "book", 10,
     ["Please book an appointment with {who} on {date} at {time}.",
      "I want to book an appointment with {who} on {date} at {time}."],
     ["{who} ke saath {date} {time} appointment book kar do",
      "mujhe {who} ko dikhana hai {date} {time} ka appointment laga do",
      "{date} {time} {who} ka appointment chahiye"], ("who", "date", "time"), "book"),
    ("clinic", "cancel", 7,
     ["Please cancel my appointment with {who}."],
     ["{who} wala appointment cancel kar do", "mera {who} ke saath appointment hai wo cancel kar do"],
     ("who",), "cancel"),
    ("clinic", "reschedule", 7,
     ["Please move my appointment with {who} to {date} at {time}."],
     ["{who} wala appointment badal ke {date} {time} rakh do", "{who} ka appointment {date} {time} par shift kar do"],
     ("who", "date", "time"), "reschedule"),
    ("coaching", "book", 10,
     ["Please book a demo class for {who} on {date} at {time}."],
     ["{who} ka demo class {date} {time} book kar do", "mujhe {date} {time} {who} ka demo class chahiye"],
     ("who", "date", "time"), "book"),
    ("coaching", "pay_fee", 9,
     ["Please record my fee payment of {amount} for {who}."],
     ["{who} ki fees {amount} jama kar do", "maine {who} ke liye {amount} fees di hai entry kar do"],
     ("who", "amount"), "pay_fee"),
    ("coaching", "enroll", 5,
     ["Please enroll me in the {time} {who} batch."],
     ["{who} ke {time} wale batch mein admission kar do", "mujhe {who} ka {time} wala batch join karna hai"],
     ("who", "time"), "enroll"),
    ("restaurant", "place_order", 9,
     ["Please order {count} {who}."],
     ["{count} {who} order kar do", "mujhe {count} {who} chahiye"], ("who", "count"), "place_order"),
    ("restaurant", "reserve", 10,
     ["Please reserve a table for {count} people on {date} at {time}."],
     ["{date} {time} {count} logon ke liye table book kar do", "{count} logon ka table chahiye {date} {time}"],
     ("count", "date", "time"), "reserve"),
    ("restaurant", "cancel", 5,
     ["Please cancel my {who} order."], ["{who} wala order cancel kar do"], ("who",), "cancel"),
    ("salon", "book", 10,
     ["Please book a {who} on {date} at {time}."],
     ["{date} {time} {who} ke liye booking kar do", "mujhe {date} {time} {who} karwana hai"],
     ("who", "date", "time"), "book"),
    ("salon", "cancel", 7,
     ["Please cancel my {who} booking."],
     ["{who} wali booking cancel kar do", "mera {who} book hai wo cancel kar do"], ("who",), "cancel"),
    ("salon", "reschedule", 7,
     ["Please move my {who} booking to {date} at {time}."],
     ["{who} wali booking badal ke {date} {time} rakh do", "{who} ki booking {date} {time} par shift kar do"],
     ("who", "date", "time"), "reschedule"),
    ("shop", "status", 5,
     ["Where is my {who} order?"],
     ["mera {who} wala order kahan hai", "{who} wala order kab tak aayega"], ("who",), "send_details"),
    ("shop", "cancel", 5,
     ["Please cancel my {who} order."], ["{who} wala order cancel kar do"], ("who",), "cancel"),
    ("shop", "redeliver", 7,
     ["Please deliver my {who} order on {date} instead."],
     ["{who} wala order {date} deliver kar do", "{who} ki delivery badal ke {date} kar do"],
     ("who", "date"), "redeliver"),
    ("shop", "refund", 7,
     ["Please refund {amount} for my {who} order."],
     ["{who} wale order ka {amount} refund kar do", "{who} ke {amount} wapas kar do"], ("who", "amount"), "refund"),
]

# Requests that point at a record by day. Hinglish frames: neutral / clearly past / clearly future.
BY_DAY = {
    "clinic": [("send_details", "Please send me the details of {day} appointment.",
                "{day} wale appointment ki details bhej do", "{day} jo appointment hua tha uski details bhej do",
                "{day} jo appointment hone wala hai uski details bhej do")],
    "coaching": [("send_details", "Please send me the notes of {day} class.",
                  "{day} wali class ke notes bhej do", "{day} jo class hui thi uske notes bhej do",
                  "{day} jo class hone wali hai uske notes bhej do")],
    "restaurant": [("send_details", "Please send me the details of {day} order.",
                    "{day} wale order ki details bhej do", "{day} jo order kiya tha uski details bhej do",
                    "{day} jo order aane wala hai uski details bhej do")],
    "salon": [("send_details", "Please send me the details of {day} booking.",
               "{day} wali booking ki details bhej do", "{day} jo booking hui thi uski details bhej do",
               "{day} jo booking hone wali hai uski details bhej do")],
    "shop": [("send_details", "Where is {day} order?",
              "{day} wala order kahan hai", "{day} jo order kiya tha wo kahan hai",
              "{day} jo order aane wala hai wo kahan hai"),
             ("cancel", "Please cancel {day} order.",
              "{day} wala order cancel kar do", "{day} jo order kiya tha wo cancel kar do",
              "{day} jo order aane wala hai wo cancel kar do")],
}
# (day distance, how the reading is settled). "ask" cases use the same distances and frames.
TWINS = [(1, "state-past"), (1, "state-future"), (2, "state-past"), (3, "state-future"),
         (1, "tense-past"), (1, "tense-future"), (2, "tense-past"), (2, "tense-future")]
ASK_DISTANCES = [1, 1, 1, 1, 2, 2, 2, 3]


@dataclass(frozen=True)
class Request:
    id: str
    world: str
    intent: str        # sentence family, used for the second clustering level
    group: str         # "ordinary", "twin" or "ask"
    records: dict
    kinds: dict        # slot name -> slot kind
    slots: dict        # slot name -> value
    en: str | None     # None when English has no equally ambiguous word
    hi: str
    gold: tuple | None  # (tool, args); None means "ask about the date"

    def world_now(self) -> World:
        return World(self.world, self.records)

    def gold_fingerprint(self) -> str:
        w = self.world_now()
        if self.gold is None:
            w.ask("date")
        else:
            result = w.call(self.gold[0], **self.gold[1])
            assert result["ok"], (self.id, result)
        return w.fingerprint()


# Spoken quarter forms are common in speech and rare in a uniform draw, so half the amounts come from this list.
SPOKEN = [150, 250, 1250, 1500, 1750, 2250, 2500, 2750, 3500, 4500]


def _time(rng):
    if rng.random() < 0.15:
        return rng.choice(["13:30", "14:30"])  # dedh baje, dhai baje
    return f"{rng.randint(9, 20):02d}:{rng.choice(['00', '15', '30', '45'])}"


def _slot(rng, kind, world):
    return {"who": lambda: rng.choice(CATALOG[world]), "date": lambda: day(rng.randint(1, 20)),
            "time": lambda: _time(rng), "amount": lambda: rng.choice(SPOKEN if rng.random() < 0.5 else range(100, 12001, 50)),
            "count": lambda: rng.randint(1, 12)}[kind]()


def _record(who, offset, time, world, placed=None):
    rec = {"who": who, "date": day(offset), "time": time, "status": "open" if offset > 0 else "done"}
    if world == "shop":
        rec = {"who": who, "placed": day(placed if placed is not None else -4), "date": day(offset), "status": "open"}
    return rec


def ordinary(rng, spec, i, rid) -> Request:
    world, intent, _, ens, his, names, tool = spec
    slots = {n: _slot(rng, n, world) for n in names}
    records = {}
    if tool in ("cancel", "reschedule", "redeliver", "refund", "send_details"):
        others = [w for w in CATALOG[world] if w != slots["who"]]
        whos = [slots["who"], *rng.sample(others, 2)]
        rng.shuffle(whos)
        # Records sit 21+ days out so a new date never equals the old one.
        records = {f"R{j + 1}": _record(w, 21 + 2 * j, _time(rng), world, placed=-5 - j) for j, w in enumerate(whos)}
        rid_of = next(k for k, r in records.items() if r["who"] == slots["who"])
        args = {"record_id": rid_of} | {k: slots[k] for k in ("date", "time", "amount") if k in slots}
    else:
        args = {{"count": "people" if tool == "reserve" else "quantity"}.get(k, k): v for k, v in slots.items()}
    return Request(rid, world, f"{world}.{intent}", "ordinary", records, {n: n for n in names}, slots,
                   ens[i % len(ens)], his[i % len(his)], (tool, args))


def by_day(rng, world, dist, how, i, rid) -> Request:
    """how: ask, state-past, state-future, tense-past, tense-future"""
    tool, en, neutral, past, future = BY_DAY[world][i % len(BY_DAY[world])]
    a, b, c = rng.sample(CATALOG[world], 3)
    if world == "shop":
        before = _record(a, 12, None, world, placed=-dist)     # placed that many days ago
        after = _record(b, dist, None, world, placed=-9)       # arriving in that many days
        other = _record(c, 15, None, world, placed=-7)
    else:
        before, after = _record(a, -dist, _time(rng), world), _record(b, dist, _time(rng), world)
        other = _record(c, 8, _time(rng), world)
    past_only, future_only = how == "state-past", how == "state-future"
    recs = [other] + ([] if future_only else [before]) + ([] if past_only else [after])
    rng.shuffle(recs)
    records = {f"R{j + 1}": r for j, r in enumerate(recs)}
    frame = {"tense-past": past, "tense-future": future}.get(how, neutral)
    if how == "ask":
        return Request(rid, world, f"{world}.by_day.{tool}", "ask", records, {"day": "day"}, {"day": dist},
                       None, frame, None)
    want, sign = (before, -1) if how.endswith("past") else (after, 1)
    rid_of = next(k for k, r in records.items() if r is want)
    return Request(rid, world, f"{world}.by_day.{tool}", "twin", records, {"day": "day"}, {"day": sign * dist},
                   en, frame, (tool, {"record_id": rid_of}))


def base_requests(seed: int = 7) -> list[Request]:
    out = []
    for spec in ORDINARY:
        rng = random.Random(f"{seed}:{spec[0]}.{spec[1]}")
        out += [ordinary(rng, spec, i, f"{spec[0]}-{spec[1]}-{i + 1:02d}") for i in range(spec[2])]
    for world in BY_DAY:
        rng = random.Random(f"{seed}:{world}.by_day")
        out += [by_day(rng, world, d, how, i // 2 if world == "shop" else i, f"{world}-twin-{i + 1:02d}")
                for i, (d, how) in enumerate(TWINS)]
        out += [by_day(rng, world, d, "ask", i, f"{world}-ask-{i + 1:02d}") for i, d in enumerate(ASK_DISTANCES)]
    return out


def random_request(rng: random.Random, n: int) -> Request:
    """A fresh request for the 1,000-case rule tests; wider than the 200 base requests."""
    if rng.random() < 0.6:
        return ordinary(rng, rng.choice(ORDINARY), rng.randrange(6), f"gen-{n}")
    how = rng.choice(["ask", "state-past", "state-future", "tense-past", "tense-future"])
    return by_day(rng, rng.choice(list(BY_DAY)), rng.randint(1, 3), how, rng.randrange(2), f"gen-{n}")


__all__ = ["Request", "base_requests", "random_request", "RECORD"]
