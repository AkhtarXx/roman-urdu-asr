"""Shared metrics for clean Roman-Urdu ASR benchmarks (speaker-cluster CI, script, timing)."""
import argparse
import json
import os
import random
import re
from collections import defaultdict
from decimal import Decimal

import jiwer

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")

# ---------------------------------------------------------------------------
# Official evaluation normalizer norm-v1.0 (WP-SPEC dataset_build/spec/normalization_spec.md)
# ---------------------------------------------------------------------------
_APOS = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u0060": "'", "\u00b4": "'"})
_NONSPEECH = re.compile(
    r"\[[^\]]{0,40}\]|\((?:laughter|laughs|laughing|music|cough|coughs|sigh|sighs|inaudible|applause|cheering|noise|silence|shrieking|screaming|beep|blank_audio)[^)]*\)",
    re.I,
)
_DEC = re.compile(r"(?<=\d)\.(?=\d)")
_NONALNUM = re.compile(r"[^a-z0-9'\s]")
_APOS_OK = re.compile(r"^(?:[a-z]+n't|[a-z]+'(?:s|re|ve|ll|d|m)|ma'am|y'all|o'clock)$")

RESTORE_PAIRS = {
    "it s": "it's", "i m": "i'm", "i ve": "i've", "i ll": "i'll", "i d": "i'd",
    "you re": "you're", "you ve": "you've", "you ll": "you'll", "you d": "you'd",
    "we re": "we're", "we ve": "we've", "we ll": "we'll", "we d": "we'd",
    "they re": "they're", "they ve": "they've", "they ll": "they'll", "they d": "they'd",
    "he s": "he's", "he ll": "he'll", "he d": "he'd", "she s": "she's", "she ll": "she'll",
    "she d": "she'd", "who s": "who's", "who ve": "who've", "who ll": "who'll", "who d": "who'd",
    "that s": "that's", "that ll": "that'll", "there s": "there's", "there ll": "there'll",
    "here s": "here's", "here ll": "here'll", "what s": "what's", "what ll": "what'll",
    "what re": "what're", "how s": "how's", "where s": "where's", "when s": "when's",
    "why s": "why's", "let s": "let's", "ain t": "ain't", "aren t": "aren't", "can t": "can't",
    "couldn t": "couldn't", "didn t": "didn't", "doesn t": "doesn't", "don t": "don't",
    "hadn t": "hadn't", "hasn t": "hasn't", "haven t": "haven't", "isn t": "isn't",
    "mightn t": "mightn't", "mustn t": "mustn't", "needn t": "needn't", "shan t": "shan't",
    "shouldn t": "shouldn't", "wasn t": "wasn't", "weren t": "weren't", "won t": "won't",
    "wouldn t": "wouldn't", "would ve": "would've", "could ve": "could've", "should ve": "should've",
    "must ve": "must've", "might ve": "might've", "everyone s": "everyone's",
    "everybody s": "everybody's", "someone s": "someone's", "somebody s": "somebody's",
    "anyone s": "anyone's", "anybody s": "anybody's", "nobody s": "nobody's", "ma am": "ma'am",
    "o clock": "o'clock", "y all": "y'all",
}

