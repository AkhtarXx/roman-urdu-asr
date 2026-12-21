"""Canonical reference implementation of WP-SPEC norm-v1.0 (stdlib only, deterministic, idempotent).

Exports: normalize_raw (N1 release canonical), normalize_eval (N2 evaluation normal form),
number_flags, qc_text_metrics, script_check, VARIANT_MAP, VERSION.
This is the exact code used to generate dataset_build/spec/worked_examples.jsonl.
Run `python norm_v1_0.py` to execute the 18 spec test vectors (normalization_spec.md section 8).
Copy to the Colab build as norm_v1_0.py (WP-VER / WP-INT / WP-SPLIT).
"""
import re
from collections import Counter

VERSION = "norm-v1.0"

# ---------------------------------------------------------------- normalize_raw
_APOS_MAP = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u0060": "'", "\u00b4": "'"})
_NONSPEECH_RE = re.compile(
    r"\[[^\]]{0,40}\]|\((?:laughter|laughs|laughing|music|cough|coughs|sigh|sighs|inaudible|applause|cheering|noise|silence|shrieking|screaming|beep|blank_audio)[^)]*\)",
    re.I,
)
_DECIMAL_DOT_RE = re.compile(r"(?<=\d)\.(?=\d)")
_NON_ALNUM_KEEP_APOS = re.compile(r"[^a-z0-9'\s]")
_APOS_OK_RE = re.compile(r"^(?:[a-z]+n't|[a-z]+'(?:s|re|ve|ll|d|m)|ma'am|y'all|o'clock)$")

# Split-contraction restoration (same table as WP-CS clean_us_cs.py _RESTORE_PAIRS).
_RESTORE_PAIRS = {
    "it s": "it's", "it ll": "it'll", "it d": "it'd",
    "i m": "i'm", "i ve": "i've", "i ll": "i'll", "i d": "i'd",
    "you re": "you're", "you ve": "you've", "you ll": "you'll", "you d": "you'd",
    "we re": "we're", "we ve": "we've", "we ll": "we'll", "we d": "we'd",
    "they re": "they're", "they ve": "they've", "they ll": "they'll", "they d": "they'd",
    "he s": "he's", "he ll": "he'll", "he d": "he'd",
    "she s": "she's", "she ll": "she'll", "she d": "she'd",
    "who s": "who's", "who ve": "who've", "who ll": "who'll", "who d": "who'd",
    "that s": "that's", "that ll": "that'll",
    "there s": "there's", "there ll": "there'll",
    "here s": "here's", "here ll": "here'll",
    "what s": "what's", "what ll": "what'll", "what re": "what're",
    "how s": "how's", "where s": "where's", "when s": "when's", "why s": "why's",
    "let s": "let's",
    "ain t": "ain't", "aren t": "aren't", "can t": "can't", "couldn t": "couldn't",
    "didn t": "didn't", "doesn t": "doesn't", "don t": "don't", "hadn t": "hadn't",
    "hasn t": "hasn't", "haven t": "haven't", "isn t": "isn't", "mightn t": "mightn't",
    "mustn t": "mustn't", "needn t": "needn't", "shan t": "shan't", "shouldn t": "shouldn't",
    "wasn t": "wasn't", "weren t": "weren't", "won t": "won't", "wouldn t": "wouldn't",
    "would ve": "would've", "could ve": "could've", "should ve": "should've",
    "must ve": "must've", "might ve": "might've",
    "everyone s": "everyone's", "everybody s": "everybody's", "someone s": "someone's",
    "somebody s": "somebody's", "anyone s": "anyone's", "anybody s": "anybody's",
    "nobody s": "nobody's",
    "ma am": "ma'am", "o clock": "o'clock", "y all": "y'all",
}


def normalize_raw(text):
    """N1: release canonical formatting (idempotent)."""
    s = str(text or "")
    s = s.translate(_APOS_MAP).lower()
    s = _NONSPEECH_RE.sub(" ", s)
    s = _DECIMAL_DOT_RE.sub(" point ", s)
    s = s.replace("%", " percent ").replace("&", " and ").replace("+", " plus ")
    s = s.replace("$", " dollar ").replace("\u20b9", " rupaye ").replace("\u20a8", " rupaye ").replace("@", " at ")
    s = _NON_ALNUM_KEEP_APOS.sub(" ", s)
    toks = []
    for t in s.split():
        t = t.strip("'")
        if not t:
            continue
        if "'" in t and not _APOS_OK_RE.match(t):
            t = t.replace("'", "")
        if t:
            toks.append(t)
    out, i, n = [], 0, len(toks)
    while i < n:
        if i + 1 < n:
            repl = _RESTORE_PAIRS.get(toks[i] + " " + toks[i + 1])
            if repl is not None:
                out.append(repl)
                i += 2
                continue
        out.append(toks[i])
        i += 1
    return " ".join(out)


