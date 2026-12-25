import ast
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import claude_bot  # noqa: E402
import review  # noqa: E402
import stats  # noqa: E402
from bots import AnswerKey, HinglishBot, KeywordBot, WithNormaliser  # noqa: E402
from intents import base_requests  # noqa: E402
from normalizer import normalize, read_phrase  # noqa: E402
from rules import SABOTAGE, check, rewrite, versions  # noqa: E402
from utterance import amount_words, reverse, time_words  # noqa: E402
from worlds import World, day  # noqa: E402

REQS = base_requests()


class Worlds(unittest.TestCase):
    def setUp(self):
        self.w = World("clinic", {"R1": {"who": "Dr Rao", "date": day(3), "time": "10:00", "status": "open"},
                                  "R2": {"who": "Dr Khan", "date": day(-1), "time": "10:00", "status": "done"}})

    def test_failed_calls_change_nothing(self):
        before = self.w.fingerprint()
        bad = [("book", dict(who="Dr Nobody", date=day(1), time="10:00")), ("book", dict(who="Dr Rao", date=day(-1), time="10:00")),
               ("book", dict(who="Dr Rao", date=day(1), time="08:00")), ("book", dict(who="Dr Rao", date=day(1), time="21:00")),
               ("book", dict(who="Dr Rao", date="kal", time="10:00")), ("cancel", dict(record_id="R2")),
               ("cancel", dict(record_id="R9")), ("reschedule", dict(record_id="R1", date=day(2), time="25:00")),
               ("book", dict(who="Dr Rao")), ("refund", dict(record_id="R1", amount=5))]
        for tool, args in bad:
            self.assertFalse(self.w.call(tool, **args)["ok"], (tool, args))
        self.assertEqual(before, self.w.fingerprint())

    def test_order_of_calls_does_not_matter_but_repeats_do(self):
        a, b, c = (World("clinic", self.w.state["records"]) for _ in range(3))
        a.call("send_details", record_id="R1"), a.call("send_details", record_id="R2")
        b.call("send_details", record_id="R2"), b.call("send_details", record_id="R1")
        c.call("send_details", record_id="R1"), c.call("send_details", record_id="R2"), c.call("send_details", record_id="R2")
        self.assertEqual(a.fingerprint(), b.fingerprint())
        self.assertNotEqual(a.fingerprint(), c.fingerprint())

    def test_asking_is_part_of_the_outcome(self):
        w = World("clinic", {})
        w.ask("date")
        v = World("clinic", {})
        v.ask("other")
        self.assertEqual(3, len({w.fingerprint(), v.fingerprint(), World("clinic", {}).fingerprint()}))


class Requests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(200, len(REQS))
        self.assertEqual(200, len({r.id for r in REQS}))
        self.assertEqual({"clinic", "coaching", "restaurant", "salon", "shop"}, {r.world for r in REQS})

    def test_same_words_need_opposite_actions(self):
        """Some ask requests share their exact text with a twin where acting is right."""
        ask = {rewrite(r, "roman")[0] for r in REQS if r.group == "ask"}
        act = {rewrite(r, "roman")[0] for r in REQS if r.group == "twin"}
        self.assertGreaterEqual(len(ask & act), 10)


class Phrases(unittest.TestCase):
    def test_against_hand_written_values(self):
        for n, s in {150: "dedh sau", 250: "dhai sau", 1250: "sava hazaar", 1500: "dedh hazaar", 2250: "sava do hazaar",
                     1750: "paune do hazaar", 3500: "saadhe teen hazaar", 2300: "do hazaar teen sau"}.items():
            self.assertEqual(s, amount_words(n))
        for t, s in {"13:30": "dedh baje", "14:30": "dhai baje", "17:15": "sava paanch baje", "12:45": "paune ek baje",
                     "17:45": "paune chhe baje"}.items():
            self.assertEqual(s, time_words(t))

    def test_no_phrase_has_two_values(self):
        for kind in ("who", "count", "amount", "time", "date", "day"):
            reverse(kind, False), reverse(kind, True)  # raises on a clash


class Checker(unittest.TestCase):
    def test_every_benchmark_version_keeps_its_meaning(self):
        for r in REQS:
            for v, ms in versions(r).items():
                self.assertIsNone(check(r, v, ms), (r.id, v, ms))

    def test_sabotage_is_caught_on_the_benchmark(self):
        for label, fn in SABOTAGE.items():
            hit = 0
            for r in REQS:
                for rule in ("roman", "number_words"):
                    bad = fn(rewrite(r, rule))
                    if bad:
                        hit += 1
                        self.assertIsNotNone(check(r, rule, bad), (label, bad))
            self.assertGreater(hit, 0, label)


