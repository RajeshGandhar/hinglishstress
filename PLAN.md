# Plan

## Goal
Measure how often the same request ends in a different business state only because of how it was written, then
measure how much a small normaliser in front of the bot repairs.

## Architecture
```
intents.py    200 base requests: world + slots + correct actions (or "ask about the date")
worlds.py     five businesses: real state, validated tools, state fingerprint
utterance.py  a sentence as typed pieces (word / slot), so rules know what they may touch
lexicon.py    Roman <-> Devanagari words, spellings, number words used by the RULES only
rules.py      rewriting rules; each has a stated invariant and a checker
normalizer.py runs before the bot; own word lists, never imports lexicon.py or rules.py
bots.py       scripted bots (answer key, controls, English-only, Hinglish keyword)
claude_bot.py optional real model behind the same interface, with a spend cap
runner.py     bot x request x version -> end state -> correct or not
stats.py      accuracy, consistency, flips; bootstrap clustered by base request
pages.py      review page, leaderboard page, chart
verify.py     every acceptance check, from a clean build folder
```
Python standard library only. The Anthropic SDK is an optional extra.

## Risks
| Risk | Answer |
| --- | --- |
| A rewrite quietly changes meaning | Typed slots, a checker per rule, sabotaged rules that the checkers must catch, human review page |
| The normaliser only undoes my own rules | Separate word lists, held-out set committed first, one test on somebody else's dataset |
| *kal* has two readings | Twin cases; asking is scored only when it is about the date |
| 2,000+ results look like 2,000 samples | Resample whole base requests; also report clustering by sentence frame |
| Scripted bots are mistaken for real models | Say so next to every number; model rows read "not run" |
| "Perfect bot" sounds like a finding | It reads the answer key and only proves the harness is sound; say so |

## Order of work
1. Held-out phrases, committed alone, before any normaliser code.
2. Worlds, base requests, rules and their checkers.
3. Bots, runner, statistics.
4. Normaliser, tuned on a separate development set, then the held-out set.
5. Pages, optional model runner, verify.py, CI, documents.
