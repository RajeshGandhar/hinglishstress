"""Runs before the bot: repairs script and spelling, then writes dates, times and amounts in one plain form.

    normalize("dr rao se parso sava paanch bje milna hai, fees dhai hazar").text
    -> "dr rao se 2026-07-13 or 2026-07-17 17:15 milna hai fees 2500 rupees"

A day word with two readings is written out as "A or B" unless the sentence says past or future, so the bot can
check its records and ask when both fit. The word lists here are its own: nothing is imported from the rule side.
"""
from __future__ import annotations

import datetime as dt
import difflib
import re
import unicodedata
from dataclasses import dataclass, field

TODAY = dt.date(2026, 7, 15)
OPEN_HOUR, CLOSE_HOUR = 9, 21

# ---- word lists --------------------------------------------------------------
_NUMBERS = """ek|do|teen tin|char chaar|paanch panch pach paach|chhe che chhah chah chh cheh chhai|saat sat|aath aat ath
nau|das dus|gyarah gyara|barah bara baarah|terah tera|chaudah chauda|pandrah pandra|solah sola|satrah satra sattrah
atharah athara attharah|unnis unees|bees bis|ikkis ikis|bais baais|teis teyis|chaubis chaubees|pachees pachis pacchis
chhabbis chabbis|sattais satais|atthais athais|untis untees|tees tis|ikattis iktis|battis|taintis|chautis|paintis|chhattis
saintis|adtis artis|untalis|chalis chaalis|iktalis|bayalis|taintalis|chavalis|paintalis|chhiyalis|saintalis|adtalis|unchas
pachas pachaas|ikyavan ikyawan|bavan bawan|tirpan|chauvan chauwan|pachpan|chhappan|sattavan|atthavan|unsath|saath
iksath|basath baasath|tirsath|chausath|painsath|chhiyasath|sadsath|adsath|unhattar|sattar|ikhattar|bahattar|tihattar
chauhattar|pachattar pachhattar pichhattar|chhihattar|satattar|athhattar|unasi|assi asi|ikyasi|bayasi|tirasi|chaurasi
pachasi|chhiyasi|satasi|athasi|navasi|nabbe nabe|ikyanve|banve|tiranve|chauranve|pachanve|chhiyanve|sattanve|atthanve
ninyanve ninyanave ninanve"""
NUM: dict[str, int] = {}
for _i, _forms in enumerate(re.split(r"[|\n]", _NUMBERS)):
    for _f in _forms.split():
        NUM[_f] = _i + 1

_WORDS = {  # canonical word: other spellings
    "kal": "kall", "parso": "parson parsoo", "narso": "narson tarso tarson", "aaj": "aj",
    "sava": "savva sawa sawwa", "saadhe": "sadhe saade sade sadey", "paune": "pone pauney paun",
    "dedh": "derh dedhh ded", "dhai": "dhaai adhai dhaayi",
    "sau": "so sao soo", "hazaar": "hazar hajar hajaar", "lakh": "lac lacs lakhs laakh", "crore": "karod",
    "rupees": "rupaye rupay rupye rupee rs inr rupe rupiya", "baje": "bje bajey baj", "tareekh": "tarikh tarik tareek",
    "din": "days day dino", "hafte": "hafta haftey week weeks", "mahine": "mahina month",
    "baad": "bad baadh later", "pehle": "pahle phle pehley ago back", "agle": "agla agli next",
    "pichle": "pichla pichli last", "aane": "ane", "beete": "bite",
    "subah": "subha savere morning", "dopahar": "dopeher afternoon", "shaam": "sham evening", "raat": "rat night",
    "nahi": "nahin nhi nai", "ko": "", "ke": "", "ki": "", "ka": "", "is": "iss this", "hi": "",
    "hai": "he hain h", "tha": "", "thi": "", "hua": "", "hui": "", "kiya": "", "hone": "", "jo": "", "wo": "voh woh",
    "wala": "vala waala", "wale": "vale waale", "wali": "vali waali", "kar": "", "karo": "", "bhej": "bej", "bhejo": "",
    "laga": "", "rakh": "", "rakho": "", "lagao": "", "uski": "", "uske": "", "mein": "me mei", "se": "", "par": "",
    "chahiye": "chaiye chahie chaahiye", "mujhe": "muje mujhey", "mera": "meraa", "meri": "", "maine": "mene maene",
    "kahan": "kaha kahaan", "kab": "", "tak": "", "liye": "lie liy", "saath": "sath", "logon": "logo logoon log",
    "wapas": "vapas wapis", "badal": "badl", "aayega": "ayega aaega aayegi", "karwana": "karvana", "dikhana": "",
    "karna": "", "di": "", "jama": "", "entry": "", "join": "", "appointment": "apointment appointmnt appt",
    "booking": "buking", "book": "", "cancel": "cancle cansel", "order": "oder ordar", "refund": "rifund",
    "deliver": "", "delivery": "delivry", "details": "detail ditels", "class": "clas", "demo": "", "notes": "",
    "batch": "bach", "admission": "admision", "fees": "", "shift": "", "table": "", "please": "plz pls",
    "bata": "bta btaa", "batao": "btao", "batado": "btado",
}
_WEEK = ["somvaar somvar somwar monday mon mande", "mangalvaar mangalvar mangalwar mangal tuesday tue tues",
         "budhvaar budhvar budhwar budh wednesday wed", "guruvaar guruvar guruwar veervar veervaar brihaspativar "
         "jumeraat thursday thurs thu", "shukravaar shukravar shukrawar shukr jumma jumme friday fri",
         "shanivaar shanivar shaniwar saturday sat", "ravivaar ravivar raviwar itvaar itvar itwar sunday sun"]