# ---------------------------------------------------------------- normalize_eval
_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
          "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6, "chhay": 6, "chheh": 6,
          "saat": 7, "aath": 8, "nau": 9}
_TEENS_TENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
               "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
               "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
               "das": 10, "gyarah": 11, "gyara": 11, "barah": 12, "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16,
               "satrah": 17, "atharah": 18, "unnees": 19, "unees": 19, "bees": 20, "ikees": 21, "ikis": 21, "baees": 22,
               "teis": 23, "chaubees": 24, "pachees": 25, "chhabbees": 26, "sattaees": 27, "atthaees": 28, "untees": 29,
               "tees": 30, "chalees": 40, "paintalees": 45, "pachas": 50, "sattar": 70, "assi": 80, "nawway": 90}
_EN_TENS = {"twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"}
_EN_UNITS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}
_SCALE = {"sau": 100, "hundred": 100, "hazaar": 1000, "hazar": 1000, "thousand": 1000, "lakh": 100000, "lak": 100000,
          "million": 1000000, "crore": 10000000, "karor": 10000000, "billion": 1000000000}
_NUM_SMALL = {**_UNITS, **_TEENS_TENS}

VARIANT_MAP = {
    "yeh": "ye", "woh": "wo", "nhi": "nahi", "nahin": "nahi", "bhut": "bohat", "bohot": "bohat", "boht": "bohat",
    "thik": "theek", "thek": "theek", "fir": "phir", "ap": "aap", "maira": "mera", "hamare": "humare",
    "chahye": "chahiye", "chaiye": "chahiye", "kro": "karo", "krna": "karna", "krta": "karta", "krti": "karti",
    "rha": "raha", "rhi": "rahi", "gya": "gaya", "gyi": "gayi", "muje": "mujhe", "mujhy": "mujhe", "hme": "hume",
    "apko": "aapko", "apka": "aapka", "apki": "aapki", "achha": "acha", "accha": "acha", "kch": "kuch", "smjh": "samajh",
    "sath": "saath", "bcz": "because", "bcoz": "because", "cuz": "because", "coz": "because", "plz": "please",
    "pls": "please", "thnx": "thanks", "thanx": "thanks", "thankx": "thanks", "ok": "okay", "oki": "okay", "okey": "okay",
    "sory": "sorry", "sorri": "sorry", "realy": "really", "rly": "really", "wat": "what", "wen": "when", "wich": "which",
    "abt": "about", "kno": "know", "knw": "know", "somthing": "something", "everythng": "everything", "peple": "people",
    "ppl": "people", "thnk": "think", "jsut": "just", "jst": "just", "wher": "where", "ther": "there", "thier": "their",
    "paisay": "paise", "paisey": "paise", "vedio": "video", "vidio": "video", "fone": "phone", "skool": "school",
    "famly": "family", "problm": "problem", "karoo": "karo", "rahee": "rahi", "gayee": "gayi", "karr": "kar",
}


def _fmt_num(v):
    if isinstance(v, float):
        if v == int(v):
            return str(int(v))
        return ("%.6f" % v).rstrip("0").rstrip(".")
    return str(v)


def _canon_numbers(tokens):
    out, i, n = [], 0, len(tokens)
    while i < n:
        t = tokens[i]
        is_num = t.isdigit() or t in _NUM_SMALL
        if is_num:
            v = int(t) if t.isdigit() else _NUM_SMALL[t]
            i += 1
            if t in _EN_TENS and i < n and tokens[i] in _EN_UNITS:
                v += _NUM_SMALL[tokens[i]]
                i += 1
            # decimal: <num> point <digit/small>+ (spoken digit by digit, e.g. "point nine nine")
            if (i < n and tokens[i] == "point" and i + 1 < n
                    and (tokens[i + 1].isdigit() or tokens[i + 1] in _NUM_SMALL)):
                i += 1
                frac = []
                while i < n and (tokens[i].isdigit() or tokens[i] in _NUM_SMALL):
                    frac.append(tokens[i] if tokens[i].isdigit() else str(_NUM_SMALL[tokens[i]]))
                    i += 1
                val = float(f"{v}." + "".join(frac))
                if i < n and tokens[i] in _SCALE:
                    val = val * _SCALE[tokens[i]]
                    i += 1
                out.append(_fmt_num(val))
                continue
            if i < n and tokens[i] in _SCALE:
                v *= _SCALE[tokens[i]]
                i += 1
            out.append(str(v))
            continue
        if t in _SCALE:
            out.append(str(_SCALE[t]))
            i += 1
            continue
        out.append(t)
        i += 1
    return out


