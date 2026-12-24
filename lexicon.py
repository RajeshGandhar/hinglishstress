"""Word lists used by the rewriting rules. The normaliser must not import this file (a test checks it)."""
from __future__ import annotations

# Roman -> Devanagari, one to one in both directions (checked at import).
_PAIRS = """
aajaega आजाएगा|aane आने|aayega आएगा|admission एडमिशन|appointment अपॉइंटमेंट|badal बदल|bag बैग|baje बजे|batch बैच
beard बियर्ड|bhai भाई|bhej भेज|bhejo भेजो|biology बायोलॉजी|biryani बिरयानी|book बुक|booking बुकिंग|bottle बॉटल|butter बटर
cancel कैंसल|chahiye चाहिए|chemistry केमिस्ट्री|class क्लास|cover कवर|deliver डिलीवर|delivery डिलीवरी|demo डेमो|details डिटेल्स|di दी
dhanyavaad धन्यवाद|dijiye दीजिए|dikhana दिखाना|dosa डोसा|dr डॉ|entry एंट्री|facial फेशियल|fees फीस|gulab गुलाब|hai है
hair हेयर|haircut हेयरकट|hone होने|hua हुआ|hui हुई|iyer अय्यर|jama जमा|jamun जामुन|ji जी|jo जो
join जॉइन|ka का|kab कब|kahan कहाँ|kar कर|karna करना|karo करो|karwana करवाना|ke के|khan खान
ki की|kiya किया|ko को|kripya कृपया|kurta कुर्ता|laga लगा|lagao लगाओ|lamp लैंप|lassi लस्सी|liye लिए
logon लोगों|maine मैंने|mango मैंगो|manicure मैनीक्योर|masala मसाला|maths मैथ्स|mehta मेहता|mein में|mera मेरा|mobile मोबाइल
mujhe मुझे|naan नान|namaste नमस्ते|notes नोट्स|order ऑर्डर|paneer पनीर|par पर|physics फिजिक्स|please प्लीज़|rakh रख
rakho रखो|rao राव|refund रिफंड|rupaye रुपये|saath साथ|school स्कूल|shift शिफ्ट|spa स्पा|table टेबल|tak तक
tha था|thi थी|tikka टिक्का|trim ट्रिम|uski उसकी|uske उसके|veg वेज|wala वाला|wale वाले|wali वाली
wapas वापस|water वॉटर|wo वो
umm उम्म|haan हाँ|toh तो|matlab मतलब|achha अच्छा|suno सुनो
kal कल|parso परसों|narso नरसों|din दिन|baad बाद
somvaar सोमवार|mangalvaar मंगलवार|budhvaar बुधवार|guruvaar गुरुवार|shukravaar शुक्रवार|shanivaar शनिवार|ravivaar रविवार
july जुलाई|august अगस्त|september सितंबर|october अक्टूबर|november नवंबर
sava सवा|dedh डेढ़|dhai ढाई|saadhe साढ़े|paune पौने|sau सौ|hazaar हज़ार
"""
NUM_ROMAN = (
    "ek do teen chaar paanch chhe saat aath nau das gyarah barah terah chaudah pandrah solah satrah atharah unnis bees "
    "ikkis baais teis chaubees pachees chhabbis sattais atthais untees tees ikattis"
).split()
NUM_DEVA = (
    "एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
    "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस"
).split()
NUM = {i + 1: w for i, w in enumerate(NUM_ROMAN)} | {50: "pachaas"}

TO_DEVA = dict(p.rsplit(" ", 1) for line in _PAIRS.split("\n") for p in line.split("|") if p)
TO_DEVA |= dict(zip(NUM_ROMAN, NUM_DEVA)) | {"pachaas": "पचास"}
TO_ROMAN = {v: k for k, v in TO_DEVA.items()}
assert len(TO_ROMAN) == len(TO_DEVA), "Devanagari table is not one to one"

DEVA_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")
ASCII_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

WEEKDAYS = "somvaar mangalvaar budhvaar guruvaar shukravaar shanivaar ravivaar".split()
MONTHS = {7: "july", 8: "august", 9: "september", 10: "october", 11: "november"}
MONTHS_EN = {7: "July", 8: "August", 9: "September", 10: "October", 11: "November"}