WEEKDAY = {w: i for i, ws in enumerate(_WEEK) for w in ws.split()}
_MONTHS = ["january jan janvari", "february feb farvari", "march mar", "april apr", "may mai", "june jun",
           "july jul julai julaai", "august aug agast", "september sept sep sitambar", "october oct oktober aktubar",
           "november nov navambar", "december dec disambar"]
MONTH = {w: i + 1 for i, ws in enumerate(_MONTHS) for w in ws.split()}

CANON: dict[str, str] = {}
for _w, _alts in _WORDS.items():
    for _a in [_w, *_alts.split()]:
        CANON[_a] = _w

# "saath" is both "with" and 60; the number reading needs a unit or currency after it (see _Reader.small).
_KEEP_WORDS = {"saath"}

# Everyday words that are not a misspelling of anything above. They pass through unchanged, so the spelling repair
# never touches them. Without this list "kya" (what) was read as "kiya" (did), a past word that moved "kal" to
# yesterday; "kardo" (do it) as "karod" (crore); "aadha" (half) as "adhai" (two and a half); "khana" (food) as "kahan".
COMMON = set("""kya kyu kyun kyon kyunki kyonki kaise kaisa kaisi kitna kitni kitne kaun kaunsa kaunsi kidhar kahin
kabhi kisi kisne kisko koi kuch kuchh sab sabhi dono main hum ham tum aap ap tu ye yeh yahi wahi unka unki unke
iska iski iske inka inki inke apna apni apne hamara hamari hamare humara humari tumhara aapka aapki aapke mujhse humse
aapse usse isse unse us un aur ya lekin magar pe bhi agar phir fir abhi ab tab jab yahan yahaan wahan wahaan idhar
udhar andar bahar upar neeche paas door saamne peeche bina bahut bohot thoda thodi thode zyada jyada kam accha acha
theek thik sahi galat naya nayi purana bada badi chhota chhoti
hoon hun hu ho hoga hogi honge hona hota hoti hote hue huye raha rahi rahe gaya gayi gaye
kare karen karu karun karunga karungi karenge karte karti karta kiye karke karni karne kardo krdo kardijiye kardena
de dena deni dene dedo dijiye dijie diya diye dunga dungi denge
le lo lena leni lene lelo lijiye liya lunga lungi lenge la lao laiye lana laya layi laye
aa aao aaiye aana ana aani aaya aayi aaye aata aati aate aaunga aaungi aayenge aaja aajao
ja jao jaiye jana jaana jane jaane jata jati jate jaunga jaungi jayenge jayega jayegi
bataiye batana bataya dekh dekho dekhiye dekhna dekha dekhi dekhe dikha dikhao
bol bolo boliye bolna bola boli suniye sunna suna mil milo milna mila mili mile milega milegi milenge milta milti
chal chalo chaliye chalna chala chalega chalegi ruk ruko rukna rehna rahna bhejna bheja bheji bhejdo bhijwa bhijwao
mangwa mangwao mangwana kha khao khaiye khana khaana khane khaya pi piyo peena bana banao banana banaya banwa
pahunch pahuncha pahunchao pahunchana hata hatao hatana badlo badalna badla likh likho likhna likha padh padho padhna
samajh samjha samjhao puch pucho puchna poochna chahta chahti chahte chahe sakta sakti sakte paya payi paye
naam number phone pata ghar dukaan dukan kaam samay waqt saal paisa paise daam keemat kimat aadmi banda
bacha bache bachi bachcha bachche beta beti bhaiya didi sahab dost yaar cheez saman samaan maal
pani paani chai doodh roti chawal dal daal sabzi sabji mirch namak cheeni meetha teekha raita dahi baal dadhi dye spa
dawai dawa bukhar dard jaldi der turant galti maaf shukriya han ha hn mat
aadha aadhe aadhi adha adhe adhi poora poori pura puri""".split())

