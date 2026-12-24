"""Development helper: bot scores on another seed, with examples of what the normaliser leaves wrong."""
import collections
import sys

from bots import HinglishBot, KeywordBot, WithNormaliser
from intents import base_requests
from normalizer import normalize
from rules import versions
from worlds import CATALOG

names = [n for ns in CATALOG.values() for n in ns]
R = base_requests(1)
for B in (WithNormaliser(KeywordBot()), WithNormaliser(HinglishBot())):
    ok, n, bad = collections.Counter(), collections.Counter(), []
    for r in R:
        g = r.gold_fingerprint()
        for v, ms in versions(r, 1).items():
            w = r.world_now()
            B.act(ms, w)
            good = w.fingerprint() == g
            for k in ("all", v, "g:" + r.group):
                ok[k] += good
                n[k] += 1
            if not good:
                bad.append((r.id, v, ms, normalize(" ".join(ms), names).text, w.asked, r.gold))
    print(B.name, {k: round(ok[k] / n[k], 3) for k in n})
for b in bad[:: max(1, len(bad) // int(sys.argv[1]))]:
    print(*b, sep="\n    ")
