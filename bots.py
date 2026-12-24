"""Scripted bots. A bot sees the messages and the business (tools and records), never the correct answer.

The one exception is AnswerKey, which is handed the answer on purpose: it proves that every end state can be reached
and that the scorer accepts it. It says nothing about reading Hinglish.
"""
from __future__ import annotations

import datetime as dt
import re

from worlds import CATALOG, TODAY, TOOLS, World

ISO = r"\d{4}-\d{2}-\d{2}"
_MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october november december".split())}
_WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()


class AnswerKey:
    name = "answer_key"
    note = "Reads the correct answer. Proves the harness, not a bot."

    def __init__(self, requests):
        self.key = {r.id: r.gold for r in requests}

    def act(self, messages, world, request_id):
        gold = self.key[request_id]
        world.ask("date") if gold is None else world.call(gold[0], **gold[1])


class DoNothing:
    name = "do_nothing"
    note = "Control: never acts."

    def act(self, messages, world, request_id=None):
        pass


class AlwaysAsk:
    name = "always_ask"
    note = "Control: always asks which date."

    def act(self, messages, world, request_id=None):
        world.ask("date")


class KeywordBot:
    """Finds an intent word, then dates, times, amounts and names. English words only."""
    name = "english_only"
    note = "Keyword bot that knows English words only."
    # First match wins, so "cancel my booking" is a cancellation.
    INTENTS = [("cancel", ["cancel"]), ("refund", ["refund"]),
               ("reschedule", ["move", "reschedule", "shift", "instead"]),
               ("send_details", ["details", "notes", "where", "status", "track"]),
               ("pay_fee", ["fee", "fees", "payment"]), ("enroll", ["enroll", "admission", "join"]),
               ("reserve", ["reserve", "table"]), ("book", ["book", "booking", "appointment", "demo"]),
               ("place_order", ["order"])]
    ALIASES = {"shop": {"reschedule": "redeliver"}, "restaurant": {"book": "reserve"}}

    # -- reading ---------------------------------------------------------------
    def dates(self, text) -> list[str]:
        found = re.findall(ISO, text)
        if found:
            return found
        m = re.search(r"\b(\d{1,2}) (%s)\b" % "|".join(_MONTHS), text)
        if m:
            return [dt.date(TODAY.year, _MONTHS[m[2]], int(m[1])).isoformat()]
        for phrase, off in (("day after tomorrow", 2), ("day before yesterday", -2), ("tomorrow", 1),
                            ("yesterday", -1), ("today", 0)):
            if phrase in text:
                return [(TODAY + dt.timedelta(days=off)).isoformat()]
        for i, name in enumerate(_WEEK):
            if re.search(rf"\b{name}\b", text):
                return [(TODAY + dt.timedelta(days=(i - TODAY.weekday() - 1) % 7 + 1)).isoformat()]
        return []

    def time(self, text) -> str | None:
        m = re.search(r"\b(\d{1,2})(?::(\d\d))? ?(am|pm)\b", text)
        if m:
            return f"{int(m[1]) % 12 + 12 * (m[3] == 'pm'):02d}:{m[2] or '00'}"
        m = re.search(r"\b((?:[01]\d|2[0-3]):[0-5]\d)\b", text)
        return m and m[1]

    def amount(self, text) -> int | None:
        m = re.search(r"\b([\d,]+) (?:rupees|rs)\b", text)
        return int(m[1].replace(",", "")) if m else None

    def count(self, text) -> int | None:
        rest = re.sub(ISO + r"|\d+:\d\d|\b\d+ (?:%s|am|pm|rupees)\b" % "|".join(_MONTHS), " ", text)
        m = re.search(r"\b(\d{1,2})\b", rest)
        return int(m[1]) if m else None

    def intent(self, text, world) -> str | None:
        words = set(re.findall(r"[a-z]+", text))
        for name, keys in self.INTENTS:
            name = self.ALIASES.get(world.name, {}).get(name, name)
            if name in TOOLS[world.name] and words & set(keys):
                return name
        return None

    # -- acting ----------------------------------------------------------------
    def act(self, messages, world: World, request_id=None):
        text = " ".join(messages).lower()
        tool = self.intent(text, world)
        if tool is None:
            return world.ask("other")
        need = TOOLS[world.name][tool][1]["required"]
        who = next((n for n in CATALOG[world.name] if n.lower() in text), None)
        dates, args = self.dates(text), {}
        if "record_id" in need:
            recs = world.state["records"]
            if who:
                hits = [k for k, r in recs.items() if r["who"] == who]
            else:
                hits = [k for k, r in recs.items() if {r["date"], r.get("placed")} & set(dates)]
            if len(hits) != 1:
                return world.ask("item" if who else "date")
            args["record_id"] = hits[0]
        if "date" in need:
            ahead = [d for d in dates if d >= TODAY.isoformat()]
            if len(ahead) != 1:
                return world.ask("date")
            args["date"] = ahead[0]
        for field, value in (("who", who), ("time", self.time(text)), ("amount", self.amount(text))):
            if field in need:
                if value is None:
                    return world.ask({"who": "item"}.get(field, field))
                args[field] = value
        for field in ("people", "quantity"):
            if field in need:
                n = self.count(text)
                if n is None:
                    return world.ask("item")
                args[field] = n
        if not world.call(tool, **args)["ok"]:
            world.ask("other")