_DEVA = """कल kal|परसों parso|परसो parso|नरसों narso|आज aaj|सवा sava|साढे saadhe|साडे saadhe|पौने paune|डेढ dedh|ढाई dhai
सौ sau|हजार hazaar|लाख lakh|करोड crore|रुपये rupees|रुपए rupees|रूपये rupees|रुपया rupees|बजे baje|तारीख tareekh|दिन din
हफ्ते hafte|हफ्ता hafte|सप्ताह hafte|महीने mahine|बाद baad|पहले pehle|अगले agle|पिछले pichle|आने aane|बीते beete|सुबह subah
दोपहर dopahar|शाम shaam|रात raat|नहीं nahi|को ko|के ke|की ki|का ka|इस is|ही hi|है hai|हैं hai|था tha|थी thi|हुआ hua|हुई hui
किया kiya|होने hone|जो jo|वो wo|वह wo|वाला wala|वाले wale|वाली wali|कर kar|करो karo|भेज bhej|भेजो bhejo|लगा laga|लगाओ lagao
रख rakh|रखो rakho|उसकी uski|उसके uske|में mein|से se|पर par|चाहिए chahiye|मुझे mujhe|मेरा mera|मेरी meri|मैंने maine
कहां kahan|कब kab|तक tak|लिए liye|साथ saath|लोगों logon|वापस wapas|बदल badal|आएगा aayega|करवाना karwana|दिखाना dikhana
करना karna|दी di|जमा jama|एंट्री entry|जॉइन join|अपॉइंटमेंट appointment|बुकिंग booking|बुक book|कैंसल cancel|ऑर्डर order
रिफंड refund|डिलीवर deliver|डिलीवरी delivery|डिटेल्स details|क्लास class|डेमो demo|नोट्स notes|बैच batch|एडमिशन admission
फीस fees|शिफ्ट shift|टेबल table|प्लीज please|सोमवार monday|मंडे monday|मंगलवार tuesday|बुधवार wednesday|गुरुवार thursday
शुक्रवार friday|फ्राइडे friday|शनिवार saturday|रविवार sunday|इतवार sunday|संडे sunday|जनवरी january|फरवरी february|मार्च march
अप्रैल april|मई may|जून june|जुलाई july|अगस्त august|सितंबर september|अक्टूबर october|नवंबर november|दिसंबर december
एक ek|दो do|तीन teen|चार char|पांच paanch|छह chhe|छः chhe|छ chhe|सात saat|आठ aath|नौ nau|दस das|ग्यारह gyarah|बारह barah
तेरह terah|चौदह chaudah|पंद्रह pandrah|पन्द्रह pandrah|सोलह solah|सत्रह satrah|अठारह atharah|उन्नीस unnis|बीस bees|इक्कीस ikkis
बाईस bais|तेईस teis|चौबीस chaubis|पच्चीस pachees|छब्बीस chhabbis|सत्ताईस sattais|अट्ठाईस atthais|उनतीस untis|तीस tees
इकतीस ikattis|चालीस chalis|पचास pachas|साठ 60|सत्तर sattar|पचहत्तर pachattar|अस्सी assi|नब्बे nabbe|निन्यानवे ninyanve
डॉ dr|मेहता mehta|राव rao|खान khan|अय्यर iyer|मैथ्स maths|फिजिक्स physics|केमिस्ट्री chemistry|बायोलॉजी biology
पनीर paneer|टिक्का tikka|वेज veg|बिरयानी biryani|मसाला masala|डोसा dosa|बटर butter|नान naan|गुलाब gulab|जामुन jamun
मैंगो mango|लस्सी lassi|हेयरकट haircut|फेशियल facial|हेयर hair|स्पा spa|मैनीक्योर manicure|बियर्ड beard|ट्रिम trim
कुर्ता kurta|मोबाइल mobile|कवर cover|वॉटर water|बॉटल bottle|स्कूल school|बैग bag|टेबल table|लैंप lamp"""