class Normaliser(unittest.TestCase):
    def test_shares_no_code_with_the_rules(self):
        tree = ast.parse((ROOT / "normalizer.py").read_text(encoding="utf-8"))
        used = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        used |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertEqual({"__future__", "datetime", "difflib", "re", "unicodedata", "dataclasses"}, used)

    def test_two_readings_stay_open_until_something_settles_them(self):
        self.assertIn("2026-07-14 or 2026-07-16", normalize("kal wala order kahan hai").text)
        self.assertIn("2026-07-14", normalize("kal jo order kiya tha").text)
        self.assertNotIn(" or ", normalize("kal jo order kiya tha").text)

    def test_do_is_a_verb_or_two(self):
        self.assertEqual("2 logon ke liye table book kar do", normalize("do logon ke liye table book kar do").text)

    def test_saath_is_with_not_sixty(self):
        self.assertIn("ke saath", normalize("dr rao ke saath appointment").text)

    def test_batao_is_not_the_past(self):
        self.assertEqual([day(-1), day(1)], normalize("kal ka batao").spans[0].value)

    def test_names_are_left_alone(self):
        self.assertIn("hair spa", normalize("hair spa book kar do", protect=["hair spa"]).text)

    def test_everyday_words_are_not_respelled(self):
        # Each of these was read as a date or money word before the review of 2026-12-25.
        self.assertEqual([day(-1), day(1)], normalize("bhai kal 4 bje wala slot h kya").spans[0].value)   # kya is not kiya
        self.assertEqual("payment 1200 kardo please", normalize("payment 1200 kardo please").text)          # not crore
        self.assertEqual("aadha kilo paneer", normalize("aadha kilo paneer").text)                          # not dhai
        self.assertEqual("khana kab aayega", normalize("khana kab aayega").text)                            # not kahan
        self.assertEqual("hair spa 17:00", normalize("hair spa 5 baje").text)                               # not september

    def test_a_short_form_must_end_like_the_tense_word(self):
        self.assertEqual([day(1)], normalize("hne wala kal").spans[0].value)                  # hne is hone
        self.assertEqual([day(-1), day(1)], normalize("kal ky slot hai").spans[0].value)      # ky is left alone
        self.assertEqual("bata do 2026-07-14 or 2026-07-16 ka slot", normalize("bta do kal ka slot").text)

    def test_more_verbs_before_do(self):
        for text in ("date badal do", "naam likh do", "paise wapas do"):
            self.assertEqual(text, normalize(text).text)

    def test_short_day_names_that_are_other_words(self):
        self.assertEqual("2026-07-14 or 2026-07-16 19:00 aana hai", normalize("kal sat baje aana hai").text)
        self.assertEqual(["2026-07-18"], normalize("sat ko").spans[0].value)
        self.assertEqual("sun bhai 2026-07-14 or 2026-07-16 17:00 aa jana", normalize("sun bhai kal 5 baje aa jana").text)
        self.assertEqual(["2026-07-19"], normalize("sun ko aana hai").spans[0].value)
        self.assertEqual("mai 17:00 aaunga", normalize("mai 5 baje aaunga").text)
        self.assertEqual(["2026-05-05"], normalize("5 mai").spans[0].value)

    def test_people_are_not_rupees(self):
        self.assertEqual("500 logon aayenge", normalize("paanch sau log aayenge").text)
        self.assertEqual("300 rupees ka refund", normalize("teen sau ka refund").text)

    def test_night_hours(self):
        self.assertEqual(["21:00", "00:00", "02:00"], [normalize(f"raat {h} baje").spans[0].value for h in (9, 12, 2)])

    def test_year_rolls_over(self):
        self.assertEqual(["2027-01-04"], read_phrase("date", "4 january", today=dt.date(2026, 12, 17)))

    def test_running_twice_changes_nothing(self):
        for r in REQS[::7]:
            for ms in versions(r).values():
                once = normalize(" ".join(ms)).text
                self.assertEqual(once, normalize(once).text)