def normalize_eval(text):
    """N2: evaluation normal form (idempotent)."""
    t = normalize_raw(text)
    t = t.replace("'", "")
    toks = _canon_numbers(t.split())
    toks = [VARIANT_MAP.get(w, w) for w in toks]
    return " ".join(toks)


# ---------------------------------------------------------------- flags / metrics
NUMBER_FLAG_ORDER = ["ascii_digits", "spelled_number", "year_like", "currency_like", "percent_like",
                     "phone_like", "decimal_like", "time_like", "ordinal_like"]
_APPROX = {"derh", "dhaai", "dhai", "saarhe", "sare", "paune", "sawa", "aadha", "adha"}
_CURRENCY = {"rupaye", "rupay", "rupee", "rupees", "rupya", "dollar", "dollars", "euro", "euros", "pound", "pounds"}
_ORD = re.compile(r"^\d+(?:st|nd|rd|th)$")


def number_flags(normalized, raw=None):
    toks = (normalized or "").split()
    raw_l = (raw or "").lower()
    flags = set()
    for i, t in enumerate(toks):
        if any(c.isdigit() for c in t):
            flags.add("ascii_digits")
            if re.fullmatch(r"\d+", t):
                if 1000 <= int(t) <= 2099 and len(t) == 4:
                    flags.add("year_like")
                if 10 <= len(t) <= 13 or (len(t) in (11, 12) and t.startswith("0")):
                    flags.add("phone_like")
            if re.fullmatch(r"\d+\.\d+", t):
                flags.add("decimal_like")
            if _ORD.match(t):
                flags.add("ordinal_like")
            if i + 1 < len(toks) and toks[i + 1] in {"baje", "bajay", "bje"}:
                flags.add("time_like")
            if t in {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"} and i + 1 < len(toks) and toks[i + 1] in {"am", "pm"}:
                flags.add("time_like")
        if t in _CURRENCY:
            flags.add("currency_like")
        if t in _APPROX:
            flags.add("spelled_number")
    if "percent" in toks or "%" in raw_l:
        flags.add("percent_like")
    return [f for f in NUMBER_FLAG_ORDER if f in flags]


def qc_text_metrics(raw, source_text):
    """WP-CS-compatible text QC measures on normalize_eval(raw)."""
    t = normalize_eval(raw)
    toks = t.split()
    reasons = []
    if len(toks) < 2:
        reasons.append("short_lt_min_words")
    if len(toks) >= 200:
        reasons.append("long_ge_max_words")
    # word run >= 4
    run = 1
    for a, b in zip(toks, toks[1:]):
        if a == b:
            run += 1
            if run >= 4:
                reasons.append("repetition_loop")
                break
        else:
            run = 1
    # non-overlapping n-gram run >= 3 for n=2,3
    if "repetition_loop" not in reasons:
        for n in (2, 3):
            found = False
            for i in range(0, len(toks) - n + 1):
                g = tuple(toks[i:i + n])
                c, j = 1, i + n
                while j + n <= len(toks) and tuple(toks[j:j + n]) == g:
                    c += 1
                    j += n
                if c >= 3:
                    found = True
                    break
            if found:
                reasons.append("repetition_loop")
                break
    # numeric loop
    digits = [x for x in toks if x.isdigit()]
    hard = False
    if any(len(x) >= 20 for x in digits):
        hard = True
    # same numeric token run >= 4
    run = 0
    prev = None
    for x in toks:
        if x.isdigit():
            run = run + 1 if x == prev else 1
            prev = x
            if run >= 4:
                hard = True
        else:
            prev, run = None, 0
    # arithmetic run >= 12
    best = 1
    i = 0
    while i < len(toks) - 1:
        a, b = toks[i], toks[i + 1]
        if a.isdigit() and b.isdigit() and len(a) <= 8 and len(b) <= 8:
            d = int(b) - int(a)
            if d != 0:
                j = i + 1
                while j + 1 < len(toks) and toks[j + 1].isdigit() and len(toks[j + 1]) <= 8 and int(toks[j + 1]) - int(toks[j]) == d:
                    j += 1
                best = max(best, j - i + 1)
                i = j
                continue
        i += 1
    if best >= 12:
        hard = True
    if len(digits) >= 8 and len(digits) / max(1, len(toks)) >= 0.5:
        hard = True
    if hard:
        reasons.append("numeric_loop")
    # length ratio vs source (bracket/paren annotations excluded)
    src = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}", " ", source_text or "")
    src_words = sum(1 for x in src.split() if re.search(r"[\w\u0600-\u06ff]", x))
    ratio = len(toks) / max(1, src_words)
    if src_words and (ratio < 0.5 or ratio > 2.0):
        reasons.append("length_ratio_outlier")
    return {"tokens": len(toks), "source_words": src_words, "length_ratio": round(ratio, 3), "reasons": reasons}