def _plain_deva(w: str) -> str:
    """Drop the dot below and write chandrabindu as anusvara, so हज़ार = हजार and पाँच = पांच."""
    return unicodedata.normalize("NFD", w).replace("\u093c", "").replace("\u0901", "\u0902")


DEVA = {_plain_deva(p.split()[0]): p.split()[1] for p in re.split(r"[|\n]", _DEVA)}


def _skeleton(w: str, fold: bool = False) -> str:
    """hazaar, hajar and hzr all give hjr. fold: a doubled letter counts once."""
    w = w.replace("w", "v").replace("z", "j").replace("ph", "f")
    if fold:
        w = re.sub(r"(.)\1+", r"\1", w)
    return w[0] + re.sub(r"[aeiou]", "", w[1:])


PAST = {"tha", "thi", "hua", "hui", "kiya", "beete"}
FUTURE = {"hone", "aane", "aayega"}
_VOCAB = {**{w: CANON[w] for w in CANON}, **{w: w for w in NUM}, **{w: w for w in WEEKDAY}, **{w: w for w in MONTH}}
_BY_SKELETON: dict[str, set] = {}
for _w, _c in _VOCAB.items():
    _target = (f"n{NUM[_w]}" if _w in NUM else f"w{WEEKDAY[_w]}" if _w in WEEKDAY
               else f"m{MONTH[_w]}" if _w in MONTH else _c)
    for _key in {_skeleton(_w), "~" + _skeleton(_w, fold=True)}:
        _BY_SKELETON.setdefault(_key, set()).add((_target, _c))


def _guess(w: str) -> str:
    """Repair an unknown word if its consonants fit exactly one known word."""
    if len(w) < 2 or not w.isalpha():
        return w
    # Exact consonants first: ddh is dedh (1.5) and must never fold into dhai (2.5).
    fits = _BY_SKELETON.get(_skeleton(w)) or _BY_SKELETON.get("~" + _skeleton(w, fold=True), set())
    if len({t for t, _ in fits}) > 1:                    # wle: wala, wale or wali? the last letter decides
        fits = {(t, c) for t, c in fits if c[-1] == w[-1]}
    if len({t for t, _ in fits}) != 1:
        return w
    squeezed = not re.search(r"[aeiou]", w[1:-1])       # vowels were dropped: kl, bje, hzr
    canon = min(c for _, c in fits)
    forms = [f for f, c in _VOCAB.items() if c == canon]
    if squeezed:
        # A past or future word changes which day "kal" is, so its short form must keep the ending: "hne" is
        # "hone", but "bt" and "ky" could be "baat" and "kya" and are left alone.
        return canon if canon not in PAST | FUTURE or any(f[-1] == w[-1] for f in forms) else w
    # With its vowels still there it must look like a known spelling, end like it, and must not decide the tense:
    # "batao" (tell me) shares its consonants with "beete" (past), "banwa" (get made) with "banve" (92).
    if len(w) >= 5 and canon not in PAST | FUTURE:
        if max((difflib.SequenceMatcher(None, w, f).ratio() for f in forms if f[-1] == w[-1]), default=0) >= 0.75:
            return canon
    return w