VARIANT_MAP = {
    "yeh": "ye", "woh": "wo", "nhi": "nahi", "nahin": "nahi", "bhut": "bohat", "bohot": "bohat",
    "boht": "bohat", "thik": "theek", "thek": "theek", "fir": "phir", "ap": "aap", "maira": "mera",
    "hamare": "humare", "chahye": "chahiye", "chaiye": "chahiye", "kro": "karo", "krna": "karna",
    "krta": "karta", "krti": "karti", "rha": "raha", "rhi": "rahi", "gya": "gaya", "gyi": "gayi",
    "muje": "mujhe", "mujhy": "mujhe", "hme": "hume", "apko": "aapko", "apka": "aapka",
    "apki": "aapki", "achha": "acha", "accha": "acha", "kch": "kuch", "smjh": "samajh",
    "sath": "saath", "bcz": "because", "bcoz": "because", "cuz": "because", "coz": "because",
    "plz": "please", "pls": "please", "thnx": "thanks", "thanx": "thanks", "thankx": "thanks",
    "ok": "okay", "oki": "okay", "okey": "okay", "sory": "sorry", "sorri": "sorry",
    "realy": "really", "rly": "really", "wat": "what", "wen": "when", "wich": "which",
    "abt": "about", "kno": "know", "knw": "know", "somthing": "something",
    "everythng": "everything", "peple": "people", "ppl": "people", "thnk": "think",
    "jsut": "just", "jst": "just", "wher": "where", "ther": "there", "thier": "their",
    "paisay": "paise", "paisey": "paise", "vedio": "video", "vidio": "video", "fone": "phone",
    "skool": "school", "famly": "family", "problm": "problem", "karoo": "karo", "rahee": "rahi",
    "gayee": "gayi", "karr": "kar",
}

SMALL = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "che": 6, "chhay": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
    "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18,
    "unnees": 19, "bees": 20, "ikees": 21, "ikis": 21, "baees": 22, "teis": 23, "chaubees": 24,
    "pachees": 25, "chhabbees": 26, "sattaees": 27, "atthaees": 28, "untees": 29, "tees": 30,
    "chalees": 40, "paintalees": 45, "pachas": 50, "sattar": 70, "assi": 80, "nawway": 90,
}
SCALE = {
    "sau": 100, "hundred": 100, "hazaar": 1000, "hazar": 1000, "thousand": 1000,
    "lakh": 100000, "lak": 100000, "million": 1000000, "crore": 10000000, "karor": 10000000,
    "billion": 1000000000,
}


def normalize_raw(text):
    s = str(text or "").translate(_APOS).lower()
    s = _NONSPEECH.sub(" ", s)
    s = _DEC.sub(" point ", s)
    s = (
        s.replace("%", " percent ").replace("&", " and ").replace("+", " plus ")
        .replace("$", " dollar ").replace("\u20b9", " rupaye ").replace("\u20a8", " rupaye ")
        .replace("@", " at ")
    )
    s = _NONALNUM.sub(" ", s)
    toks = []
    for t in s.split():
        t = t.strip("'")
        if t and "'" in t and not _APOS_OK.match(t):
            t = t.replace("'", "")
        if t:
            toks.append(t)
    out, i, n = [], 0, len(toks)
    while i < n:
        if i + 1 < n and (toks[i] + " " + toks[i + 1]) in RESTORE_PAIRS:
            out.append(RESTORE_PAIRS[toks[i] + " " + toks[i + 1]])
            i += 2
        else:
            out.append(toks[i])
            i += 1
    return " ".join(out)


def _fmt_decimal(value):
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return str(int(value))
        return format(value.normalize(), "f")
    return str(value)


def _parse_number(toks, i):
    n = len(toks)
    t = toks[i]
    if t.isdigit():
        base = int(t)
        j = i + 1
    elif t in SMALL:
        base = SMALL[t]
        j = i + 1
        if base >= 20 and base % 10 == 0 and j < n and toks[j] in SMALL and 1 <= SMALL[toks[j]] <= 9:
            base += SMALL[toks[j]]
            j += 1
    else:
        return None, i
    value = str(base)
    if j < n and toks[j] == "point" and j + 1 < n and (toks[j + 1].isdigit() or toks[j + 1] in SMALL):
        digits = []
        k = j + 1
        while k < n:
            if toks[k].isdigit():
                digits.append(toks[k])
            elif toks[k] in SMALL and SMALL[toks[k]] <= 9:
                digits.append(str(SMALL[toks[k]]))
            else:
                break
            k += 1
        if digits:
            value = value + "." + "".join(digits)
            j = k
    if j < n and toks[j] in SCALE:
        try:
            value = _fmt_decimal(Decimal(value) * SCALE[toks[j]])
        except Exception:
            pass
        j += 1
    return value, j


