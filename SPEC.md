# HinglishStress: does the business bot still work when people type like people?

## Problem
Business bots are tested in clean English or clean Hindi. Indian customers type "bhai kal 4 bje wala slot h kya", mix scripts, and send dates as "parso". Measure how often the same request leads to a different action only because of how it was written, and show how to fix it.

## Prior work to read first
- Rehan2424/hinglish-toolbench: tool-calling accuracy on synthetic Hinglish
- npci/TauIndianBankBench: banking agents
- Semantic Invariance in Agentic AI (arXiv 2603.13173): the same idea for English rewrites

## Build
1. Five small business worlds with real state and tools: clinic booking, coaching admission, restaurant order, salon appointment, shop order tracking.
2. Two hundred base requests with a known correct end state.
3. Rewriting rules that keep meaning: Devanagari, Roman, mixed script, vowel dropping, common spellings, number and date words ("dhai hazaar", "parso", "savva paanch"), polite and blunt tone, split messages, voice-note style text. Every rule states what must stay the same. Rules are code, not model output, wherever possible.
4. The measure: for one request, do all versions reach the same correct end state? Report consistency as well as accuracy, with intervals clustered by base request.
5. A review page where the owner, a native speaker, can approve or reject 150 sampled rewrites with one key press. Results stay marked "awaiting human review" until that file exists.
6. A normaliser that runs before the bot (dates, amounts, spellings), with a before and after comparison.
7. A leaderboard page. Scripted bots without a key; real models if a key is set, cheapest current model first.

## Hard parts
Rewrites that quietly change the meaning. Words with two readings ("kal" is yesterday or tomorrow): the right move may be to ask. Statistics on related samples.

## Acceptance checks
1. Every rule passes a round-trip or invariant test on 1,000 generated cases.
2. A perfect scripted bot scores 100% and a bot that reads only English scores below 40%.
3. "kal", "parso" and similar words are covered by at least 30 cases where asking is the correct action.
4. The normaliser reaches at least 95% exact match on a held-out set of 500 date and amount phrases that were written before the normaliser and never used to tune it.
5. The human review page works offline and saves its file.
6. The full scripted run finishes in under 5 minutes.
