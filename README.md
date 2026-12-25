# HinglishStress

Business bots are tested in clean English, but Indian customers type "bhai kal 4 bje wala slot h kya", mix scripts and
write dates as "parso". HinglishStress sends a bot the same request written up to 12 ways and measures how often the
outcome changes only because of the writing.

## Main result

**A small normaliser in front of a Hinglish keyword bot raised consistent requests from 0% to 99%** (198 of 200; 95%
interval 97.5% to 100%). A request is consistent only if every version of it ends in the same correct business state.

![Requests handled correctly by writing style, with and without the normaliser](docs/chart.svg)

Read that number with three facts in mind:

- **The bot is a script, not a language model.** It knows common Roman Hinglish words in one spelling and no Devanagari
  at all, which is why its starting point is 0%. Real models have not been run.
- **One author wrote both the rewrites and the normaliser.** They share no code, but they share a view of Hinglish.
- **No native speaker has approved the rewrites yet.** Status: awaiting human review.

On text written by someone else ([Hinglish ToolBench](https://github.com/Rehan2424/hinglish-toolbench) test messages),
the normaliser's first run found 63 of 63 amounts and 38 of 43 dates. After two bugs were fixed using that project's
separate validation split, it found 42 of 43 dates.

A second Claude session then reviewed the project and wrote its own sentences ([data/probe.txt](data/probe.txt)).
Before it had read the normaliser, 17 of 18 came out right. The miss was the first sentence of this README: "kya" (what)
was read as "kiya" (did), a past word, so "kal" became yesterday. Of 27 more sentences aimed at mistakes of that kind,
7 were right. After the fix, 40 new sentences scored 37 on their first run. Those 40 are not used for fixes, and the
3 misses are listed under Limits.

## All scripted bots

200 requests, 2,251 versions. Intervals are 95% and resample whole requests, because versions of one request are not
independent.

| Bot | Consistent requests | Correct versions |
| --- | --- | --- |
| Answer key (reads the correct answers; proves the test can be passed) | 100% | 100% |
| Hinglish keywords + normaliser | 99.0% (97.5 to 100) | 99.9% (99.8 to 100) |
| English only + normaliser | 79.0% (73.5 to 85.0) | 80.9% (75.7 to 86.1) |
| Always asks "which date?" | 20.0% (14.5 to 25.5) | 17.8% (12.8 to 23.3) |
| Hinglish keywords | 0.0% (0 to 1.9) | 40.9% (38.1 to 43.7) |
| English only | 0.0% (0 to 1.9) | 28.1% (24.3 to 31.9) |
| claude-haiku-5-5 | not run | not run |

The requests come from only 22 sentence families. Resampling families instead of requests gives wider intervals: 64.4%
to 90.4% for the consistency of "English only + normaliser".

Open [docs/leaderboard.html](docs/leaderboard.html) for every writing style.

## In plain words

**What it does.** HinglishStress takes one customer request and writes it in many ways: Roman Hindi, Devanagari, mixed script, short spellings, split messages. It sends each one to a bot and checks whether the bot does the same correct thing every time. It also includes a small normaliser that cleans such text before a bot reads it.

**Who it is for**

- Teams that run WhatsApp, chat or voice bots for Indian customers.
- Clinics, coaching institutes, restaurants, salons and shops that are choosing a bot and want it tested first.
- Developers and researchers who work with Hinglish text.

**Why it is useful.** A bot that works in clean English can book the wrong day when a customer writes "parso". This shows which writing styles break a bot, before a customer finds out.

**How to use it**

1. **Look:** download the repository and open `docs/leaderboard.html` to see the scores for every writing style.
2. **Clean a message:** call `normalize(...)` as shown below. It fits in front of any bot.
3. **Test your own bot:** add a small class to `bots.py` and run `python runner.py`.

The method is under [How it works](#how-it-works).

## Quick start

Needs Python 3.11 or newer. Nothing to install.

```
python runner.py        # every scripted bot on every version, about 10 seconds
python verify.py        # every acceptance check, about half a minute; needs Chrome or Edge for the review page test
python probe.py --show  # the reviewer's sentences, with every one the normaliser still gets wrong
```

Clean one message:

```
python -c "from normalizer import normalize; print(normalize('dr rao se parso sava paanch bje milna hai').text)"
dr rao se 2026-07-13 or 2026-07-17 17:15 milna hai
```

"Parso" is the day before yesterday or the day after tomorrow, so both dates are written out. The bot can check its
records and ask only when both fit. (The project's clock is fixed at Wednesday 15 July 2026.)

Test your own bot: write a class with `name`, `note` and `act(messages, world, request_id)`, call `world.call(tool, ...)`
or `world.ask("date")`, and add it to `all_bots` in [bots.py](bots.py).

Run a real model (optional, capped at 5 US dollars): `pip install "anthropic>=2.25"`, set `ANTHROPIC_API_KEY`, then
`python claude_bot.py`.

Review the rewrites: open [review/index.html](review/index.html), press A or R for each of 150, press S to save, then
`python review.py import path/to/human_review.json`.

## How it works

1. **200 requests** in five businesses (clinic, coaching, restaurant, salon, shop), each with real records and one
   correct end state.
2. **12 writing styles**, all code: clean English, Roman, Devanagari, mixed script, dropped vowels, common spellings,
   number and date words, polite, blunt, split messages, voice-note style, and several at once. Each states what must
   not change, and a checker reads the final text back to the original values.
3. **40 requests where asking is the right action**, because *kal*, *parso* or *narso* fits two records. Another 40 use
   the same words where only one reading fits, so always asking fails too.

## Limits

- Sentences come from fixed frames. Real chats are messier, and results here do not predict accuracy on them.
- One turn only: when a bot asks, the conversation ends there.
- "Asks about the date" is scored by topic, so a bot that asks because it understood nothing about the date also gets
  credit. The 40 paired requests expose such bots.
- The held-out phrases (533 of 540 right, 98.7%) were committed before the normaliser, but by the same author.
- Known bug: "teen hzar" is read as 3, not 3000. It was found by the held-out set, so it is reported, not patched.
- Known bugs from the reviewer's last 40 sentences, also reported and not patched: "subh" is not read as "subah", so
  "kl subh 8 bje" becomes 20:00; "krwa do" is read as "krwa 2"; and "dhai sau gram paneer" becomes 250 rupees.
- The spelling repair knows only its own word lists. A short form of a word outside them can still be forced onto a
  known word, and that can change a date or an amount.

## Related work

[Hinglish ToolBench](https://github.com/Rehan2424/hinglish-toolbench) and
[Hinglish-FC](https://huggingface.co/datasets/MukulVashistha/hinglish-fc-test) measure tool-calling accuracy on
Hinglish. [TauIndianBankBench](https://github.com/npci/TauIndianBankBench) scores banking agents by end state and steps.
[Semantic Invariance in Agentic AI](https://arxiv.org/abs/2603.13173) tests English rewrites. This project adds paired
versions of one request scored by end state. Details are in [PRIOR-ART.md](PRIOR-ART.md).

## How this was built and checked

Built with Claude Code (Claude Opus 5.6). It was checked by `verify.py`: 1,000 generated cases per rule, 3,000 rewrites
sabotaged on purpose (all caught), unit tests, a real browser pressing 150 keys on the review page, and an exact
comparison of fresh results with the committed ones. A second Claude Code session (Claude Fable 5.2) reviewed it on
2026-12-25: it ran `verify.py` from a clean clone on Linux, tested the normaliser with the sentences described above
and fixed what they showed. A person has not yet reviewed the code or the Hindi.

More: [REPORT.md](REPORT.md), [DECISIONS.md](DECISIONS.md). Licence: [MIT](LICENSE).