# ---------------------------------------------------------------- script checks
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
BENGALI = re.compile(r"[\u0980-\u09FF]")
CYRILLIC = re.compile(r"[\u0400-\u04FF]")
CJK = re.compile(r"[\u4E00-\u9FFF\u3040-\u30FF]")


def script_check(roman, source=None):
    roman = roman or ""
    source = source or ""
    other = [c for c in roman if ord(c) > 127 and not ARABIC.match(c) and not DEVANAGARI.match(c)]
    return {
        "roman_is_ascii": all(ord(c) < 128 for c in roman),
        "roman_has_arabic": bool(ARABIC.search(roman)),
        "roman_has_devanagari": bool(DEVANAGARI.search(roman)),
        "roman_has_other_non_ascii": bool(other),
        "source_has_arabic": bool(ARABIC.search(source)),
        "source_has_devanagari": bool(DEVANAGARI.search(source)),
        "source_has_latin_islands": bool(re.search(r"[A-Za-z]{2,}", source)),
    }


SELF_TEST_VECTORS = [
    ("baby it's not just about me", "baby it's not just about me", "baby its not just about me"),
    ("baby it s not just about me", "baby it's not just about me", "baby its not just about me"),
    ("i don't understand you won't buy it", "i don't understand you won't buy it", "i dont understand you wont buy it"),
    ("ma'am se hai", "ma'am se hai", "maam se hai"),
    ("100% rely", "100 percent rely", "100 percent rely"),
    ("8%, 13%", "8 percent 13 percent", "8 percent 13 percent"),
    ("1.5 trillion dollars", "1 point 5 trillion dollars", "1.5 trillion dollars"),
    ("30.9 million dollar", "30 point 9 million dollar", "30900000 dollar"),
    ("30 9 million dollar", "30 9 million dollar", "30 9000000 dollar"),
    ("t-shirts pehenein", "t shirts pehenein", "t shirts pehenein"),
    ("[Laughter] you mean solo?", "you mean solo", "you mean solo"),
    ("www.trulykomal.com pe", "www trulykomal com pe", "www trulykomal com pe"),
    ("yeh bohot acha hai", "yeh bohot acha hai", "ye bohat acha hai"),
    ("pachees hazaar logon ne", "pachees hazaar logon ne", "25000 logon ne"),
    ("ek do saal baad", "ek do saal baad", "1 2 saal baad"),
    ("do behnein", "do behnein", "2 behnein"),
    ("ninety nine point nine nine billion dollars", "ninety nine point nine nine billion dollars", "99990000000 dollars"),
    ("fiancée ke naam se", "fianc e ke naam se", "fianc e ke naam se"),
]


def _self_test():
    for raw, n1, n2 in SELF_TEST_VECTORS:
        assert normalize_raw(raw) == n1, (raw, normalize_raw(raw), n1)
        assert normalize_eval(raw) == n2, (raw, normalize_eval(raw), n2)
        assert normalize_raw(n1) == n1
        assert normalize_eval(n2) == n2
    print("norm-v1.0 self-test OK:", len(SELF_TEST_VECTORS), "vectors")


if __name__ == "__main__":
    _self_test()
