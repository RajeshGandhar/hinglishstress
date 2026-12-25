"""Runs every acceptance check in SPEC.md from an empty build folder. Exits 0 only if all pass.

    python verify.py                    check
    python verify.py --save             also store the fresh numbers in results/ and rebuild docs/ and review/
    python verify.py --record FILE      also write this run's check table to FILE, with the machine it ran on
"""
from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
BUILD = HERE / "build"
FRESH = BUILD / "results"
PARTS = {  # independent of each other, so they run at the same time
    "rules": "import rulecheck, runner; runner.write_json(OUT / 'rulecheck.json', rulecheck.run())",
    "bots": "import runner; runner.write_json(OUT / 'scripted.json', runner.run())",
    "browser": "import browser_check, runner; runner.write_json(OUT / 'browser.json', browser_check.run(OUT.parent / 'browser'))",
    "heldout": "import verify; verify.heldout_part(OUT)",
    "probe": "import probe, runner; runner.write_json(OUT / 'probe.json', probe.run())",
}


def heldout_part(out: Path) -> None:
    import heldout
    import phrases
    from runner import write_json

    res = phrases.score(heldout.load())
    part = lambda *ks: {"right": sum(r["ok"] for r in res if r["kind"] in ks), "total": sum(r["kind"] in ks for r in res)}
    write_json(out / "heldout.json", {
        "sha256": heldout.sha256(), "date_and_amount": part("date", "amount"), "date": part("date"),
        "amount": part("amount"), "time": part("time"),
        "misses": [{k: r[k] for k in ("kind", "ctx", "phrase", "gold", "got")} for r in res if not r["ok"]]})


def run_part(name: str) -> tuple[str, float, str]:
    code = f"from pathlib import Path\nif __name__ == '__main__':\n OUT = Path({str(FRESH)!r})\n {PARTS[name]}\n"
    script = BUILD / f"part_{name}.py"  # a real file, so worker processes can start on Windows
    script.write_text(f"import sys\nsys.path.insert(0, {str(HERE)!r})\n" + code, encoding="utf-8")
    return _timed(name, [sys.executable, str(script)])


def _timed(name, cmd):
    t = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        bad = "" if p.returncode == 0 else (p.stderr or p.stdout)[-1500:]
    except subprocess.TimeoutExpired:
        bad = "timed out after 600 s"
    return name, time.perf_counter() - t, bad


def git(*args) -> str | None:
    p = subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


def heldout_came_first() -> tuple[bool | None, str]:
    """The phrases were committed before the normaliser existed and have not changed since."""
    if git("rev-parse", "--is-shallow-repository") != "false":
        return None, "same file as at the first run; order not checked, no git history here"
    log = (git("log", "--format=%H", "--", "data/heldout.txt") or "").split()
    first = (git("log", "--diff-filter=A", "--format=%H", "--", "normalizer.py") or "").split()
    if not log or not first:
        return None, "same file as at the first run; order not checked, no git history here"
    before = git("merge-base", "--is-ancestor", log[-1], first[-1]) is not None and log[-1] != first[-1]
    clean = git("status", "--porcelain", "--", "data/heldout.txt") == ""
    return before and len(log) == 1 and clean, f"committed in {log[-1][:7]}, normaliser first in {first[-1][:7]}, edits since: {len(log) - 1}"


def ask_cases() -> dict:
    """Requests where asking is right, with both readings confirmed from the records, not from the label."""
    import datetime as dt
    from intents import base_requests
    from utterance import DAY_WORDS
    from worlds import TODAY

    out = dict.fromkeys(DAY_WORDS.values(), 0)
    for r in base_requests():
        if r.gold is None:
            n = r.slots["day"]
            days = {d for rec in r.records.values() for d in (rec["date"], rec.get("placed"))}
            if {(TODAY + dt.timedelta(days=s * n)).isoformat() for s in (-1, 1)} <= days:
                out[DAY_WORDS[n]] += 1
    return out


def differences() -> list[str]:
    bad = []
    pairs = [(FRESH / n, HERE / "results" / n) for n in ("rulecheck.json", "scripted.json", "heldout.json", "probe.json")]
    pairs += [(BUILD / "docs" / n, HERE / "docs" / n) for n in ("chart.svg", "leaderboard.html")]
    pairs += [(BUILD / "browser" / "review" / "index.html", HERE / "review" / "index.html")]
    for new, old in pairs:
        if not old.exists() or not new.exists() or new.read_text(encoding="utf-8") != old.read_text(encoding="utf-8"):
            bad.append(old.relative_to(HERE).as_posix())
    return bad


