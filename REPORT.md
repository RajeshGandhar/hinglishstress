# Report

## Built
- Five business worlds with validated tools, 200 base requests, 12 writing rules, checkers and 10 kinds of sabotage.
- A normaliser for script, spelling, dates, times and amounts.
- Six text-reading or control bots plus an answer key, clustered statistics, a leaderboard and an offline review page.
- An optional runner for a real model with a spending cap.
- `verify.py`, which runs everything from an empty build folder, and a CI file that runs the same command.

## Acceptance checks
Measured by `python verify.py`. Files are in `results/`.

| Check | Result |
| --- | --- |
| 1. Rules, 1,000 generated cases each | 12 of 12 rules at 1000/1000 |
| 2. Answer key 100%, English-only below 40% | 100.0% and 28.1% |
| 3. At least 30 cases where asking is right | 40: kal 20, parso 15, narso 5 |
| 4. Normaliser at least 95% on held-out dates and amounts | 98.7% (533 of 540), same as the first run |
| 5. Review page works offline and saves | 150 key presses in a real browser with the network blocked; the saved file is valid |
| 6. Scripted run under 5 minutes | 9.2 seconds on one laptop, with other checks running beside it |

"1,000 cases" are generated from fixed frames, so some repeat: the Roman rule produced 486 different texts.

## What the results say
- Politeness, bluntness and splitting did not hurt the Hinglish keyword bot at all: 70% correct, the same as plain Roman.
  These rules add words around the request, and a keyword bot ignores them. A language model might not.
- Script, spelling and number words did the damage. The same bot got 0% on Devanagari and on number words.
- The normaliser does not translate. An English-only bot behind it stops at 79.0% consistency, because sentences such as
  "kahan hai" still contain no English intent word.
- Without the normaliser the Hinglish bot got 22% of the ask cases right (88 of 400), because it assumes kal is tomorrow.

## What failed or went wrong
- **First outside test was worse than the held-out set suggested**: 38 of 43 dates against 279 of 279. It exposed two
  bugs. A date in January was put in the wrong year, and the spelling repair turned *batao* ("tell me") into *beete*
  ("past"), which silently moved *kal* to yesterday. After the fixes: 42 of 43.
- **A reviewer's own sentences found the same kind of bug again.** A second Claude session wrote 18 sentences before
  reading the normaliser: 17 right. The miss was this project's own example, "bhai kal 4 bje wala slot h kya": "kya"
  (what) was repaired to "kiya" (did), a past word, and "kal" silently became yesterday. 27 follow-up sentences scored
  7. They showed that the repair forced everyday words onto date and money words: "kardo" became crore, "aadha" (half)
  became dhai (2.5), "khana" became kahan, "sat baje" became Saturday and "paanch sau log" became 500 rupees. The
  benchmark never caught this because its sentences contain no "kya" and no everyday word outside its frames. Fixed with
  a list of everyday words that are never respelled, a rule that a short form must end like the past or future word it
  is read as, more verbs before "do", and night hours after midnight. No benchmark or held-out number moved.
- **The fix is not complete.** 40 new sentences written after it scored 37. The three misses are in the README and
  are left unpatched, so that group stays a fair test.
- **Seven held-out amounts are still wrong.** Five are spellings *hzar* or *hjar*; three of those return nothing and two
  return a number a thousand times too small. The others are "paanch-sau" and a corrected phrase, "do-dhai sau wala
  nahi, dhai sau". They stay unfixed so the held-out set stays clean. A fix needs a new held-out set.
- **Two requests are still inconsistent** with the full pipeline: "jn" is not read back as "join".
- The first version of the benchmark contained no *dedh*, and two dropped-vowel forms changed or blurred the meaning.
  All three were corrected before the final run.

## Left out or not done
- **Real models: not run.** No API key was set. The code path is tested with a scripted client: a tool call, a question,
  a cut-off reply and the spending cap.
- **Human review: awaiting.** The browser test's answers are a machine's and are never stored as a review.
- **CI had not been run while this was being built**, because nothing was pushed. The reviewing session ran
  `python verify.py` from a clean clone on Linux with Python 3.13: 12 of 12 checks passed
  ([results/verify_linux.json](results/verify_linux.json)). CI first ran on GitHub on 25 December 2026, with Python 3.11
  and 3.13, and passed. How its runs end now is on the repository's Actions page.
- **The outside check was not repeated after the review's fix.** `external_check.py` needs a download that the
  reviewing machine could not make. The 42 of 43 dates were measured with the normaliser before that fix.
- The outside check is not part of `verify.py`, because it needs a download. Repeat it with `external_check.py`.
- No conversation beyond one turn, no real customer text, and no dialects beyond common Hindi-English writing.

## How far to trust it
The harness, the rule checks and the paired statistics are solid within the frames used. The 99% is an upper bound for
friendly conditions: closed vocabulary, one author, scripted bot. Outside evidence is 106 short messages and 85
sentences from one reviewer. On free text the normaliser still makes mistakes that change the meaning, so do not put
it in front of a real bot without a test on real chats.