_ORD = re.compile(r"(\d+)(st|nd|rd|th)$")
_TOKEN = re.compile(r"\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{1,2}[:.]\d\d(?=\s*(?:am|pm|baje|bje|bajey|बजे))"
                    r"|\d{1,2}:\d\d|\d{1,2}/\d{1,2}(?!\d)|\d{1,2}-\d{1,2}(?!\d)|\d[\d,]*(?:\.\d+)?|₹|o'clock|[a-z]+"
                    r"|[\u0900-\u0965\u0970-\u097f]+|[,/&+-]")


def tokenize(text: str, protect=()) -> list[str]:
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789")).lower()
    text = re.sub(r"(\d)\s*/-", r"\1 rs", text)
    text = re.sub(r"\b2moro\b", "tomorrow", text)
    text = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", text)
    text = re.sub(r"\b(rs|inr)\.", r"\1 ", text)
    out = []
    for t in _TOKEN.findall(text):
        if re.match(r"[\u0900-\u097f]", t):
            t = DEVA.get(_plain_deva(t), t)
        if t in protect or t in NUM or t in WEEKDAY or t in MONTH:
            out.append(t)
        elif t in CANON:
            out.append(CANON[t])
        elif t in ENGLISH:
            out.append(ENGLISH[t])
        elif t in COMMON:
            out.append(t)
        elif t.isascii() and t.isalpha():
            out.append(_guess(t))
        else:
            out.append(t)
    return out


ENGLISH = {w: w for w in """a an the my i of on at in to for with and want move after before today tomorrow yesterday am pm k l
only instead people where record payment enroll reserve send dr hair bus bas total pure poore sirf bhai ji haan toh umm
matlab achha suno namaste kripya dhanyavaad one two three""".split()}
ENGLISH |= {"tmrw": "tomorrow", "tmrow": "tomorrow", "tomorow": "tomorrow", "tmr": "tomorrow"}
FILLER = {"umm", "matlab", "achha", "suno", "toh", "haan"}


# ---- reading spans -------------------------------------------------------------
@dataclass
class Span:
    kind: str       # date, time, amount or number
    value: object   # list of ISO dates, "HH:MM" or int
    start: int
    end: int


@dataclass
class Result:
    text: str
    spans: list = field(default_factory=list)


UNITS = {"sau": 100, "hazaar": 1000, "k": 1000, "lakh": 100000, "l": 100000, "crore": 10_000_000}
VERBS = {"kar", "bhej", "laga", "rakh", "de", "bata", "hata", "karwa", "dila", "bana", "badal", "dikha", "likh", "bol",
         "la", "chhod", "nikal", "bhar", "khol", "samjha", "suna", "bula", "utha", "kaat", "jod", "badha", "ghata", "rok",
         "chala", "pahuncha", "mangwa", "bhijwa", "lagwa", "banwa", "dilwa", "rakhwa", "hatwa", "wapas"}
# After a number these say what is counted, so the number is not money and not a day of the month.
COUNTED = {"logon", "din", "hafte", "mahine"}
DAYPART = {"subah", "dopahar", "shaam", "raat"}


