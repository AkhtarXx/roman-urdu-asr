#!/usr/bin/env python3
"""Independent verifier for WP-SPLIT outputs (stdlib only).

Checks:
  * freeze.sha256 format, per-file SHA-256, config digest, input digests (when given), root freeze hash
  * JSONL schema, unique clip ids, duration cap, domain/tier values, Latin normalized text
  * FLEURS official test lock (external-only; core has none; manifest completeness when given)
  * hours shares (~96/2/2), test >=120 speakers, test >=360 clips, <=5 clips/speaker,
    no speaker >5% of test hours, 50/30/20 domain quotas (hours) on test_pool and dev
  * zero speaker/component/exact-text/13-gram/MinHash/audio overlap across splits
  * normalized-text dedup inside core
  * optional audio-pairs cross-split check and speaker-map alias-group cross-split check

This file intentionally does NOT import build_splits.py; normalization, MinHash/LSH,
freeze parsing and checks are implemented independently from the same frozen spec.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

FREEZE_FORMAT = "romanurdu-split-freeze-v1"
RELEASE_FREEZE_FORMAT = "split_freeze:v1"
DOMAINS = ("cs", "pure_urdu", "english_heavy")
SCHEMA_DOMAINS = ("code_switched", "pure_urdu", "pakistani_english")
CORE_SPLITS = ("train", "dev", "test_pool")
ALL_SPLITS = ("train", "dev", "test_pool", "external_fleurs_test")
RELEASE_SPLIT = {
    "train": "train",
    "dev": "dev",
    "test_pool": "test",
    "external_fleurs_test": "external_test",
}
SPLIT_FILES = {
    "train": "train.jsonl",
    "dev": "dev.jsonl",
    "test_pool": "test_pool.jsonl",
    "external_fleurs_test": "external_fleurs_test.jsonl",
}
FROZEN_FILES = ("train.jsonl", "dev.jsonl", "test_pool.jsonl", "external_fleurs_test.jsonl", "leakage_report.md")

# Must match build_splits.py defaults for optional --config hashing only.
DEFAULT_CONFIG: Dict[str, Any] = {
    "schema_version": "1.0",
    "seed": 20261220,
    "target_fractions": {"train": 0.96, "dev": 0.02, "test_pool": 0.02},
    "fraction_tolerance_abs": 0.005,
    "train_share_floor": 0.95,
    "train_share_ceiling": 0.97,
    "split_version": "split-v1.0",
    "min_test_hours": 1.5,
    "max_test_hours": 2.5,
    "min_test_speakers": 120,
    "min_test_clips": 360,
    "max_test_category_clip_share": 0.35,
    "max_clips_per_speaker_test": 5,
    "max_speaker_hours_share_test": 0.05,
    "min_dev_speakers": 60,
    "min_dev_clips": 150,
    "max_clips_per_speaker_dev": 5,
    "max_speaker_hours_share_dev": 0.05,
    "domain_quotas": {"cs": 0.50, "pure_urdu": 0.30, "english_heavy": 0.20},
    "domain_quota_tolerance": 0.03,
    "dev_domain_quota_tolerance": 0.05,
    "enforce_dev_domain_quotas": True,
    "domain_inference": {"english_heavy_min_ratio": 0.50, "cs_min_ratio": 0.05},
    "content": {
        "shingle_words": 13,
        "short_text_fallback": True,
        "short_text_min_tokens": 8,
        "short_text_edit_similarity": 0.90,
        "minhash_num_perm": 128,
        "minhash_bands": 32,
        "minhash_rows_per_band": 4,
        "near_dup_jaccard": 0.80,
        "max_candidate_pairs": 2_000_000,
    },
    "audio": {
        "pair_similarity_threshold": 0.90,
        "include_review_tier": True,
        "include_undecided_pairs": True,
        "allow_unknown_clip_ids": False,
    },
    "dedup": {"drop_exact_text_duplicates": True},
    "fleurs": {"lock_official_test": True, "require_test_rows": True},
    "validation": {
        "max_duration_sec": 28.0,
        "allowed_label_tiers": ["G", "S", "H"],
        "allow_missing_external_metadata": True,
    },
    "source_namespace_aliases": {
        "us_cs": "us_cs", "us-cs": "us_cs", "urdu_speech_us_cs": "us_cs", "urduspeech_us_cs": "us_cs",
        "urduspeech_corpus_us_cs": "us_cs", "urdu_speech_corpus_us_cs": "us_cs",
        "us_std": "us_std", "us-std": "us_std", "urdu_speech_us_std": "us_std", "urduspeech_us_std": "us_std",
        "urduspeech_corpus_us_std": "us_std",
        "us_engpk": "us_engpk", "us-engpk": "us_engpk", "us_eng_pk": "us_engpk",
        "urdu_speech_us_engpk": "us_engpk", "urduspeech_us_engpk": "us_engpk",
        "azizkhan": "azizkhan", "azizkhan22": "azizkhan", "azizkhan22_roman_urdu_cs_asr": "azizkhan",
        "roman_urdu_cs_asr": "azizkhan",
        "fleurs": "fleurs", "google_fleurs": "fleurs", "fleurs_ur_pk": "fleurs", "google_fleurs_ur_pk": "fleurs",
        "common_voice": "common_voice", "common_voice_ur": "common_voice", "mozilla_common_voice": "common_voice",
        "cv_ur": "common_voice",
    },
}


class VerifyError(Exception):
    pass


# ---------------------------------------------------------------------------
# Basic utilities
# ---------------------------------------------------------------------------


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = json.loads(json.dumps(base))
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise VerifyError(f"file not found: {path}") from exc


def read_jsonl(path: Path) -> List[Tuple[int, Dict[str, Any]]]:
    rows: List[Tuple[int, Dict[str, Any]]] = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for lineno, line in enumerate(f, 1):
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError as exc:
                raise VerifyError(f"{path.name}:{lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise VerifyError(f"{path.name}:{lineno}: expected JSON object")
            rows.append((lineno, obj))
    return rows


def _norm_token(s: Any) -> str:
    s = unicodedata.normalize("NFKC", str(s)).strip().casefold()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


# ---------------------------------------------------------------------------
# Independent normalization / phonetic shingles (same frozen spec)
# ---------------------------------------------------------------------------

_APOS = str.maketrans({
    "\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u201b": "'", "\u2032": "'", "\u00b4": "'",
    "\u201c": '"', "\u201d": '"', "\u2013": " ", "\u2014": " ", "\u2212": " ", "\u00a0": " ",
    "\u200b": "", "\u200c": "", "\u200d": "", "\ufeff": "",
})
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_NONASCII_LETTER = re.compile(r"[^\W\d_a-z]", re.UNICODE)

# Copy of the frozen spelling-variant lexicon (variant -> canonical).
WORD_VARIANTS: Dict[str, str] = {
    "hai": "hai", "hay": "hai", "hae": "hai", "hye": "hai", "ha": "hai",
    "hain": "hain", "hayn": "hain", "hainn": "hain", "hen": "hain",
    "nahi": "nahi", "nahin": "nahi", "nhi": "nahi", "nhe": "nahi", "nahe": "nahi", "nai": "nahi",
    "kya": "kya", "kyaa": "kya", "kia": "kya", "kayah": "kya",
    "kyun": "kyun", "kyu": "kyun", "kyon": "kyun", "qyun": "kyun", "kyoun": "kyun",
    "kaise": "kaise", "kese": "kaise", "kaisay": "kaise", "kaisy": "kaise", "kysay": "kaise",
    "kaisa": "kaisa", "kesa": "kaisa", "kaisaa": "kaisa",
    "kaisi": "kaisi", "kesi": "kaisi", "kaisee": "kaisi",
    "mujhe": "mujhe", "muje": "mujhe", "mujhy": "mujhe", "mujhay": "mujhe", "mujhai": "mujhe", "mujhae": "mujhe",
    "tumhe": "tumhe", "tumhy": "tumhe", "tumhay": "tumhe", "tumhain": "tumhe", "tumhein": "tumhe",
    "usko": "usko", "ussko": "usko", "uskoo": "usko",
    "use": "use", "usay": "use", "ussey": "use", "usy": "use",
    "isko": "isko", "issko": "isko", "iskoo": "isko",
    "ise": "ise", "isay": "ise", "issey": "ise", "isy": "ise",
    "unko": "unko", "unkoo": "unko", "unhe": "unhe", "unhein": "unhe", "unhy": "unhe", "unhay": "unhe",
    "hum": "hum", "ham": "hum", "humm": "hum",
    "humne": "humne", "hamne": "humne",
    "aap": "aap", "ap": "aap", "aapnay": "aapne", "aapne": "aapne",
    "mera": "mera", "maira": "mera", "meyra": "mera", "meraa": "mera",
    "meri": "meri", "mairi": "meri", "meyri": "meri", "meree": "meri",
    "mere": "mere", "meray": "mere", "meyre": "mere",
    "tera": "tera", "taira": "tera", "teraa": "tera",
    "teri": "teri", "tairi": "teri", "teree": "teri",
    "tere": "tere", "teray": "tere", "tairay": "tere",
    "hamara": "hamara", "humara": "hamara", "hamaraa": "hamara",
    "hamari": "hamari", "humari": "hamari", "hamaree": "hamari",
    "hamare": "hamare", "humare": "hamare", "hamaray": "hamare", "humaray": "hamare",
    "tumhara": "tumhara", "tumharaa": "tumhara",
    "tumhari": "tumhari", "tumharee": "tumhari",
    "tumhare": "tumhare", "tumharay": "tumhare",
    "ka": "ka", "kaa": "ka", "ki": "ki", "kee": "ki", "ke": "ke", "kay": "ke",
    "ko": "ko", "koo": "ko", "se": "se", "say": "se", "sey": "se",
    "mein": "mein", "main": "mein", "me": "mein", "men": "mein", "mayn": "mein", "mai": "mein", "mey": "mein",
    "hun": "hun", "hoon": "hun", "hu": "hun", "ho": "ho", "hoo": "ho",
    "hota": "hota", "hotaa": "hota", "hoti": "hoti", "hotee": "hoti", "hote": "hote", "hotay": "hote",
    "raha": "raha", "rahaa": "raha", "rahi": "rahi", "rahee": "rahi", "rahe": "rahe", "rahay": "rahe",
    "gaya": "gaya", "gayaa": "gaya", "gayi": "gayi", "gayee": "gayi", "gaye": "gaye", "gayay": "gaye",
    "diya": "diya", "diyaa": "diya", "dijiye": "dijiye", "dijiyay": "dijiye",
    "kijiye": "kijiye", "kijiyay": "kijiye", "kijye": "kijiye",
    "aur": "aur", "or": "aur", "awr": "aur", "aor": "aur",
    "ek": "ek", "aik": "ek", "ayk": "ek", "eik": "ek",
    "to": "to", "toh": "to", "tou": "to",
    "bhi": "bhi", "bhee": "bhi", "bhii": "bhi", "bi": "bhi",
    "yeh": "yeh", "ye": "yeh", "yah": "yeh", "yee": "yeh",
    "woh": "woh", "wo": "woh", "voh": "woh", "vo": "woh", "woah": "woh",
    "jo": "jo", "joo": "jo", "kis": "kis", "kiss": "kis",
    "kaun": "kaun", "kon": "kaun", "koun": "kaun", "kawn": "kaun",
    "acha": "acha", "achha": "acha", "accha": "acha", "achcha": "acha", "achaa": "acha", "ashcha": "acha",
    "bahut": "bahut", "bohot": "bahut", "bohat": "bahut", "bhut": "bahut", "bht": "bahut", "bahoot": "bahut",
    "thoda": "thoda", "thora": "thoda", "thodaa": "thoda", "thorra": "thoda",
    "zyada": "zyada", "ziyada": "zyada", "ziada": "zyada", "zyadah": "zyada", "ziyadah": "zyada",
    "agar": "agar", "agr": "agar", "lekin": "lekin", "lakin": "lekin", "magar": "magar",
    "kyunki": "kyunki", "kyunke": "kyunki", "kyonke": "kyunki", "qyunke": "kyunki", "kuynke": "kyunki",
    "wala": "wala", "walla": "wala", "walaa": "wala", "wali": "wali", "wallee": "wali",
    "wale": "wale", "walay": "wale", "walon": "walon", "waloon": "walon",
    "chahiye": "chahiye", "chahye": "chahiye", "chaiye": "chahiye", "chahie": "chahiye",
    "chahy": "chahiye", "chahiyay": "chahiye", "chaheye": "chahiye",
    "karna": "karna", "karnaa": "karna", "krna": "karna",
    "karni": "karni", "krni": "karni", "karnee": "karni",
    "karne": "karne", "karnay": "karne", "krne": "karne",
    "karta": "karta", "kartaa": "karta", "krta": "karta",
    "karti": "karti", "kartee": "karti", "krti": "karti",
    "karte": "karte", "kartay": "karte", "krte": "karte",
    "jana": "jana", "janaa": "jana", "jaana": "jana", "janna": "jana",
    "jata": "jata", "jaata": "jata", "jati": "jati", "jaati": "jati",
    "jate": "jate", "jaate": "jate", "jatay": "jate", "jaatay": "jate",
    "aana": "aana", "ana": "aana", "aanaa": "aana",
    "aata": "aata", "ata": "aata", "aataa": "aata",
    "aati": "aati", "ati": "aati", "aatee": "aati",
    "aate": "aate", "aatay": "aate", "ate": "aate",
    "khana": "khana", "khaana": "khana", "khanah": "khana",
    "peena": "peena", "pina": "peena", "peenay": "peene", "pine": "peene", "peene": "peene",
    "sona": "sona", "sonaa": "sona",
    "shukriya": "shukriya", "shukria": "shukriya", "shukriyah": "shukriya", "shukrya": "shukriya", "shukriaa": "shukriya",
    "mehrbani": "mehrbani", "meharbani": "mehrbani", "mehrbanii": "mehrbani", "meharbanii": "mehrbani",
    "khuda": "khuda", "khudaa": "khuda", "khudah": "khuda",
    "assalam": "assalam", "asalam": "assalam", "assalaam": "assalam",
    "alaikum": "alaikum", "alaykum": "alaikum", "alaikom": "alaikum",
    "school": "school", "skul": "school", "iskul": "school", "scool": "school", "skool": "school",
    "college": "college", "colg": "college", "collage": "college", "kolej": "college",
    "office": "office", "ofis": "office", "offis": "office", "ofees": "office",
    "mobile": "mobile", "mobail": "mobile", "mobel": "mobile", "mobille": "mobile",
    "computer": "computer", "komputer": "computer", "compyuter": "computer", "computar": "computer",
    "teacher": "teacher", "teecher": "teacher", "ticher": "teacher", "teachar": "teacher",
    "class": "class", "klas": "class", "clas": "class", "cllass": "class",
    "phone": "phone", "fon": "phone", "fone": "phone", "phoon": "phone",
    "video": "video", "vidio": "video", "vedio": "video", "vidiyo": "video",
    "camera": "camera", "kamera": "camera", "camra": "camera",
    "bike": "bike", "baik": "bike", "baike": "bike",
    "doctor": "doctor", "daktar": "doctor", "daaktar": "doctor", "doctar": "doctor",
    "pakistan": "pakistan", "pakistaan": "pakistan", "pakistann": "pakistan",
}

_DIGRAPHS = [("chh", "C"), ("ch", "C"), ("sh", "S"), ("kh", "K"), ("gh", "G"), ("ph", "F"),
             ("th", "T"), ("dh", "D"), ("jh", "J"), ("zh", "Z"), ("bh", "B"), ("rh", "R"),
             ("lh", "L"), ("nh", "N")]
_VOWELS = [("aa", "a"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"), ("ai", "e"),
           ("ay", "e"), ("au", "o"), ("aw", "o"), ("ei", "e"), ("ey", "e"), ("ou", "o"),
           ("ow", "o"), ("ie", "i")]


def normalize_transcript(text: Any) -> Tuple[str, str, List[str]]:
    """norm-v1.0 output alphabet: [a-z0-9. ] with apostrophes joined and decimal dots kept."""
    if not isinstance(text, str):
        raise VerifyError("transcript is not a string")
    s = unicodedata.normalize("NFKC", text).translate(_DIGITS).translate(_APOS)
    if _ARABIC.search(s):
        raise VerifyError("transcript contains Arabic/Urdu script characters")
    s = s.casefold()
    if _NONASCII_LETTER.search(s):
        raise VerifyError("transcript contains non-ASCII letters")
    s = s.replace("'", "")
    s = re.sub(r"[^a-z0-9.]+", " ", s)
    tokens: List[str] = []
    for t in s.split():
        t = t.strip(".")
        if not t or not re.search(r"[a-z0-9]", t):
            continue
        t = re.sub(r"\.{2,}", ".", t)
        tokens.append(t)
    if not tokens:
        raise VerifyError("transcript has no tokens")
    clean = " ".join(tokens)
    if not re.search(r"[a-z]", clean):
        raise VerifyError("transcript has no Latin letters")
    return clean, clean, tokens


def phonetic_token(token: str) -> str:
    if re.fullmatch(r"[0-9.]+", token):
        return token
    tok = token.replace("'", "")
    if not tok:
        return tok
    tok = WORD_VARIANTS.get(tok, tok)
    if re.fullmatch(r"[0-9.]+", tok):
        return tok
    s = tok
    for src, dst in _DIGRAPHS:
        s = s.replace(src, dst)
    s = s.replace("q", "k").replace("x", "ks").replace("c", "k").replace("w", "v").lower()
    for src, dst in _VOWELS:
        s = s.replace(src, dst)
    s = re.sub(r"([a-z])\1+", r"\1", s)
    if len(s) > 1:
        s = s[0] + re.sub(r"[aeiou]", "", s[1:])
    return s or tok


def content_shingles(tokens: Sequence[str], cfg: Dict[str, Any]) -> Set[Tuple[str, ...]]:
    k = int(cfg["content"]["shingle_words"])
    ct = [phonetic_token(t) for t in tokens]
    if len(ct) >= k:
        return {tuple(ct[i : i + k]) for i in range(len(ct) - k + 1)}
    if cfg["content"]["short_text_fallback"] and ct:
        return {("__short__",) + tuple(ct)}
    return set()


# ---------------------------------------------------------------------------
# MinHash / LSH
# ---------------------------------------------------------------------------

_P = (1 << 61) - 1
_M64 = (1 << 64) - 1


def _splitmix64(x: int) -> int:
    x = (x + 0x9E3779B97F4A7C15) & _M64
    z = x
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _M64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _M64
    return (z ^ (z >> 31)) & _M64


def make_perms(num_perm: int, seed: int) -> Tuple[List[int], List[int]]:
    a: List[int] = []
    b: List[int] = []
    base = (int(seed) & _M64) ^ 0xD1B54A32D192ED03
    for i in range(num_perm):
        a.append((_splitmix64((base + 2 * i + 1) & _M64) % (_P - 1)) + 1)
        b.append(_splitmix64((base + 2 * i + 2) & _M64) % _P)
    return a, b


def shingle_text(shingle: Tuple[str, ...]) -> str:
    if shingle and shingle[0] == "__short__":
        return "[short] " + " ".join(shingle[1:])
    return " ".join(shingle)


def signature(shingles: Iterable[Tuple[str, ...]], a: Sequence[int], b: Sequence[int]) -> Tuple[int, ...]:
    base_hashes = sorted({int.from_bytes(hashlib.blake2b(shingle_text(sh).encode("utf-8"), digest_size=8, person=b"ru-shing").digest(), "big") for sh in shingles})
    if not base_hashes:
        return tuple([0] * len(a))
    out: List[int] = []
    for ai, bi in zip(a, b):
        best: Optional[int] = None
        for x in base_hashes:
            v = (ai * x + bi) % _P
            if best is None or v < best:
                best = v
        out.append(best if best is not None else 0)
    return tuple(out)


def jaccard(a: Set[Tuple[str, ...]], b: Set[Tuple[str, ...]]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / (len(a) + len(b) - inter) if inter else 0.0


def token_edit_similarity(a: Sequence[str], b: Sequence[str]) -> float:
    n, m = len(a), len(b)
    if n == 0 and m == 0:
        return 1.0
    if n == 0 or m == 0:
        return 0.0
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        ai = a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return 1.0 - (prev[m] / max(n, m))


def category_for_row(row: Dict[str, Any]) -> Optional[str]:
    raw = row.get("speaker_category") or row.get("category")
    if raw is None or str(raw).strip() == "":
        raw = None
        for cand in (row.get("original_speaker_id"), row.get("speaker_id")):
            if cand and "/" in str(cand):
                prefix = str(cand).split("/", 1)[0].strip()
                if prefix and not prefix.upper().startswith("SPEAKER"):
                    raw = prefix
                    break
    if raw is None or str(raw).strip() == "":
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip().upper()
    s = _CATEGORY_ALIASES.get(s, s)
    s = re.sub(r"[^A-Z0-9_.-]+", "_", s).strip("_")
    return s or None


def quota_domain_for_row(row: Dict[str, Any], cfg: Dict[str, Any]) -> str:
    d = str(row.get("domain", ""))
    if d == "pure_urdu":
        return "pure_urdu"
    if d == "pakistani_english":
        return "english_heavy"
    if d == "code_switched":
        er = row.get("english_ratio")
        if er is not None and str(er).strip() != "":
            try:
                v = float(er)
            except (TypeError, ValueError):
                v = -1.0
            if v >= float(cfg["domain_inference"]["english_heavy_min_ratio"]):
                return "english_heavy"
        return "cs"
    return "cs"


# ---------------------------------------------------------------------------
# Freeze parsing
# ---------------------------------------------------------------------------


def parse_freeze(path: Path) -> Tuple[Dict[str, str], Dict[str, str]]:
    text = read_text(path)
    headers: Dict[str, str] = {}
    files: Dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        if raw.startswith("#"):
            body = raw[1:].strip()
            if "=" not in body:
                raise VerifyError(f"freeze.sha256:{lineno}: malformed header comment")
            k, v = body.split("=", 1)
            k = k.strip()
            if k in headers:
                raise VerifyError(f"freeze.sha256:{lineno}: duplicate header {k}")
            headers[k] = v.strip()
        else:
            m = re.match(r"^([0-9a-f]{64})  (.+)$", raw)
            if not m:
                raise VerifyError(f"freeze.sha256:{lineno}: expected '<64hex>  <filename>'")
            digest, name = m.group(1), m.group(2)
            if name in files:
                raise VerifyError(f"freeze.sha256:{lineno}: duplicate file entry {name}")
            files[name] = digest
    return headers, files


def recompute_freeze_hash(headers: Dict[str, str], files: Dict[str, str]) -> str:
    file_lines = "".join(f"{files[name]}  {name}\n" for name in sorted(files))
    payload = (
        headers["format"] + "\n" + headers["config_sha256"] + "\n" + headers["manifest_sha256"] + "\n"
        + headers["audio_pairs_sha256"] + "\n" + headers["speaker_map_sha256"] + "\n" + file_lines
    )
    return sha256_bytes(payload.encode("utf-8"))


# ---------------------------------------------------------------------------
# FLEURS / namespace helpers
# ---------------------------------------------------------------------------


def build_alias_map(cfg: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in cfg["source_namespace_aliases"].items():
        out[_norm_token(k)] = _norm_token(v)
    return out


def canonical_namespace(name: Any, aliases: Dict[str, str]) -> str:
    k = _norm_token(name)
    if not k:
        raise VerifyError("empty source_dataset / namespace")
    return aliases.get(k, k)


def _first_present(obj: Dict[str, Any], keys: Sequence[str]) -> Any:
    for k in keys:
        if k in obj and obj[k] is not None and obj[k] != "":
            return obj[k]
    return None


def _raw_source_split(row: Dict[str, Any]) -> Optional[str]:
    v = _first_present(row, ("source_split", "fleurs_split", "original_split"))
    if v is not None:
        return str(v)
    return None


def manifest_is_fleurs_test(row: Dict[str, Any], aliases: Dict[str, str]) -> bool:
    if canonical_namespace(row.get("source_dataset", ""), aliases) != "fleurs":
        return False
    if row.get("is_fleurs_official_test") is True:
        return True
    sv = _first_present(row, ("source_split", "fleurs_split", "original_split", "split"))
    if sv is None:
        raise VerifyError(f"manifest FLEURS row {row.get('clip_id')!r} has no split field")
    return _norm_token(sv) in {"test", "official_test", "test_official"}


def output_is_fleurs_official(row: Dict[str, Any], aliases: Dict[str, str], from_external_file: bool) -> bool:
    if canonical_namespace(row.get("source_dataset", ""), aliases) != "fleurs":
        return False
    if row.get("is_fleurs_official_test") is True:
        return True
    sv = _raw_source_split(row)
    if sv is not None and _norm_token(sv) in {"test", "official_test", "test_official"}:
        return True
    # External file membership is itself a lock assertion, but require source=fleurs and
    # a test source split (or explicit flag) rather than trusting membership blindly.
    return False


# ---------------------------------------------------------------------------
# Speaker-map alias parser (optional independent check)
# ---------------------------------------------------------------------------


class SimpleDSU:
    def __init__(self) -> None:
        self.p: Dict[str, str] = {}

    def add(self, x: str) -> None:
        if x not in self.p:
            self.p[x] = x

    def find(self, x: str) -> str:
        self.add(x)
        root = x
        while self.p[root] != root:
            root = self.p[root]
        while self.p[x] != x:
            nxt = self.p[x]
            self.p[x] = root
            x = nxt
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if ra > rb:
            ra, rb = rb, ra
        self.p[rb] = ra


_CATEGORY_ALIASES = {
    "INTERVIEWS": "INTERVIEW", "INTERVIEW": "INTERVIEW",
    "COMEDY_SHOWS": "COMEDY_SHOW", "COMEDY_SHOW": "COMEDY_SHOW",
    "FILMS": "FILM", "FILM": "FILM", "DRAMAS": "DRAMA", "DRAMA": "DRAMA",
    "NEWS": "NEWS", "SPEECHES": "SPEECH", "SPEECH": "SPEECH",
}


def _member_norm(s: Any) -> str:
    s = unicodedata.normalize("NFKC", str(s)).replace("\u200b", "").replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = s.strip().upper()
    s = "/".join(_CATEGORY_ALIASES.get(p.strip(), p.strip()) for p in s.split("/"))
    s = re.sub(r"(?<![0-9])0+([0-9]+)", r"\1", s)
    s = re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("_")
    if len(s) > 64:
        digest = sha256_bytes(s.encode("utf-8"))[:12]
        s = s[: 64 - 1 - len(digest)] + "_" + digest
    return s


def namespaced_speaker(raw: Any, source_ns: Optional[str], aliases: Dict[str, str]) -> str:
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    if ":" in s:
        ns_part, member = s.split(":", 1)
        ns = canonical_namespace(ns_part, aliases)
    else:
        if not source_ns:
            raise VerifyError(f"cannot namespace speaker {raw!r} without source")
        ns = source_ns
        member = s
    m = _member_norm(member)
    if not m:
        raise VerifyError(f"empty speaker member in {raw!r}")
    return f"{ns}:{m}"


def canonical_speaker_id(raw: Any, aliases: Dict[str, str]) -> str:
    s = unicodedata.normalize("NFKC", str(raw)).strip()
    if ":" in s:
        ns_part, member = s.split(":", 1)
        m = _member_norm(member)
        if not m:
            raise VerifyError(f"empty canonical speaker member in {raw!r}")
        return f"{canonical_namespace(ns_part, aliases)}:{m}"
    m = _member_norm(s)
    if not m:
        raise VerifyError(f"empty canonical speaker id {raw!r}")
    return f"global:{m}"


def load_speaker_map_pairs(path: Path, aliases: Dict[str, str]) -> List[Tuple[str, str]]:
    text = read_text(path).strip()
    if not text:
        return []
    entries: List[Tuple[str, str]] = []

    def collect(obj: Any, default_src: Optional[str]) -> None:
        if isinstance(obj, list):
            for x in obj:
                collect(x, default_src)
            return
        if not isinstance(obj, dict):
            raise VerifyError("speaker map entries must be objects")
        if isinstance(obj.get("members"), list):
            canon_raw = _first_present(obj, ("canonical_speaker_id", "canonical", "target", "to"))
            if canon_raw is None:
                raise VerifyError("speaker map cluster missing canonical_speaker_id")
            canon = canonical_speaker_id(canon_raw, aliases)
            src_default = obj.get("source_dataset", default_src)
            for m in obj["members"]:
                if isinstance(m, dict):
                    raw = _first_present(m, ("speaker_id", "original_speaker_id", "member", "id", "alias"))
                    msrc = m.get("source_dataset", src_default)
                else:
                    raw, msrc = m, src_default
                if raw is None:
                    raise VerifyError("speaker map cluster member missing id")
                ns_src = canonical_namespace(msrc, aliases) if msrc not in (None, "") else None
                entries.append((namespaced_speaker(raw, ns_src, aliases), canon))
            return
        src = obj.get("source_dataset", default_src)
        found_container = False
        for key in ("aliases", "map", "speaker_map", "mapping"):
            val = obj.get(key)
            if isinstance(val, dict):
                found_container = True
                for k, v in val.items():
                    pair(k, v, src)
        if found_container:
            return
        raw = _first_present(obj, ("speaker_id", "original_speaker_id", "member", "alias", "from", "source_speaker_id"))
        if raw is not None:
            canon_raw = _first_present(obj, ("canonical_speaker_id", "canonical", "target", "to", "canonical_id"))
            if canon_raw is None:
                raise VerifyError("speaker map row missing canonical_speaker_id")
            ns_src = canonical_namespace(src, aliases) if src not in (None, "") else None
            entries.append((namespaced_speaker(raw, ns_src, aliases), canonical_speaker_id(canon_raw, aliases)))
            return
        meta = {"format", "version", "description", "notes", "metadata", "schema_version"}
        for k, v in obj.items():
            if k in meta or str(k).startswith("_"):
                continue
            pair(k, v, src)

    def pair(raw_key: Any, value: Any, default_src: Optional[str]) -> None:
        if isinstance(value, list):
            canon = canonical_speaker_id(raw_key, aliases)
            for m in value:
                pair(m, canon, default_src)
            return
        if isinstance(value, dict):
            canon_raw = _first_present(value, ("canonical_speaker_id", "canonical", "target", "to", "canonical_id"))
            if canon_raw is None:
                raise VerifyError("speaker map value missing canonical_speaker_id")
            src = value.get("source_dataset", default_src)
            canon = canonical_speaker_id(canon_raw, aliases)
        else:
            src = default_src
            canon = canonical_speaker_id(value, aliases)
        ns_src = canonical_namespace(src, aliases) if src not in (None, "") else None
        entries.append((namespaced_speaker(raw_key, ns_src, aliases), canon))

    if path.suffix.lower() == ".json":
        try:
            collect(json.loads(text), None)
        except json.JSONDecodeError as exc:
            raise VerifyError(f"invalid speaker map JSON: {exc}") from exc
    else:
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if lines and lines[0].lstrip().startswith(("{", "[")):
            for line in lines:
                try:
                    collect(json.loads(line), None)
                except json.JSONDecodeError as exc:
                    raise VerifyError(f"invalid speaker map JSONL: {exc}") from exc
        else:
            delim = "\t" if "\t" in lines[0] else ","
            for row in csv.DictReader(io.StringIO(text), delimiter=delim):
                collect(dict(row), None)
    return entries


# ---------------------------------------------------------------------------
# Audio-pair parser (optional cross-split edge check)
# ---------------------------------------------------------------------------


def included_audio_pairs(path: Path, cfg: Dict[str, Any]) -> Tuple[int, List[Tuple[str, str]]]:
    rows = read_jsonl(path)
    threshold = float(cfg["audio"]["pair_similarity_threshold"])
    include_undecided = bool(cfg["audio"]["include_undecided_pairs"])
    include_review = bool(cfg["audio"].get("include_review_tier", True))
    endpoints_keys = (
        ("clip_id_a", "clip_id_b"), ("a", "b"), ("left", "right"), ("clip_a", "clip_b"),
        ("id_a", "id_b"), ("clip_id_1", "clip_id_2"), ("source_clip_id", "target_clip_id"),
    )
    pos = {"duplicate", "dup", "match", "matched", "same", "same_audio", "near_duplicate", "near_duplicates",
           "yes", "true", "1", "positive", "accept", "accepted", "merge"}
    neg = {"non_duplicate", "nonduplicate", "distinct", "different", "no", "false", "0", "negative",
           "reject", "rejected", "keep_separate"}
    dup_roles = {"exact_duplicate", "near_duplicate", "near_duplicates", "candidate_duplicate", "duplicate", "dup", "same_audio"}
    skip_roles = {"speaker_similarity", "speaker", "speaker_embedding"}
    out: List[Tuple[str, str]] = []
    for lineno, obj in rows:
        a = b = None
        for ka, kb in endpoints_keys:
            if obj.get(ka) not in (None, "") and obj.get(kb) not in (None, ""):
                a, b = str(obj[ka]).strip(), str(obj[kb]).strip()
                break
        if a is None or b is None:
            raise VerifyError(f"audio pairs line {lineno}: missing endpoints")
        if a == b:
            continue
        raw_role = _first_present(obj, ("role", "edge_role"))
        if raw_role is not None:
            role = _norm_token(raw_role)
            if role in skip_roles:
                continue
            if role not in dup_roles:
                raise VerifyError(f"audio pairs line {lineno}: unknown role {raw_role!r}")
        raw_tier = _first_present(obj, ("tier", "band"))
        tier: Optional[str] = None
        if raw_tier is not None:
            tier = _norm_token(raw_tier)
            if tier == "weak":
                continue
            if tier not in {"strong", "review"}:
                raise VerifyError(f"audio pairs line {lineno}: unknown tier {raw_tier!r}")
        decision: Optional[str] = None
        for bf in ("is_duplicate", "duplicate", "same_audio", "near_duplicate", "match"):
            if bf in obj and isinstance(obj[bf], bool):
                decision = "positive" if obj[bf] else "negative"
                break
        if decision is None:
            raw_dec = _first_present(obj, ("decision", "label", "status", "match_decision", "verdict"))
            if raw_dec is not None:
                s = _norm_token(raw_dec)
                if s in pos:
                    decision = "positive"
                elif s in neg:
                    decision = "negative"
                else:
                    raise VerifyError(f"audio pairs line {lineno}: unknown decision {raw_dec!r}")
        score: Optional[float] = None
        raw_score = _first_present(obj, ("similarity", "score", "jaccard", "cosine", "chromaprint_similarity", "confidence"))
        if raw_score is not None:
            try:
                score = float(raw_score)
            except (TypeError, ValueError) as exc:
                raise VerifyError(f"audio pairs line {lineno}: bad score {raw_score!r}") from exc
            if not math.isfinite(score):
                raise VerifyError(f"audio pairs line {lineno}: non-finite score")
        if decision == "negative":
            continue
        include = False
        if tier == "strong":
            include = True
        elif tier == "review":
            include = include_review
        elif decision == "positive":
            include = True
        elif score is not None:
            include = score >= threshold
        else:
            include = include_undecided
        if include:
            out.append((a, b))
    return len(rows), out


# ---------------------------------------------------------------------------
# Checks runner
# ---------------------------------------------------------------------------


class CheckLog:
    def __init__(self) -> None:
        self.checks: List[Dict[str, Any]] = []
        self.warnings: List[str] = []

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def failed(self) -> List[Dict[str, Any]]:
        return [c for c in self.checks if not c["ok"]]


def compute_hours_bounds(H_core: float, cfg: Dict[str, Any]) -> Dict[str, float]:
    frac = cfg["target_fractions"]
    tol = float(cfg["fraction_tolerance_abs"])
    dev_target = float(frac["dev"]) * H_core
    dev_lo = max(0.0, float(frac["dev"]) - tol) * H_core
    dev_hi = (float(frac["dev"]) + tol) * H_core
    test_share_lo = max(0.0, float(frac["test_pool"]) - tol) * H_core
    test_share_hi = (float(frac["test_pool"]) + tol) * H_core
    test_lo = max(test_share_lo, float(cfg["min_test_hours"]))
    test_hi = min(test_share_hi, float(cfg["max_test_hours"]))
    if test_lo > test_hi + 1e-12:
        test_lo, test_hi = test_share_lo, test_share_hi
    test_target = float(frac["test_pool"]) * H_core
    test_target = min(max(test_target, test_lo), test_hi)
    return {"dev_target": dev_target, "dev_lo": dev_lo, "dev_hi": dev_hi, "test_target": test_target, "test_lo": test_lo, "test_hi": test_hi}


def verify(splits_dir: Path, cfg_arg: Optional[Path], manifest_path: Optional[Path], audio_pairs_path: Optional[Path], speaker_map_path: Optional[Path]) -> CheckLog:
    log = CheckLog()
    eps = 1e-9

    # --- Files present -----------------------------------------------------
    missing = [n for n in (*FROZEN_FILES, "freeze.sha256") if not (splits_dir / n).is_file()]
    log.add("required files present", not missing, f"missing={missing}" if missing else "all 6 artifacts present")
    if missing:
        return log

    # --- Freeze file -------------------------------------------------------
    try:
        headers, listed = parse_freeze(splits_dir / "freeze.sha256")
        freeze_ok = True
        freeze_err = ""
    except VerifyError as exc:
        headers, listed, freeze_ok, freeze_err = {}, {}, False, str(exc)
    log.add("freeze.sha256 parse", freeze_ok, freeze_err or "parsed")
    if not freeze_ok:
        return log
    required_headers = {"format", "freeze_hash", "split_freeze_sha256", "split_version", "config_sha256", "manifest_sha256", "audio_pairs_sha256", "speaker_map_sha256", "config_json"}
    missing_h = sorted(required_headers - set(headers))
    log.add("freeze headers complete", not missing_h and headers.get("format") == FREEZE_FORMAT,
            f"missing={missing_h}, format={headers.get('format')!r}")
    extra_files = sorted(set(listed) - set(FROZEN_FILES))
    missing_files = sorted(set(FROZEN_FILES) - set(listed))
    log.add("freeze file list exact", not extra_files and not missing_files, f"missing={missing_files}, extra={extra_files}")

    # Config from freeze (authoritative, self-describing).
    cfg: Optional[Dict[str, Any]] = None
    try:
        cfg = json.loads(headers["config_json"])
        if not isinstance(cfg, dict):
            raise ValueError("config_json is not an object")
        cfg_sha = sha256_bytes(canonical_json(cfg).encode("utf-8"))
        log.add("config_json matches config_sha256", cfg_sha == headers.get("config_sha256"), cfg_sha)
    except Exception as exc:  # noqa: BLE001
        log.add("config_json matches config_sha256", False, f"invalid config_json: {exc}")
    if cfg is None:
        return log
    if cfg_arg is not None:
        try:
            user = json.loads(read_text(cfg_arg))
            merged = deep_merge(DEFAULT_CONFIG, user)
            exp_sha = sha256_bytes(canonical_json(merged).encode("utf-8"))
            log.add("--config matches freeze config_sha256", exp_sha == headers.get("config_sha256"),
                    f"config={exp_sha}, freeze={headers.get('config_sha256')}")
        except Exception as exc:  # noqa: BLE001
            log.add("--config matches freeze config_sha256", False, f"could not load --config: {exc}")

    # Per-file digests.
    digest_bad: List[str] = []
    for name in sorted(FROZEN_FILES):
        actual = sha256_file(splits_dir / name)
        if listed.get(name) != actual:
            digest_bad.append(name)
    log.add("per-file SHA-256 digests", not digest_bad, f"mismatch={digest_bad}" if digest_bad else "5/5 match")

    # Root freeze hash.
    try:
        recomputed = recompute_freeze_hash(headers, listed) if not missing_files else ""
        log.add("freeze root hash", bool(recomputed) and recomputed == headers.get("freeze_hash"),
                f"recomputed={recomputed[:16]}..., header={headers.get('freeze_hash','')[:16]}...")
    except Exception as exc:  # noqa: BLE001
        log.add("freeze root hash", False, str(exc))

    # Input digests (only for inputs supplied to verifier).
    for label, pth, hkey in (
        ("manifest", manifest_path, "manifest_sha256"),
        ("audio pairs", audio_pairs_path, "audio_pairs_sha256"),
        ("speaker map", speaker_map_path, "speaker_map_sha256"),
    ):
        if pth is not None:
            if not pth.is_file():
                log.add(f"input digest: {label}", False, f"file not found: {pth}")
            else:
                actual = sha256_file(pth)
                log.add(f"input digest: {label}", actual == headers.get(hkey), f"{actual[:16]}... vs {headers.get(hkey,'')[:16]}...")

    # --- Load JSONL --------------------------------------------------------
    rows_by_split: Dict[str, List[Dict[str, Any]]] = {}
    parse_errors: List[str] = []
    for split, fname in SPLIT_FILES.items():
        try:
            loaded = read_jsonl(splits_dir / fname)
            rows_by_split[split] = [obj for _, obj in loaded]
        except VerifyError as exc:
            parse_errors.append(str(exc))
            rows_by_split[split] = []
    log.add("JSONL parse", not parse_errors, "; ".join(parse_errors[:3]) if parse_errors else "4/4 files parsed")
    if parse_errors:
        return log

    aliases = build_alias_map(cfg)
    allowed_tiers = {str(x).upper() for x in cfg["validation"]["allowed_label_tiers"]}
    max_dur = float(cfg["validation"]["max_duration_sec"])
    required_fields = ("clip_id", "source_dataset", "speaker_id", "speaker_component_id", "normalized_transcript",
                       "duration_sec", "domain", "label_tier", "split", "content_component_id", "audio_component_id",
                       "source_split", "original_speaker_id")
    schema_errors: List[str] = []
    transcript_errors: List[str] = []
    clip_ids_seen: Dict[str, str] = {}
    dup_clip_ids: List[str] = []
    split_label_bad: List[str] = []
    dur_bad: List[str] = []
    domain_bad: List[str] = []
    tier_bad: List[str] = []

    # Parsed row facts used by later checks.
    facts: Dict[str, Dict[str, Any]] = {}
    for split in ALL_SPLITS:
        for idx, row in enumerate(rows_by_split[split]):
            loc = f"{split}[{idx}]"
            missing_f = [f for f in required_fields if f not in row]
            if missing_f:
                schema_errors.append(f"{loc}: missing {missing_f}")
                continue
            cid = row.get("clip_id")
            if not isinstance(cid, str) or not cid.strip():
                schema_errors.append(f"{loc}: bad clip_id")
                continue
            if cid != cid.strip():
                schema_errors.append(f"{cid}: clip_id whitespace")
            if cid in clip_ids_seen:
                dup_clip_ids.append(cid)
            clip_ids_seen[cid] = split
            if row.get("split") != RELEASE_SPLIT[split]:
                split_label_bad.append(f"{cid}: split={row.get('split')!r} in {split}.jsonl (expected {RELEASE_SPLIT[split]!r})")
            dur = row.get("duration_sec")
            if isinstance(dur, bool) or not isinstance(dur, (int, float)) or not math.isfinite(float(dur)) or float(dur) <= 0 or float(dur) > max_dur + 1e-9:
                dur_bad.append(f"{cid}: {dur!r}")
                dur_f = 0.0
            else:
                dur_f = float(dur)
            dom = row.get("domain")
            if dom not in SCHEMA_DOMAINS:
                domain_bad.append(f"{cid}: {dom!r}")
            tier = str(row.get("label_tier", "")).strip().upper()
            if tier in {"P", "PSEUDO", "PSEUDO_LABEL"} or tier not in allowed_tiers:
                tier_bad.append(f"{cid}: {tier!r}")
            text = row.get("normalized_transcript")
            try:
                clean, exact, tokens = normalize_transcript(text)
                shingles = content_shingles(tokens, cfg)
            except VerifyError as exc:
                transcript_errors.append(f"{cid}: {exc}")
                clean, exact, tokens, shingles = "", "", [], set()
            # Keep cleaned facts only if row passed schema basics.
            if not missing_f and isinstance(cid, str) and cid.strip() == cid:
                facts[cid] = {
                    "split": split,
                    "row": row,
                    "duration": dur_f,
                    "hours": dur_f / 3600.0,
                    "quota_domain": quota_domain_for_row(row, cfg),
                    "domain": dom if dom in SCHEMA_DOMAINS else "",
                    "speaker": str(row.get("speaker_id", "")),
                    "speaker_component": str(row.get("speaker_component_id", "")),
                    "component": str(row.get("content_component_id", "")),
                    "audio_component": str(row.get("audio_component_id", "")),
                    "tier": tier,
                    "category": category_for_row(row),
                    "tokens": tokens,
                    "exact": exact,
                    "shingles": shingles,
                    "audio_sha": str(row.get("audio_sha256") or ""),
                    "pcm_sha": str(row.get("pcm_sha256") or ""),
                    "audio_fp": str(row.get("audio_fingerprint") or ""),
                }

    log.add("required fields", not schema_errors, "; ".join(schema_errors[:3]) if schema_errors else "all rows complete")
    log.add("unique clip_id across outputs", not dup_clip_ids, f"duplicates={dup_clip_ids[:5]}")
    log.add("split field matches filename", not split_label_bad, "; ".join(split_label_bad[:3]) if split_label_bad else "ok")
    log.add("duration cap <= max_duration_sec", not dur_bad, "; ".join(dur_bad[:3]) if dur_bad else f"all <= {max_dur}s")
    log.add("domain values valid", not domain_bad, "; ".join(domain_bad[:3]) if domain_bad else "ok")
    log.add("label tiers valid (no pseudo P)", not tier_bad, "; ".join(tier_bad[:3]) if tier_bad else "ok")
    log.add("normalized transcripts Latin/non-empty", not transcript_errors, "; ".join(transcript_errors[:3]) if transcript_errors else "ok")
    if schema_errors or transcript_errors or dup_clip_ids:
        return log

    # --- FLEURS official test lock ----------------------------------------
    external_rows = rows_by_split["external_fleurs_test"]
    fleurs_bad_external: List[str] = []
    for row in external_rows:
        if not output_is_fleurs_official(row, aliases, from_external_file=True):
            fleurs_bad_external.append(str(row.get("clip_id")))
    log.add("external_fleurs_test rows are official FLEURS test only", not fleurs_bad_external,
            f"non-FLEURS-test rows={fleurs_bad_external[:5]}" if fleurs_bad_external else f"{len(external_rows)} rows")

    fleurs_in_core: List[str] = []
    for split in CORE_SPLITS:
        for row in rows_by_split[split]:
            if output_is_fleurs_official(row, aliases, from_external_file=False):
                fleurs_in_core.append(str(row.get("clip_id")))
    log.add("no FLEURS official test in train/dev/test_pool", not fleurs_in_core,
            f"found={fleurs_in_core[:5]}" if fleurs_in_core else "0")
    if cfg["fleurs"]["require_test_rows"]:
        log.add("FLEURS external test non-empty", len(external_rows) > 0, f"{len(external_rows)} rows")

    # Manifest audit if provided.
    if manifest_path is not None and manifest_path.is_file():
        try:
            man_rows = [obj for _, obj in read_jsonl(manifest_path)]
            man_fleurs_test: Set[str] = set()
            man_core: Set[str] = set()
            man_all: Set[str] = set()
            for r in man_rows:
                cid = str(r.get("clip_id", ""))
                if not cid:
                    continue
                man_all.add(cid)
                if manifest_is_fleurs_test(r, aliases):
                    man_fleurs_test.add(cid)
                else:
                    man_core.add(cid)
            ext_ids = {str(r["clip_id"]) for r in external_rows}
            core_ids = {cid for cid, f in facts.items() if f["split"] in CORE_SPLITS}
            log.add("manifest FLEURS test set == external_fleurs_test set", ext_ids == man_fleurs_test,
                    f"external={len(ext_ids)}, manifest_test={len(man_fleurs_test)}, "
                    f"missing={len(man_fleurs_test - ext_ids)}, extra={len(ext_ids - man_fleurs_test)}")
            not_in_manifest = sorted(core_ids - man_all)
            log.add("all core outputs come from manifest", not not_in_manifest,
                    f"unknown={not_in_manifest[:5]}" if not_in_manifest else f"{len(core_ids)} core clips")
            overlap_core_fleurs = sorted(core_ids & man_fleurs_test)
            log.add("manifest FLEURS test not in core outputs", not overlap_core_fleurs,
                    f"found={overlap_core_fleurs[:5]}" if overlap_core_fleurs else "0")
        except VerifyError as exc:
            log.add("manifest audit", False, str(exc))

    # --- Split stats -------------------------------------------------------
    stats: Dict[str, Dict[str, Any]] = {}
    for split in ALL_SPLITS:
        ids = [cid for cid, f in facts.items() if f["split"] == split]
        hours = sum(facts[c]["hours"] for c in ids)
        dh = {d: 0.0 for d in DOMAINS}
        dc = {d: 0 for d in DOMAINS}
        spk_h: Dict[str, float] = defaultdict(float)
        spk_c: Dict[str, int] = defaultdict(int)
        for c in ids:
            f = facts[c]
            dh[f["quota_domain"]] += f["hours"]
            dc[f["quota_domain"]] += 1
            spk_h[f["speaker"]] += f["hours"]
            spk_c[f["speaker"]] += 1
        max_spk_h = max(spk_h.values()) if spk_h else 0.0
        max_spk_c = max(spk_c.values()) if spk_c else 0
        stats[split] = {
            "clips": len(ids),
            "hours": hours,
            "speakers": len(spk_h),
            "domain_hours": dh,
            "domain_clips": dc,
            "domain_hour_shares": {d: (dh[d] / hours if hours > 0 else 0.0) for d in DOMAINS},
            "max_speaker_hours": max_spk_h,
            "max_speaker_hours_share": (max_spk_h / hours if hours > 0 else 0.0),
            "max_speaker_clips": max_spk_c,
        }
    H_core = sum(stats[s]["hours"] for s in CORE_SPLITS)
    bounds = compute_hours_bounds(H_core, cfg) if H_core > 0 else {}
    test_hours = stats["test_pool"]["hours"]
    dev_hours = stats["dev"]["hours"]
    train_hours = stats["train"]["hours"]
    test_share = test_hours / H_core if H_core > 0 else 0.0
    dev_share = dev_hours / H_core if H_core > 0 else 0.0
    train_share = train_hours / H_core if H_core > 0 else 0.0

    frac = cfg["target_fractions"]
    ftol = float(cfg["fraction_tolerance_abs"])
    log.add("H_core > 0", H_core > 0, f"H_core={H_core:.4f}h")
    log.add("test_pool hours share ~target", abs(test_share - float(frac["test_pool"])) <= ftol + eps,
            f"{100*test_share:.2f}% vs {100*float(frac['test_pool']):.2f}% +/- {100*ftol:.2f}pp")
    log.add("dev hours share ~target", abs(dev_share - float(frac["dev"])) <= ftol + eps,
            f"{100*dev_share:.2f}% vs {100*float(frac['dev']):.2f}% +/- {100*ftol:.2f}pp")
    log.add("train hours share in [floor, ceiling]",
            float(cfg["train_share_floor"]) - eps <= train_share <= float(cfg["train_share_ceiling"]) + eps,
            f"{100*train_share:.2f}% in [{100*float(cfg['train_share_floor']):.2f}%, {100*float(cfg['train_share_ceiling']):.2f}%]")
    if bounds:
        log.add("test_pool hours within bounds", bounds["test_lo"] - eps <= test_hours <= bounds["test_hi"] + eps,
                f"{test_hours:.4f}h in [{bounds['test_lo']:.4f}, {bounds['test_hi']:.4f}]")

    # --- Test constraints --------------------------------------------------
    log.add("test_pool speakers >= min", stats["test_pool"]["speakers"] >= int(cfg["min_test_speakers"]),
            f"{stats['test_pool']['speakers']} >= {cfg['min_test_speakers']}")
    log.add("test_pool clips >= min", stats["test_pool"]["clips"] >= int(cfg["min_test_clips"]),
            f"{stats['test_pool']['clips']} >= {cfg['min_test_clips']}")
    log.add("test_pool max clips/speaker <= cap",
            stats["test_pool"]["max_speaker_clips"] <= int(cfg["max_clips_per_speaker_test"]),
            f"max={stats['test_pool']['max_speaker_clips']} <= {cfg['max_clips_per_speaker_test']}")
    log.add("test_pool max speaker hours share <= cap",
            stats["test_pool"]["max_speaker_hours_share"] <= float(cfg["max_speaker_hours_share_test"]) + eps,
            f"{100*stats['test_pool']['max_speaker_hours_share']:.2f}% <= {100*float(cfg['max_speaker_hours_share_test']):.2f}%")
    # Dev caps (WP-SPEC split_rules §3.1/§4 step 7).
    log.add("dev speakers >= min", stats["dev"]["speakers"] >= int(cfg["min_dev_speakers"]),
            f"{stats['dev']['speakers']} >= {cfg['min_dev_speakers']}")
    log.add("dev clips >= min", stats["dev"]["clips"] >= int(cfg["min_dev_clips"]),
            f"{stats['dev']['clips']} >= {cfg['min_dev_clips']}")
    log.add("dev max clips/speaker <= cap",
            stats["dev"]["max_speaker_clips"] <= int(cfg["max_clips_per_speaker_dev"]),
            f"max={stats['dev']['max_speaker_clips']} <= {cfg['max_clips_per_speaker_dev']}")
    log.add("dev max speaker hours share <= cap",
            stats["dev"]["max_speaker_hours_share"] <= float(cfg["max_speaker_hours_share_dev"]) + eps,
            f"{100*stats['dev']['max_speaker_hours_share']:.2f}% <= {100*float(cfg['max_speaker_hours_share_dev']):.2f}%")

    # --- Domain quotas -----------------------------------------------------
    quotas = cfg["domain_quotas"]
    qtol = float(cfg["domain_quota_tolerance"])
    dev_qtol = float(cfg.get("dev_domain_quota_tolerance", 0.05))
    for d in DOMAINS:
        sh = stats["test_pool"]["domain_hour_shares"][d]
        qd = float(quotas[d])
        log.add(f"test domain hours quota: {d}", abs(sh - qd) <= qtol + eps,
                f"{100*sh:.2f}% vs {100*qd:.2f}% +/- {100*qtol:.2f}pp")
    if int(cfg["min_test_clips"]) > 0:
        for d in DOMAINS:
            need = float(quotas[d]) * int(cfg["min_test_clips"])
            have = stats["test_pool"]["domain_clips"][d]
            log.add(f"test domain clips minimum: {d}", have + eps >= need, f"{have} >= {need:.2f}")
    if cfg.get("enforce_dev_domain_quotas", True):
        for d in DOMAINS:
            sh = stats["dev"]["domain_hour_shares"][d]
            qd = float(quotas[d])
            log.add(f"dev domain hours quota: {d}", abs(sh - qd) <= dev_qtol + eps,
                    f"{100*sh:.2f}% vs {100*qd:.2f}% +/- {100*dev_qtol:.2f}pp")

    # --- Tier rules --------------------------------------------------------
    test_tiers = Counter(facts[c]["tier"] for c in facts if facts[c]["split"] == "test_pool")
    train_dev_h = sum(1 for c in facts if facts[c]["split"] in {"train", "dev"} and facts[c]["tier"] == "H")
    log.add("tier rule: no G in test_pool", test_tiers.get("G", 0) == 0, f"G clips in test_pool={test_tiers.get('G', 0)}")
    log.add("tier rule: no H in train/dev", train_dev_h == 0, f"H clips in train/dev={train_dev_h}")
    ext_tiers = Counter(facts[c]["tier"] for c in facts if facts[c]["split"] == "external_fleurs_test")
    log.add("tier rule: external_test is tier S only", ext_tiers.get("S", 0) == sum(ext_tiers.values()) and sum(ext_tiers.values()) >= 0,
            f"external tiers={dict(ext_tiers)}")
    test_cats = Counter(facts[c]["category"] for c in facts if facts[c]["split"] == "test_pool" and facts[c]["category"])
    if test_cats and stats["test_pool"]["clips"] > 0:
        top_cat, top_n = max(sorted(test_cats), key=lambda k: test_cats[k]), max(test_cats.values())
        share = top_n / stats["test_pool"]["clips"]
        cap = float(cfg.get("max_test_category_clip_share", 0.35))
        log.add("test category clip share <= cap", share <= cap + eps,
                f"max={100*share:.2f}% ({top_cat}, {top_n}/{stats['test_pool']['clips']}) <= {100*cap:.2f}%")
    else:
        log.add("test category clip share <= cap", True, "not applicable: no speaker category encoded in raw speaker IDs")

    # --- Core exact dedup --------------------------------------------------
    core_exact_counter: Counter = Counter()
    for cid, f in facts.items():
        if f["split"] in CORE_SPLITS and f["exact"]:
            core_exact_counter[f["exact"]] += 1
    core_dupes = sum(v - 1 for v in core_exact_counter.values() if v > 1)
    log.add("core normalized-text dedup (zero exact duplicates)", core_dupes == 0, f"{core_dupes} duplicate(s)")

    # --- Pairwise cross-split overlaps ------------------------------------
    split_sets: Dict[str, Dict[str, Set[Any]]] = {}
    for split in ALL_SPLITS:
        ids = [cid for cid, f in facts.items() if f["split"] == split]
        split_sets[split] = {
            "speaker": {facts[c]["speaker"] for c in ids},
            "speaker_component": {facts[c]["speaker_component"] for c in ids if facts[c]["speaker_component"]},
            "component": {facts[c]["component"] for c in ids},
            "audio_component": {facts[c]["audio_component"] for c in ids if facts[c]["audio_component"]},
            "exact": {facts[c]["exact"] for c in ids if facts[c]["exact"]},
            "shingle": set().union(*(facts[c]["shingles"] for c in ids)) if ids else set(),
            "audio_sha": {facts[c]["audio_sha"] for c in ids if facts[c]["audio_sha"]},
            "pcm_sha": {facts[c]["pcm_sha"] for c in ids if facts[c]["pcm_sha"]},
            "audio_fp": {facts[c]["audio_fp"] for c in ids if facts[c]["audio_fp"]},
        }
    for key, label in (
        ("speaker", "speaker"),
        ("speaker_component", "speaker_component_id"),
        ("component", "content_component_id"),
        ("audio_component", "audio_component_id"),
        ("exact", "exact normalized text"),
        ("shingle", "canonical 13-word shingle / short-utterance key"),
        ("audio_sha", "audio_sha256"),
        ("pcm_sha", "pcm_sha256"),
        ("audio_fp", "audio_fingerprint"),
    ):
        bad: List[str] = []
        for i, a in enumerate(ALL_SPLITS):
            for b in ALL_SPLITS[i + 1 :]:
                inter = split_sets[a][key] & split_sets[b][key]
                if inter:
                    sample = sorted((x if isinstance(x, str) else " ".join(x) for x in inter))[:3]
                    bad.append(f"{a}__vs__{b}={len(inter)} (e.g. {sample})")
        log.add(f"zero cross-split {label} overlap", not bad, "; ".join(bad) if bad else "all 6 split pairs = 0")

    # Cross-split MinHash/LSH near-duplicate check.
    content = cfg["content"]
    num_perm = int(content["minhash_num_perm"])
    bands = int(content["minhash_bands"])
    rows_per_band = int(content["minhash_rows_per_band"])
    threshold = float(content["near_dup_jaccard"])
    a_perm, b_perm = make_perms(num_perm, int(cfg["seed"]))
    sigs: Dict[str, Tuple[int, ...]] = {}
    for cid, f in facts.items():
        if len(f["shingles"]) >= 2:
            sigs[cid] = signature(f["shingles"], a_perm, b_perm)
    buckets: Dict[Tuple[int, Tuple[int, ...]], List[str]] = defaultdict(list)
    for cid in sorted(sigs):
        sig = sigs[cid]
        for b in range(bands):
            buckets[(b, sig[b * rows_per_band : (b + 1) * rows_per_band])].append(cid)
    cross_candidates: Set[Tuple[str, str]] = set()
    for key in sorted(buckets):
        members = buckets[key]
        if len(members) < 2:
            continue
        by_split: Dict[str, List[str]] = defaultdict(list)
        for cid in members:
            by_split[facts[cid]["split"]].append(cid)
        split_keys = sorted(by_split)
        for i, sa in enumerate(split_keys):
            for sb in split_keys[i + 1 :]:
                for x in by_split[sa]:
                    for y in by_split[sb]:
                        cross_candidates.add((x, y) if x < y else (y, x))
    cross_verified: List[Tuple[str, str]] = []
    for x, y in sorted(cross_candidates):
        if jaccard(facts[x]["shingles"], facts[y]["shingles"]) + 1e-12 >= threshold:
            cross_verified.append((x, y))
    log.add("zero cross-split MinHash/LSH near-duplicates", not cross_verified,
            f"{len(cross_verified)} verified pair(s) at Jaccard>={threshold}, candidates={len(cross_candidates)}"
            + (f", e.g. {cross_verified[:2]}" if cross_verified else ""))

    # Cross-split short-text edit similarity (8..12 tokens, >= 0.90).
    short_min = int(content["short_text_min_tokens"])
    short_k = int(content["shingle_words"])
    short_thr = float(content["short_text_edit_similarity"])
    short_tokens: Dict[str, Tuple[str, ...]] = {}
    for cid, f in facts.items():
        if short_min <= len(f["tokens"]) < short_k:
            short_tokens[cid] = tuple(phonetic_token(t) for t in f["tokens"])
    del_index: Dict[Tuple[str, ...], List[str]] = defaultdict(list)
    for cid in sorted(short_tokens):
        ct = short_tokens[cid]
        variants: Set[Tuple[str, ...]] = {ct}
        for i in range(len(ct)):
            variants.add(ct[:i] + ct[i + 1 :])
        for v in sorted(variants):
            del_index[v].append(cid)
    short_cross: Set[Tuple[str, str]] = set()
    for v in sorted(del_index):
        members = del_index[v]
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                x, y = members[i], members[j]
                if facts[x]["split"] != facts[y]["split"]:
                    short_cross.add((x, y) if x < y else (y, x))
    short_verified = [(x, y) for x, y in sorted(short_cross) if token_edit_similarity(short_tokens[x], short_tokens[y]) + 1e-12 >= short_thr]
    log.add("zero cross-split short-text edit near-duplicates", not short_verified,
            f"{len(short_verified)} verified pair(s) at similarity>={short_thr}"
            + (f", e.g. {short_verified[:2]}" if short_verified else ""))

    # Release freeze hash (WP-SPEC split_freeze:v1) from output rows.
    assignments = []
    for cid, f in facts.items():
        row = f["row"]
        assignments.append((cid, str(row.get("split", "")), str(row.get("content_component_id", ""))))
    assignments.sort(key=lambda t: t[0].encode("utf-8"))
    canonical_release = RELEASE_FREEZE_FORMAT + "\n" + "".join(
        f"{cid}\t{rel}\t{comp}\n" for cid, rel, comp in assignments
    )
    release_sha = sha256_bytes(canonical_release.encode("utf-8"))
    log.add("split_freeze:v1 release hash matches header", release_sha == headers.get("split_freeze_sha256"),
            f"recomputed={release_sha[:16]}..., header={headers.get('split_freeze_sha256','')[:16]}...")

    # --- Optional audio pairs edge check ----------------------------------
    if audio_pairs_path is not None and audio_pairs_path.is_file():
        try:
            total_pairs, included = included_audio_pairs(audio_pairs_path, cfg)
            cross_audio: List[str] = []
            known_edges = 0
            for a, b in included:
                if a in facts and b in facts:
                    known_edges += 1
                    if facts[a]["split"] != facts[b]["split"]:
                        cross_audio.append(f"{a}({facts[a]['split']})--{b}({facts[b]['split']})")
            log.add("zero cross-split audio-pair edges", not cross_audio,
                    f"{len(cross_audio)} crossing edge(s), e.g. {cross_audio[:3]}" if cross_audio else f"{known_edges} active edges checked")
        except VerifyError as exc:
            log.add("zero cross-split audio-pair edges", False, str(exc))
    else:
        log.warn("audio-pairs not supplied; near-duplicate audio edges were not independently rechecked (audio hashes/fingerprints were checked)")

    # --- Optional speaker-map alias-group check ---------------------------
    if speaker_map_path is not None and speaker_map_path.is_file():
        try:
            pairs = load_speaker_map_pairs(speaker_map_path, aliases)
            sd = SimpleDSU()
            for alias, target in pairs:
                sd.union(alias, target)
            group_splits: Dict[str, Set[str]] = defaultdict(set)
            group_speakers: Dict[str, Set[str]] = defaultdict(set)
            for cid, f in facts.items():
                row = f["row"]
                raw = row.get("original_speaker_id") or row.get("speaker_id")
                ns = namespaced_speaker(raw, canonical_namespace(row.get("source_dataset", ""), aliases), aliases)
                if ns in sd.p:
                    root = sd.find(ns)
                    group_splits[root].add(f["split"])
                    group_speakers[root].add(f["speaker"])
            bad_groups = [r for r, sp in group_splits.items() if len(sp) > 1]
            multi_speaker_groups = [r for r, sp in group_speakers.items() if len(sp) > 1]
            log.add("speaker-map alias groups not split across splits", not bad_groups,
                    f"{len(bad_groups)} split group(s): {bad_groups[:3]}" if bad_groups else f"{len(group_splits)} mapped alias group(s) checked")
            log.add("speaker-map alias groups share one output speaker_id", not multi_speaker_groups,
                    f"{len(multi_speaker_groups)} inconsistent group(s)" if multi_speaker_groups else "ok")
        except VerifyError as exc:
            log.add("speaker-map alias groups not split across splits", False, str(exc))
    else:
        log.warn("speaker-map not supplied; alias-group merge check skipped (canonical speaker_id overlap was checked)")

    return log


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Independent leakage/overlap/quota checker for WP-SPLIT outputs.")
    p.add_argument("--splits-dir", required=True, help="directory containing split outputs + freeze.sha256")
    p.add_argument("--config", default=None, help="optional original split config JSON to compare with freeze config")
    p.add_argument("--manifest", default=None, help="optional verified manifest for FLEURS/lock completeness audit")
    p.add_argument("--audio-pairs", default=None, help="optional WP-AUDIO pairs for independent cross-split edge check")
    p.add_argument("--speaker-map", default=None, help="optional speaker map for independent alias-group check")
    p.add_argument("--json-out", default=None, help="optional path to write machine-readable check results JSON")
    p.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = p.parse_args(argv)

    try:
        log = verify(
            Path(args.splits_dir),
            Path(args.config) if args.config else None,
            Path(args.manifest) if args.manifest else None,
            Path(args.audio_pairs) if args.audio_pairs else None,
            Path(args.speaker_map) if args.speaker_map else None,
        )
    except VerifyError as exc:
        print(f"[FAIL] verifier error: {exc}")
        return 1

    for c in log.checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
    for w in log.warnings:
        print(f"[WARN] {w}")
    failed = log.failed()
    warnings_fail = bool(args.strict and log.warnings)
    ok = not failed and not warnings_fail
    print("")
    print(f"RESULT: {'PASS' if ok else 'FAIL'} ({len(log.checks) - len(failed)}/{len(log.checks)} checks passed"
          + (f", {len(log.warnings)} warning(s)" if log.warnings else "") + ")")

    if args.json_out:
        out = {
            "result": "PASS" if ok else "FAIL",
            "checks": log.checks,
            "warnings": log.warnings,
            "failed": [c["name"] for c in failed],
        }
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
