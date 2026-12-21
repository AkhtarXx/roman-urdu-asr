#!/usr/bin/env python3
"""audit_us_engpk.py - WP-ENG transcript audit for ASLP-lab/UrduSpeech US-EngPk.

Runs on the Colab runtime (stdlib only, no network, no downloads). It walks the
US-EngPk `*_final_transcription.jsonl` files under the corpus root, measures
script ratios (Latin vs Arabic vs Devanagari vs other), flags Urdu-script /
mixed-script / Roman-Urdu-suspect rows, checks duration/confidence/duplicates,
and emits a per-row audit manifest, aggregate stats, a Markdown report and a
deterministic stratified review sample.

Typical use on Colab:

    python audit_us_engpk.py \
        --root /content/UrduSpeech/corpus/US-EngPk \
        --out-dir /content/audit_us_engpk

Default root: /content/UrduSpeech/corpus/US-EngPk (auto-falls back to
/content/UrduSpeech/UrduSpeech-EngPk if the corpus/ layout is absent).

Outputs (written to --out-dir):
    audit_manifest.jsonl        one JSON row per source transcript row
    audit_stats.json            aggregate statistics + provenance
    audit_report.md             human-readable summary
    audit_sample.jsonl          deterministic stratified review sample
    audit_sample_review.csv     CSV template for the human/LLM/ASR review
    benchmark_engpk_stats.json  only if US-benchmark-EngPk is found (optional)

The script never reads or prints any Hugging Face token and never downloads
anything. All paths are local to the machine where it runs.
"""

from __future__ import annotations

import argparse
import csv
import datetime as _dt
import hashlib
import json
import math
import os
import random
import re
import string
import sys
import unicodedata
import wave
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCRIPT_VERSION = "1.0.0"

DEFAULT_ROOTS = [
    "/content/UrduSpeech/corpus/US-EngPk",
    "/content/UrduSpeech/UrduSpeech-EngPk",
    "/content/UrduSpeech/corpus/US-EngPk/UrduSpeech-EngPk",
]

BENCHMARK_REL_CANDIDATES = [
    "../../benchmark/US-benchmark-EngPk",
    "../../../benchmark/US-benchmark-EngPk",
    "../benchmark/US-benchmark-EngPk",
]
BENCHMARK_ABS_CANDIDATES = [
    "/content/UrduSpeech/benchmark/US-benchmark-EngPk",
]

# ---------------------------------------------------------------------------
# Lexicons
# ---------------------------------------------------------------------------

# Unambiguous Roman-Urdu function words / verb forms. None of these is a
# standard English word, so >=2 hits (or 1 hit in a short/non-English-looking
# row) is a strong signal that the transcript is Roman Urdu, not English.
STRONG_ROMAN_URDU = {
    "hai", "hain", "nahi", "nahin", "kya", "kyun", "kyon", "acha", "achha",
    "achcha", "theek", "thik", "yaar", "bhai", "karo", "karna", "karta",
    "karti", "karte", "mera", "meri", "tera", "teri", "tere", "aap", "tum",
    "mein", "lekin", "magar", "bahut", "bohat", "kaise", "kaisa", "kaisi",
    "wala", "wali", "wale", "hoon", "raha", "rahi", "rahe", "gaya", "gayi",
    "gaye", "diya", "liya", "kaha", "bola", "boli", "suno", "dekho", "batao",
    "chalo", "aao", "jao", "haan", "abhi", "phir", "koi", "toh", "khuda",
    "afsos", "hua", "wahan", "woh", "rakha", "baat", "cheez", "kyunki",
    "isliye", "warna", "shayad", "zaroor", "bilkul", "pyaar", "zindagi",
    "duniya", "khush", "dukh", "abbu", "ammi", "baji", "bhaiya", "chacha",
    "mamu", "khala", "rishta", "shaadi", "nikah", "jahez", "rupay", "rupiya",
    "rupaye", "bhi", "kuch",
}

# Tokens that are Roman Urdu in some contexts but are also English words,
# names, or cultural/religious expressions used inside English sentences.
# A single hit triggers human/LLM review; 3+ hits in a short row trigger
# "Roman-Urdu suspect".
AMBIGUOUS_ROMAN_URDU = {
    "hun", "ho", "mat", "na", "ji", "tha", "thi", "aur", "wo", "par", "kal",
    "kam", "sab", "chal", "shukriya", "mubarak", "inshallah", "mashallah",
    "alhamdulillah", "wallah", "bismillah", "salam", "assalam", "alaikum",
    "ramzan",
}

# Pakistani cultural / food / currency loanwords that are normal in English
# sentences and must NOT trigger Roman-Urdu flags.
LOANWORDS = {
    "nihari", "chai", "lassi", "naan", "paratha", "biryani", "karahi",
    "haleem", "samosa", "roti", "sabzi", "gosht", "chawal", "pakora",
    "dhaba", "bazaar", "bazar", "rupee", "rupees", "lakh", "crore", "tola",
    "madrasa", "masjid", "namaz", "roza", "qorma", "korma", "kehwa",
    "doodh", "sahab", "sahib", "allah", "eid", "qawwali", "ghazal",
    "mushaira", "dal",
}

# Common English function words, used only as a feature (english_stopword_ratio)
# to distinguish English orthography from Roman-Urdu sentences or phonetic
# English transliterations. Not a classifier on its own.
ENGLISH_STOPWORDS = set(
    """
    a an the and or but if then than so because as of to in on at by for with
    from into about over after before under between out up down off again once
    here there when where why how all any both each few more most other some
    such no nor not only own same too very can will just should now is am are
    was were be been being have has had having do does did doing would could
    ought i me my myself we our ours ourselves you your yours yourself
    yourselves he him his himself she her hers herself it its itself they them
    their theirs themselves what which who whom this that these those
    """.split()
)

URDU_SPECIFIC_LETTERS = set("ٹڈڑںھہےیگکچپژۂۃ")

BRACKET_TAG_RE = re.compile(r"\[([^\[\]]{1,80})\]")
WORD_RE = re.compile(r"[A-Za-z\u00C0-\u024F]+")
TOKEN_SPLIT_RE = re.compile(r"\s+")
STRIP_PUNCT = string.punctuation + "،؛؟۔“”‘’…—–«»·•"

LATIN_ASCII_RE = re.compile(r"[A-Za-z]")
ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
LATIN_EXT_RE = re.compile(r"[\u00C0-\u024F\u1E00-\u1EFF]")
ARABIC_INDIC_DIGIT_RE = re.compile(r"[\u0660-\u0669\u06F0-\u06F9]")
# LLM meta-commentary / refusal leakage inside a "transcript" (seen once in the
# live US-EngPk census: "(Note: The spoken language is Mandarin Chinese, which
# differs from the 'Urdu' language specified in the constraints...)").
LLM_META_RE = re.compile(
    r"(?i)(\bnote\s*:|\bspoken language\b|\bconstraints\b|\bas an ai\b|\bi'?m sorry\b|"
    r"\bi cannot\b|\btranscription is provided\b|\blanguage specified\b|\bthe audio (?:is|contains)\b)"
)

DECISION_ORDER = [
    "include_candidate_english",
    "quarantine_arabic_script",
    "quarantine_devanagari_mixed",
    "quarantine_other_script",
    "quarantine_roman_urdu_suspect",
    "quarantine_roman_urdu_review",
    "quarantine_llm_meta_commentary",
    "quarantine_over_28s",
    "quarantine_too_short",
    "quarantine_low_confidence",
    "quarantine_missing_audio",
    "quarantine_duplicate_conflict",
    "drop_duplicate_clip",
    "drop_no_real_words_bracket_only",
    "drop_no_real_words_empty",
]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            return None
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        out = float(text)
    except ValueError:
        return None
    if math.isnan(out) or math.isinf(out):
        return None
    return out