class _Reader:
    def __init__(self, toks, direction, today):
        self.t, self.today = toks, today
        self.direction = direction or self._tense()

    def _tense(self):
        words = set(self.t)
        # "aane wala" beats a stray past word; "jo order kiya tha" is past.
        return "f" if words & FUTURE else "p" if words & PAST else None

    def at(self, i):
        return self.t[i] if 0 <= i < len(self.t) else ""

    # -- numbers --
    def small(self, i):
        """One number without a unit: (value, next index)."""
        w = self.at(i)
        if re.fullmatch(r"\d[\d,]*(\.\d+)?", w):
            return float(w.replace(",", "")), i + 1
        if w in NUM:
            if w == "do" and self.at(i - 1) in VERBS:
                return None                          # "kar do" is a verb, not two
            if w in _KEEP_WORDS and self.at(i + 1) not in {*UNITS, "rupees"}:
                return None                          # "ke saath" is "with", not sixty
            return float(NUM[w]), i + 1
        return None

    def mixed(self, i):
        """A number with an optional quarter word: saadhe teen, dedh, sava (= 1.25)."""
        w = self.at(i)
        if w in ("dedh", "dhai"):
            return {"dedh": 1.5, "dhai": 2.5}[w], i + 1
        if w in ("sava", "saadhe", "paune"):
            n = self.small(i + 1)
            if n:
                return n[0] + {"sava": 0.25, "saadhe": 0.5, "paune": -0.25}[w], n[1]
            if self.at(i + 1) in UNITS and w != "saadhe":
                return {"sava": 1.25, "paune": 0.75}[w], i + 1
            return None
        return self.small(i)

    def amount(self, i):
        """(value, next index, has a unit)"""
        total, unit_seen, last, j = 0.0, False, 10 ** 12, i
        while True:
            n = self.mixed(j)
            if not n and self.at(j) in UNITS and j == i and self.at(j) not in ("k", "l"):
                return None
            if not n:
                break
            unit = UNITS.get(self.at(n[1]))
            if unit:
                if unit >= last:
                    break
                total, last, unit_seen, j = total + n[0] * unit, unit, True, n[1] + 1
            else:
                if j != i and (n[0] >= last or self.at(n[1]) in ("baje", "din", "logon", *MONTH)):
                    break
                total, j = total + n[0], n[1]
                break
        return (total, j, unit_seen) if j > i else None

    # -- times --
    @staticmethod
    def clock(hour, minute, part=None, ampm=None):
        if ampm:
            hour = hour % 12 + (12 if ampm == "pm" else 0)
        elif hour <= 12:
            if part == "subah":
                hour %= 12
            elif part == "raat":
                hour = hour % 12 + (12 if hour % 12 >= 5 else 0)     # raat 9 is 21:00; raat 12 and raat 2 are after midnight
            elif part == "shaam":
                hour = hour % 12 + 12
            else:
                hour = next((h for h in (hour, hour + 12) if OPEN_HOUR <= h < CLOSE_HOUR), hour)
        return f"{hour:02d}:{minute:02d}" if hour < 24 and minute < 60 else None

    def time(self, i):
        j, part = i, None
        if self.at(j) in DAYPART:
            part, j = self.at(j), j + 1
            j += self.at(j) == "ko"
        at_word = self.at(j) == "at"
        j += at_word
        w = self.at(j)
        m = re.fullmatch(r"(\d{1,2})[:.](\d\d)", w)
        if m:
            h, mi, j, sure = int(m[1]), int(m[2]), j + 1, ":" in w
        else:
            fraction = self.at(j) in ("sava", "saadhe", "paune")
            n = self.mixed(j)
            if not n or not 0.75 <= n[0] < 24 or n[0] * 4 % 1:
                return None
            if self.at(n[1]) in {*UNITS, "rupees", "din", "hafte", "logon", "tareekh", *MONTH}:
                return None
            h, mi, j = int(n[0]), int(n[0] % 1 * 60), n[1]
            sure = fraction or at_word or bool(part)
        ampm = None
        if self.at(j) in ("am", "pm"):
            ampm, j, sure = self.at(j), j + 1, True
        elif self.at(j) in ("baje", "o'clock"):
            j, sure = j + 1, True
        if self.at(j) in DAYPART and not part:
            part, j = self.at(j), j + 1
            j += self.at(j) == "ko"
        value = self.clock(h, mi, part, ampm)
        return Span("time", value, i, j) if sure and value else None

    # -- dates --
    def _near(self, month, d, year=None):
        """The date in the stated direction; if none is stated, the closest one (4 January, said in December)."""
        years = [year + 2000 if year < 100 else year] if year else [self.today.year + k for k in (0, 1, -1)]
        options = []
        for y in years:
            try:
                options.append(dt.date(y, month, d))
            except ValueError:
                pass
        if not year and self.direction:
            options = [o for o in options if (o <= self.today if self.direction == "p" else o >= self.today)]
        return min(options, key=lambda o: abs((o - self.today).days), default=None)

    def _month_day(self, d, shift=0):
        """The nearest d-th of a month in the stated direction, or in the next / previous month."""
        base = self.today.year * 12 + self.today.month - 1
        steps = [shift] if shift else ([0, -1, -2] if self.direction == "p" else [0, 1, 2])
        for s in steps:
            try:
                got = dt.date((base + s) // 12, (base + s) % 12 + 1, d)
            except ValueError:
                continue
            if shift or (got <= self.today if self.direction == "p" else got >= self.today):
                return got
        return None

    def _day_context(self, i):
        """Is the short word at i used as a day? True next to a day word, a number or a word such as "ko"."""
        before, after = self.at(i - 1), self.at(i + 1)
        link = {"ya", "aur", "or", "and", "/", "-", "&", ","}
        return (before in {"agle", "pichle", "is", "wale", "wala", "on", "kal", *WEEKDAY} | link and i > 0
                or after in {"", "ko", "ka", "ke", "ki", "tak", "se", "hi", "wala", "wale", "wali", *DAYPART, *WEEKDAY} | link - {","}
                or bool(self.small(i + 1)) or bool(re.fullmatch(r"\d{1,2}[:.]\d\d", after)))

    def date(self, i):
        got = self._date(i)
        if not got:
            return None
        days, j = got
        if not days or None in days:
            return None
        j += self.at(j) == "hi"
        j += self.at(j) == "ko"
        return Span("date", [d.isoformat() for d in days], i, j)

    def _date(self, i):
        t, w, plus = self.today, self.at(i), lambda n: self.today + dt.timedelta(days=n)
        m = re.fullmatch(r"(\d{4})-(\d\d?)-(\d\d?)", w)
        if m:
            return [self._near(int(m[2]), int(m[3]), int(m[1]))], i + 1
        m = re.fullmatch(r"(\d\d?)[/.-](\d\d?)(?:[/.-](\d{2,4}))?", w)
        if m and int(m[2]) <= 12 and (m[3] or "." not in w):      # 3.5 is a number, 3.5.2026 a date
            return [self._near(int(m[2]), int(m[1]), int(m[3]) if m[3] else None)], i + 1
        if w == "aane" and self.at(i + 1) in ("wale", "wala"):
            if self.at(i + 2) == "kal":
                return [plus(1)], i + 3
            if self.at(i + 2) in WEEKDAY:
                return [plus((WEEKDAY[self.at(i + 2)] - t.weekday() - 1) % 7 + 1)], i + 3
        if w == "beete" and self.at(i + 1) == "kal":
            return [plus(-1)], i + 2
        if w in ("aaj", "today"):
            return [t], i + 1
        if w == "din" and self.t[i + 1:i + 3] == ["after", "tomorrow"]:
            return [plus(2)], i + 3
        if w == "din" and self.t[i + 1:i + 3] == ["before", "yesterday"]:
            return [plus(-2)], i + 3
        if w in ("tomorrow", "yesterday"):
            return [plus(1 if w == "tomorrow" else -1)], i + 1
        if w in ("kal", "parso", "narso"):
            n = {"kal": 1, "parso": 2, "narso": 3}[w]
            return {"f": [plus(n)], "p": [plus(-n)]}.get(self.direction, [plus(-n), plus(n)]), i + 1
        # agle / pichle ...
        if w in ("agle", "pichle", "is"):
            j, sign = i + 1, {"agle": 1, "pichle": -1, "is": 0}[w]
            if self.at(j) == "hafte" and self.at(j + 1) in WEEKDAY:
                monday = t - dt.timedelta(days=t.weekday()) + dt.timedelta(days=7 * sign)
                return [monday + dt.timedelta(days=WEEKDAY[self.at(j + 1)])], j + 2
            if self.at(j) == "mahine":
                j += 1
                j += self.at(j) in ("ki", "ke")
                n = self.small(j)
                if n and self.at(n[1]) == "tareekh":
                    return [self._month_day(int(n[0]), sign)], n[1] + 1
                return None
            if self.at(j) in WEEKDAY:
                k = WEEKDAY[self.at(j)]
                back = plus(-((t.weekday() - k - 1) % 7 + 1))
                return [back if sign < 0 else plus((k - t.weekday() - 1) % 7 + 1)], j + 1
            return None
        if w == "sat" and self.at(i + 1) in ("baje", "rupees", *UNITS, *COUNTED):
            return None                                  # "sat baje" is seven o'clock, not Saturday
        if w == "sun" and not self._day_context(i):
            return None                                  # "sun bhai" is "listen", not Sunday
        if w in WEEKDAY:
            k = WEEKDAY[w]
            if self.direction == "p":
                return [plus(-((t.weekday() - k - 1) % 7 + 1))], i + 1
            return [plus((k - t.weekday() - 1) % 7 + 1)], i + 1
        if w in MONTH:
            n = self.small(i + 1)
            # "mai 5 baje aaunga" is "I will come at five", not the fifth of May.
            if n and n[0] <= 31 and n[0] % 1 == 0 and self.at(n[1]) not in ("baje", "rupees", *UNITS, *COUNTED):
                return [self._near(MONTH[w], int(n[0]))], n[1]
            return None
        # counted days: "teen din baad", "in 3 days", "hafte baad"
        j = i + (w in ("in", "after"))
        n = self.small(j)
        if not n and self.at(j) in ("one", "two", "three"):
            n = ({"one": 1, "two": 2, "three": 3}[self.at(j)], j + 1)
        if not n and self.at(j) == "hafte" and w not in ("in", "after"):
            n = (1, j)
        if not n or n[0] % 1:
            return None
        k, j2 = int(n[0]), n[1]
        if self.at(j2) in ("din", "hafte"):
            size, j3 = 7 if self.at(j2) == "hafte" else 1, j2 + 1
            if j > i:
                return [plus(k * size)], j3
            if self.at(j3) == "mein":
                return [plus(k * size)], j3 + 1
            j3 += self.at(j3) in ("ke", "se")
            if self.at(j3) in ("baad", "pehle"):
                return [plus(k * size * (1 if self.at(j3) == "baad" else -1))], j3 + 1
            return None
        if j > i:
            return None
        if self.at(j2) in MONTH and k <= 31:
            return [self._near(MONTH[self.at(j2)], k)], j2 + 1
        if self.at(j2) == "tareekh" and 1 <= k <= 31:
            return [self._month_day(k)], j2 + 1
        return None

    # -- whole sentence --
    def money(self, i):
        j, marked = i, False
        if self.at(j) in ("₹", "rupees"):
            j, marked = j + 1, True
        n = self.amount(j)
        if not n:
            return None
        value, j, unit = n
        if self.at(j) == "rupees":
            j, marked = j + 1, True
        if abs(value - round(value)) > 1e-6:
            return None
        # "teen sau ka refund" is money; "paanch sau logon" is five hundred people.
        money = marked or (unit and self.at(j) not in COUNTED)
        return Span("amount" if money else "number", int(round(value)), i, j)

    def spans(self):
        out, i = [], 0
        while i < len(self.t):
            s = self.date(i) or self.time(i) or self.money(i)
            if s:
                out.append(s)
                i = s.end
            else:
                i += 1
        # "kal nahi, parso": a value that is taken back is dropped when another of its kind follows.
        keep = []
        for n, s in enumerate(out):
            after = [w for w in self.t[s.end:s.end + 2] if w not in {"wala", "wale", ","}]
            if after[:1] == ["nahi"] and any(o.kind == s.kind for o in out[n + 1:]):
                continue
            keep.append(s)
        return keep


def _write(s: Span) -> str:
    if s.kind == "date":
        return " or ".join(s.value)
    return f"{s.value} rupees" if s.kind == "amount" else str(s.value)


def normalize(text: str, protect=(), direction: str | None = None, today: dt.date = TODAY) -> Result:
    """protect: business names (doctors, dishes) that must never be respelled."""
    names = {w for n in protect for w in n.lower().split()}
    toks = [t for t in tokenize(text, names) if t not in FILLER]
    spans = _Reader(toks, direction, today).spans()
    out, i = [], 0
    for s in spans:
        out += toks[i:s.start] + [_write(s)]
        i = s.end
    return Result(" ".join(w for w in out + toks[i:] if w not in ",-/+&"), spans)


def read_phrase(kind: str, phrase: str, direction: str | None = None, today: dt.date = TODAY):
    """The single date, time or amount in a phrase, or None. Used to score phrase lists."""
    want = {"amount": ("amount", "number")}.get(kind, (kind,))
    hits = [s for s in normalize(phrase, direction=direction, today=today).spans if s.kind in want]
    return hits[0].value if hits else None