class Statistics(unittest.TestCase):
    def test_known_table(self):
        o = {"a": {"x": (True, "1"), "y": (True, "1")}, "b": {"x": (True, "1"), "y": (False, "2")},
             "c": {"x": (False, "3"), "y": (False, "3")}, "d": {"x": (True, "1"), "y": (True, "1")}}
        s = stats.summarise(o, dict.fromkeys(o, "f"))
        got = [s[m]["value"] for m in ("accuracy", "consistency", "same_outcome", "wording_failures")]
        self.assertEqual([5 / 8, 2 / 4, 3 / 4, 1 / 4], got)

    def test_clustered_interval_is_wider_when_versions_move_together(self):
        o = {str(i): {str(v): (i % 2 == 0, "s") for v in range(10)} for i in range(60)}
        s = stats.summarise(o, dict.fromkeys(o, "f"))["accuracy"]
        width = lambda c: c[1] - c[0]
        self.assertGreater(width(s["ci"]), 2 * width(s["ci_if_wrongly_treated_as_independent"]))


class FakeClient:
    """Stands in for anthropic.Anthropic(): replays scripted replies and records the requests."""

    def __init__(self, replies):
        self.replies, self.sent, self.messages = list(replies), [], NS(create=self._create)

    def _create(self, **kw):
        self.sent.append(json.loads(json.dumps(kw, default=str)))
        stop, blocks = self.replies.pop(0)
        return NS(stop_reason=stop, content=[NS(type="tool_use", id=f"t{i}", name=n, input=a) if n else NS(type="text", text=a)
                                             for i, (n, a) in enumerate(blocks)], usage=NS(input_tokens=1000, output_tokens=100))


class ModelRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.spend = Path(self.tmp.name) / "spend.json"
        self.model = next(iter(claude_bot.MODELS))

    def bot(self, replies, cap=5.0, **kw):
        client = FakeClient(replies)
        return client, claude_bot.ClaudeBot(client, self.model, claude_bot.Budget(self.spend, cap), **kw)

    def test_tool_call_reaches_the_correct_state(self):
        r = next(r for r in REQS if r.group == "ordinary")
        client, bot = self.bot([("tool_use", [r.gold]), ("end_turn", [(None, "Done")])])
        w = r.world_now()
        bot.act(rewrite(r, "split"), w)
        self.assertEqual(r.gold_fingerprint(), w.fingerprint())
        self.assertEqual("tool_result", client.sent[1]["messages"][-1]["content"][0]["type"])
        self.assertEqual(2, json.loads(self.spend.read_text())["calls"])
        self.assertAlmostEqual(2 * (1000 * 0.10 + 100 * 0.50) / 1e6, bot.budget.data["spent_usd"])

    def test_asking_about_the_date(self):
        r = next(r for r in REQS if r.group == "ask")
        _, bot = self.bot([("tool_use", [("ask_customer", {"about": "date", "question": "Kaunsa kal?"})])])
        w = r.world_now()
        bot.act(rewrite(r, "roman"), w)
        self.assertEqual(r.gold_fingerprint(), w.fingerprint())

    def test_cut_off_reply_runs_no_tools(self):
        r = next(r for r in REQS if r.group == "ordinary")
        _, bot = self.bot([("max_tokens", [r.gold])])
        w = r.world_now()
        bot.act(rewrite(r, "roman"), w)
        self.assertEqual(r.world_now().fingerprint(), w.fingerprint())

    def test_cap_stops_before_the_call(self):
        client, bot = self.bot([("end_turn", [])], cap=0.000001)
        row = claude_bot.evaluate([bot], REQS[:1])[0]
        self.assertEqual([], client.sent)
        self.assertIn("cap", row["stopped_early"])
        self.assertNotIn("accuracy", row)


class Review(unittest.TestCase):
    def test_partial_or_foreign_files_do_not_count(self):
        items = review.sample()
        self.assertEqual(150, len({i["id"] for i in items}))
        full = {"sample_sha256": review.sample_sha(items), "decisions": {i["id"]: "approve" for i in items}}
        self.assertIsNone(review.validate(full))
        self.assertIsNotNone(review.validate(full | {"sample_sha256": "x"}))
        self.assertIsNotNone(review.validate(full | {"decisions": dict(list(full["decisions"].items())[:149])}))
        self.assertIsNotNone(review.validate(full | {"decisions": full["decisions"] | {items[0]["id"]: "maybe"}}))


class Bots(unittest.TestCase):
    def test_clean_english_is_fully_handled(self):
        for bot in (KeywordBot(), HinglishBot(), WithNormaliser(KeywordBot()), AnswerKey(REQS)):
            for r in REQS:
                if r.en:
                    w = r.world_now()
                    bot.act(rewrite(r, "english"), w, r.id)
                    self.assertEqual(r.gold_fingerprint(), w.fingerprint(), (bot.name, r.id))


if __name__ == "__main__":
    unittest.main()