def to_int(value: Any) -> Optional[int]:
    f = to_float(value)
    return int(round(f)) if f is not None else None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def letter_script(ch: str) -> Optional[str]:
    """Return 'latin', 'arabic', 'devanagari', 'other' for Unicode letters."""
    cat = unicodedata.category(ch)
    if not cat.startswith("L"):
        return None
    name = unicodedata.name(ch, "")
    if name.startswith("LATIN "):
        return "latin"
    if name.startswith("ARABIC "):
        return "arabic"
    if name.startswith("DEVANAGARI "):
        return "devanagari"
    return "other"


def round_or_none(value: Optional[float], digits: int = 6) -> Optional[float]:
    if value is None:
        return None
    return round(value, digits)


def norm_text_key(text: str) -> str:
    return TOKEN_SPLIT_RE.sub(" ", text or "").strip()


# ---------------------------------------------------------------------------
# Transcript analysis
# ---------------------------------------------------------------------------

def analyze_transcript(text: str) -> Dict[str, Any]:
    """Compute script counts/ratios, tags, lexicon features and flags."""
    raw = text if isinstance(text, str) else ("" if text is None else str(text))

    tags = [m.group(1).strip().lower() for m in BRACKET_TAG_RE.finditer(raw)]
    text_no_tags = BRACKET_TAG_RE.sub(" ", raw)

    counts = {
        "n_latin_letters": 0,
        "n_ascii_latin_letters": 0,
        "n_latin_ext_letters": 0,
        "n_arabic_letters": 0,
        "n_urdu_specific_letters": 0,
        "n_devanagari_letters": 0,
        "n_other_letters": 0,
        "n_ascii_digits": 0,
        "n_arabic_indic_digits": 0,
    }
    # Script counts are computed on the text with bracket tags removed: tags
    # such as [Laughter] or [Music] are non-speech annotations, not words.
    for ch in text_no_tags:
        script = letter_script(ch)
        if script == "latin":
            counts["n_latin_letters"] += 1
            if ord(ch) < 128:
                counts["n_ascii_latin_letters"] += 1
            else:
                counts["n_latin_ext_letters"] += 1
        elif script == "arabic":
            counts["n_arabic_letters"] += 1
            if ch in URDU_SPECIFIC_LETTERS:
                counts["n_urdu_specific_letters"] += 1
        elif script == "devanagari":
            counts["n_devanagari_letters"] += 1
        elif script == "other":
            counts["n_other_letters"] += 1
        if "0" <= ch <= "9":
            counts["n_ascii_digits"] += 1
        elif ARABIC_INDIC_DIGIT_RE.match(ch):
            counts["n_arabic_indic_digits"] += 1

    total_letters = (
        counts["n_latin_letters"]
        + counts["n_arabic_letters"]
        + counts["n_devanagari_letters"]
        + counts["n_other_letters"]
    )

    def ratio(n: int) -> Optional[float]:
        return round(n / total_letters, 6) if total_letters else None

    latin_ratio = ratio(counts["n_latin_letters"])
    arabic_ratio = ratio(counts["n_arabic_letters"])
    devanagari_ratio = ratio(counts["n_devanagari_letters"])
    other_ratio = ratio(counts["n_other_letters"])

    # Token-level script accounting on the text with bracket tags removed.
    tokens = [t for t in TOKEN_SPLIT_RE.split(text_no_tags) if t]
    tok_counts = {
        "n_tokens": len(tokens),
        "n_letter_tokens": 0,
        "n_latin_tokens": 0,
        "n_arabic_tokens": 0,
        "n_devanagari_tokens": 0,
        "n_other_script_tokens": 0,
        "n_mixed_script_tokens": 0,
        "n_numeric_tokens": 0,
    }
    for tok in tokens:
        core = tok.strip(STRIP_PUNCT)
        if not core:
            continue
        scripts_in_tok = set()
        has_digit = False
        for ch in core:
            script = letter_script(ch)
            if script:
                scripts_in_tok.add(script)
            elif ch.isdigit():
                has_digit = True
        if not scripts_in_tok:
            if has_digit:
                tok_counts["n_numeric_tokens"] += 1
            continue
        tok_counts["n_letter_tokens"] += 1
        if len(scripts_in_tok) > 1:
            tok_counts["n_mixed_script_tokens"] += 1
        if "latin" in scripts_in_tok:
            tok_counts["n_latin_tokens"] += 1
        if "arabic" in scripts_in_tok:
            tok_counts["n_arabic_tokens"] += 1
        if "devanagari" in scripts_in_tok:
            tok_counts["n_devanagari_tokens"] += 1
        if "other" in scripts_in_tok:
            tok_counts["n_other_script_tokens"] += 1

    lt = tok_counts["n_letter_tokens"]

    def tok_ratio(n: int) -> Optional[float]:
        return round(n / lt, 6) if lt else None

    # Word features (Latin-script words only, bracket tags already removed).
    words = [w.lower() for w in WORD_RE.findall(text_no_tags)]
    n_words = len(words)
    strong_hits = [w for w in words if w in STRONG_ROMAN_URDU]
    ambiguous_hits = [w for w in words if w in AMBIGUOUS_ROMAN_URDU]
    loanword_hits = [w for w in words if w in LOANWORDS]
    stopword_hits = [w for w in words if w in ENGLISH_STOPWORDS]
    english_stopword_ratio = round(len(stopword_hits) / n_words, 6) if n_words else None
    strong_ratio = (len(strong_hits) / n_words) if n_words else 0.0

    # Roman-Urdu content heuristics (tuned on the live HF census: flags the one
    # genuine Roman-Urdu sentence, the "na na na" chant, and 9 review rows).
    roman_urdu_suspect = (
        len(strong_hits) >= 2
        or (
            len(strong_hits) >= 1
            and (
                english_stopword_ratio is None
                or english_stopword_ratio < 0.20
                or strong_ratio >= 0.08
            )
        )
        or (len(ambiguous_hits) >= 3 and (len(ambiguous_hits) / max(1, n_words)) >= 0.30)
    )
    roman_urdu_review = (not roman_urdu_suspect) and (len(strong_hits) >= 1 or len(ambiguous_hits) >= 1)

    # Script family classification.
    present = []
    if counts["n_latin_letters"]:
        present.append("latin")
    if counts["n_arabic_letters"]:
        present.append("arabic")
    if counts["n_devanagari_letters"]:
        present.append("devanagari")
    if counts["n_other_letters"]:
        present.append("other")

    if total_letters == 0:
        script_class = "no_letters"
    elif len(present) == 1:
        script_class = {
            "latin": "latin_only",
            "arabic": "arabic_only",
            "devanagari": "devanagari_only",
            "other": "other_script_only",
        }[present[0]]
    else:
        shares = {
            "latin": counts["n_latin_letters"] / total_letters,
            "arabic": counts["n_arabic_letters"] / total_letters,
            "devanagari": counts["n_devanagari_letters"] / total_letters,
            "other": counts["n_other_letters"] / total_letters,
        }
        major = max(present, key=lambda k: shares[k])
        minor = sorted(k for k in present if k != major)
        minor_share = sum(shares[k] for k in minor)
        if major == "latin" and minor_share < 0.02:
            script_class = "latin_dominant_minor_other"
        elif major == "latin":
            script_class = "latin_mixed_" + "_".join(minor)
        elif "latin" in present:
            script_class = major + "_dominant_mixed_latin"
        else:
            script_class = major + "_mixed_" + "_".join(minor)

    has_real_words = total_letters > 0  # tags already removed from text_no_tags
    has_arabic = counts["n_arabic_letters"] > 0
    has_devanagari = counts["n_devanagari_letters"] > 0
    has_other_script = counts["n_other_letters"] > 0
    mixed_script = len(present) >= 2

    flags: List[str] = []
    if raw.strip() == "":
        flags.append("empty_transcript")
    if tags:
        flags.append("bracket_tags_present")
    if not has_real_words:
        flags.append("bracket_only" if tags else "no_real_words")
    if has_arabic:
        flags.append("arabic_script_present")
        if (arabic_ratio or 0.0) >= 0.5:
            flags.append("urdu_script_dominant")
        # Any Arabic script inside US-EngPk is either an Urdu-script
        # transliteration of English or Urdu-language text; never auto-include.
        flags.append("transliteration_suspect")
    if has_devanagari:
        flags.append("devanagari_present")
    if has_other_script:
        flags.append("other_script_present")
    if has_arabic or has_devanagari or has_other_script:
        flags.append("non_latin_script_present")
    if mixed_script:
        flags.append("mixed_script")
    if counts["n_latin_ext_letters"] > 0:
        flags.append("latin_extended_chars")
    if roman_urdu_suspect:
        flags.append("roman_urdu_suspect")
    if roman_urdu_review:
        flags.append("roman_urdu_review")
    if LLM_META_RE.search(raw):
        flags.append("llm_meta_commentary_suspect")

    out: Dict[str, Any] = {
        "transcript": raw,
        "transcript_no_tags": norm_text_key(text_no_tags),
        "bracket_tags": tags,
        "n_bracket_tags": len(tags),
        "has_real_words": has_real_words,
        "script_class": script_class,
        "total_letters": total_letters,
        "latin_ratio": latin_ratio,
        "arabic_ratio": arabic_ratio,
        "devanagari_ratio": devanagari_ratio,
        "other_ratio": other_ratio,
        "latin_token_ratio": tok_ratio(tok_counts["n_latin_tokens"]),
        "arabic_token_ratio": tok_ratio(tok_counts["n_arabic_tokens"]),
        "devanagari_token_ratio": tok_ratio(tok_counts["n_devanagari_tokens"]),
        "n_words": n_words,
        "english_stopword_ratio": english_stopword_ratio,
        "roman_urdu_strong_hits": len(strong_hits),
        "roman_urdu_ambiguous_hits": len(ambiguous_hits),
        "roman_urdu_loanword_hits": len(loanword_hits),
        "roman_urdu_hit_tokens": sorted(set(strong_hits + ambiguous_hits)),
        "roman_urdu_loanword_tokens": sorted(set(loanword_hits)),
        "flags": flags,
    }
    out.update(counts)
    out.update(tok_counts)
    return out


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

