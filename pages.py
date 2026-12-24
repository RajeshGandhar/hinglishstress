"""Builds docs/chart.svg and docs/leaderboard.html from the files in results/. No number is typed in here."""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

import review
from runner import HERE

LABEL = {"english": "Clean English", "roman": "Roman Hinglish", "devanagari": "Devanagari", "mixed_script": "Mixed script",
         "drop_vowels": "Dropped vowels", "spelling": "Common spellings", "number_words": "Number and date words",
         "polite": "Polite", "blunt": "Blunt", "split": "Split messages", "voice_note": "Voice-note style",
         "whatsapp": "Several at once"}
LIGHT = {"surface": "#ffffff", "ink": "#191919", "soft": "#5c5c5c", "grid": "#e4e4e4", "before": "#f47230",
         "after": "#257de0", "link": "#c4c4c4"}
E = html.escape


def pct(x):
    """Whole percent, but never round an imperfect score up to 100% or a non-zero one down to 0%."""
    return f"{100 * x:.1f}%" if 0 < x < 0.005 or 0.995 <= x < 1 else f"{100 * x:.0f}%"


def nice(name):
    return name.replace("_", " ").replace("+", " + ")


def rng(m):
    return " to ".join(pct(v).rstrip("%") for v in m["ci"])


def chart(res: dict, bot: str = "hinglish_keywords", colours: dict | None = None) -> str:
    """One row per writing style: share of requests done correctly, without and with the normaliser."""
    c = colours or LIGHT
    rows = {r["bot"]: r["by_rule"] for r in res["bots"]}
    before, after = rows[bot], rows[bot + "+normaliser"]
    share = lambda d, k: d[k]["right"] / d[k]["total"]
    names = sorted(LABEL, key=lambda k: -share(before, k))
    left, right, top, step = 190, 660, 92, 30
    x = lambda v: left + v * (right - left)
    height = top + step * len(names) + 34
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 {height}" role="img" aria-labelledby="t d" '
         f'font-family="system-ui, Segoe UI, sans-serif" font-size="14">',
         '<title id="t">Requests handled correctly, by writing style</title>',
         '<desc id="d">' + E("; ".join(f"{LABEL[k]}: {pct(share(before, k))} without the normaliser, "
                                      f"{pct(share(after, k))} with it" for k in names)) + "</desc>",
         f'<rect width="720" height="{height}" fill="{c["surface"]}"/>',
         f'<text x="16" y="28" font-size="17" font-weight="600" fill="{c["ink"]}">'
         'Requests handled correctly, by writing style</text>']
    for cx, key, text in ((22, "before", "Hinglish keyword bot"), (200, "after", "Same bot with the normaliser")):
        s += [f'<circle cx="{cx}" cy="51" r="6" fill="{c[key]}"/>',
              f'<text x="{cx + 12}" y="56" fill="{c["soft"]}">{text}</text>']
    for v in (0, 0.25, 0.5, 0.75, 1):
        s += [f'<line x1="{x(v):.1f}" y1="{top - 8}" x2="{x(v):.1f}" y2="{height - 34}" stroke="{c["grid"]}"/>',
              f'<text x="{x(v):.1f}" y="{height - 14}" text-anchor="middle" font-size="13" fill="{c["soft"]}">{pct(v)}</text>']
    for i, k in enumerate(names):
        y, b, a = top + 8 + i * step, share(before, k), share(after, k)
        s.append(f'<text x="{left - 22}" y="{y + 5}" text-anchor="end" fill="{c["ink"]}">{LABEL[k]}</text>')
        if a - b > 0.001:
            s.append(f'<line x1="{x(b):.1f}" y1="{y}" x2="{x(a):.1f}" y2="{y}" stroke="{c["link"]}" stroke-width="2"/>')
            s.append(f'<circle cx="{x(b):.1f}" cy="{y}" r="6" fill="{c["before"]}" stroke="{c["surface"]}" stroke-width="2">'
                     f'<title>{LABEL[k]}: {before[k]["right"]} of {before[k]["total"]} without</title></circle>')
            s.append(f'<text x="{x(b) + 12:.1f}" y="{y - 5}" font-size="12" fill="{c["soft"]}">{pct(b)}</text>')
        s.append(f'<circle cx="{x(a):.1f}" cy="{y}" r="6" fill="{c["after"]}" stroke="{c["surface"]}" stroke-width="2">'
                 f'<title>{LABEL[k]}: {after[k]["right"]} of {after[k]["total"]} with</title></circle>')
        s.append(f'<text x="{x(a) + 12:.1f}" y="{y + 5}" font-size="12" fill="{c["soft"]}">{pct(a)}</text>')
    return "\n".join(s) + "\n</svg>\n"


def leaderboard(res: dict, models: dict, reviewed: dict) -> str:
    def row(r):
        cells = "".join(f'<td>{pct(r[m]["value"])}<small>{rng(r[m])}</small></td>'
                        for m in ("consistency", "accuracy", "wording_failures"))
        return f'<tr><th scope="row">{E(nice(r["bot"]))}<small>{E(r.get("note", ""))}</small></th>{cells}</tr>'

    bots = sorted(res["bots"], key=lambda r: -r["consistency"]["value"])
    if models["status"] == "run":
        model_rows = "".join(row(r) for r in models["bots"] if "accuracy" in r)
    else:
        model_rows = (f'<tr><th scope="row">{E(models["planned_first"])}<small>{E(models["reason"])}</small></th>'
                      '<td colspan="3">Not run</td></tr>')
    shown = [r for r in res["bots"] if r["bot"].startswith(("english", "hinglish"))]
    detail = "".join(
        f'<tr><th scope="row">{LABEL[k]}</th>' + "".join(
            f'<td>{pct(r["by_rule"][k]["right"] / r["by_rule"][k]["total"])}<small>{r["by_rule"][k]["right"]} of '
            f'{r["by_rule"][k]["total"]}</small></td>' for r in shown) + "</tr>" for k in LABEL)
    heads = "".join(f'<th scope="col">{E(nice(r["bot"]))}</th>' for r in shown)
    colours = {k: f"var(--{k})" for k in LIGHT}
    review_text = reviewed["status"] if reviewed["approved"] is None else (
        f"{reviewed['approved']} approved and {reviewed['rejected']} rejected of {review.SAMPLE}")
    fill = {"REQUESTS": res["requests"], "VERSIONS": f"{res['versions']:,}", "ROWS": "".join(map(row, bots)),
            "MODELS": model_rows, "HEADS": heads, "DETAIL": detail, "CHART": chart(res, colours=colours),
            "REVIEW": E(review_text)}
    page = (HERE / "web" / "leaderboard.html").read_text(encoding="utf-8")
    for k, v in fill.items():
        page = page.replace("{{%s}}" % k, str(v))
    return page


def build(results: Path, out: Path) -> None:
    load = lambda n: json.loads((results / n).read_text(encoding="utf-8"))
    res = load("scripted.json")
    out.mkdir(parents=True, exist_ok=True)
    (out / "chart.svg").write_text(chart(res), encoding="utf-8", newline="\n")
    (out / "leaderboard.html").write_text(leaderboard(res, load("models.json"), review.status()),
                                          encoding="utf-8", newline="\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=HERE / "results")
    ap.add_argument("--out", type=Path, default=HERE / "docs")
    a = ap.parse_args()
    build(a.results, a.out)
