#!/usr/bin/env python3
"""
clean_us_cs.py - CPU-only cleaning for the UrduSpeech US-CS romanized manifest.

Reads data_backup/urduSpeech_roman.jsonl (16,021 rows; fields: audio, source_text,
text_roman, roman_raw, duration_s, speaker, category, clip, source, split) and writes
cleaned train/test manifests + a JSON summary. Standard library only; no GPU, no network.

Cleaning rules (dataset_build/BLUEPRINT.md, stages 2, 5, 6):
  R1 duration      keep duration_s <= --max-duration (default 28.0 s; hard cap for Whisper)
  R2 script        drop rows whose roman_raw OR text_roman contains any non-ASCII character
                   (Arabic, Devanagari, Cyrillic, CJK, Bengali, Latin-extended, ...).
                   NOTE: text_roman was produced by a lossy ASCII fold
                   (" ".join(re.sub(r"[^a-z0-9]", " ", roman_raw.lower()).split())), so
                   non-ASCII tokens vanish there and leave word fragments ("memوری" -> "mem");
                   roman_raw is therefore the primary check and the preferred text base.
  R3 short         drop rows with fewer than --min-words tokens (default 2 -> drops 1-word rows)
  R4 long          drop rows with >= --max-words tokens (default 200)
  R5 repetition    drop rows with a consecutive word run >= 4, OR a consecutive (non-overlapping)
                   bigram run >= 3, OR a consecutive (non-overlapping) trigram run >= 3
                   (e.g. "wah wah wah wah", "j h j h j h j h", "ishq lara ishq lara ishq lara")
  R6 numeric loop  drop rows with any >= 20-digit token, a constant-step numeric run >= 12
                   tokens, the same numeric token repeated >= 4 times in a row, or >= 50%
                   numeric tokens (with >= 8 tokens total)
  R7 length ratio  drop rows with roman_words / source_words < --min-ratio (0.5) or
                   > --max-ratio (2.0); source words exclude [bracket] / (paren) annotations
  R8 exact dedup   default ON (--exact-dedup on): within each split keep the first row (manifest
                   order) per evaluation-normalized text; drop train rows whose text equals a
                   kept clean test row's text. Test rows are never dropped for leaking train.
  R9 13-gram dedup optional helper (--ngram-dedup off|cross|within|all, default "cross"):
                   drop train rows sharing any 13-token shingle with a kept clean test row
                   ("cross"); "within"/"all" also greedily drop later train rows sharing a
                   shingle with an already-kept train row. Test rows are never dropped here.

Transcript normalization (preferred base = roman_raw, which still carries apostrophes):
  lowercase -> curly apostrophe to ASCII -> every char outside [a-z0-9' whitespace] becomes a
  space -> strip apostrophes at token edges -> restore split English contractions
  ("it s" -> "it's", "i m" -> "i'm", "don t" -> "don't", "ma am" -> "ma'am", ...) ->
  collapse whitespace.  text_eval = lowercase, apostrophes deleted, other non-[a-z0-9] -> space.

Usage (local):
  python clean_us_cs.py
  python clean_us_cs.py --input data_backup/urduSpeech_roman.jsonl --out-dir .
Usage (Colab):
  python clean_us_cs.py --input /content/urduSpeech_roman.jsonl --out-dir /content/clean_us_cs
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

VERSION = "1.0.0"
SCRIPT_NAME = "clean_us_cs.py"
SOURCE_DATASET = "UrduSpeech US-CS"
SOURCE_LICENSE = "CC-BY-4.0"
SPEAKER_NAMESPACE = "us_cs"
CLIP_NAMESPACE = "us_cs"

# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class CleanConfig:
    max_duration: float = 28.0
    min_words: int = 2
    max_words: int = 200
    min_ratio: float = 0.5
    max_ratio: float = 2.0
    exact_dedup: bool = True
    ngram_dedup: str = "cross"  # off | cross | within | all
    ngram: int = 13


# --------------------------------------------------------------------------------------
# Transcript normalization
# --------------------------------------------------------------------------------------

# Split forms produced by the lossy text_roman fold ("it's" -> "it s"), mapped back to
# ASCII-apostrophe forms. Only two-token patterns are needed; verified against the corpus.
_RESTORE_PAIRS: Dict[str, str] = {
    # pronoun / auxiliary + clitic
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
    # negations
    "ain t": "ain't", "aren t": "aren't", "can t": "can't", "couldn t": "couldn't",
    "didn t": "didn't", "doesn t": "doesn't", "don t": "don't", "hadn t": "hadn't",
    "hasn t": "hasn't", "haven t": "haven't", "isn t": "isn't", "mightn t": "mightn't",
    "mustn t": "mustn't", "needn t": "needn't", "shan t": "shan't", "shouldn t": "shouldn't",
    "wasn t": "wasn't", "weren t": "weren't", "won t": "won't", "wouldn t": "wouldn't",
    # modal + have
    "would ve": "would've", "could ve": "could've", "should ve": "should've",
    "must ve": "must've", "might ve": "might've",
    # indefinites + 's (possessive or contraction; both take an apostrophe)
    "everyone s": "everyone's", "everybody s": "everybody's", "someone s": "someone's",
    "somebody s": "somebody's", "anyone s": "anyone's", "anybody s": "anybody's",
    "nobody s": "nobody's",
    # special forms
    "ma am": "ma'am", "o clock": "o'clock", "y all": "y'all",
}

_NON_ALNUM_KEEP_APOS = re.compile(r"[^a-z0-9'\s]")
_NON_ALNUM = re.compile(r"[^a-z0-9\s]")


def normalize_transcript(text: str) -> Tuple[str, int]:
    """Normalize a romanized transcript; return (clean_text, split_pairs_restored).

    Keeps ASCII apostrophes inside words (English contractions/possessives), removes all
    other punctuation, lowercases, and restores split contractions listed in _RESTORE_PAIRS.
    """
    s = text.lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'")
    s = _NON_ALNUM_KEEP_APOS.sub(" ", s)
    toks: List[str] = []
    for t in s.split():
        t = t.strip("'")
        if t:
            toks.append(t)
    out: List[str] = []
    restored = 0
    i = 0
    n = len(toks)
    while i < n:
        if i + 1 < n:
            pair = toks[i] + " " + toks[i + 1]
            repl = _RESTORE_PAIRS.get(pair)
            if repl is not None:
                out.append(repl)
                restored += 1
                i += 2
                continue
        out.append(toks[i])
        i += 1
    return " ".join(out), restored


def eval_normalize(text: str) -> str:
    """WER-style evaluation normal form: lowercase, apostrophes deleted, other non-alnum -> space."""
    s = text.lower().replace("'", "")
    s = _NON_ALNUM.sub(" ", s)
    return " ".join(s.split())


_BRACKET_RE = re.compile(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}")
_SOURCE_WORDCHAR_RE = re.compile(r"[\w\u0600-\u06ff]", re.UNICODE)


def source_word_count(source_text: str) -> int:
    """Count source-script words, excluding [bracket] / (paren) / {brace} annotations."""
    s = _BRACKET_RE.sub(" ", source_text or "")
    return sum(1 for t in s.split() if _SOURCE_WORDCHAR_RE.search(t))


# --------------------------------------------------------------------------------------
# Degeneration / QC measures
# --------------------------------------------------------------------------------------


def non_ascii_chars(text: str) -> List[str]:
    return sorted({ch for ch in (text or "") if ord(ch) > 127})


def max_word_run(tokens: Sequence[str]) -> Tuple[int, str]:
    """Longest run of the same token repeated consecutively."""
    if not tokens:
        return 0, ""
    best, best_tok, cur = 1, tokens[0], 1
    for a, b in zip(tokens, tokens[1:]):
        if a == b:
            cur += 1
            if cur > best:
                best, best_tok = cur, b
        else:
            cur = 1
    return best, best_tok


def max_consecutive_ngram(tokens: Sequence[str], n: int) -> Tuple[int, Tuple[str, ...]]:
    """Max number of consecutive NON-OVERLAPPING repeats of any n-gram.

    'j h j h j h'      -> (3, ('j', 'h'))
    'a a a a' (n=2)    -> (2, ('a', 'a'))
    'ishq lara' x3     -> (3, ('ishq', 'lara')) for n=2 and n=3 alike
    """
    m = len(tokens)
    if m < n:
        return 0, ()
    best_count, best_gram = 1, tuple(tokens[:n])
    for i in range(0, m - n + 1):
        g = tuple(tokens[i:i + n])
        c = 1
        j = i + n
        while j + n <= m and tuple(tokens[j:j + n]) == g:
            c += 1
            j += n
        if c > best_count:
            best_count, best_gram = c, g
    return best_count, best_gram


def numeric_stats(tokens: Sequence[str]) -> Dict[str, Any]:
    """Digit-token statistics and numeric-loop indicators on whitespace tokens."""
    n = len(tokens)
    digit_tokens = [t for t in tokens if t.isdigit()]
    nd = len(digit_tokens)
    max_digit_len = max((len(t) for t in digit_tokens), default=0)

    # consecutive identical numeric tokens
    same_best, same_tok = 0, None
    prev = None
    run = 0
    for t in tokens:
        if t.isdigit():
            if t == prev:
                run += 1
            else:
                run, prev = 1, t
            if run > same_best:
                same_best, same_tok = run, t
        else:
            prev, run = None, 0

    # consecutive numeric tokens with a constant non-zero difference (<= 8 digits each)
    arith_best, arith_step, arith_first = 1, None, None
    i = 0
    while i < n - 1:
        a, b = tokens[i], tokens[i + 1]
        if a.isdigit() and b.isdigit() and len(a) <= 8 and len(b) <= 8:
            d = int(b) - int(a)
            if d != 0:
                j = i + 1
                while (
                    j + 1 < n
                    and tokens[j + 1].isdigit()
                    and len(tokens[j + 1]) <= 8
                    and int(tokens[j + 1]) - int(tokens[j]) == d
                ):
                    j += 1
                length = j - i + 1
                if length > arith_best:
                    arith_best, arith_step, arith_first = length, d, a
                i = j
                continue
        i += 1

    digit_share = (nd / n) if n else 0.0
    giant_digit = max_digit_len >= 20
    long_digit = 8 <= max_digit_len < 20
    hard_loop = bool(
        giant_digit
        or same_best >= 4
        or arith_best >= 12
        or (nd >= 8 and digit_share >= 0.5)
    )
    soft = bool(
        (not hard_loop)
        and (
            long_digit
            or same_best == 3
            or 5 <= arith_best < 12
            or (nd >= 5 and digit_share >= 0.3)
        )
    )
    return {
        "digit_tokens": nd,
        "digit_share": digit_share,
        "max_digit_len": max_digit_len,
        "giant_digit": giant_digit,
        "long_digit": long_digit,
        "same_num_run": same_best,
        "same_num_token": same_tok,
        "arith_run": arith_best,
        "arith_step": arith_step,
        "arith_first": arith_first,
        "hard_loop": hard_loop,
        "soft_loop": soft,
    }


def analyze_row_text(roman_raw: str, text_roman: str, source_text: str, cfg: CleanConfig) -> Dict[str, Any]:
    """Compute all text-level measures and hard/soft flags (duration is added separately)."""
    toks = (text_roman or "").split()
    n = len(toks)
    wr, wr_tok = max_word_run(toks)
    bg, bg_gram = max_consecutive_ngram(toks, 2)
    tg, tg_gram = max_consecutive_ngram(toks, 3)
    num = numeric_stats(toks)
    sw = source_word_count(source_text)
    ratio = (n / sw) if sw > 0 else None

    hard: List[str] = []
    soft: List[str] = []

    na_raw = non_ascii_chars(roman_raw)
    na_txt = non_ascii_chars(text_roman)
    if na_raw or na_txt:
        hard.append("non_ascii_script")

    if n < cfg.min_words:
        hard.append("short_lt_min_words")
    elif n <= 3:
        soft.append("short_le_3_words")

    if n >= cfg.max_words:
        hard.append("long_ge_max_words")
    elif n >= 150:
        soft.append("long_ge_150_words")

    if wr >= 4 or bg >= 3 or tg >= 3:
        hard.append("repetition_loop")
    elif wr == 3:
        soft.append("word_run_3")

    if num["hard_loop"]:
        hard.append("numeric_loop")
    elif num["soft_loop"]:
        soft.append("numeric_run_soft")

    if ratio is None or ratio < cfg.min_ratio or ratio > cfg.max_ratio:
        hard.append("length_ratio_outlier")
    elif ratio < 0.6:
        soft.append("ratio_borderline_low")
    elif ratio > 1.5:
        soft.append("ratio_borderline_high")

    return {
        "words": n,
        "source_words": sw,
        "ratio": ratio,
        "non_ascii_raw": na_raw,
        "non_ascii_text": na_txt,
        "max_word_run": wr,
        "max_word_run_token": wr_tok,
        "max_bigram_run": bg,
        "max_bigram": list(bg_gram),
        "max_trigram_run": tg,
        "max_trigram": list(tg_gram),
        "numeric": num,
        "hard": hard,
        "soft": soft,
    }


def row_hard_flags(row: Dict[str, Any], text_info: Dict[str, Any], cfg: CleanConfig) -> List[str]:
    """Hard flags in precedence order (duration first)."""
    flags: List[str] = []
    dur = float(row.get("duration_s", 0.0))
    if dur > cfg.max_duration:
        flags.append("duration_over_cap")
    flags.extend(text_info["hard"])
    return flags


# --------------------------------------------------------------------------------------
# Content dedup helpers
# --------------------------------------------------------------------------------------


def shingles(text_eval: str, n: int = 13) -> Set[Tuple[str, ...]]:
    """Word n-gram shingles on an evaluation-normalized text.

    Texts shorter than n tokens yield a single whole-text shingle (so only identical short
    texts match; exact dedup already handles those).
    """
    toks = text_eval.split()
    if not toks:
        return set()
    if len(toks) < n:
        return {tuple(toks)}
    return {tuple(toks[i:i + n]) for i in range(len(toks) - n + 1)}


def build_shingle_index(rows: Sequence[Dict[str, Any]], n: int) -> Dict[Tuple[str, ...], int]:
    index: Dict[Tuple[str, ...], int] = {}
    for i, r in enumerate(rows):
        for s in shingles(r["text_eval"], n):
            index.setdefault(s, i)
    return index


def rows_sharing_shingles(
    rows: Sequence[Dict[str, Any]], other_index: Dict[Tuple[str, ...], int], n: int
) -> Set[int]:
    """Indices (into rows) of rows sharing >= 1 n-shingle with other_index."""
    hit: Set[int] = set()
    for i, r in enumerate(rows):
        for s in shingles(r["text_eval"], n):
            if s in other_index:
                hit.add(i)
                break
    return hit


# --------------------------------------------------------------------------------------
# Record construction + full pipeline
# --------------------------------------------------------------------------------------


def build_clean_record(row: Dict[str, Any], info: Dict[str, Any], cfg: CleanConfig) -> Dict[str, Any]:
    raw = row.get("roman_raw") or ""
    base = raw if raw.strip() else (row.get("text_roman") or "")
    text, restored = normalize_transcript(base)
    clip = row.get("clip", "")
    stem = clip[:-4] if clip.lower().endswith(".wav") else clip
    rec = dict(row)  # keep all original fields verbatim for provenance
    rec.update(
        {
            "clip_id": f"{CLIP_NAMESPACE}:{stem}",
            "speaker_id": f"{SPEAKER_NAMESPACE}:{row.get('speaker', '')}",
            "source_dataset": SOURCE_DATASET,
            "source_license": SOURCE_LICENSE,
            "text": text,
            "text_eval": eval_normalize(text),
            "qc_flags": list(info["soft"]),
            "qc": {
                "words": info["words"],
                "source_words": info["source_words"],
                "length_ratio": round(info["ratio"], 4) if info["ratio"] is not None else None,
                "text_base": "roman_raw" if raw.strip() else "text_roman",
                "apostrophes": text.count("'"),
                "split_pairs_restored": restored,
                "digit_tokens": info["numeric"]["digit_tokens"],
                "max_word_run": info["max_word_run"],
                "max_bigram_run": info["max_bigram_run"],
                "max_trigram_run": info["max_trigram_run"],
            },
            "clean_version": VERSION,
        }
    )
    return rec


def _hr(rows: Iterable[Dict[str, Any]]) -> float:
    return sum(float(r["duration_s"]) for r in rows) / 3600.0


def _counts(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    return {"rows": len(rows), "hours": round(_hr(rows), 4)}


def clean_rows(
    rows: Sequence[Dict[str, Any]],
    cfg: CleanConfig,
    text_infos: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run the full cleaning pipeline.

    Returns a dict with keys: train (list), test (list), dropped (list), summary (dict).
    `text_infos` may carry precomputed analyze_row_text() results (same row order and same
    word/length thresholds) to avoid recomputation across dedup scenarios.
    """
    if cfg.ngram_dedup not in ("off", "cross", "within", "all"):
        raise ValueError(f"invalid ngram_dedup mode: {cfg.ngram_dedup!r}")

    # ---- 1. per-row hard filters ----
    survivors: List[Tuple[int, Dict[str, Any], Dict[str, Any]]] = []
    dropped: List[Dict[str, Any]] = []
    independent: Dict[str, Dict[str, Any]] = collections.OrderedDict()
    independent_rows: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)

    for idx, r in enumerate(rows):
        if text_infos is not None:
            info = text_infos[idx]
        else:
            info = analyze_row_text(r.get("roman_raw") or "", r.get("text_roman") or "", r.get("source_text") or "", cfg)
        flags = row_hard_flags(r, info, cfg)
        for f in flags:
            independent_rows[f].append(r)
        if flags:
            dropped.append(
                {
                    "index": idx,
                    "clip": r.get("clip"),
                    "clip_id": f"{CLIP_NAMESPACE}:{(r.get('clip') or '')[:-4] if (r.get('clip') or '').lower().endswith('.wav') else r.get('clip')}",
                    "split": r.get("split"),
                    "category": r.get("category"),
                    "duration_s": r.get("duration_s"),
                    "reasons": flags,
                }
            )
        else:
            survivors.append((idx, r, info))

    for f, rs in independent_rows.items():
        independent[f] = _counts(rs)

    # primary reason attribution (first flag in precedence order)
    primary: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for d in dropped:
        primary[d["reasons"][0]].append(d)

    # ---- 2. build clean records ----
    train: List[Dict[str, Any]] = []
    test: List[Dict[str, Any]] = []
    for idx, r, info in survivors:
        rec = build_clean_record(r, info, cfg)
        if rec["split"] == "train":
            train.append(rec)
        elif rec["split"] == "test":
            test.append(rec)
        else:
            raise ValueError(f"unexpected split {rec['split']!r} for clip {rec.get('clip')!r}")

    passed_counts = {"train": _counts(train), "test": _counts(test)}
    passed_counts["total"] = _counts(train + test)

    # ---- 3. exact dedup ----
    exact = {
        "enabled": bool(cfg.exact_dedup),
        "within_train": {"rows": 0, "hours": 0.0},
        "within_test": {"rows": 0, "hours": 0.0},
        "cross_split_train": {"rows": 0, "hours": 0.0},
        "train_rows_with_text_in_raw_test": 0,
        "test_rows_with_text_in_raw_train": 0,
    }
    # diagnostics on the raw (pre-dedup) exact-text cross-split overlap
    raw_test_texts = {r["text_eval"] for r in test}
    raw_train_texts = {r["text_eval"] for r in train}
    exact["train_rows_with_text_in_raw_test"] = sum(1 for r in train if r["text_eval"] in raw_test_texts)
    exact["test_rows_with_text_in_raw_train"] = sum(1 for r in test if r["text_eval"] in raw_train_texts)

    if cfg.exact_dedup:
        # within test: keep first
        seen: Set[str] = set()
        test_kept: List[Dict[str, Any]] = []
        wt: List[Dict[str, Any]] = []
        for rec in test:
            if rec["text_eval"] in seen:
                wt.append(rec)
            else:
                seen.add(rec["text_eval"])
                test_kept.append(rec)
        exact["within_test"] = _counts(wt)
        test = test_kept

        # within train: keep first
        seen = set()
        train_kept: List[Dict[str, Any]] = []
        wtr: List[Dict[str, Any]] = []
        for rec in train:
            if rec["text_eval"] in seen:
                wtr.append(rec)
            else:
                seen.add(rec["text_eval"])
                train_kept.append(rec)
        exact["within_train"] = _counts(wtr)
        train = train_kept

        # cross-split: drop train rows whose text equals a kept clean test row's text
        test_texts = {r["text_eval"] for r in test}
        ct = [r for r in train if r["text_eval"] in test_texts]
        train = [r for r in train if r["text_eval"] not in test_texts]
        exact["cross_split_train"] = _counts(ct)

    # ---- 4. content 13-gram dedup ----
    n = cfg.ngram
    # diagnostics before any n-gram dedup
    test_index = build_shingle_index(test, n)
    train_leak_before = rows_sharing_shingles(train, test_index, n)
    ngram_summary: Dict[str, Any] = {
        "enabled": cfg.ngram_dedup != "off",
        "mode": cfg.ngram_dedup,
        "n": n,
        "test_rows_sharing_ngram_with_train_before": len(rows_sharing_shingles(test, build_shingle_index(train, n), n)),
        "train_rows_sharing_ngram_with_test_before": len(train_leak_before),
        "train_rows_sharing_ngram_with_test_before_hours": round(_hr([train[i] for i in train_leak_before]), 4),
        "cross_split_train_removed": {"rows": 0, "hours": 0.0},
        "within_train_removed": {"rows": 0, "hours": 0.0},
    }

    if cfg.ngram_dedup in ("cross", "all"):
        leak_idx = rows_sharing_shingles(train, build_shingle_index(test, n), n)
        removed = [train[i] for i in leak_idx]
        train = [r for i, r in enumerate(train) if i not in leak_idx]
        ngram_summary["cross_split_train_removed"] = _counts(removed)

    if cfg.ngram_dedup in ("within", "all"):
        kept_shingles: Set[Tuple[str, ...]] = set()
        train_kept = []
        removed = []
        for r in train:
            sh = shingles(r["text_eval"], n)
            if sh & kept_shingles:
                removed.append(r)
            else:
                kept_shingles |= sh
                train_kept.append(r)
        train = train_kept
        ngram_summary["within_train_removed"] = _counts(removed)

    # diagnostics after dedup
    test_index = build_shingle_index(test, n)
    ngram_summary["train_rows_sharing_ngram_with_test_after"] = len(rows_sharing_shingles(train, test_index, n))
    ngram_summary["test_rows_sharing_ngram_with_train_after"] = len(rows_sharing_shingles(test, build_shingle_index(train, n), n))
    # test-test overlap (informational; test is never dropped for this)
    tcnt: Dict[Tuple[str, ...], int] = collections.Counter()
    for r in test:
        for s in shingles(r["text_eval"], n):
            tcnt[s] += 1
    ngram_summary["test_rows_sharing_ngram_with_another_test_row"] = sum(
        1 for r in test if any(tcnt[s] > 1 for s in shingles(r["text_eval"], n))
    )

    # ---- 5. final summaries ----
    def by_cat(rs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        cats = sorted({r["category"] for r in rs})
        for c in cats:
            sub = [r for r in rs if r["category"] == c]
            out[c] = _counts(sub)
        return out

    def speakers(rs: Sequence[Dict[str, Any]]) -> int:
        return len({r["speaker_id"] for r in rs})

    soft_counter: Dict[str, int] = collections.Counter()
    for r in train + test:
        for f in r["qc_flags"]:
            soft_counter[f] += 1

    final = {
        "train": {**_counts(train), "speakers": speakers(train), "by_category": by_cat(train)},
        "test": {**_counts(test), "speakers": speakers(test), "by_category": by_cat(test)},
        "total": {**_counts(train + test), "speakers": speakers(train + test)},
        "speaker_overlap_train_test": len({r["speaker_id"] for r in train} & {r["speaker_id"] for r in test}),
        "qc_flags_retained": dict(sorted(soft_counter.items())),
    }

    summary: Dict[str, Any] = {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "options": dataclasses.asdict(cfg),
        "input": {"rows": len(rows), "hours": round(_hr(rows), 4), "by_split": {}},
        "hard_filter": {
            "flags_independent": independent,
            "drops_primary": {k: _counts(v) for k, v in primary.items()},
            "dropped_total": _counts(dropped),
            "passed": passed_counts,
        },
        "exact_dedup": exact,
        "ngram_dedup": ngram_summary,
        "final": final,
    }
    for sp in ("train", "test"):
        sub = [r for r in rows if r.get("split") == sp]
        summary["input"]["by_split"][sp] = _counts(sub)

    return {"train": train, "test": test, "dropped": dropped, "summary": summary}


# --------------------------------------------------------------------------------------
# I/O helpers
# --------------------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def default_root() -> Path:
    # dataset_build/sources/urdu_speech_us_cs/clean_us_cs.py -> repo root
    return Path(__file__).resolve().parents[3]


def format_summary_text(s: Dict[str, Any]) -> str:
    L: List[str] = []
    add = L.append
    inp = s["input"]
    add(f"clean_us_cs.py v{s['version']} - input {inp['rows']} rows / {inp['hours']:.3f} h")
    for sp in ("train", "test"):
        c = inp["by_split"][sp]
        add(f"  input {sp:<5}: {c['rows']:>6} rows / {c['hours']:.3f} h")
    add("Hard filters (independent rows; rows can violate several):")
    for k, v in s["hard_filter"]["flags_independent"].items():
        add(f"  {k:<24} {v['rows']:>6} rows / {v['hours']:.3f} h")
    add("Drops attributed to first matching rule:")
    for k, v in s["hard_filter"]["drops_primary"].items():
        add(f"  {k:<24} {v['rows']:>6} rows / {v['hours']:.3f} h")
    dt = s["hard_filter"]["dropped_total"]
    ps = s["hard_filter"]["passed"]
    add(f"  {'DROPPED':<24} {dt['rows']:>6} rows / {dt['hours']:.3f} h")
    add(f"  {'PASSED':<24} {ps['total']['rows']:>6} rows / {ps['total']['hours']:.3f} h")
    ex = s["exact_dedup"]
    add(f"Exact dedup ({'on' if ex['enabled'] else 'off'}): within-train -{ex['within_train']['rows']} rows, "
        f"within-test -{ex['within_test']['rows']} rows, cross-split train -{ex['cross_split_train']['rows']} rows")
    ng = s["ngram_dedup"]
    add(f"N-gram dedup ({ng['mode']}, n={ng['n']}): cross-split train -{ng['cross_split_train_removed']['rows']} rows / "
        f"{ng['cross_split_train_removed']['hours']:.3f} h, within-train -{ng['within_train_removed']['rows']} rows")
    add(f"  residual 13-gram train<->test overlap: {ng['train_rows_sharing_ngram_with_test_after']} train rows, "
        f"{ng['test_rows_sharing_ngram_with_train_after']} test rows")
    fin = s["final"]
    for sp in ("train", "test"):
        c = fin[sp]
        add(f"  FINAL {sp:<5}: {c['rows']:>6} rows / {c['hours']:.3f} h / {c['speakers']} speakers")
    add(f"  FINAL total: {fin['total']['rows']} rows / {fin['total']['hours']:.3f} h / {fin['total']['speakers']} speakers "
        f"(speaker overlap train/test: {fin['speaker_overlap_train_test']})")
    return "\n".join(L)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    root = default_root()
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description="Clean UrduSpeech US-CS romanized manifest (CPU only).")
    p.add_argument("--input", type=Path, default=root / "data_backup" / "urduSpeech_roman.jsonl",
                   help="input manifest JSONL (default: data_backup/urduSpeech_roman.jsonl)")
    p.add_argument("--out-dir", type=Path, default=here, help="output directory (default: this folder)")
    p.add_argument("--train-out", type=Path, default=None, help="override cleaned train JSONL path")
    p.add_argument("--test-out", type=Path, default=None, help="override cleaned test JSONL path")
    p.add_argument("--summary-out", type=Path, default=None, help="override summary JSON path")
    p.add_argument("--dropped-out", type=Path, default=None, help="dropped rows JSONL path ('none' to disable)")
    p.add_argument("--max-duration", type=float, default=28.0, help="hard duration cap in seconds (keep <= cap)")
    p.add_argument("--min-words", type=int, default=2, help="drop rows with fewer words")
    p.add_argument("--max-words", type=int, default=200, help="drop rows with >= this many words")
    p.add_argument("--min-ratio", type=float, default=0.5, help="min roman_words / source_words")
    p.add_argument("--max-ratio", type=float, default=2.0, help="max roman_words / source_words")
    p.add_argument("--exact-dedup", choices=["on", "off"], default="on",
                   help="exact-text dedup within splits + cross-split train-leak removal (default on)")
    p.add_argument("--ngram-dedup", choices=["off", "cross", "within", "all"], default="cross",
                   help="content n-gram dedup helper: off | cross (train vs test) | within (also within train) | all")
    p.add_argument("--ngram", type=int, default=13, help="shingle size in words (default 13)")
    p.add_argument("--quiet", action="store_true", help="suppress human-readable summary on stdout")
    return p.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    in_path: Path = args.input
    if not in_path.exists():
        print(f"ERROR: input not found: {in_path}", file=sys.stderr)
        return 2
    out_dir: Path = args.out_dir
    train_out: Path = args.train_out or (out_dir / "cleaned_train.jsonl")
    test_out: Path = args.test_out or (out_dir / "cleaned_test.jsonl")
    summary_out: Path = args.summary_out or (out_dir / "clean_summary.json")
    if args.dropped_out is None:
        dropped_out: Optional[Path] = out_dir / "cleaned_dropped.jsonl"
    elif str(args.dropped_out).lower() == "none":
        dropped_out = None
    else:
        dropped_out = args.dropped_out

    cfg = CleanConfig(
        max_duration=args.max_duration,
        min_words=args.min_words,
        max_words=args.max_words,
        min_ratio=args.min_ratio,
        max_ratio=args.max_ratio,
        exact_dedup=(args.exact_dedup == "on"),
        ngram_dedup=args.ngram_dedup,
        ngram=args.ngram,
    )

    rows = load_jsonl(in_path)
    result = clean_rows(rows, cfg)
    summary = result["summary"]

    n_train = write_jsonl(train_out, result["train"])
    n_test = write_jsonl(test_out, result["test"])
    dropped_rows: Optional[int] = None
    if dropped_out is not None:
        dropped_rows = write_jsonl(dropped_out, result["dropped"])

    summary["generated_utc"] = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    summary["input"].update({"path": str(in_path), "sha256": sha256_file(in_path)})
    summary["outputs"] = {
        "train": {"path": str(train_out), "rows": n_train, "sha256": sha256_file(train_out)},
        "test": {"path": str(test_out), "rows": n_test, "sha256": sha256_file(test_out)},
    }
    if dropped_out is not None:
        summary["outputs"]["dropped"] = {"path": str(dropped_out), "rows": dropped_rows, "sha256": sha256_file(dropped_out)}

    summary_out.parent.mkdir(parents=True, exist_ok=True)
    with open(summary_out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")

    if not args.quiet:
        print(format_summary_text(summary))
        print(f"Wrote {train_out} ({n_train} rows), {test_out} ({n_test} rows), {summary_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