def resolve_root(cli_root: Optional[str]) -> Path:
    if cli_root:
        return Path(cli_root).expanduser().resolve()
    for candidate in DEFAULT_ROOTS:
        p = Path(candidate)
        if p.exists():
            return p.resolve()
    return Path(DEFAULT_ROOTS[0])


def find_transcript_files(root: Path) -> List[Path]:
    files = sorted(p for p in root.rglob("*_final_transcription.jsonl") if p.is_file())
    if not files:
        # Tolerate a flat directory or a differently named split.
        files = sorted(
            p for p in root.rglob("*.jsonl")
            if p.is_file() and "paralinguistic" not in p.name.lower()
            and "clean_transcription" not in p.name.lower()
        )
    return files


def index_audio_files(root: Path) -> Dict[str, str]:
    """Map lowercased basename -> relative POSIX path for every audio file."""
    index: Dict[str, str] = {}
    audio_exts = {".wav", ".flac", ".mp3", ".ogg", ".m4a"}
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if os.path.splitext(fn)[1].lower() in audio_exts:
                full = Path(dirpath) / fn
                try:
                    rel = full.relative_to(root).as_posix()
                except ValueError:
                    rel = full.as_posix()
                index.setdefault(fn.lower(), rel)
    return index


def wav_duration_seconds(path: Path) -> Optional[float]:
    try:
        with wave.open(str(path), "rb") as wf:
            rate = wf.getframerate()
            frames = wf.getnframes()
            if not rate:
                return None
            return round(frames / float(rate), 3)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Row-level processing
# ---------------------------------------------------------------------------

def process_corpus(
    root: Path,
    files: Sequence[Path],
    max_dur: float,
    min_conf: float,
    min_dur: float,
    audio_mode: str,
    read_wav_headers: bool,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    audio_index: Dict[str, str] = {}
    if audio_mode != "off":
        audio_index = index_audio_files(root)
    audio_checked = audio_mode == "on" or (audio_mode == "auto" and bool(audio_index))

    file_meta: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    row_index = 0

    for path in files:
        rel_file = path.relative_to(root).as_posix()
        parts = rel_file.split("/")
        fmt_dir = parts[0] if len(parts) > 1 else ""
        cat_dir = parts[1] if len(parts) > 2 else ""
        file_sha = sha256_file(path)
        n_lines = 0
        n_bad = 0
        with path.open("r", encoding="utf-8-sig") as fh:
            for line_no, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    n_bad += 1
                    continue
                if not isinstance(obj, dict):
                    n_bad += 1
                    continue
                n_lines += 1
                row = build_row(obj, row_index, rel_file, fmt_dir, cat_dir, line_no)
                rows.append(row)
                row_index += 1
        file_meta.append({
            "file": rel_file,
            "bytes": path.stat().st_size,
            "sha256": file_sha,
            "rows": n_lines,
            "bad_lines": n_bad,
        })

    # Duplicate-clip analysis.
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["clip_id"]].append(row)

    for clip_id, group in groups.items():
        if len(group) == 1:
            row = group[0]
            row["duplicate_group_size"] = 1
            row["duplicate_text_differs"] = False
            row["is_canonical_clip"] = True
            continue
        distinct_texts = {norm_text_key(r["transcript"]) for r in group}
        conflict = len(distinct_texts) > 1

        def rank(r: Dict[str, Any]) -> Tuple[Any, ...]:
            return (
                1 if r["has_real_words"] else 0,
                1 if (r["duration_sec"] is not None and r["duration_sec"] <= max_dur) else 0,
                r["confidence_score"] if r["confidence_score"] is not None else -1.0,
                -r["n_bracket_tags"],
                r["n_words"],
                -r["_row_index"],
            )

        canonical = max(group, key=rank)
        for r in group:
            r["duplicate_group_size"] = len(group)
            r["duplicate_text_differs"] = conflict
            r["is_canonical_clip"] = r is canonical

    # Audio presence + duration.
    wav_cache: Dict[str, Optional[float]] = {}
    for row in rows:
        clip = row["clip_id"]
        rel_audio = audio_index.get(clip.lower()) if audio_index else None
        row["audio_relpath"] = rel_audio
        row["audio_found"] = (rel_audio is not None) if audio_checked else None
        row["audio_duration_sec"] = None
        if rel_audio and read_wav_headers and rel_audio.lower().endswith(".wav"):
            if rel_audio not in wav_cache:
                wav_cache[rel_audio] = wav_duration_seconds(root / rel_audio)
            row["audio_duration_sec"] = wav_cache[rel_audio]
            if (
                row["audio_duration_sec"] is not None
                and row["duration_sec"] is not None
                and abs(row["audio_duration_sec"] - row["duration_sec"]) > 1.0
            ):
                row["flags"].append("audio_duration_mismatch")
        if audio_checked and rel_audio is None:
            row["flags"].append("missing_audio")

    # Row decisions (before duplicate dedupe), then final decisions.
    for row in rows:
        row["row_decision"] = decide_row(row, max_dur, min_conf, min_dur, audio_checked)
        row["decision"] = finalize_decision(row)

    audio_stats = {
        "audio_check_enabled": audio_checked,
        "wav_headers_read": bool(read_wav_headers),
        "indexed_audio_files": len(audio_index),
        "rows_audio_found": sum(1 for r in rows if r.get("audio_found") is True),
        "rows_missing_audio": sum(1 for r in rows if "missing_audio" in r["flags"]),
        "missing_audio_clips": sorted({r["clip_id"] for r in rows if "missing_audio" in r["flags"]}),
        "rows_audio_duration_mismatch": sum(1 for r in rows if "audio_duration_mismatch" in r["flags"]),
    }
    return rows, file_meta, audio_stats