def main() -> int:
    save, started = "--save" in sys.argv, time.perf_counter()
    if BUILD.exists():
        shutil.rmtree(BUILD)
    FRESH.mkdir(parents=True)
    with ThreadPoolExecutor() as pool:
        tests = pool.submit(_timed, "tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests"])
        done = {n: (s, bad) for n, s, bad in [*pool.map(run_part, PARTS), tests.result()]}
    broken = {n: bad for n, (_, bad) in done.items() if bad}
    for n, bad in broken.items():
        print(f"--- part '{n}' did not finish ---\n{bad}\n")

    import pages
    load = lambda n: json.loads((FRESH / n).read_text(encoding="utf-8")) if (FRESH / n).exists() else None
    rules, bots, browser, held, probed = map(load, ("rulecheck.json", "scripted.json", "browser.json", "heldout.json", "probe.json"))
    if save:
        for f in FRESH.glob("*.json"):
            shutil.copy(f, HERE / "results" / f.name)
        (HERE / "results" / "timing.json").write_text(json.dumps(
            {"what": "Seconds per part, all parts running at the same time on one 12-thread Windows laptop",
             **{n: round(s, 1) for n, (s, _) in sorted(done.items())}}, indent=1) + "\n", encoding="utf-8", newline="\n")
    if bots:
        for f in ("models.json",):
            shutil.copy(HERE / "results" / f, FRESH / f)
        pages.build(FRESH, BUILD / "docs")
    if save and bots and browser:
        shutil.copytree(BUILD / "docs", HERE / "docs", dirs_exist_ok=True)
        (HERE / "review").mkdir(exist_ok=True)
        shutil.copy(BUILD / "browser" / "review" / "index.html", HERE / "review" / "index.html")

    checks: list[tuple[str, str, bool]] = []
    add = lambda name, measured, ok: checks.append((name, measured, bool(ok)))
    missing = "part did not finish"

    if rules:
        worst = min(rules["rules"], key=lambda r: r["passed"] / r["cases"])
        add("1. Every rule keeps its invariant on 1,000 generated cases",
            f"{len(rules['rules'])} rules, worst {worst['rule']} {worst['passed']}/{worst['cases']}",
            all(r["passed"] == r["cases"] >= 1000 for r in rules["rules"]))
    else:
        add("1. Every rule keeps its invariant on 1,000 generated cases", missing, False)
    if bots:
        acc = {r["bot"]: r["accuracy"]["value"] for r in bots["bots"]}
        add("2a. Perfect scripted bot (answer key) scores 100%", f"{100 * acc['answer_key']:.1f}%", acc["answer_key"] == 1)
        add("2b. English-only bot scores below 40%", f"{100 * acc['english_only']:.1f}%", acc["english_only"] < 0.4)
    else:
        add("2. Perfect bot 100%, English-only bot below 40%", missing, False)
    asks = ask_cases()
    add("3. At least 30 cases where asking is correct", f"{sum(asks.values())} ({', '.join(f'{k} {v}' for k, v in asks.items())})",
        sum(asks.values()) >= 30)
    if held:
        d = held["date_and_amount"]
        first, how = heldout_came_first()
        add("4a. Normaliser: at least 95% on 500+ held-out dates and amounts",
            f"{100 * d['right'] / d['total']:.1f}% ({d['right']}/{d['total']})", d["total"] >= 500 and d["right"] / d["total"] >= 0.95)
        same = held["sha256"] == json.loads((HERE / "results/heldout_first_run.json").read_text(encoding="utf-8"))["heldout_sha256"]
        add("4b. Held-out phrases predate the normaliser and are unchanged", how, same and first is not False)
    else:
        add("4. Normaliser on held-out phrases", missing, False)
    if browser:
        ok = browser["external_links"] == 0 and browser["undo_works"] and browser["file_saved"] and browser["file_valid"]
        add("5. Review page works offline and saves its file",
            browser.get("error") or f"{browser['browser']}, network blocked, {browser['answered']}/{browser['items']} answered by key, file valid: {browser['file_valid']}", ok)
    else:
        add("5. Review page works offline and saves its file", missing, False)
    add("6. Full scripted run finishes in under 5 minutes", f"{done['bots'][0]:.1f} s", "bots" not in broken and done["bots"][0] < 300)
    if rules:
        s = rules["sabotage"]
        add("Extra. Checkers catch rewrites that change the meaning", f"{sum(x['caught'] for x in s)}/{sum(x['cases'] for x in s)}",
            all(x["caught"] == x["cases"] for x in s))
    if probed:
        # Not a pass mark for the normaliser: these sentences came from a reviewer and three of them are still wrong.
        first = json.loads((HERE / "results/probe_d_first_run.json").read_text(encoding="utf-8"))
        d = probed["groups"]["D"]
        add("Extra. Reviewer's sentences: the unseen group scores as on its first run",
            f"{d['right']}/{d['total']}; all groups {probed['all']['right']}/{probed['all']['total']}",
            d == first["group_d"] and probed["sha256"] == first["probe_sha256"])
    else:
        add("Extra. Reviewer's sentences", missing, False)
    add("Extra. Unit tests", "all pass" if "tests" not in broken else "failed", "tests" not in broken)
    diff = differences()
    add("Extra. Committed results and pages are reproduced exactly", "identical" if not diff else "differs: " + ", ".join(diff), not diff)

    width = max(len(c[0]) for c in checks)
    print()
    for name, measured, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{width}}  {measured}")
    import review
    print(f"\nHuman review of rewrites: {review.status()['status']}")
    models = json.loads((HERE / "results/models.json").read_text(encoding="utf-8"))
    print(f"Real model results: {models['status']}" + (f" ({models['reason']})" if "reason" in models else ""))
    bad = sum(not c[2] for c in checks)
    print(f"{len(checks) - bad} of {len(checks)} checks passed in {time.perf_counter() - started:.0f} s")
    if "--record" in sys.argv:
        record = {"system": platform.system(), "release": platform.release(), "python": platform.python_version(),
                  "commit": git("rev-parse", "HEAD"), "uncommitted_changes": bool(git("status", "--porcelain")),
                  "passed": len(checks) - bad, "checks": len(checks),
                  "table": [{"check": n, "measured": m, "pass": ok} for n, m, ok in checks if not n.startswith("6.")]}
        Path(sys.argv[sys.argv.index("--record") + 1]).write_text(
            json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