def canon_numbers(toks):
    out, i, n = [], 0, len(toks)
    while i < n:
        val, j = _parse_number(toks, i)
        if val is None:
            out.append(toks[i])
            i += 1
        else:
            out.append(val)
            i = j
    return out


def normalize_eval(text):
    toks = normalize_raw(text).replace("'", "").split()
    toks = canon_numbers(toks)
    return " ".join(VARIANT_MAP.get(w, w) for w in toks)


# Prefer the canonical WP-SPEC reference implementation (dataset_build/spec/norm_v1_0.py)
# when it is present next to this file on Colab; the code above is a tested fallback.
try:
    from norm_v1_0 import (  # type: ignore
        VERSION as NORMALIZER_VERSION,
        normalize_eval as _official_normalize_eval,
        normalize_raw as _official_normalize_raw,
    )

    normalize_eval = _official_normalize_eval
    normalize_raw = _official_normalize_raw
except Exception:
    NORMALIZER_VERSION = "norm-v1.0"


def normalize(text):
    """Legacy normalizer kept for continuity with earlier benchmark summaries."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def is_other_alpha(c):
    return c.isalpha() and not c.isascii() and not ARABIC.match(c) and not DEVANAGARI.match(c)


def script_metrics(texts):
    latin = arabic = dev = other = 0
    for text in texts:
        for c in text:
            if not c.isalpha():
                continue
            if c.isascii():
                latin += 1
            elif ARABIC.match(c):
                arabic += 1
            elif DEVANAGARI.match(c):
                dev += 1
            else:
                other += 1
    total = max(1, latin + arabic + dev + other)
    n = max(1, len(texts))
    return {
        "latin_ratio": round(latin / total, 4),
        "pure_latin_rate": round(
            sum(
                1
                for t in texts
                if not ARABIC.search(t)
                and not DEVANAGARI.search(t)
                and not any(is_other_alpha(c) for c in t)
            )
            / n,
            4,
        ),
        "any_arabic_rate": round(sum(1 for t in texts if ARABIC.search(t)) / n, 4),
        "any_devanagari_rate": round(sum(1 for t in texts if DEVANAGARI.search(t)) / n, 4),
        "any_other_script_rate": round(sum(1 for t in texts if any(is_other_alpha(c) for c in t)) / n, 4),
        "empty_rate": round(sum(1 for t in texts if not any(c.isalnum() for c in t)) / n, 4),
    }


def bootstrap_ci(refs, hyps, n=1000, seed=42):
    rng = random.Random(seed)
    idx = list(range(len(refs)))
    vals = []
    for _ in range(n):
        sample = [rng.choice(idx) for _ in idx]
        rr = [refs[i] for i in sample]
        hh = [hyps[i] for i in sample]
        try:
            vals.append(jiwer.wer(rr, hh))
        except ValueError:
            continue
    if not vals:
        return [None, None]
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals))], 4)]


def speaker_cluster_ci(refs, hyps, speakers, n=1000, seed=42):
    by = defaultdict(list)
    for ref, hyp, spk in zip(refs, hyps, speakers):
        by[spk].append((ref, hyp))
    keys = sorted(by)
    if len(keys) < 2:
        return [None, None]
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        sample = [rng.choice(keys) for _ in keys]
        rr, hh = [], []
        for k in sample:
            for r, h in by[k]:
                rr.append(r)
                hh.append(h)
        try:
            vals.append(jiwer.wer(rr, hh))
        except ValueError:
            continue
    if not vals:
        return [None, None]
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals))], 4)]


def per_speaker_stats(refs, hyps, speakers):
    by = defaultdict(list)
    for ref, hyp, spk in zip(refs, hyps, speakers):
        by[spk].append((ref, hyp))
    wers = []
    for items in by.values():
        rr = [r for r, _ in items]
        hh = [h for _, h in items]
        try:
            wers.append(jiwer.wer(rr, hh))
        except ValueError:
            continue
    n = max(1, len(wers))
    return {
        "macro_wer": round(sum(wers) / n, 4) if wers else None,
        "min_speaker_wer": round(min(wers), 4) if wers else None,
        "max_speaker_wer": round(max(wers), 4) if wers else None,
        "n_speakers": len(wers),
    }


def timing_stats(durations, seconds, warmup=3):
    pairs = [(d, s) for d, s in zip(durations, seconds) if d and d > 0 and s is not None and s > 0]
    if not pairs:
        return {"seconds_per_audio_second": None, "median_seconds_per_audio_second": None,
                "median_rtfx": None, "total_rtfx": None, "total_inference_seconds": 0.0}
    total_d = sum(d for d, _ in pairs)
    total_s = sum(s for _, s in pairs)
    ratios = sorted(s / d for d, s in pairs[warmup:] if d > 0) or sorted(s / d for d, s in pairs)
    med = ratios[len(ratios) // 2]
    return {
        "seconds_per_audio_second": round(total_s / max(1e-9, total_d), 4),
        "median_seconds_per_audio_second": round(med, 4),
        "median_rtfx": round(1.0 / med, 3) if med > 0 else None,
        "total_rtfx": round(total_d / max(1e-9, total_s), 3),
        "total_inference_seconds": round(total_s, 1),
        "timing_warmup_clips_excluded": warmup,
    }


def score_rows(rows, model_name="", test_name="", extra=None):
    refs_raw = [r["reference"] for r in rows]
    hyps_raw = [r["hypothesis"] for r in rows]
    # Official norm-v1.0 evaluation normal form (apostrophes, contractions, numbers, variants)
    refs = [normalize_eval(x) or "empty" for x in refs_raw]
    hyps = [normalize_eval(x) for x in hyps_raw]
    # Legacy normalizer for continuity with earlier summaries
    refs_legacy = [normalize(x) or "empty" for x in refs_raw]
    hyps_legacy = [normalize(x) for x in hyps_raw]
    speakers = [str(r.get("speaker", "")) for r in rows]
    durations = [float(r.get("duration_s", 0) or 0) for r in rows]
    seconds = [r.get("seconds") for r in rows]
    out = jiwer.process_words(refs, hyps)
    summary = {
        "model": model_name,
        "test": test_name,
        "normalizer": NORMALIZER_VERSION,
        "samples": len(rows),
        "audio_hours": round(sum(durations) / 3600, 3),
        "wer": round(float(jiwer.wer(refs, hyps)), 4),
        "wer_norm_v1": round(float(jiwer.wer(refs, hyps)), 4),
        "cer": round(float(jiwer.cer(refs, hyps)), 4),
        "cer_norm_v1": round(float(jiwer.cer(refs, hyps)), 4),
        "wer_legacy": round(float(jiwer.wer(refs_legacy, hyps_legacy)), 4),
        "cer_legacy": round(float(jiwer.cer(refs_legacy, hyps_legacy)), 4),
        "wer_breakdown": {
            "substitutions": int(out.substitutions),
            "deletions": int(out.deletions),
            "insertions": int(out.insertions),
            "hits": int(out.hits),
            "ref_words": int(out.substitutions + out.deletions + out.hits),
        },
        "wer_ci95_clip": bootstrap_ci(refs, hyps),
        "wer_ci95_speaker_cluster": speaker_cluster_ci(refs, hyps, speakers),
        **per_speaker_stats(refs, hyps, speakers),
        **script_metrics(hyps_raw),
        **timing_stats(durations, seconds),
    }
    if extra:
        summary.update(extra)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pred", required=True)
    parser.add_argument("--out", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--test", default="")
    args = parser.parse_args()
    rows = []
    with open(args.pred, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    summary = score_rows(rows, args.model, args.test)
    text = json.dumps(summary, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print("saved", args.out)


if __name__ == "__main__":
    main()
