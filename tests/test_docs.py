"""The numbers in README.md and REPORT.md must match results/."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / "results" / n).read_text(encoding="utf-8"))


class Numbers(unittest.TestCase):
    def setUp(self):
        self.readme = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
        self.report = " ".join((ROOT / "REPORT.md").read_text(encoding="utf-8").split())
        self.res = load("scripted.json")
        self.bots = {b["bot"]: b for b in self.res["bots"]}

    def test_table(self):
        short = lambda v: f"{100 * v:.1f}".replace("100.0", "100") if v else "0"
        names = {"Hinglish keywords + normaliser": "hinglish_keywords+normaliser", "English only + normaliser": "english_only+normaliser",
                 'Always asks "which date?"': "always_ask", "Hinglish keywords": "hinglish_keywords", "English only": "english_only"}
        for label, bot in names.items():
            cells = [f"{100 * self.bots[bot][m]['value']:.1f}% ({' to '.join(map(short, self.bots[bot][m]['ci']))})"
                     for m in ("consistency", "accuracy")]
            self.assertIn(f"| {label} | {cells[0]} | {cells[1]} |", self.readme)

    def test_sentences(self):
        con = self.bots["hinglish_keywords+normaliser"]["consistency"]
        self.assertIn(f"from {100 * self.bots['hinglish_keywords']['consistency']['value']:.0f}% to {100 * con['value']:.0f}%", self.readme)
        self.assertIn(f"{round(con['value'] * self.res['requests'])} of {self.res['requests']}", self.readme)
        self.assertIn(f"{self.res['versions']:,} versions", self.readme)
        lo, hi = self.bots["english_only+normaliser"]["consistency"]["ci_by_family"]
        self.assertIn(f"{100 * lo:.1f}% to {100 * hi:.1f}%", self.readme)
        d = load("heldout.json")["date_and_amount"]
        self.assertIn(f"{d['right']} of {d['total']} right, {100 * d['right'] / d['total']:.1f}%", self.readme)
        first, now = load("external_first_run.json")["scores"], load("external.json")["scores"]
        for s in (f"{first['amount']['found']} of {first['amount']['total']} amounts", f"{first['date']['found']} of {first['date']['total']} dates",
                  f"{now['date']['found']} of {now['date']['total']} dates"):
            self.assertIn(s, self.readme)
        caught = load("rulecheck.json")["sabotage"]
        self.assertIn(f"{sum(c['cases'] for c in caught):,} rewrites sabotaged on purpose (all caught)", self.readme)
        self.assertEqual(sum(c["cases"] for c in caught), sum(c["caught"] for c in caught))

    def test_reviewer_sentences(self):
        first, d, now = load("probe_first_run.json"), load("probe_d_first_run.json"), load("probe.json")
        g, rest = first["groups"], {k: sum(first["groups"][x][k] for x in "BC") for k in ("right", "total")}
        for s in (f"{g['A']['right']} of {g['A']['total']} came out right", f"Of {rest['total']} more sentences",
                  f"{rest['right']} were right", f"{d['group_d']['total']} new sentences scored {d['group_d']['right']}",
                  f"{len(d['misses'])} misses"):
            self.assertIn(s, self.readme)
        for s in (f"wrote {g['A']['total']} sentences before reading the normaliser: {g['A']['right']} right",
                  f"{rest['total']} follow-up sentences scored {rest['right']}",
                  f"{d['group_d']['total']} new sentences written after it scored {d['group_d']['right']}",
                  f"{now['all']['total']} sentences from one reviewer"):
            self.assertIn(s, " ".join(self.report.split()))
        self.assertEqual(d["group_d"], now["groups"]["D"])
        quoted = [q for q in re.findall(r'"([^"]+)"', self.readme) if len(q) > 5]
        for miss in d["misses"]:                      # each open miss is quoted in the README
            self.assertTrue(any(q in miss["sentence"] for q in quoted), miss["sentence"])

    def test_second_machine(self):
        run = load("verify_linux.json")
        self.assertIn(f"on {run['system']} with Python {run['python'].rsplit('.', 1)[0]}: {run['passed']} of {run['checks']} checks passed",
                      " ".join(self.report.split()))
        self.assertFalse(run["uncommitted_changes"])

    def test_report(self):
        roman = next(r for r in load("rulecheck.json")["rules"] if r["rule"] == "roman")
        ask = self.bots["hinglish_keywords"]["by_group"]["ask"]
        for s in (f"{roman['distinct_texts']} different texts", f"({ask['right']} of {ask['total']})",
                  f"{load('timing.json')['bots']} seconds"):
            self.assertIn(s, self.report)
        style = self.bots["hinglish_keywords"]["by_rule"]
        for k in ("roman", "polite", "blunt", "split"):
            self.assertEqual(0.70, style[k]["right"] / style[k]["total"])


if __name__ == "__main__":
    unittest.main()