def build_row(
    obj: Dict[str, Any],
    row_index: int,
    rel_file: str,
    fmt_dir: str,
    cat_dir: str,
    line_no: int,
) -> Dict[str, Any]:
    transcript = obj.get("Transcription")
    if transcript is None:
        transcript = ""
    if not isinstance(transcript, str):
        transcript = str(transcript)

    feats = analyze_transcript(transcript)
    duration = to_float(obj.get("Duration_seconds"))
    confidence = to_float(obj.get("Confidence_score"))
    word_count = to_int(obj.get("Word_count"))
    char_count = to_int(obj.get("Character_count"))
    clip_id = str(obj.get("Audio_Clip", "") or "")
    speaker_id = str(obj.get("Speaker_id", "") or "")

    actual_words = feats["n_tokens"]
    actual_chars = len(transcript)
    word_count_mismatch = bool(
        word_count is not None and abs(word_count - actual_words) > max(2, int(0.2 * actual_words))
    )
    char_count_mismatch = bool(
        char_count is not None and abs(char_count - actual_chars) > max(2, int(0.1 * max(1, actual_chars)))
    )

    flags = list(feats["flags"])
    if duration is not None and duration > 28.0:
        flags.append("over_28s")
    if duration is not None and duration > 35.0:
        flags.append("over_35s")
    if duration is not None and duration < 0.5:
        flags.append("too_short_lt_0_5s")
    if duration is None:
        flags.append("missing_duration")
    if confidence is not None and confidence < 0.90:
        flags.append("low_confidence_lt_0_90")
    if confidence is not None and confidence < 0.95:
        flags.append("confidence_lt_0_95")
    if confidence is None:
        flags.append("missing_confidence")
    if word_count_mismatch:
        flags.append("word_count_mismatch")
    if char_count_mismatch:
        flags.append("char_count_mismatch")

    row: Dict[str, Any] = {
        "clip_id": clip_id,
        "source_file": rel_file,
        "source_line": line_no,
        "source_format_dir": fmt_dir,
        "source_category_dir": cat_dir,
        "source_row_index": row_index,
        "speaker_id": speaker_id,
        "audio_category": str(obj.get("Audio_category", "") or ""),
        "audio_format": str(obj.get("Audio_format", "") or ""),
        "audio_id": str(obj.get("audio_id", "") or ""),
        "duration_sec": duration,
        "confidence_score": confidence,
        "accuracy_level": str(obj.get("Accuracy_level", "") or ""),
        "upstream_word_count": word_count,
        "upstream_character_count": char_count,
        "actual_token_count": actual_words,
        "actual_char_count": actual_chars,
        "word_count_mismatch": word_count_mismatch,
        "char_count_mismatch": char_count_mismatch,
    }
    row.update(feats)
    row["flags"] = flags
    row["_row_index"] = row_index
    return row


def decide_row(
    row: Dict[str, Any],
    max_dur: float,
    min_conf: float,
    min_dur: float,
    audio_checked: bool,
) -> str:
    flags = set(row["flags"])
    if not row["has_real_words"]:
        return "drop_no_real_words_bracket_only" if "bracket_tags_present" in flags else "drop_no_real_words_empty"
    if "arabic_script_present" in flags:
        return "quarantine_arabic_script"
    if "devanagari_present" in flags:
        return "quarantine_devanagari_mixed"
    if "other_script_present" in flags:
        return "quarantine_other_script"
    if "roman_urdu_suspect" in flags:
        return "quarantine_roman_urdu_suspect"
    if "roman_urdu_review" in flags:
        return "quarantine_roman_urdu_review"
    if "llm_meta_commentary_suspect" in flags:
        return "quarantine_llm_meta_commentary"
    duration = row["duration_sec"]
    if duration is not None and duration > max_dur:
        return "quarantine_over_28s"
    if duration is not None and duration < min_dur:
        return "quarantine_too_short"
    confidence = row["confidence_score"]
    if confidence is not None and confidence < min_conf:
        return "quarantine_low_confidence"
    if audio_checked and row.get("audio_found") is False:
        return "quarantine_missing_audio"
    if row["duplicate_group_size"] > 1 and row["duplicate_text_differs"]:
        return "quarantine_duplicate_conflict"
    if row["duplicate_group_size"] > 1 and not row["is_canonical_clip"]:
        return "drop_duplicate_clip"
    return "include_candidate_english"