# Spellings seen in chat. A variant may belong to one word only, and may not be another word (checked below).
SPELLINGS = {
    "hai": ["he", "hain"], "chahiye": ["chaiye", "chahie"], "mujhe": ["muje", "mujhey"], "mera": ["meraa"],
    "kahan": ["kaha", "kahaan"], "bhej": ["bej"], "liye": ["lie", "liy"], "wala": ["vala", "waala"],
    "wale": ["vale", "waale"], "wali": ["vali", "waali"], "wapas": ["vapas", "wapis"], "badal": ["badl"],
    "aayega": ["ayega", "aaega"], "maine": ["mene", "maene"], "saath": ["sath"], "mein": ["me", "mei"],
    "logon": ["logo", "logoon"], "appointment": ["apointment", "appointmnt", "appt"], "booking": ["buking"],
    "cancel": ["cancle", "cansel"], "delivery": ["delivry"], "order": ["oder", "ordar"], "refund": ["rifund"],
    "details": ["detail", "ditels"], "class": ["clas"], "batch": ["bach"], "admission": ["admision"],
    "rupaye": ["rupay", "rupee", "rupye"], "baje": ["bje", "bajey"], "parso": ["parson", "parsoo"],
    "kal": ["kall"], "narso": ["narson"], "baad": ["bad", "baadh"],
    "somvaar": ["somvar", "somwar"], "mangalvaar": ["mangalvar", "mangalwar"], "budhvaar": ["budhvar", "budhwar"],
    "guruvaar": ["guruvar", "guruwar"], "shukravaar": ["shukravar", "shukrawar"],
    "shanivaar": ["shanivar", "shaniwar"], "ravivaar": ["ravivar", "raviwar"],
    "july": ["julai"], "august": ["agast"], "september": ["sept"],
    "sava": ["savva", "sawa"], "dedh": ["derh", "dedhh"], "dhai": ["dhaai", "adhai"],
    "saadhe": ["sadhe", "saade"], "paune": ["pone", "pauney"], "hazaar": ["hazar", "hajar"], "sau": ["so", "sao"],
    "teen": ["tin"], "chaar": ["char"], "paanch": ["panch", "pach"], "chhe": ["chhah", "cheh"], "aath": ["aat"],
    "gyarah": ["gyara"], "barah": ["bara"], "pandrah": ["pandra"], "bees": ["bis"], "pachaas": ["pachas"],
}
UNSPELL: dict[str, str] = {}
for _w, _vs in SPELLINGS.items():
    for _v in _vs:
        assert _v not in UNSPELL and _v not in TO_DEVA, f"spelling {_v!r} has two readings"
        UNSPELL[_v] = _w


def drop_vowels(word: str) -> str:
    """baje -> bje, kal -> kl, order -> ordr. First and last letters stay."""
    return word[0] + "".join(c for c in word[1:-1] if c not in "aeiou") + word[-1:] if len(word) > 1 else word


# Names of people, dishes and services are never shortened, so they are left out here.
from worlds import CATALOG  # noqa: E402

NAME_WORDS = {w for names in CATALOG.values() for n in names for w in n.lower().split()}
_all = set(TO_DEVA) | set(UNSPELL) | NAME_WORDS
_shorts: dict[str, list[str]] = {}
def _fold(word: str) -> str:
    """Doubled letters count once: people cannot tell chbs (24) from chhbbs (26)."""
    return "".join(c for i, c in enumerate(word) if i == 0 or c != word[i - 1])


for _w in TO_DEVA:
    _shorts.setdefault(_fold(drop_vowels(_w)), []).append(_w)
# Short forms that are themselves common words with another meaning: kiya (did) -> kya (what), hua -> ha (yes).
REAL_WORDS = {"kya", "ha", "bhi", "na", "ho", "is", "us", "th", "ds", "st", "nu", "su"}
# Safe only if no other word shortens to the same letters and the short form is not itself a word.
SHORT = {ws[0]: s for ws in _shorts.values() for s in [drop_vowels(ws[0])]
         if len(ws) == 1 and len(s) >= 2 and s != ws[0] and ws[0] not in NAME_WORDS and ws[0] != "hai"
         and s not in REAL_WORDS
         and (s not in _all or UNSPELL.get(s) == ws[0])}
UNSHORT = {s: w for w, s in SHORT.items()}
# "kal" -> "kl" is the most common one in real chats; keep it available whatever the filter says.
assert SHORT.get("kal") == "kl", "kal must stay shortenable"
