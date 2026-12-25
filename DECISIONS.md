# Decisions

1. **Measure pairs, not another accuracy score.** Hinglish tool-calling accuracy already exists
   ([PRIOR-ART.md](PRIOR-ART.md)). Holding the request and the state fixed isolates the effect of the writing.
2. **The "perfect scripted bot" is an answer key.** It proves every correct state is reachable and accepted. A
   text-reading bot at 100% would prove only that it was tuned to this set, so the readers are reported separately.
3. **The end state includes questions asked and details sent.** Otherwise "where is my order?" would leave no trace and
   doing nothing would look right. An unneeded question counts as wrong.
4. **Ask requests have no English version.** English has no everyday word that means both yesterday and tomorrow, so a
   translation would settle the question and change the correct action.
5. **Twin requests.** The same day word appears where records or tense leave one reading. Without them, "always ask on
   kal" would look perfect.
6. **"kal" in a new booking is not ambiguous.** The past cannot be booked. The bot, not the normaliser, drops past dates.
7. **The normaliser writes "A or B" for an unsettled day word.** Guessing would hide the problem, and a special marker
   would need every bot to learn it.
8. **Opening hours are 09:00 to 21:00**, so every 12-hour clock time has one reading and "paanch baje" is fair.
9. **Short forms that a person could misread are blocked in the rules.** "chbs" (24 or 26) and "kya" from "kiya"
   were removed. They test the reader's luck, not the bot.
10. **Rules and normaliser share no word list.** A unit test checks the imports. Sharing would make the before and after
    comparison circular.
11. **Held-out misses are not fixed.** The normaliser changed twice after the first held-out run, both times because of
    another project's validation split. The held-out score did not move.
12. **Resample whole requests**, and show sentence-family resampling beside it. Treating 2,251 versions as independent
    makes intervals too narrow. When a score is exactly 0% or 100%, a Wilson interval on 200 requests is used.
13. **Same outcome is never quoted alone.** A bot that does nothing has 100% same outcome.
14. **Split messages arrive together**, as after a short wait for the customer to finish. A bot that answers each piece
    alone is not modelled.
15. **Standard library only.** The quick start needs no install. The model runner uses the official SDK as an optional
    extra.
16. **Half of the amounts are drawn from spoken quarter forms.** A uniform draw left *dedh* out of the benchmark
    completely; a unit test noticed.
17. **Work through each model request fully or drop it.** If the spending cap is reached, only requests finished in
    every version are scored, so the cap cannot lower or raise consistency.
18. **Everyday words are listed, not guessed.** The spelling repair matched consonants against a closed word list, so
    any other short word could be forced onto one of its words. About 400 common words now pass through untouched.
    The rule side keeps its own, separate list; the two files still share nothing.
19. **A short form of a past or future word must keep its ending.** "hne" is still read as "hone", but "ky" and "bt"
    are left alone. A missed tense leaves both dates open and the bot asks; a wrong tense moves the date silently.
20. **The reviewer's last group of sentences is a test, not a to-do list.** Groups A to C were used for the fix, so
    only their first run counts. Group D was written afterwards; `verify.py` fails if its score moves from the first
    run, and a fix for its misses needs a new group.
21. **INTERVIEW.md is not kept in this repository.** CLAUDE.md asks for it. It holds the owner's own notes for
    explaining the project, and nothing the project needs, so it stays with the owner.