def finalize_decision(row: Dict[str, Any]) -> str:
    return row["row_decision"]


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def aggregate(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    def dur(r: Dict[str, Any]) -> float:
        return r["duration_sec"] or 0.0

    def summarize(subset: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        return {
            "rows": len(subset),
            "hours": round(sum(dur(r) for r in subset) / 3600.0, 3),
            "unique_clips": len({r["clip_id"] for r in subset}),
            "speakers": len({r["speaker_id"] for r in subset if r["speaker_id"]}),
        }

    decisions: Dict[str, Any] = {}
    for key in DECISION_ORDER:
        subset = [r for r in rows if r["decision"] == key]
        if subset:
            decisions[key] = summarize(subset)
    for key in sorted({r["decision"] for r in rows} - set(decisions)):
        decisions[key] = summarize([r for r in rows if r["decision"] == key])

    script_classes = Counter(r["script_class"] for r in rows)
    flag_counts: Dict[str, int] = Counter()
    flag_hours: Dict[str, float] = defaultdict(float)
    for r in rows:
        for fl in set(r["flags"]):
            flag_counts[fl] += 1
            flag_hours[fl] += dur(r)
    flags_out = {
        k: {"rows": v, "hours": round(flag_hours[k] / 3600.0, 3)}
        for k, v in sorted(flag_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    }

    def group_stats(key_fn) -> Dict[str, Any]:
        buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in rows:
            buckets[key_fn(r)].append(r)
        out: Dict[str, Any] = {}
        for k in sorted(buckets):
            sub = buckets[k]
            out[k] = summarize(sub)
            out[k]["include_candidate_rows"] = sum(1 for r in sub if r["decision"] == "include_candidate_english")
            out[k]["include_candidate_hours"] = round(
                sum(dur(r) for r in sub if r["decision"] == "include_candidate_english") / 3600.0, 3
            )
            out[k]["arabic_rows"] = sum(1 for r in sub if "arabic_script_present" in r["flags"])
            out[k]["devanagari_rows"] = sum(1 for r in sub if "devanagari_present" in r["flags"])
            out[k]["roman_urdu_suspect_rows"] = sum(1 for r in sub if "roman_urdu_suspect" in r["flags"])
            out[k]["no_real_words_rows"] = sum(1 for r in sub if not r["has_real_words"])
            out[k]["over_28s_rows"] = sum(1 for r in sub if (r["duration_sec"] or 0.0) > 28.0)
        return out

    by_format = group_stats(lambda r: r["source_format_dir"] or r["audio_format"] or "unknown")
    by_category = group_stats(lambda r: f'{r["source_format_dir"]}/{r["audio_category"] or r["source_category_dir"]}')

    def dur_bucket(r: Dict[str, Any]) -> str:
        d = r["duration_sec"]
        if d is None:
            return "missing"
        if d < 0.5:
            return "<0.5s"
        if d < 2:
            return "0.5-2s"
        if d < 5:
            return "2-5s"
        if d < 10:
            return "5-10s"
        if d < 20:
            return "10-20s"
        if d <= 28:
            return "20-28s"
        if d <= 35:
            return "28-35s"
        return ">35s"

    def conf_bucket(r: Dict[str, Any]) -> str:
        c = r["confidence_score"]
        if c is None:
            return "missing"
        if c < 0.80:
            return "<0.80"
        if c < 0.90:
            return "0.80-0.90"
        if c < 0.95:
            return "0.90-0.95"
        if c < 0.98:
            return "0.95-0.98"
        return ">=0.98"

    duration_buckets = dict(sorted(Counter(dur_bucket(r) for r in rows).items()))
    confidence_buckets = dict(sorted(Counter(conf_bucket(r) for r in rows).items()))

    # Token/letter weighted script shares (covers all rows, not only non-empty).
    total_letters = sum(r["total_letters"] for r in rows)
    letter_totals = {
        "latin_letters": sum(r["n_latin_letters"] for r in rows),
        "ascii_latin_letters": sum(r["n_ascii_latin_letters"] for r in rows),
        "latin_ext_letters": sum(r["n_latin_ext_letters"] for r in rows),
        "arabic_letters": sum(r["n_arabic_letters"] for r in rows),
        "urdu_specific_letters": sum(r["n_urdu_specific_letters"] for r in rows),
        "devanagari_letters": sum(r["n_devanagari_letters"] for r in rows),
        "other_letters": sum(r["n_other_letters"] for r in rows),
        "total_letters": total_letters,
    }
    letter_shares = {
        k: (round(v / total_letters, 6) if total_letters else None)
        for k, v in letter_totals.items()
        if k != "total_letters"
    }
    token_totals = {
        "tokens": sum(r["n_tokens"] for r in rows),
        "letter_tokens": sum(r["n_letter_tokens"] for r in rows),
        "latin_tokens": sum(r["n_latin_tokens"] for r in rows),
        "arabic_tokens": sum(r["n_arabic_tokens"] for r in rows),
        "devanagari_tokens": sum(r["n_devanagari_tokens"] for r in rows),
        "other_script_tokens": sum(r["n_other_script_tokens"] for r in rows),
        "mixed_script_tokens": sum(r["n_mixed_script_tokens"] for r in rows),
    }
    letter_tokens = token_totals["letter_tokens"]
    token_shares = {
        k: (round(token_totals[k] / letter_tokens, 6) if letter_tokens else None)
        for k in ("latin_tokens", "arabic_tokens", "devanagari_tokens", "other_script_tokens")
    }

    dup_groups = [r for r in rows if r["duplicate_group_size"] > 1]
    dup_group_ids = {r["clip_id"] for r in dup_groups}
    conflict_group_ids = {r["clip_id"] for r in dup_groups if r["duplicate_text_differs"]}
    duplicates = {
        "duplicate_rows": len(dup_groups),
        "duplicate_groups": len(dup_group_ids),
        "identical_text_groups": len(dup_group_ids - conflict_group_ids),
        "conflicting_text_groups": len(conflict_group_ids),
        "conflicting_text_rows": sum(1 for r in rows if r["duplicate_text_differs"]),
        "conflicting_text_hours": round(
            sum(dur(r) for r in rows if r["duplicate_text_differs"]) / 3600.0, 3
        ),
        "duplicate_clip_ids": sorted(dup_group_ids),
    }

    total_hours = round(sum(dur(r) for r in rows) / 3600.0, 3)
    inc = [r for r in rows if r["decision"] == "include_candidate_english"]

    return {
        "totals": {
            "rows": len(rows),
            "hours": total_hours,
            "unique_clips": len({r["clip_id"] for r in rows}),
            "unique_speakers": len({r["speaker_id"] for r in rows if r["speaker_id"]}),
            "unique_texts": len({norm_text_key(r["transcript"]).lower() for r in rows if r["transcript"].strip()}),
        },
        "include_candidate_english": summarize(inc),
        "decisions": decisions,
        "script_classes": dict(sorted(script_classes.items(), key=lambda kv: (-kv[1], kv[0]))),
        "letter_totals": letter_totals,
        "letter_shares": letter_shares,
        "token_totals": token_totals,
        "token_shares": token_shares,
        "flags": flags_out,
        "duplicates": duplicates,
        "by_format": by_format,
        "by_category": by_category,
        "duration_buckets": duration_buckets,
        "confidence_buckets": confidence_buckets,
    }


# ---------------------------------------------------------------------------
# Benchmark (US-benchmark-EngPk) reference stats
# ---------------------------------------------------------------------------

def find_benchmark_root(root: Path, cli_benchmark: Optional[str]) -> Optional[Path]:
    if cli_benchmark:
        p = Path(cli_benchmark).expanduser()
        return p.resolve() if p.exists() else None
    for rel in BENCHMARK_REL_CANDIDATES:
        p = (root / rel).resolve()
        if p.exists():
            return p
    for cand in BENCHMARK_ABS_CANDIDATES:
        p = Path(cand)
        if p.exists():
            return p
    return None


def benchmark_stats(bench_root: Path) -> Dict[str, Any]:
    files = sorted(bench_root.rglob("*clean_transcription*.jsonl"))
    rows: List[Dict[str, Any]] = []
    for path in files:
        with path.open("r", encoding="utf-8-sig") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    obj["_file"] = path.relative_to(bench_root).as_posix()
                    rows.append(obj)

    arabic_rows = []
    devanagari_rows = 0
    latin_rows = 0
    no_letters_rows = 0
    gt_diff_rows = 0
    gt_arabic_rows = 0
    hours = 0.0
    for obj in rows:
        raw = str(obj.get("Transcription") or "")
        gt = obj.get("ground_truth")
        if gt is not None and str(gt).strip() != raw.strip():
            gt_diff_rows += 1
        if gt is not None and ARABIC_RE.search(str(gt)):
            gt_arabic_rows += 1
        if ARABIC_RE.search(raw):
            arabic_rows.append({
                "file": obj["_file"],
                "clip_id": obj.get("Audio_Clip"),
                "transcription": raw,
                "ground_truth": gt,
            })
        if DEVANAGARI_RE.search(raw):
            devanagari_rows += 1
        if LATIN_ASCII_RE.search(raw) or LATIN_EXT_RE.search(raw):
            latin_rows += 1
        if not (ARABIC_RE.search(raw) or DEVANAGARI_RE.search(raw) or LATIN_ASCII_RE.search(raw) or LATIN_EXT_RE.search(raw)):
            no_letters_rows += 1
        d = to_float(obj.get("Duration_seconds"))
        if d:
            hours += d

    return {
        "benchmark_root": str(bench_root),
        "files": [p.relative_to(bench_root).as_posix() for p in files],
        "rows": len(rows),
        "hours": round(hours / 3600.0, 3),
        "speakers": len({str(o.get("Speaker_id")) for o in rows if o.get("Speaker_id")}),
        "rows_with_latin": latin_rows,
        "rows_with_arabic_script": len(arabic_rows),
        "rows_with_devanagari": devanagari_rows,
        "rows_without_letters": no_letters_rows,
        "rows_ground_truth_differs_from_transcription": gt_diff_rows,
        "rows_ground_truth_contains_arabic": gt_arabic_rows,
        "arabic_script_examples": arabic_rows[:10],
        "fields": sorted({k for o in rows for k in o.keys() if k != "_file"}),
    }


# ---------------------------------------------------------------------------
# Stratified review sample
# ---------------------------------------------------------------------------

SAMPLE_STRATA = [
    # (name, description, max_rows, predicate)
    ("arabic_script", "Any Arabic-script (Urdu-script) letters present", 60,
     lambda r: "arabic_script_present" in r["flags"]),
    ("devanagari_mixed", "Devanagari (Hindi) script present", 60,
     lambda r: "devanagari_present" in r["flags"]),
    ("other_non_latin_script", "Other non-Latin script present", 30,
     lambda r: "other_script_present" in r["flags"]),
    ("llm_meta_commentary", "LLM meta-commentary / refusal leakage in transcript", 15,
     lambda r: "llm_meta_commentary_suspect" in r["flags"]),
    ("roman_urdu_suspect", "Roman-Urdu content suspected", 30,
     lambda r: "roman_urdu_suspect" in r["flags"]),
    ("roman_urdu_review", "Single Roman-Urdu/ambiguous marker hit", 20,
     lambda r: "roman_urdu_review" in r["flags"]),
    ("duplicate_conflict", "Same clip_id with differing transcripts", 20,
     lambda r: r["duplicate_text_differs"]),
    ("low_confidence", "Confidence_score < 0.90", 20,
     lambda r: "low_confidence_lt_0_90" in r["flags"]),
    ("over_28s", "Duration > 28.0 s (over Whisper cap)", 15,
     lambda r: "over_28s" in r["flags"]),
    ("no_real_words", "Empty or bracket-tag-only transcript", 15,
     lambda r: not r["has_real_words"]),
    ("latin_extended", "Non-ASCII Latin letters (diacritics/names)", 10,
     lambda r: "latin_extended_chars" in r["flags"]),
]


def build_sample(rows: Sequence[Dict[str, Any]], sample_size: int, seed: int) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    selected: List[Dict[str, Any]] = []
    selected_keys = set()          # (clip_id, source_row_index)
    selected_clips = set()         # clip_id for single-row strata

    def add(row: Dict[str, Any], stratum: str, reason: str) -> None:
        key = (row["clip_id"], row["source_row_index"])
        if key in selected_keys:
            return
        selected_keys.add(key)
        selected_clips.add(row["clip_id"])
        selected.append({"row": row, "stratum": stratum, "stratum_reason": reason})

    for name, desc, cap, pred in SAMPLE_STRATA:
        candidates = [r for r in rows if pred(r)]
        candidates.sort(key=lambda r: (r["clip_id"], r["source_row_index"]))
        if name == "duplicate_conflict":
            # Keep conflicting rows of the same clip together so reviewers can
            # compare the two annotations of the same audio.
            by_clip: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for r in candidates:
                by_clip[r["clip_id"]].append(r)
            clip_ids = sorted(by_clip)
            rng.shuffle(clip_ids)
            for clip_id in clip_ids:
                group = sorted(by_clip[clip_id], key=lambda r: r["source_row_index"])
                if len(selected) + len(group) > sample_size:
                    break
                for r in group:
                    add(r, name, desc)
                if sum(1 for s in selected if s["stratum"] == name) >= cap:
                    break
            continue
        rng.shuffle(candidates)
        taken = 0
        for r in candidates:
            if taken >= cap or len(selected) >= sample_size:
                break
            if r["clip_id"] in selected_clips:
                continue
            add(r, name, desc)
            taken += 1

    # Fill the remainder with clean English candidates, balanced round-robin
    # across (format, category) groups, deterministic with the same seed.
    remaining = sample_size - len(selected)
    if remaining > 0:
        clean = [
            r for r in rows
            if r["decision"] == "include_candidate_english" and r["clip_id"] not in selected_clips
        ]
        by_group: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in clean:
            by_group[f'{r["source_format_dir"]}/{r["audio_category"] or r["source_category_dir"]}'].append(r)
        group_names = sorted(by_group)
        for g in group_names:
            by_group[g].sort(key=lambda r: (r["clip_id"], r["source_row_index"]))
            rng.shuffle(by_group[g])
        cursor = {g: 0 for g in group_names}
        progress = True
        while remaining > 0 and progress:
            progress = False
            rng.shuffle(group_names)
            for g in group_names:
                if remaining <= 0:
                    break
                bucket = by_group[g]
                while cursor[g] < len(bucket) and bucket[cursor[g]]["clip_id"] in selected_clips:
                    cursor[g] += 1
                if cursor[g] < len(bucket):
                    add(bucket[cursor[g]], "clean_english_random", "Auto-pass English candidate, stratified by format x category")
                    cursor[g] += 1
                    remaining -= 1
                    progress = True

    # Stable order: stratum order, then clip_id.
    stratum_rank = {name: i for i, (name, _d, _c, _p) in enumerate(SAMPLE_STRATA)}
    stratum_rank["clean_english_random"] = len(stratum_rank)
    selected.sort(key=lambda s: (stratum_rank[s["stratum"]], s["row"]["clip_id"], s["row"]["source_row_index"]))

    out: List[Dict[str, Any]] = []
    for i, item in enumerate(selected, start=1):
        row = item["row"]
        out.append({
            "sample_id": f"ENGPK-S{i:04d}",
            "stratum": item["stratum"],
            "stratum_reason": item["stratum_reason"],
            "clip_id": row["clip_id"],
            "source_file": row["source_file"],
            "source_line": row["source_line"],
            "speaker_id": row["speaker_id"],
            "audio_category": row["audio_category"],
            "audio_format": row["audio_format"],
            "duration_sec": row["duration_sec"],
            "confidence_score": row["confidence_score"],
            "transcript": row["transcript"],
            "script_class": row["script_class"],
            "latin_ratio": row["latin_ratio"],
            "arabic_ratio": row["arabic_ratio"],
            "devanagari_ratio": row["devanagari_ratio"],
            "latin_token_ratio": row["latin_token_ratio"],
            "english_stopword_ratio": row["english_stopword_ratio"],
            "roman_urdu_hit_tokens": row["roman_urdu_hit_tokens"],
            "flags": row["flags"],
            "decision": row["decision"],
            "audio_relpath": row.get("audio_relpath"),
            "review_status": "pending",
            "reviewer_id_hashed": "",
            "reviewer_is_english_orthography": "",
            "reviewer_spoken_language": "",
            "reviewer_has_non_english_speech": "",
            "reviewer_wer_0_1": "",
            "reviewer_notes": "",
        })
    return out


REVIEW_CSV_COLUMNS = [
    "sample_id", "stratum", "clip_id", "source_file", "audio_relpath", "duration_sec",
    "speaker_id", "audio_category", "confidence_score", "script_class",
    "latin_ratio", "arabic_ratio", "devanagari_ratio", "roman_urdu_hit_tokens",
    "transcript",
    "reviewer_id_hashed", "reviewer_is_english_orthography", "reviewer_spoken_language",
    "reviewer_has_non_english_speech", "reviewer_wer_0_1", "reviewer_notes",
]


def write_review_csv(sample: Sequence[Dict[str, Any]], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=REVIEW_CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for s in sample:
            out = dict(s)
            out["roman_urdu_hit_tokens"] = ",".join(out.get("roman_urdu_hit_tokens") or [])
            writer.writerow(out)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def fmt_table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> List[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return lines


def build_report(stats: Dict[str, Any], sample: Sequence[Dict[str, Any]], manifest_rows: Sequence[Dict[str, Any]]) -> str:
    agg = stats["aggregate"]
    meta = stats["meta"]
    totals = agg["totals"]
    lines: List[str] = []
    lines.append("# US-EngPk transcript audit report")
    lines.append("")
    lines.append(f"- Generated (UTC): {meta['generated_at_utc']}")
    lines.append(f"- Script: `audit_us_engpk.py` v{meta['script_version']}")
    lines.append(f"- Corpus root: `{meta['root']}`")
    lines.append(f"- Transcript files parsed: {meta['n_transcript_files']} (bad lines: {meta['n_bad_lines']})")
    lines.append(f"- Thresholds: max_dur={meta['thresholds']['max_dur_sec']} s, "
                 f"min_dur={meta['thresholds']['min_dur_sec']} s, min_conf={meta['thresholds']['min_confidence']}, "
                 f"sample_size={meta['sample_size']}, seed={meta['seed']}")
    lines.append("")
    lines.append("## Headline")
    lines.append("")
    inc = agg["include_candidate_english"]
    ls = agg["letter_shares"]
    ts = agg["token_shares"]
    lines.append(
        f"- Rows: **{totals['rows']}**, unique clips: **{totals['unique_clips']}**, "
        f"speakers: **{totals['unique_speakers']}**, total duration: **{totals['hours']} h**."
    )
    lines.append(
        f"- Script census: Arabic-script rows **{agg['flags'].get('arabic_script_present', {}).get('rows', 0)}** "
        f"({agg['flags'].get('arabic_script_present', {}).get('hours', 0.0)} h), "
        f"Devanagari rows **{agg['flags'].get('devanagari_present', {}).get('rows', 0)}**, "
        f"Latin-extended rows **{agg['flags'].get('latin_extended_chars', {}).get('rows', 0)}**."
    )
    lines.append(
        f"- Letter shares: Latin **{ls.get('latin_letters')}**, Arabic **{ls.get('arabic_letters')}**, "
        f"Devanagari **{ls.get('devanagari_letters')}**, other **{ls.get('other_letters')}** "
        f"(total letters: {agg['letter_totals']['total_letters']})."
    )
    lines.append(
        f"- Token shares: Latin **{ts.get('latin_tokens')}**, Arabic **{ts.get('arabic_tokens')}**, "
        f"Devanagari **{ts.get('devanagari_tokens')}**, other **{ts.get('other_script_tokens')}**."
    )
    lines.append(
        f"- Auto-pass candidate pool (`include_candidate_english`): **{inc['rows']} rows / {inc['hours']} h / "
        f"{inc['unique_clips']} clips / {inc['speakers']} speakers** (before human/ASR/LLM review)."
    )
    lines.append("")
    lines.append("## Decision summary")
    lines.append("")
    rows = []
    for k, v in agg["decisions"].items():
        rows.append([k, v["rows"], v["hours"], v["unique_clips"], v["speakers"]])
    lines.extend(fmt_table(["decision", "rows", "hours", "unique clips", "speakers"], rows))
    lines.append("")
    lines.append("## Script classes")
    lines.append("")
    lines.extend(fmt_table(["script_class", "rows"], [[k, v] for k, v in agg["script_classes"].items()]))
    lines.append("")
    lines.append("## Flags")
    lines.append("")
    lines.extend(fmt_table(["flag", "rows", "hours"], [[k, v["rows"], v["hours"]] for k, v in agg["flags"].items()]))
    lines.append("")
    lines.append("## Duplicates")
    lines.append("")
    dup = agg["duplicates"]
    lines.append(
        f"- Duplicate rows: {dup['duplicate_rows']}; duplicate clip groups: {dup['duplicate_groups']} "
        f"(identical text: {dup['identical_text_groups']}, conflicting text: {dup['conflicting_text_groups']}); "
        f"conflicting rows: {dup['conflicting_text_rows']} ({dup['conflicting_text_hours']} h)."
    )
    lines.append("")
    lines.append("## Audio check")
    lines.append("")
    au = stats["audio"]
    lines.append(
        f"- Enabled: {au['audio_check_enabled']}; indexed audio files: {au['indexed_audio_files']}; "
        f"rows with audio found: {au['rows_audio_found']}; rows missing audio: {au['rows_missing_audio']}; "
        f"duration mismatches (>1 s vs metadata): {au['rows_audio_duration_mismatch']}."
    )
    if au["missing_audio_clips"]:
        lines.append("- Missing audio clip IDs: " + ", ".join(f"`{c}`" for c in au["missing_audio_clips"]))
    lines.append("")
    lines.append("## By format")
    lines.append("")
    rows = []
    for k, v in agg["by_format"].items():
        rows.append([k, v["rows"], v["hours"], v["include_candidate_rows"], v["include_candidate_hours"],
                     v["arabic_rows"], v["devanagari_rows"], v["roman_urdu_suspect_rows"], v["no_real_words_rows"], v["over_28s_rows"]])
    lines.extend(fmt_table(["format", "rows", "hours", "include rows", "include hours", "arabic", "devanagari",
                            "roman-urdu suspect", "no real words", ">28 s"], rows))
    lines.append("")
    lines.append("## By category")
    lines.append("")
    rows = []
    for k, v in agg["by_category"].items():
        rows.append([k, v["rows"], v["hours"], v["include_candidate_rows"], v["include_candidate_hours"],
                     v["devanagari_rows"], v["roman_urdu_suspect_rows"], v["no_real_words_rows"], v["over_28s_rows"]])
    lines.extend(fmt_table(["format/category", "rows", "hours", "include rows", "include hours", "devanagari",
                            "roman-urdu suspect", "no real words", ">28 s"], rows))
    lines.append("")
    lines.append("## Duration buckets (rows)")
    lines.append("")
    lines.extend(fmt_table(["bucket", "rows"], [[k, v] for k, v in agg["duration_buckets"].items()]))
    lines.append("")
    lines.append("## Confidence buckets (rows)")
    lines.append("")
    lines.extend(fmt_table(["bucket", "rows"], [[k, v] for k, v in agg["confidence_buckets"].items()]))
    lines.append("")
    lines.append("## Review sample")
    lines.append("")
    strata_counts = Counter(s["stratum"] for s in sample)
    lines.extend(fmt_table(["stratum", "rows in sample"], [[k, v] for k, v in sorted(strata_counts.items())]))
    lines.append("")
    lines.append(f"- Sample file: `audit_sample.jsonl` ({len(sample)} rows); review template: `audit_sample_review.csv`.")
    lines.append("")
    lines.append("## Flagged examples")
    lines.append("")
    examples = [r for r in manifest_rows if "arabic_script_present" in r["flags"]][:5]
    examples += [r for r in manifest_rows if "devanagari_present" in r["flags"]][:5]
    examples += [r for r in manifest_rows if "roman_urdu_suspect" in r["flags"]][:5]
    seen = set()
    for r in examples:
        if r["clip_id"] in seen:
            continue
        seen.add(r["clip_id"])
        lines.append(f"- `{r['clip_id']}` ({r['source_file']}, {r['duration_sec']} s, conf={r['confidence_score']}): "
                     f"{r['transcript'][:200]!r}")
    if not seen:
        lines.append("- None.")
    lines.append("")
    bench = stats.get("benchmark")
    if bench:
        lines.append("## US-benchmark-EngPk reference (optional, not part of corpus)")
        lines.append("")
        lines.append(
            f"- Root: `{bench['benchmark_root']}`; rows: {bench['rows']}; hours: {bench['hours']}; "
            f"speakers: {bench['speakers']}."
        )
        lines.append(
            f"- Rows with Latin: {bench['rows_with_latin']}; Arabic script: {bench['rows_with_arabic_script']}; "
            f"Devanagari: {bench['rows_with_devanagari']}; no letters: {bench['rows_without_letters']}."
        )
        lines.append(
            f"- Rows where ground_truth differs from Transcription: {bench['rows_ground_truth_differs_from_transcription']}; "
            f"ground_truth rows still containing Arabic script: {bench['rows_ground_truth_contains_arabic']}."
        )
        for ex in bench["arabic_script_examples"][:5]:
            lines.append(f"  - `{ex['clip_id']}`: Transcription={ex['transcription']!r} -> ground_truth={ex['ground_truth']!r}")
        lines.append("")
    lines.append("## Interpretation")
    lines.append("")
    lines.append(
        "- `include_candidate_english` means the row passed automatic transcript gates only. It still "
        "requires audio QC (16 kHz mono, silence trim, corrupt/clipped checks), cross-source dedup, and "
        "the stratified human/ASR/LLM review before it can enter the English domain at tier S."
    )
    lines.append(
        "- Any Arabic-script row is treated as `transliteration_suspect` and quarantined, never auto-included "
        "and never romanized into Roman Urdu."
    )
    lines.append(
        "- English-orthography rows must not be passed through the Roman-Urdu romanizer; they belong to the "
        "separate `pakistani_english` domain (or are excluded from a Roman-Urdu-only release)."
    )
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit ASLP-lab/UrduSpeech US-EngPk transcripts: script ratios, transliteration/mixed flags, manifest + stats + sample.",
    )
    parser.add_argument("--root", default=None, help="US-EngPk corpus root (default: /content/UrduSpeech/corpus/US-EngPk with fallbacks).")
    parser.add_argument("--out-dir", default=None, help="Output directory (default: /content/audit_us_engpk if /content exists, else ./audit_us_engpk_out).")
    parser.add_argument("--benchmark-root", default=None, help="Optional US-benchmark-EngPk root for reference stats (auto-detected if omitted).")
    parser.add_argument("--no-benchmark", action="store_true", help="Disable US-benchmark-EngPk reference stats.")
    parser.add_argument("--audio-check", choices=["auto", "on", "off"], default="auto",
                        help="Check audio presence under root (auto = on if any audio files are indexed).")
    parser.add_argument("--no-wav-headers", action="store_true", help="Skip reading WAV headers for duration cross-check.")
    parser.add_argument("--sample-size", type=int, default=150, help="Stratified review sample size (default 150).")
    parser.add_argument("--seed", type=int, default=20261220, help="Random seed for sampling (default 20261220).")
    parser.add_argument("--max-dur", type=float, default=28.0, help="Hard duration cap in seconds (default 28.0).")
    parser.add_argument("--min-dur", type=float, default=0.5, help="Minimum duration in seconds (default 0.5).")
    parser.add_argument("--min-conf", type=float, default=0.90, help="Minimum upstream Confidence_score (default 0.90).")
    parser.add_argument("--quiet", action="store_true", help="Only print the output paths and key totals.")
    return parser.parse_args(argv)


def default_out_dir() -> Path:
    if Path("/content").exists():
        return Path("/content/audit_us_engpk")
    return Path.cwd() / "audit_us_engpk_out"


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    root = resolve_root(args.root)
    if not root.exists():
        print(f"[audit_us_engpk] ERROR: corpus root not found: {root}", file=sys.stderr)
        print("[audit_us_engpk] Pass --root /content/UrduSpeech/corpus/US-EngPk (after the download finishes).", file=sys.stderr)
        return 2

    files = find_transcript_files(root)
    if not files:
        print(f"[audit_us_engpk] ERROR: no *_final_transcription.jsonl files found under {root}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir).expanduser() if args.out_dir else default_out_dir()
    out_dir.mkdir(parents=True, exist_ok=True)

    rows, file_meta, audio_stats = process_corpus(
        root=root,
        files=files,
        max_dur=args.max_dur,
        min_conf=args.min_conf,
        min_dur=args.min_dur,
        audio_mode=args.audio_check,
        read_wav_headers=not args.no_wav_headers,
    )
    agg = aggregate(rows)

    sample = build_sample(rows, args.sample_size, args.seed)

    bench = None
    if not args.no_benchmark:
        bench_root = find_benchmark_root(root, args.benchmark_root)
        if bench_root is not None:
            try:
                bench = benchmark_stats(bench_root)
            except Exception as exc:  # never fail the main audit on optional benchmark stats
                bench = {"error": f"{type(exc).__name__}: {exc}", "benchmark_root": str(bench_root)}

    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {
        "script_version": SCRIPT_VERSION,
        "generated_at_utc": now,
        "root": str(root),
        "out_dir": str(out_dir),
        "n_transcript_files": len(files),
        "transcript_files": file_meta,
        "n_bad_lines": sum(f["bad_lines"] for f in file_meta),
        "thresholds": {
            "max_dur_sec": args.max_dur,
            "min_dur_sec": args.min_dur,
            "min_confidence": args.min_conf,
        },
        "sample_size": args.sample_size,
        "seed": args.seed,
        "audio_check_mode": args.audio_check,
        "wav_headers_read": not args.no_wav_headers,
        "lexicons": {
            "strong_roman_urdu_tokens": len(STRONG_ROMAN_URDU),
            "ambiguous_roman_urdu_tokens": len(AMBIGUOUS_ROMAN_URDU),
            "loanword_tokens": len(LOANWORDS),
            "english_stopwords": len(ENGLISH_STOPWORDS),
        },
    }
    stats: Dict[str, Any] = {
        "meta": meta,
        "aggregate": agg,
        "audio": audio_stats,
        "sample": {
            "rows": len(sample),
            "strata": dict(sorted(Counter(s["stratum"] for s in sample).items())),
        },
        "benchmark": bench,
    }

    # 1) manifest
    manifest_path = out_dir / "audit_manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            clean = {k: v for k, v in r.items() if not k.startswith("_")}
            fh.write(json.dumps(clean, ensure_ascii=False, separators=(",", ":")) + "\n")

    # 2) stats
    stats_path = out_dir / "audit_stats.json"
    with stats_path.open("w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)

    # 3) report
    report_path = out_dir / "audit_report.md"
    report_path.write_text(build_report(stats, sample, rows), encoding="utf-8")

    # 4) sample + review CSV
    sample_path = out_dir / "audit_sample.jsonl"
    with sample_path.open("w", encoding="utf-8") as fh:
        for s in sample:
            fh.write(json.dumps(s, ensure_ascii=False, separators=(",", ":")) + "\n")
    csv_path = out_dir / "audit_sample_review.csv"
    write_review_csv(sample, csv_path)

    # 5) optional benchmark stats file
    bench_path = None
    if bench is not None and "error" not in bench:
        bench_path = out_dir / "benchmark_engpk_stats.json"
        with bench_path.open("w", encoding="utf-8") as fh:
            json.dump(bench, fh, ensure_ascii=False, indent=2)

    totals = agg["totals"]
    inc = agg["include_candidate_english"]
    flags = agg["flags"]
    if not args.quiet:
        print("=" * 78)
        print("US-EngPk transcript audit complete")
        print("=" * 78)
        print(f"root: {root}")
        print(f"files: {len(files)}  rows: {totals['rows']}  unique clips: {totals['unique_clips']}  "
              f"speakers: {totals['unique_speakers']}  hours: {totals['hours']}")
        print(f"letters: total={agg['letter_totals']['total_letters']}  latin={agg['letter_shares'].get('latin_letters')}  "
              f"arabic={agg['letter_shares'].get('arabic_letters')}  devanagari={agg['letter_shares'].get('devanagari_letters')}  "
              f"other={agg['letter_shares'].get('other_letters')}")
        print(f"rows with Arabic script: {flags.get('arabic_script_present', {}).get('rows', 0)}  "
              f"Devanagari: {flags.get('devanagari_present', {}).get('rows', 0)}  "
              f"Roman-Urdu suspect: {flags.get('roman_urdu_suspect', {}).get('rows', 0)}  "
              f"Roman-Urdu review: {flags.get('roman_urdu_review', {}).get('rows', 0)}")
        print(f"auto-pass candidate pool: {inc['rows']} rows / {inc['hours']} h / {inc['unique_clips']} clips / {inc['speakers']} speakers")
        print("-" * 78)
        print("decisions:")
        for k, v in agg["decisions"].items():
            print(f"  {k:36s} rows={v['rows']:5d}  hours={v['hours']:7.3f}  clips={v['unique_clips']:5d}  speakers={v['speakers']:4d}")
        print("-" * 78)
        print(f"audio check: enabled={audio_stats['audio_check_enabled']}  indexed={audio_stats['indexed_audio_files']}  "
              f"missing rows={audio_stats['rows_missing_audio']}  duration mismatches={audio_stats['rows_audio_duration_mismatch']}")
        if bench and "error" not in bench:
            print(f"benchmark US-benchmark-EngPk: rows={bench['rows']} hours={bench['hours']} "
                  f"arabic_rows={bench['rows_with_arabic_script']} ground_truth_stripped_rows="
                  f"{bench['rows_ground_truth_differs_from_transcription']}")
        print("-" * 78)
    print("outputs:")
    for p in [manifest_path, stats_path, report_path, sample_path, csv_path] + ([bench_path] if bench_path else []):
        print(f"  {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