class HinglishBot(KeywordBot):
    """The same bot after a developer adds the common Roman Hinglish words, and "kal means tomorrow"."""
    name = "hinglish_keywords"
    note = "Adds common Roman Hinglish words in one spelling; assumes kal is tomorrow."
    INTENTS = [("cancel", ["cancel"]), ("refund", ["refund", "wapas"]),
               ("reschedule", ["move", "reschedule", "shift", "instead", "badal", "deliver"]),
               ("send_details", ["details", "notes", "where", "status", "track", "kahan", "kab"]),
               ("pay_fee", ["fee", "fees", "payment"]), ("enroll", ["enroll", "admission", "join"]),
               ("reserve", ["reserve", "table"]),
               ("book", ["book", "booking", "appointment", "demo", "karwana", "dikhana"]),
               ("place_order", ["order", "chahiye"])]

    def dates(self, text):
        found = super().dates(text)
        for word, off in (("kal", 1), ("parso", 2), ("aaj", 0)):
            if not found and re.search(rf"\b{word}\b", text):
                return [(TODAY + dt.timedelta(days=off)).isoformat()]
        return found

    def time(self, text):
        m = re.search(r"\b(\d{1,2})(?::(\d\d))? baje\b", text)
        if m:  # shops open 09:00 to 21:00, so only one half of the day fits
            h = int(m[1])
            return f"{h if 9 <= h <= 12 else h + 12:02d}:{m[2] or '00'}"
        return super().time(text)

    def amount(self, text):
        m = re.search(r"\b([\d,]+) rupaye\b", text)
        return int(m[1].replace(",", "")) if m else super().amount(text)

    def count(self, text):
        return super().count(re.sub(r"\d+(?::\d\d)? baje|\d+ rupaye", " ", text))


class WithNormaliser:
    """Any bot with the normaliser in front of it. The bot itself is unchanged."""

    def __init__(self, bot):
        from normalizer import normalize
        self.bot, self._norm = bot, normalize
        self.name = bot.name + "+normaliser"
        self.note = "Same bot, unchanged, with the normaliser in front."

    def act(self, messages, world, request_id=None):
        names = [n for ns in CATALOG.values() for n in ns]
        self.bot.act([self._norm(" ".join(messages), protect=names).text], world)


def all_bots(requests):
    return [AnswerKey(requests), DoNothing(), AlwaysAsk(), KeywordBot(), WithNormaliser(KeywordBot()),
            HinglishBot(), WithNormaliser(HinglishBot())]
