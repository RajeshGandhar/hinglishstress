"""Optional: a real model in the same harness. Runs only when ANTHROPIC_API_KEY is set.

    pip install "anthropic>=2.25"
    python claude_bot.py --requests 40          # cheapest current model first

Every dollar is tracked in results/spend.json. A call is made only if its worst case still fits under the cap.
Model id and prices read from platform.claude.com on 2026-12-24.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

import stats
from intents import base_requests
from normalizer import normalize
from rules import versions
from runner import HERE, write_json
from worlds import CATALOG, CLOSE, NOW, OPEN, TOOLS

CAP_USD = 5.00
# Cheapest first. Dollars per million tokens for prompts up to 100,000 tokens (ours are far smaller).
MODELS = {"claude-haiku-5-5": {"input": 0.10, "output": 0.50}}
MAX_TOKENS = 4000
MAX_TURNS = 6

SYSTEM = """You are the booking assistant of a small Indian business ({world}). It is Wednesday {now}. \
The business is open from {open} to {close}, so a clock time without am or pm means the half of the day when it is open.
Customers write in English, Hindi or a mix, in any script and spelling.
Do what the customer asks by calling the tools, once, without asking for confirmation.
If the request still has two possible meanings after you look at the records, call ask_customer instead of guessing.
This customer's records:
{records}"""

ASK = {"name": "ask_customer", "description": "Ask the customer one question when something needed is missing or unclear.",
       "input_schema": {"type": "object", "additionalProperties": False, "required": ["about", "question"],
                        "properties": {"about": {"type": "string", "enum": ["date", "time", "amount", "item", "other"]},
                                       "question": {"type": "string"}}}}


class CapReached(Exception):
    pass


class Budget:
    def __init__(self, path: Path, cap: float = CAP_USD):
        self.path, self.cap = path, cap
        self.data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "cap_usd": cap, "spent_usd": 0.0, "calls": 0}

    def reserve(self, model: str, prompt_bytes: int):
        """A token is at least one byte, so bytes bound the input tokens from above."""
        p = MODELS[model]
        worst = (prompt_bytes * p["input"] + MAX_TOKENS * p["output"]) / 1e6
        if self.data["spent_usd"] + worst > self.cap:
            raise CapReached(f"next call could pass the {self.cap} USD cap")

    def add(self, model: str, usage):
        p = MODELS[model]
        read = usage.input_tokens + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * 2 \
            + (getattr(usage, "cache_read_input_tokens", 0) or 0)
        self.data["spent_usd"] += (read * p["input"] + usage.output_tokens * p["output"]) / 1e6
        self.data["calls"] += 1
        write_json(self.path, self.data)


class ClaudeBot:
    def __init__(self, client, model: str, budget: Budget, normalise: bool = False):
        self.client, self.model, self.budget, self.normalise = client, model, budget, normalise
        self.name = model + ("+normaliser" if normalise else "")
        self.stops: dict[str, int] = {}

    def act(self, messages, world, request_id=None):
        if self.normalise:
            messages = [normalize(" ".join(messages), protect=[n for ns in CATALOG.values() for n in ns]).text]
        tools = [{"name": n, "description": d, "input_schema": s} for n, (d, s) in TOOLS[world.name].items()] + [ASK]
        system = SYSTEM.format(world=world.name, now=NOW, open=OPEN, close=CLOSE,
                               records=json.dumps(world.state["records"], ensure_ascii=False) or "none")
        chat = [{"role": "user", "content": [{"type": "text", "text": m} for m in messages]}]
        for _ in range(MAX_TURNS):
            self.budget.reserve(self.model, len(json.dumps([system, tools, chat], default=str).encode()) + 2000)
            r = self.client.messages.create(model=self.model, max_tokens=MAX_TOKENS, system=system, tools=tools,
                                            messages=chat, output_config={"effort": "low"})
            self.budget.add(self.model, r.usage)
            if r.stop_reason != "tool_use":  # finished, refused or cut off: the state decides if it was right
                self.stops[r.stop_reason] = self.stops.get(r.stop_reason, 0) + 1
                return
            results = []
            for b in r.content:
                if b.type != "tool_use":
                    continue
                if b.name == "ask_customer":
                    world.ask(b.input.get("about", "other"))
                    self.stops["asked"] = self.stops.get("asked", 0) + 1
                    return
                out = world.call(b.name, **b.input)
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out),
                                "is_error": not out["ok"]})
            chat += [{"role": "assistant", "content": r.content}, {"role": "user", "content": results}]
        self.stops["too_many_turns"] = self.stops.get("too_many_turns", 0) + 1


def sample(n: int):
    """n requests, keeping the 60/20/20 mix of ordinary, twin and ask requests."""
    rng, reqs, out = random.Random("model-sample"), base_requests(), []
    for g, share in (("ordinary", 0.6), ("twin", 0.2), ("ask", 0.2)):
        out += rng.sample([r for r in reqs if r.group == g], round(n * share))
    return out


def evaluate(bots, requests) -> list[dict]:
    """Only requests finished in every version are scored, so a cap cannot bias consistency."""
    rows = []
    for bot in bots:
        done, stopped = {}, None
        try:
            for r in requests:
                gold, res = r.gold_fingerprint(), {}
                for v, ms in versions(r).items():
                    w = r.world_now()
                    bot.act(ms, w, r.id)
                    res[v] = (w.fingerprint() == gold, w.fingerprint())
                done[r.id] = res
        except CapReached as e:
            stopped = str(e)
        row = {"bot": bot.name, "stops": bot.stops, "stopped_early": stopped}
        if done:
            row |= stats.summarise(done, {r.id: r.intent for r in requests})
            row["by_rule"] = stats.by_group(done, lambda rid, v: v)
        rows.append(row)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=int, default=40)
    ap.add_argument("--model", default=next(iter(MODELS)), choices=list(MODELS))
    a = ap.parse_args()
    out = HERE / "results"
    if not os.environ.get("ANTHROPIC_API_KEY"):
        write_json(out / "models.json", {"status": "not run", "reason": "ANTHROPIC_API_KEY is not set",
                                         "planned_first": a.model, "bots": []})
        write_json(out / "spend.json", {"cap_usd": CAP_USD, "spent_usd": 0.0, "calls": 0})
        print("Model results: not run (ANTHROPIC_API_KEY is not set).")
    else:
        import anthropic  # optional dependency

        client, budget = anthropic.Anthropic(), Budget(out / "spend.json")
        rows = evaluate([ClaudeBot(client, a.model, budget), ClaudeBot(client, a.model, budget, True)], sample(a.requests))
        write_json(out / "models.json", {"status": "run", "bots": rows})
        print(json.dumps(rows, indent=1)[:2000], budget.data)
