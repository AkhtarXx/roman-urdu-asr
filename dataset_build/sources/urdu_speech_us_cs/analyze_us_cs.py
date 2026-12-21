#!/usr/bin/env python3
"""
analyze_us_cs.py - WP-CS analysis of data_backup/urduSpeech_roman.jsonl.

Writes report.json + report.md into this folder (dataset_build/sources/urdu_speech_us_cs/).
Read-only on data_backup/. Standard library only; CPU only; no network.

Usage:
  python analyze_us_cs.py
  python analyze_us_cs.py --input /content/urduSpeech_roman.jsonl --benchmark /content/benchmark_urduSpeech_test.jsonl
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import hashlib
import json
import math
import re
import statistics
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import clean_us_cs as C  # noqa: E402

DEFAULT_INPUT = ROOT / "data_backup" / "urduSpeech_roman.jsonl"
DEFAULT_BENCH = ROOT / "data_backup" / "benchmark_urduSpeech_test.jsonl"

ENG_NUMBER_WORDS = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety",
    "hundred", "thousand", "million", "billion", "lakh", "lac", "crore", "dozen", "half", "quarter",
]
URDU_NUMBER_WORDS = [
    "ek", "do", "teen", "char", "chaar", "panch", "paanch", "chhe", "che", "cheh", "chhay",
    "saat", "aath", "nau", "das", "gyarah", "barah", "terah", "chaudah", "pandrah", "solah",
    "satrah", "atharah", "unnees", "bees", "pachees", "pachas", "pachaas", "sattar", "assi",
    "nabbe", "sau", "hazar", "hazaar", "lakh", "crore",
]
# ek/do dominate Urdu numeral hits but are ambiguous (indefinite article "ek", English verb "do").
AMBIGUOUS_URDU_NUMERALS = {"ek", "do", "char", "sau", "lakh", "crore"}

APOSTROPHE_FRAGMENTS = ("s", "t", "m", "re", "ve", "ll", "d")


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def hrs(rows_or_durs: Iterable[Any]) -> float:
    total = 0.0
    for x in rows_or_durs:
        total += float(x["duration_s"]) if isinstance(x, dict) else float(x)
    return total / 3600.0


def rc(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    return {"rows": len(rows), "hours": round(hrs(rows), 4)}


def quantile(sorted_vals: Sequence[float], p: float) -> Optional[float]:
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p
    f, c = math.floor(k), math.ceil(k)
    if f == c:
        return float(sorted_vals[f])
    return float(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f))


def describe(vals: Sequence[float], digits: int = 4) -> Dict[str, Any]:
    s = sorted(float(v) for v in vals)
    if not s:
        return {}
    r = lambda x: round(x, digits) if x is not None else None
    return {
        "n": len(s),
        "min": r(s[0]),
        "p1": r(quantile(s, 0.01)),
        "p5": r(quantile(s, 0.05)),
        "p10": r(quantile(s, 0.10)),
        "p25": r(quantile(s, 0.25)),
        "median": r(quantile(s, 0.50)),
        "mean": r(statistics.fmean(s)),
        "p75": r(quantile(s, 0.75)),
        "p90": r(quantile(s, 0.90)),
        "p95": r(quantile(s, 0.95)),
        "p99": r(quantile(s, 0.99)),
        "max": r(s[-1]),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pct(n: float, d: float, digits: int = 2) -> float:
    return round(100.0 * n / d, digits) if d else 0.0


def script_bucket(ch: str) -> str:
    try:
        name = unicodedata.name(ch)
    except ValueError:
        return "UNNAMED"
    head = name.split()[0]
    mapping = {
        "LATIN": "Latin (extended)",
        "ARABIC": "Arabic",
        "DEVANAGARI": "Devanagari",
        "CYRILLIC": "Cyrillic",
        "CJK": "CJK",
        "BENGALI": "Bengali",
    }
    return mapping.get(head, head.title())


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def md_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    def fmt(x: Any) -> str:
        if isinstance(x, float):
            return f"{x:,.3f}" if abs(x) < 1e6 else f"{x:,.0f}"
        if isinstance(x, int):
            return f"{x:,}"
        return str(x)
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(fmt(x) for x in r) + " |")
    return "\n".join(out)


def excerpt(s: str, n: int = 110) -> str:
    s = s.replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


# --------------------------------------------------------------------------------------
# Main analysis
# --------------------------------------------------------------------------------------


def analyze(rows: List[Dict[str, Any]], bench: List[Dict[str, Any]], in_path: Path, bench_path: Path) -> Dict[str, Any]:
    N = len(rows)
    total_hours = hrs(rows)
    cfg = C.CleanConfig()
    report: Dict[str, Any] = {}

    # ---------------- per-row text info (shared across sections) ----------------
    infos: List[Dict[str, Any]] = []
    for r in rows:
        info = C.analyze_row_text(r.get("roman_raw") or "", r.get("text_roman") or "", r.get("source_text") or "", cfg)
        info["duration_flag"] = float(r["duration_s"]) > cfg.max_duration
        infos.append(info)

    # ---------------- meta ----------------
    report["meta"] = {
        "title": "WP-CS UrduSpeech US-CS romanized manifest analysis",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": "analyze_us_cs.py",
        "input": {
            "path": str(in_path),
            "bytes": in_path.stat().st_size,
            "sha256": sha256_file(in_path),
            "rows": N,
            "hours": round(total_hours, 4),
            "columns": list(rows[0].keys()),
            "source": sorted({r["source"] for r in rows}),
        },
        "benchmark": {
            "path": str(bench_path),
            "bytes": bench_path.stat().st_size,
            "sha256": sha256_file(bench_path),
            "rows": len(bench),
            "hours": round(hrs(bench), 4),
            "columns": list(bench[0].keys()),
        },
        "definitions": {
            "hours": "sum(duration_s)/3600",
            "quantiles": "linear interpolation between order statistics (numpy default)",
            "words": "whitespace tokens of text_roman (ASCII [a-z0-9 ] form)",
            "source_words": "whitespace tokens of source_text after removing [..]/(..)/{..} annotations, requiring a word character",
            "length_ratio": "words(text_roman) / source_words(source_text)",
            "word_run": "longest run of the identical consecutive token",
            "ngram_run": "max count of consecutive NON-OVERLAPPING repeats of any n-gram",
            "13gram": "13-token shingles over text_roman (raw) or text_eval (cleaned); texts shorter than 13 tokens give one whole-text shingle",
            "text_roman_transform": "verified for all 16,021 rows: ' '.join(re.sub(r'[^a-z0-9]', ' ', roman_raw.lower()).split())",
        },
    }

    # ---------------- by split ----------------
    by_split: Dict[str, Any] = {}
    for sp in ("train", "test"):
        sub = [r for r in rows if r["split"] == sp]
        d = describe([r["duration_s"] for r in sub], 3)
        spk = collections.Counter(r["speaker"] for r in sub)
        by_split[sp] = {
            "rows": len(sub),
            "hours": round(hrs(sub), 4),
            "share_rows_pct": pct(len(sub), N),
            "share_hours_pct": pct(hrs(sub), total_hours),
            "speakers": len(spk),
            "clips_per_speaker_max": max(spk.values()),
            "duration_min": d["min"],
            "duration_median": d["median"],
            "duration_p90": d["p90"],
            "duration_max": d["max"],
            "gt_28s_rows": sum(1 for r in sub if r["duration_s"] > 28.0),
            "gt_28s_hours": round(hrs([r for r in sub if r["duration_s"] > 28.0]), 4),
            "gt_30s_rows": sum(1 for r in sub if r["duration_s"] > 30.0),
            "gt_30s_hours": round(hrs([r for r in sub if r["duration_s"] > 30.0]), 4),
        }
    d_all = describe(durs_all := [r["duration_s"] for r in rows], 3)
    by_split["total"] = {
        "rows": N,
        "hours": round(total_hours, 4),
        "share_rows_pct": 100.0,
        "share_hours_pct": 100.0,
        "speakers": len({r["speaker"] for r in rows}),
        "clips_per_speaker_max": max(collections.Counter(r["speaker"] for r in rows).values()),
        "duration_min": d_all["min"],
        "duration_median": d_all["median"],
        "duration_p90": d_all["p90"],
        "duration_max": d_all["max"],
        "gt_28s_rows": by_split["train"]["gt_28s_rows"] + by_split["test"]["gt_28s_rows"],
        "gt_28s_hours": round(by_split["train"]["gt_28s_hours"] + by_split["test"]["gt_28s_hours"], 4),
        "gt_30s_rows": by_split["train"]["gt_30s_rows"] + by_split["test"]["gt_30s_rows"],
        "gt_30s_hours": round(by_split["train"]["gt_30s_hours"] + by_split["test"]["gt_30s_hours"], 4),
    }
    report["by_split"] = by_split

    # ---------------- by category / split x category ----------------
    cats = sorted({r["category"] for r in rows}, key=lambda c: -hrs([r for r in rows if r["category"] == c]))
    by_category: List[Dict[str, Any]] = []
    by_split_category: List[Dict[str, Any]] = []
    for cat in cats:
        sub = [r for r in rows if r["category"] == cat]
        tr = [r for r in sub if r["split"] == "train"]
        te = [r for r in sub if r["split"] == "test"]
        d = describe([r["duration_s"] for r in sub], 3)
        by_category.append({
            "category": cat,
            "rows": len(sub),
            "hours": round(hrs(sub), 4),
            "share_rows_pct": pct(len(sub), N),
            "share_hours_pct": pct(hrs(sub), total_hours),
            "speakers": len({r["speaker"] for r in sub}),
            "duration_min": d["min"],
            "duration_median": d["median"],
            "duration_mean": d["mean"],
            "duration_p90": d["p90"],
            "duration_max": d["max"],
            "gt_28s_rows": sum(1 for r in sub if r["duration_s"] > 28.0),
            "gt_28s_hours": round(hrs([r for r in sub if r["duration_s"] > 28.0]), 4),
            "gt_30s_rows": sum(1 for r in sub if r["duration_s"] > 30.0),
            "gt_30s_hours": round(hrs([r for r in sub if r["duration_s"] > 30.0]), 4),
            "le_28s_rows": sum(1 for r in sub if r["duration_s"] <= 28.0),
            "le_28s_hours": round(hrs([r for r in sub if r["duration_s"] <= 28.0]), 4),
        })
        by_split_category.append({
            "category": cat,
            "train_rows": len(tr), "train_hours": round(hrs(tr), 4),
            "test_rows": len(te), "test_hours": round(hrs(te), 4),
            "train_gt_28s_rows": sum(1 for r in tr if r["duration_s"] > 28.0),
            "test_gt_28s_rows": sum(1 for r in te if r["duration_s"] > 28.0),
        })
    report["by_category"] = by_category
    report["by_split_category"] = by_split_category

    # ---------------- duration ----------------
    durs = sorted(float(r["duration_s"]) for r in rows)
    bins_spec = [
        ("[0, 2)", lambda d: d < 2),
        ("[2, 5)", lambda d: 2 <= d < 5),
        ("[5, 10)", lambda d: 5 <= d < 10),
        ("[10, 15)", lambda d: 10 <= d < 15),
        ("[15, 20)", lambda d: 15 <= d < 20),
        ("[20, 25)", lambda d: 20 <= d < 25),
        ("[25, 28]", lambda d: 25 <= d <= 28.0),
        ("(28, 30]", lambda d: 28.0 < d <= 30.0),
        ("(30, 35]", lambda d: 30.0 < d <= 35.0),
        ("(35, 40]", lambda d: 35.0 < d <= 40.0),
        ("(40, inf)", lambda d: d > 40.0),
    ]
    dur_bins = []
    for label, fn in bins_spec:
        sub = [r for r in rows if fn(float(r["duration_s"]))]
        dur_bins.append({"bin": label, "rows": len(sub), "hours": round(hrs(sub), 4)})
    gt28 = [r for r in rows if r["duration_s"] > 28.0]
    gt30 = [r for r in rows if r["duration_s"] > 30.0]
    report["duration"] = {
        "overall": describe(durs, 3),
        "hours": round(total_hours, 4),
        "gt_28s": {**rc(gt28), "share_rows_pct": pct(len(gt28), N), "share_hours_pct": pct(hrs(gt28), total_hours),
                   "by_split": {sp: rc([r for r in gt28 if r["split"] == sp]) for sp in ("train", "test")}},
        "gt_30s": {**rc(gt30), "share_rows_pct": pct(len(gt30), N), "share_hours_pct": pct(hrs(gt30), total_hours),
                   "by_split": {sp: rc([r for r in gt30 if r["split"] == sp]) for sp in ("train", "test")}},
        "exact_28_0_rows": sum(1 for r in rows if float(r["duration_s"]) == 28.0),
        "exact_30_0_rows": sum(1 for r in rows if float(r["duration_s"]) == 30.0),
        "le_28s": rc([r for r in rows if r["duration_s"] <= 28.0]),
        "bins": dur_bins,
        "by_split": {
            sp: describe([r["duration_s"] for r in rows if r["split"] == sp], 3) for sp in ("train", "test")
        },
    }

    # ---------------- mixed script ----------------
    # per-row non-ASCII chars and script buckets, computed once (avoids rescanning every char)
    row_nonascii = {
        "roman_raw": [[ch for ch in r["roman_raw"] if ord(ch) > 127] for r in rows],
        "text_roman": [[ch for ch in r["text_roman"] if ord(ch) > 127] for r in rows],
    }
    row_scripts = {
        key: [{script_bucket(ch) for ch in chs} for chs in row_nonascii[key]]
        for key in ("roman_raw", "text_roman")
    }

    def script_report(key: str) -> Dict[str, Any]:
        char_counts: collections.Counter = collections.Counter()
        for chs in row_nonascii[key]:
            char_counts.update(chs)
        scripts: Dict[str, Any] = {}
        by_script: Dict[str, List[Tuple[str, int]]] = collections.defaultdict(list)
        for ch, cnt in char_counts.items():
            by_script[script_bucket(ch)].append((ch, cnt))
        for sc, lst in sorted(by_script.items(), key=lambda x: -sum(n for _, n in x[1])):
            chars = {ch: n for ch, n in sorted(lst, key=lambda x: -x[1])}
            hit = [r for r, scs in zip(rows, row_scripts[key]) if sc in scs]
            scripts[sc] = {
                "distinct_chars": len(lst),
                "char_count": sum(n for _, n in lst),
                "chars": chars,
                "rows": len(hit),
                "hours": round(hrs(hit), 4),
                "by_split": {sp: rc([r for r in hit if r["split"] == sp]) for sp in ("train", "test")},
            }
        hit_any = [r for r, chs in zip(rows, row_nonascii[key]) if chs]
        return {
            "rows_with_nonascii": len(hit_any),
            "hours": round(hrs(hit_any), 4),
            "share_rows_pct": pct(len(hit_any), N),
            "by_split": {sp: rc([r for r in hit_any if r["split"] == sp]) for sp in ("train", "test")},
            "distinct_nonascii_chars": len(char_counts),
            "nonascii_char_total": sum(char_counts.values()),
            "scripts": scripts,
        }

    mixed_raw = script_report("roman_raw")
    mixed_txt = script_report("text_roman")

    # examples: rows with non-ASCII in roman_raw
    examples_mixed = []
    for r in rows:
        raw = r["roman_raw"]
        pos = next((i for i, ch in enumerate(raw) if ord(ch) > 127), None)
        if pos is None:
            continue
        chs = C.non_ascii_chars(raw)
        examples_mixed.append({
            "clip": r["clip"],
            "split": r["split"],
            "category": r["category"],
            "duration_s": r["duration_s"],
            "scripts": sorted({script_bucket(ch) for ch in chs}),
            "nonascii_chars": chs,
            "roman_raw_excerpt": raw[max(0, pos - 45): pos + 70],
            "text_roman_excerpt": r["text_roman"][max(0, pos - 45): pos + 70],
        })
    # keep a spread across scripts: up to 2 examples per script (a row may carry several scripts)
    picked, seen_script, picked_clips = [], collections.Counter(), set()
    for e in sorted(examples_mixed, key=lambda e: (e["scripts"], e["clip"])):
        for sc in e["scripts"]:
            if seen_script[sc] < 2 and e["clip"] not in picked_clips:
                picked.append(e)
                seen_script[sc] += 1
                picked_clips.add(e["clip"])
    picked.sort(key=lambda e: (e["scripts"], e["clip"]))
    mixed_raw["examples"] = picked[:16]

    # text_roman lossy-fold verification
    fold_mismatch = 0
    for r in rows:
        if " ".join(re.sub(r"[^a-z0-9]", " ", r["roman_raw"].lower()).split()) != r["text_roman"]:
            fold_mismatch += 1
    mixed_txt["lossy_fold_rule"] = "' '.join(re.sub(r'[^a-z0-9]', ' ', roman_raw.lower()).split())"
    mixed_txt["lossy_fold_mismatches"] = fold_mismatch

    # source_text script noise (context)
    src_scripts: Dict[str, Any] = {}
    sc_rows: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        found = {script_bucket(ch) for ch in set(r["source_text"]) if ord(ch) > 127}
        for sc in found:
            sc_rows[sc].append(r)
    for sc, rs in sorted(sc_rows.items(), key=lambda x: -len(x[1])):
        src_scripts[sc] = rc(rs)
    report["mixed_script"] = {
        "roman_raw": mixed_raw,
        "text_roman": mixed_txt,
        "source_text_note": {
            "description": "source_text is Urdu-script by design; non-Arabic scripts below are source-side noise, not romanizer output",
            "rows_by_script": src_scripts,
        },
    }

    # ---------------- degeneration ----------------
    words = [info["words"] for info in infos]
    word_desc = describe(words, 3)
    one_word = [(r, i) for r, i in zip(rows, infos) if i["words"] <= 1]
    le2 = [r for r, i in zip(rows, infos) if i["words"] <= 2]
    le3 = [r for r, i in zip(rows, infos) if i["words"] <= 3]
    ge150 = [r for r, i in zip(rows, infos) if i["words"] >= 150]
    ge200 = [r for r, i in zip(rows, infos) if i["words"] >= 200]
    ge250 = [r for r, i in zip(rows, infos) if i["words"] >= 250]
    short = {
        "word_count_distribution": word_desc,
        "one_word": {**rc([r for r, _ in one_word]), "share_rows_pct": pct(len(one_word), N),
                     "by_split": {sp: rc([r for r, _ in one_word if r["split"] == sp]) for sp in ("train", "test")},
                     "examples": [{"clip": r["clip"], "split": r["split"], "duration_s": r["duration_s"],
                                   "text_roman": r["text_roman"], "source_text": r["source_text"]} for r, _ in one_word[:12]]},
        "le_2_words": {**rc(le2), "share_rows_pct": pct(len(le2), N)},
        "le_3_words": {**rc(le3), "share_rows_pct": pct(len(le3), N),
                       "by_split": {sp: rc([r for r, i in zip(rows, infos) if i["words"] <= 3 and r["split"] == sp]) for sp in ("train", "test")}},
    }
    long_ = {
        "ge_150_words": {**rc(ge150), "share_rows_pct": pct(len(ge150), N)},
        "ge_200_words": {**rc(ge200), "share_rows_pct": pct(len(ge200), N),
                         "by_split": {sp: rc([r for r, i in zip(rows, infos) if i["words"] >= 200 and r["split"] == sp]) for sp in ("train", "test")},
                         "examples": [{"clip": r["clip"], "split": r["split"], "duration_s": r["duration_s"], "words": i["words"],
                                       "max_word_run": i["max_word_run"], "ratio": round(i["ratio"], 2) if i["ratio"] else None,
                                       "text_excerpt": r["text_roman"][:100]} for r, i in zip(rows, infos) if i["words"] >= 200]},
        "ge_250_words": {**rc(ge250), "share_rows_pct": pct(len(ge250), N)},
        "max_words": max(words),
    }

    def subset(pred) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
        return [(r, i) for r, i in zip(rows, infos) if pred(i)]

    wr3 = subset(lambda i: i["max_word_run"] >= 3)
    wr4 = subset(lambda i: i["max_word_run"] >= 4)
    wr5 = subset(lambda i: i["max_word_run"] >= 5)
    bg3 = subset(lambda i: i["max_bigram_run"] >= 3)
    bg4 = subset(lambda i: i["max_bigram_run"] >= 4)
    tg3 = subset(lambda i: i["max_trigram_run"] >= 3)
    tg4 = subset(lambda i: i["max_trigram_run"] >= 4)
    rep_hard = subset(lambda i: "repetition_loop" in i["hard"])
    rep_soft_only = subset(lambda i: i["max_word_run"] == 3 and "repetition_loop" not in i["hard"])
    rep_examples = sorted(rep_hard, key=lambda x: (-x[1]["max_word_run"], -x[1]["max_bigram_run"], -x[1]["max_trigram_run"], x[0]["clip"]))
    # any (non-consecutive) n-gram repeated >= 3 times, for context
    any_ngram = {}
    for n in (2, 3, 4):
        hit = []
        for r in rows:
            t = r["text_roman"].split()
            if len(t) < n * 3:
                continue
            cnt = collections.Counter(tuple(t[k:k + n]) for k in range(len(t) - n + 1))
            if cnt and max(cnt.values()) >= 3:
                hit.append(r)
        any_ngram[f"{n}gram_anywhere_ge3"] = rc(hit)
    repetition = {
        "word_run_ge_3": rc([r for r, _ in wr3]),
        "word_run_ge_4": rc([r for r, _ in wr4]),
        "word_run_ge_5": rc([r for r, _ in wr5]),
        "bigram_run_ge_3": rc([r for r, _ in bg3]),
        "bigram_run_ge_4": rc([r for r, _ in bg4]),
        "trigram_run_ge_3": rc([r for r, _ in tg3]),
        "trigram_run_ge_4": rc([r for r, _ in tg4]),
        "hard_union": {**rc([r for r, _ in rep_hard]), "share_rows_pct": pct(len(rep_hard), N),
                       "by_split": {sp: rc([r for r, _ in rep_hard if r["split"] == sp]) for sp in ("train", "test")}},
        "soft_word_run_eq_3_only": rc([r for r, _ in rep_soft_only]),
        "max_word_run": max((i["max_word_run"] for i in infos), default=0),
        "any_ngram_repeated_ge3_context": any_ngram,
        "examples": [
            {"clip": r["clip"], "split": r["split"], "duration_s": r["duration_s"], "words": i["words"],
             "max_word_run": i["max_word_run"], "max_word_run_token": i["max_word_run_token"],
             "max_bigram_run": i["max_bigram_run"], "max_bigram": " ".join(i["max_bigram"]),
             "max_trigram_run": i["max_trigram_run"], "max_trigram": " ".join(i["max_trigram"]),
             "text_excerpt": excerpt(r["text_roman"], 120)}
            for r, i in rep_examples[:15]
        ],
    }

    # numeric loops
    num_hard = subset(lambda i: "numeric_loop" in i["hard"])
    giant = subset(lambda i: i["numeric"]["giant_digit"])
    same4 = subset(lambda i: i["numeric"]["same_num_run"] >= 4)
    arith12 = subset(lambda i: i["numeric"]["arith_run"] >= 12)
    dshare = subset(lambda i: i["numeric"]["digit_tokens"] >= 8 and i["numeric"]["digit_share"] >= 0.5)
    long_digit_soft = subset(lambda i: "numeric_run_soft" in i["soft"] and i["numeric"]["long_digit"])
    same3_soft = subset(lambda i: "numeric_run_soft" in i["soft"] and i["numeric"]["same_num_run"] == 3)
    arith_soft = subset(lambda i: "numeric_run_soft" in i["soft"] and 5 <= i["numeric"]["arith_run"] < 12)
    numeric = {
        "giant_digit_token_ge20": rc([r for r, _ in giant]),
        "same_num_run_ge4": rc([r for r, _ in same4]),
        "arith_run_ge12": rc([r for r, _ in arith12]),
        "digit_share_ge50pct_ge8_tokens": rc([r for r, _ in dshare]),
        "hard_union": {**rc([r for r, _ in num_hard]), "share_rows_pct": pct(len(num_hard), N),
                       "by_split": {sp: rc([r for r, _ in num_hard if r["split"] == sp]) for sp in ("train", "test")}},
        "soft_long_digit_8_19": rc([r for r, _ in long_digit_soft]),
        "soft_same_num_run_3": rc([r for r, _ in same3_soft]),
        "soft_arith_run_5_11": rc([r for r, _ in arith_soft]),
        "rows": [
            {"clip": r["clip"], "split": r["split"], "duration_s": r["duration_s"],
             "giant_digit": i["numeric"]["giant_digit"], "max_digit_len": i["numeric"]["max_digit_len"],
             "same_num_run": i["numeric"]["same_num_run"], "same_num_token": i["numeric"]["same_num_token"],
             "arith_run": i["numeric"]["arith_run"], "arith_step": i["numeric"]["arith_step"],
             "arith_first": i["numeric"]["arith_first"], "digit_tokens": i["numeric"]["digit_tokens"],
             "digit_share": round(i["numeric"]["digit_share"], 3), "words": i["words"],
             "text_excerpt": excerpt(r["text_roman"], 130)}
            for r, i in sorted(num_hard, key=lambda x: x[0]["clip"])
        ],
    }

    # length ratio
    ratios = [i["ratio"] for i in infos if i["ratio"] is not None]
    ratio_desc = describe(ratios, 3)
    def ratio_subset(lo: Optional[float], hi: Optional[float], lo_incl: bool = True, hi_incl: bool = False):
        out = []
        for r, i in zip(rows, infos):
            x = i["ratio"]
            if x is None:
                continue
            ok_lo = True if lo is None else (x >= lo if lo_incl else x > lo)
            ok_hi = True if hi is None else (x <= hi if hi_incl else x < hi)
            if ok_lo and ok_hi:
                out.append((r, i))
        return out
    r_lt04 = ratio_subset(None, 0.4)
    r_lt05 = ratio_subset(None, 0.5)
    r_0506 = ratio_subset(0.5, 0.6)
    r_gt15 = ratio_subset(1.5, None, lo_incl=False)
    r_gt20 = ratio_subset(2.0, None, lo_incl=False)
    r_gt25 = ratio_subset(2.5, None, lo_incl=False)
    r_gt30 = ratio_subset(3.0, None, lo_incl=False)
    ratio_hard = subset(lambda i: "length_ratio_outlier" in i["hard"])
    ratio_low = [(r, i) for r, i in ratio_hard if i["ratio"] is not None and i["ratio"] < 0.5]
    ratio_high = [(r, i) for r, i in ratio_hard if i["ratio"] is not None and i["ratio"] > 2.0]
    length_ratio = {
        "distribution": ratio_desc,
        "lt_0.4": rc([r for r, _ in r_lt04]),
        "lt_0.5": rc([r for r, _ in r_lt05]),
        "[0.5,0.6)": rc([r for r, _ in r_0506]),
        "gt_1.5": rc([r for r, _ in r_gt15]),
        "gt_2.0": rc([r for r, _ in r_gt20]),
        "gt_2.5": rc([r for r, _ in r_gt25]),
        "gt_3.0": rc([r for r, _ in r_gt30]),
        "hard_union_lt0.5_or_gt2.0": {
            **rc([r for r, _ in ratio_hard]), "share_rows_pct": pct(len(ratio_hard), N),
            "low_lt_0.5": rc([r for r, _ in ratio_low]), "high_gt_2.0": rc([r for r, _ in ratio_high]),
            "by_split": {sp: rc([r for r, _ in ratio_hard if r["split"] == sp]) for sp in ("train", "test")},
        },
        "rows": [
            {"clip": r["clip"], "split": r["split"], "duration_s": r["duration_s"], "words": i["words"],
             "source_words": i["source_words"], "ratio": round(i["ratio"], 3) if i["ratio"] is not None else None,
             "other_hard_flags": [f for f in i["hard"] if f != "length_ratio_outlier"],
             "text_excerpt": excerpt(r["text_roman"], 110), "source_excerpt": excerpt(r["source_text"], 60)}
            for r, i in sorted(ratio_hard, key=lambda x: (x[1]["ratio"] if x[1]["ratio"] is not None else 0.0))[:40]
        ],
    }

    # hard-rule union (text rules + duration) and pairwise overlaps
    rule_names = ["duration_over_cap", "non_ascii_script", "short_lt_min_words", "long_ge_max_words",
                  "repetition_loop", "numeric_loop", "length_ratio_outlier"]
    row_rules: List[List[str]] = []
    for r, i in zip(rows, infos):
        flags = (["duration_over_cap"] if i["duration_flag"] else []) + list(i["hard"])
        row_rules.append(flags)
    text_rules = rule_names[1:]  # everything except duration (includes non_ascii_script)
    degen_rules = ["short_lt_min_words", "long_ge_max_words", "repetition_loop", "numeric_loop", "length_ratio_outlier"]
    text_union_idx = [k for k, f in enumerate(row_rules) if any(x in text_rules for x in f)]
    degen_union_idx = [k for k, f in enumerate(row_rules) if any(x in degen_rules for x in f)]
    all_union_idx = [k for k, f in enumerate(row_rules) if f]
    pair_overlap: Dict[str, Dict[str, int]] = {}
    for a in rule_names:
        pair_overlap[a] = {b: sum(1 for f in row_rules if a in f and b in f) for b in rule_names}
    degeneration_union = {
        "non_duration_rules_union": {**rc([rows[k] for k in text_union_idx]), "share_rows_pct": pct(len(text_union_idx), N),
                                     "by_split": {sp: rc([rows[k] for k in text_union_idx if rows[k]["split"] == sp]) for sp in ("train", "test")}},
        "degeneration_only_union": {**rc([rows[k] for k in degen_union_idx]), "share_rows_pct": pct(len(degen_union_idx), N),
                                    "by_split": {sp: rc([rows[k] for k in degen_union_idx if rows[k]["split"] == sp]) for sp in ("train", "test")}},
        "all_hard_rules_union_incl_duration": {**rc([rows[k] for k in all_union_idx]), "share_rows_pct": pct(len(all_union_idx), N)},
        "pairwise_overlap_rows": pair_overlap,
        "multi_flag_rows": {
            "text_rules": sum(1 for k in text_union_idx if sum(1 for x in row_rules[k] if x in text_rules) >= 2),
            "all_rules": sum(1 for k in all_union_idx if len(row_rules[k]) >= 2),
        },
    }
    report["degeneration"] = {
        "short": short,
        "long": long_,
        "repetition": repetition,
        "numeric_loop": numeric,
        "length_ratio": length_ratio,
        "union": degeneration_union,
    }

    # ---------------- exact duplicates ----------------
    def dup_block(key: str) -> Dict[str, Any]:
        c = collections.Counter(r[key] for r in rows)
        groups = {t: n for t, n in c.items() if n > 1}
        rows_in_groups = [r for r in rows if c[r[key]] > 1]
        redundant = sum(n - 1 for n in groups.values())
        # hours of redundant copies = rows in groups minus one (first) per group
        seen = set()
        redundant_rows = []
        for r in rows:
            t = r[key]
            if c[t] > 1:
                if t in seen:
                    redundant_rows.append(r)
                else:
                    seen.add(t)
        out = {
            "unique": len(c),
            "dup_groups": len(groups),
            "rows_in_dup_groups": len(rows_in_groups),
            "redundant_rows": redundant,
            "redundant_hours": round(hrs(redundant_rows), 4),
            "max_group_size": max(c.values()),
            "by_split": {},
        }
        for sp in ("train", "test"):
            cc = collections.Counter(r[key] for r in rows if r["split"] == sp)
            g = {t: n for t, n in cc.items() if n > 1}
            out["by_split"][sp] = {
                "unique": len(cc),
                "dup_groups": len(g),
                "rows_in_dup_groups": sum(g.values()),
                "redundant_rows": sum(n - 1 for n in g.values()),
            }
        tr_t = {r[key] for r in rows if r["split"] == "train"}
        te_t = {r[key] for r in rows if r["split"] == "test"}
        shared = tr_t & te_t
        te_rows = [r for r in rows if r["split"] == "test" and r[key] in shared]
        tr_rows = [r for r in rows if r["split"] == "train" and r[key] in shared]
        out["cross_split"] = {
            "shared_distinct_texts": len(shared),
            "test_rows": len(te_rows), "test_hours": round(hrs(te_rows), 4),
            "train_rows": len(tr_rows), "train_hours": round(hrs(tr_rows), 4),
        }
        top = sorted(groups.items(), key=lambda x: (-x[1], x[0]))[:15]
        out["top_groups"] = []
        for t, n in top:
            rs = [r for r in rows if r[key] == t]
            out["top_groups"].append({
                "count": n,
                "text": t,
                "splits": dict(collections.Counter(r["split"] for r in rs)),
                "categories": sorted({r["category"] for r in rs}),
                "speakers": len({r["speaker"] for r in rs}),
                "clips": [r["clip"] for r in rs[:6]],
            })
        return out

    dup_tr = dup_block("text_roman")
    dup_raw = dup_block("roman_raw")
    # normalized (cleaned) text duplicates, using clean normalization
    norm_texts = []
    for r in rows:
        t, _ = C.normalize_transcript(r["roman_raw"])
        norm_texts.append(C.eval_normalize(t))
    nc = collections.Counter(norm_texts)
    c_text_roman = collections.Counter(r["text_roman"] for r in rows)
    dup_norm = {
        "unique": len(nc),
        "dup_groups": sum(1 for n in nc.values() if n > 1),
        "rows_in_dup_groups": sum(n for n in nc.values() if n > 1),
        "redundant_rows": sum(n - 1 for n in nc.values() if n > 1),
        "identical_to_text_roman_grouping": (
            set(nc) == set(c_text_roman)
            and all((nc[t] > 1) == (c_text_roman[t] > 1) for t in nc)
        ),
    }

    # 13-gram overlap on the raw manifest
    def ngram_overlap_raw(a_rows: List[Dict[str, Any]], b_rows: List[Dict[str, Any]], n: int = 13):
        b_idx: Dict[Tuple[str, ...], int] = {}
        for j, r in enumerate(b_rows):
            for s in C.shingles(r["text_roman"], n):
                b_idx.setdefault(s, j)
        hit_a = [i for i, r in enumerate(a_rows) if any(s in b_idx for s in C.shingles(r["text_roman"], n))]
        return hit_a

    tr_all = [r for r in rows if r["split"] == "train"]
    te_all = [r for r in rows if r["split"] == "test"]
    te_hit = ngram_overlap_raw(te_all, tr_all)
    tr_hit = ngram_overlap_raw(tr_all, te_all)
    # within train: rows sharing any shingle with another train row
    tr_sh_cnt: collections.Counter = collections.Counter()
    for r in tr_all:
        for s in C.shingles(r["text_roman"]):
            tr_sh_cnt[s] += 1
    tr_within = [r for r in tr_all if any(tr_sh_cnt[s] > 1 for s in C.shingles(r["text_roman"]))]
    te_sh_cnt: collections.Counter = collections.Counter()
    for r in te_all:
        for s in C.shingles(r["text_roman"]):
            te_sh_cnt[s] += 1
    te_within = [r for r in te_all if any(te_sh_cnt[s] > 1 for s in C.shingles(r["text_roman"]))]
    # after <=28 s only
    tr28 = [r for r in tr_all if r["duration_s"] <= 28.0]
    te28 = [r for r in te_all if r["duration_s"] <= 28.0]
    te28_hit = ngram_overlap_raw(te28, tr28)
    tr28_hit = ngram_overlap_raw(tr28, te28)
    ngram_raw = {
        "n": 13,
        "test_rows_sharing_with_train": {**rc([te_all[i] for i in te_hit]), "share_rows_pct": pct(len(te_hit), len(te_all))},
        "train_rows_sharing_with_test": {**rc([tr_all[i] for i in tr_hit]), "share_rows_pct": pct(len(tr_hit), len(tr_all))},
        "train_rows_sharing_with_another_train_row": {**rc(tr_within), "share_rows_pct": pct(len(tr_within), len(tr_all))},
        "test_rows_sharing_with_another_test_row": {**rc(te_within), "share_rows_pct": pct(len(te_within), len(te_all))},
        "after_le28s_filter": {
            "train_rows": len(tr28), "test_rows": len(te28),
            "test_rows_sharing_with_train": rc([te28[i] for i in te28_hit]),
            "train_rows_sharing_with_test": rc([tr28[i] for i in tr28_hit]),
        },
    }
    report["duplicates"] = {
        "exact_text_roman": dup_tr,
        "exact_roman_raw": dup_raw,
        "exact_normalized_eval_text": dup_norm,
        "ngram_13_raw_manifest": ngram_raw,
    }

    # ---------------- apostrophes / contractions ----------------
    apos_forms: collections.Counter = collections.Counter()
    apos_rows = []
    apos_any_rows = [r for r in rows if "'" in r["roman_raw"]]
    for r in rows:
        found = re.findall(r"[A-Za-z]+'[A-Za-z]+", r["roman_raw"])
        if found:
            apos_rows.append(r)
            apos_forms.update(w.lower() for w in found)
    contraction_forms = set(C._RESTORE_PAIRS.values())
    contraction_tokens = sum(n for w, n in apos_forms.items() if w in contraction_forms)
    total_apos_tokens = sum(apos_forms.values())

    # split patterns in text_roman: count adjacent token pairs directly (exact, handles
    # adjacent repeats like "ma am ma am" and avoids 78 regex passes over 16k rows)
    pair_counts: collections.Counter = collections.Counter()
    pair_rows: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        toks = r["text_roman"].split()
        pairs = [toks[i] + " " + toks[i + 1] for i in range(len(toks) - 1)]
        if pairs:
            pair_counts.update(pairs)
            for p in set(pairs):
                pair_rows[p].append(r)
    pattern_stats: Dict[str, Dict[str, Any]] = {}
    split_rows = set()
    split_pairs_total = 0
    for pair, repl in C._RESTORE_PAIRS.items():
        hit = pair_rows.get(pair, [])
        if not hit:
            continue
        occ = pair_counts[pair]
        pattern_stats[pair] = {"replacement": repl, "rows": len(hit), "occurrences": occ,
                               "hours": round(hrs(hit), 4),
                               "by_split": {sp: sum(1 for r in hit if r["split"] == sp) for sp in ("train", "test")}}
        split_rows.update(r["clip"] for r in hit)
        split_pairs_total += occ
    # recovery: all split rows recovered when normalizing roman_raw
    recovered = 0
    for r in rows:
        if r["clip"] not in split_rows:
            continue
        clean, restored = C.normalize_transcript(r["roman_raw"])
        padded_clean = " " + clean + " "
        residual = any((" " + pair + " ") in padded_clean for pair in C._RESTORE_PAIRS)
        if not residual:
            recovered += 1
    # fragment tokens in text_roman
    frag_counts = collections.Counter()
    for r in rows:
        for t in r["text_roman"].split():
            if t in APOSTROPHE_FRAGMENTS:
                frag_counts[t] += 1
    # rows where text_roman differs from lowercased roman_raw
    lower_diff = [r for r in rows if r["text_roman"] != r["roman_raw"].lower()]
    upper_rows = [r for r in rows if any(ch.isupper() for ch in r["roman_raw"])]
    curly = sum(1 for r in rows if "\u2019" in r["roman_raw"] or "\u2018" in r["roman_raw"])
    apos_split_list = sorted(pattern_stats.items(), key=lambda x: -x[1]["rows"])
    report["apostrophes"] = {
        "roman_raw": {
            "rows_with_any_apostrophe": len(apos_any_rows),
            "hours_with_any_apostrophe": round(hrs(apos_any_rows), 4),
            "share_rows_with_any_apostrophe_pct": pct(len(apos_any_rows), N),
            "rows_with_apostrophe": len(apos_rows),
            "hours": round(hrs(apos_rows), 4),
            "share_rows_pct": pct(len(apos_rows), N),
            "by_split": {sp: rc([r for r in apos_rows if r["split"] == sp]) for sp in ("train", "test")},
            "apostrophe_tokens": total_apos_tokens,
            "distinct_forms": len(apos_forms),
            "contraction_tokens": contraction_tokens,
            "possessive_or_other_tokens": total_apos_tokens - contraction_tokens,
            "curly_apostrophe_rows": curly,
            "top_forms": apos_forms.most_common(25),
        },
        "text_roman": {
            "rows_with_apostrophe": sum(1 for r in rows if "'" in r["text_roman"]),
            "rows_with_split_contraction": len(split_rows),
            "hours_with_split_contraction": round(hrs([r for r in rows if r["clip"] in split_rows]), 4),
            "share_rows_pct": pct(len(split_rows), N),
            "by_split": {sp: sum(1 for r in rows if r["clip"] in split_rows and r["split"] == sp) for sp in ("train", "test")},
            "split_pairs_total": split_pairs_total,
            "patterns": pattern_stats,
            "top_patterns": [{"pattern": k, **v} for k, v in apos_split_list[:20]],
            "fragment_token_counts": dict(frag_counts.most_common()),
            "rows_split_recovered_from_roman_raw": recovered,
            "rows_text_roman_ne_roman_raw_lower": len(lower_diff),
            "rows_roman_raw_has_uppercase": len(upper_rows),
            "rows_roman_raw_has_uppercase_hours": round(hrs(upper_rows), 4),
        },
    }

    # ---------------- numbers ----------------
    digit_rows = [r for r in rows if re.search(r"\d", r["text_roman"])]
    digit_tok_counter: collections.Counter = collections.Counter()
    for r in rows:
        digit_tok_counter.update(re.findall(r"\d+", r["text_roman"]))
    digit_token_lengths = collections.Counter()
    for t, n in digit_tok_counter.items():
        digit_token_lengths[len(t)] += n
    n_digit_tokens_per_row = [len(re.findall(r"\d+", r["text_roman"])) for r in rows]

    def word_vocab_hits(vocab: Sequence[str]) -> Tuple[collections.Counter, List[Dict[str, Any]]]:
        vs = set(vocab)
        cnt: collections.Counter = collections.Counter()
        hit = []
        for r in rows:
            found = [t for t in re.findall(r"[a-z]+", r["text_roman"]) if t in vs]
            if found:
                hit.append(r)
                cnt.update(found)
        return cnt, hit

    eng_cnt, eng_rows = word_vocab_hits(ENG_NUMBER_WORDS)
    urd_cnt, urd_rows = word_vocab_hits(URDU_NUMBER_WORDS)
    urd_unamb_cnt, urd_unamb_rows = word_vocab_hits([w for w in URDU_NUMBER_WORDS if w not in AMBIGUOUS_URDU_NUMERALS])
    digit_set = {r["clip"] for r in digit_rows}
    eng_set = {r["clip"] for r in eng_rows}
    urd_set = {r["clip"] for r in urd_rows}
    alnum_rows = [r for r in rows if re.search(r"\b\d+[a-z]+\b", r["text_roman"])]
    src_digit_ascii = [r for r in rows if re.search(r"[0-9]", r["source_text"])]
    src_digit_urdu = [r for r in rows if re.search(r"[\u06f0-\u06f9]", r["source_text"])]
    roman_digit_src_nodigit = [r for r in rows if r["clip"] in digit_set and r["clip"] not in {x["clip"] for x in src_digit_ascii}]
    combos = {
        "digit_only": [r for r in rows if r["clip"] in digit_set and r["clip"] not in eng_set and r["clip"] not in urd_set],
        "english_number_word_only": [r for r in rows if r["clip"] in eng_set and r["clip"] not in digit_set and r["clip"] not in urd_set],
        "urdu_number_word_only": [r for r in rows if r["clip"] in urd_set and r["clip"] not in digit_set and r["clip"] not in eng_set],
        "digit_and_english_word": [r for r in rows if r["clip"] in digit_set and r["clip"] in eng_set and r["clip"] not in urd_set],
        "digit_and_urdu_word": [r for r in rows if r["clip"] in digit_set and r["clip"] in urd_set and r["clip"] not in eng_set],
        "english_and_urdu_word": [r for r in rows if r["clip"] in eng_set and r["clip"] in urd_set and r["clip"] not in digit_set],
        "all_three": [r for r in rows if r["clip"] in digit_set and r["clip"] in eng_set and r["clip"] in urd_set],
    }
    any_number = digit_set | eng_set | urd_set
    report["numbers"] = {
        "digits": {
            "rows": len(digit_rows), "hours": round(hrs(digit_rows), 4), "share_rows_pct": pct(len(digit_rows), N),
            "by_split": {sp: rc([r for r in digit_rows if r["split"] == sp]) for sp in ("train", "test")},
            "tokens": sum(digit_tok_counter.values()), "distinct_tokens": len(digit_tok_counter),
            "top_tokens": digit_tok_counter.most_common(20),
            "token_length_distribution": dict(sorted(digit_token_lengths.items())),
            "rows_ge_5_digit_tokens": sum(1 for x in n_digit_tokens_per_row if x >= 5),
            "rows_ge_10_digit_tokens": sum(1 for x in n_digit_tokens_per_row if x >= 10),
            "rows_ge_20_digit_tokens": sum(1 for x in n_digit_tokens_per_row if x >= 20),
            "max_digit_tokens_in_row": max(n_digit_tokens_per_row),
        },
        "english_number_words": {
            "rows": len(eng_rows), "hours": round(hrs(eng_rows), 4), "share_rows_pct": pct(len(eng_rows), N),
            "tokens": sum(eng_cnt.values()), "distinct": len(eng_cnt), "top": eng_cnt.most_common(20),
        },
        "urdu_number_words": {
            "rows": len(urd_rows), "hours": round(hrs(urd_rows), 4), "share_rows_pct": pct(len(urd_rows), N),
            "tokens": sum(urd_cnt.values()), "distinct": len(urd_cnt), "top": urd_cnt.most_common(20),
            "ambiguous_note": "ek (7,479) and do (945) dominate; they are also an indefinite article and the English verb 'do'",
            "excluding_ambiguous_ek_do_char_sau_lakh_crore": {
                "rows": len(urd_unamb_rows), "hours": round(hrs(urd_unamb_rows), 4),
                "tokens": sum(urd_unamb_cnt.values()), "top": urd_unamb_cnt.most_common(20),
            },
        },
        "any_number_signal": {**rc([r for r in rows if r["clip"] in any_number]),
                              "share_rows_pct": pct(len(any_number), N)},
        "combos": {k: rc(v) for k, v in combos.items()},
        "source_text_digits": {
            "rows_ascii_digits": len(src_digit_ascii), "hours": round(hrs(src_digit_ascii), 4),
            "rows_urdu_extended_digits": len(src_digit_urdu),
            "roman_digit_rows_without_source_ascii_digit": len(roman_digit_src_nodigit),
            "roman_digit_rows_without_source_ascii_digit_hours": round(hrs(roman_digit_src_nodigit), 4),
        },
        "alnum_tokens": {
            "rows": len(alnum_rows), "hours": round(hrs(alnum_rows), 4),
            "examples": sorted({t for r in alnum_rows for t in re.findall(r"\b\d+[a-z]+\b", r["text_roman"])})[:25],
        },
    }

    # ---------------- speakers ----------------
    spk_rows: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        spk_rows[r["speaker"]].append(r)
    clips_per_spk = [len(v) for v in spk_rows.values()]
    spk_hours = {k: hrs(v) for k, v in spk_rows.items()}

    def spk_bucket(n: int) -> str:
        if n == 1: return "1"
        if n <= 4: return "2-4"
        if n <= 9: return "5-9"
        if n <= 19: return "10-19"
        if n <= 49: return "20-49"
        if n <= 99: return "50-99"
        return "100+"

    def speaker_block(sub: List[Dict[str, Any]]) -> Dict[str, Any]:
        by: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
        for r in sub:
            by[r["speaker"]].append(r)
        cps = [len(v) for v in by.values()]
        sh = {k: hrs(v) for k, v in by.items()}
        sub_h = hrs(sub)
        top = sorted(by.items(), key=lambda x: (-len(x[1]), -hrs(x[1]), x[0]))[:10]
        gt5 = {k: v for k, v in by.items() if len(v) > 5}
        gt5_rows = [r for v in gt5.values() for r in v]
        return {
            "rows": len(sub), "hours": round(sub_h, 4), "speakers": len(by),
            "clips_per_speaker": {
                "min": min(cps), "median": statistics.median(cps), "mean": round(statistics.fmean(cps), 2),
                "p90": round(quantile(sorted(cps), 0.9), 2), "p99": round(quantile(sorted(cps), 0.99), 2), "max": max(cps),
                "buckets": dict(sorted(collections.Counter(spk_bucket(x) for x in cps).items(),
                                       key=lambda kv: ["1", "2-4", "5-9", "10-19", "20-49", "50-99", "100+"].index(kv[0]))),
            },
            "speakers_gt_5_clips": {"speakers": len(gt5), "rows": len(gt5_rows), "hours": round(hrs(gt5_rows), 4),
                                    "share_rows_pct": pct(len(gt5_rows), len(sub)), "share_hours_pct": pct(hrs(gt5_rows), sub_h)},
            "max_speaker_hours_share_pct": round(100.0 * max(sh.values()) / sub_h, 3) if sub_h else 0.0,
            "top_speakers": [
                {"speaker": k, "rows": len(v), "hours": round(hrs(v), 4),
                 "share_hours_pct": pct(hrs(v), sub_h), "categories": sorted({r["category"] for r in v})}
                for k, v in top
            ],
        }

    tr_spk = {r["speaker"] for r in rows if r["split"] == "train"}
    te_spk = {r["speaker"] for r in rows if r["split"] == "test"}
    report["speakers"] = {
        "total_distinct": len(spk_rows),
        "train_distinct": len(tr_spk),
        "test_distinct": len(te_spk),
        "train_test_overlap": len(tr_spk & te_spk),
        "overall_clips_per_speaker": {
            "min": min(clips_per_spk), "median": statistics.median(clips_per_spk),
            "mean": round(statistics.fmean(clips_per_spk), 2), "p90": round(quantile(sorted(clips_per_spk), 0.9), 2),
            "max": max(clips_per_spk),
            "buckets": dict(sorted(collections.Counter(spk_bucket(x) for x in clips_per_spk).items(),
                                   key=lambda kv: ["1", "2-4", "5-9", "10-19", "20-49", "50-99", "100+"].index(kv[0]))),
        },
        "overall_top_speakers": [
            {"speaker": k, "rows": len(v), "hours": round(hrs(v), 4), "categories": sorted({r["category"] for r in v})}
            for k, v in sorted(spk_rows.items(), key=lambda x: (-len(x[1]), x[0]))[:10]
        ],
        "train": speaker_block([r for r in rows if r["split"] == "train"]),
        "test": speaker_block([r for r in rows if r["split"] == "test"]),
        "test_constraints": {
            "min_120_speakers": len(te_spk) >= 120,
            "test_speakers": len(te_spk),
            "speakers_gt_5_clips": sum(1 for v in spk_rows.values() if v and v[0]["split"] == "test" and len(v) > 5),
            "max_speaker_hours_share_pct": speaker_block([r for r in rows if r["split"] == "test"])["max_speaker_hours_share_pct"],
        },
    }

    # ---------------- benchmark overlap ----------------
    by_audio = {r["audio"]: r for r in rows}
    by_clip = {r["clip"]: r for r in rows}
    bench_audio_in_manifest = sum(1 for b in bench if b["audio"] in by_audio)
    bench_clip_in_manifest = sum(1 for b in bench if b["audio"].rsplit("/", 1)[-1] in by_clip)
    field_eq = collections.Counter()
    text_eq_text_roman = 0
    text_eq_roman_raw = 0
    for b in bench:
        r = by_audio.get(b["audio"])
        if r is None:
            continue
        field_eq["found"] += 1
        if r["split"] == "test": field_eq["split_test"] += 1
        if b["speaker"] == r["speaker"]: field_eq["speaker_eq"] += 1
        if b["category"] == r["category"]: field_eq["category_eq"] += 1
        if float(b["duration_s"]) == float(r["duration_s"]): field_eq["duration_eq"] += 1
        if b["source_text"] == r["source_text"]: field_eq["source_text_eq"] += 1
        if b["text"] == r["text_roman"]: text_eq_text_roman += 1
        if b["text"] == r["roman_raw"]: text_eq_roman_raw += 1
    bench_audio = {b["audio"] for b in bench}
    manifest_test = [r for r in rows if r["split"] == "test"]
    bench_durs = [float(b["duration_s"]) for b in bench]
    bench_gt28 = [b for b in bench if float(b["duration_s"]) > 28.0]
    bench_gt30 = [b for b in bench if float(b["duration_s"]) > 30.0]
    bench_texts = {b["text"] for b in bench}
    tr_rows_exact_bench = [r for r in tr_all if r["text_roman"] in bench_texts]
    bench_rows_exact_train = [b for b in bench if b["text"] in {r["text_roman"] for r in tr_all}]
    shared_texts = bench_texts & {r["text_roman"] for r in tr_all}
    bench_idx = {}
    for j, b in enumerate(bench):
        for s in C.shingles(b["text"], 13):
            bench_idx.setdefault(s, j)
    tr_hit_bench = [r for r in tr_all if any(s in bench_idx for s in C.shingles(r["text_roman"], 13))]
    tr_idx = {}
    for j, r in enumerate(tr_all):
        for s in C.shingles(r["text_roman"], 13):
            tr_idx.setdefault(s, j)
    bench_hit_train = [b for b in bench if any(s in tr_idx for s in C.shingles(b["text"], 13))]
    report["benchmark_overlap"] = {
        "benchmark_rows": len(bench),
        "benchmark_hours": round(hrs(bench), 4),
        "benchmark_columns": list(bench[0].keys()),
        "benchmark_sources": dict(collections.Counter(b["source"] for b in bench)),
        "benchmark_speakers": len({b["speaker"] for b in bench}),
        "benchmark_categories": dict(collections.Counter(b["category"] for b in bench)),
        "benchmark_duration": describe(bench_durs, 3),
        "benchmark_gt_28s": rc(bench_gt28),
        "benchmark_gt_30s": rc(bench_gt30),
        "matching": {
            "bench_audio_found_in_manifest": bench_audio_in_manifest,
            "bench_clip_basename_found_in_manifest": bench_clip_in_manifest,
            "bench_rows_in_manifest_test_split": field_eq["split_test"],
            "manifest_test_rows_present_in_benchmark": sum(1 for r in manifest_test if r["audio"] in bench_audio),
            "field_equal_counts": dict(field_eq),
            "bench_text_equals_manifest_text_roman": text_eq_text_roman,
            "bench_text_equals_manifest_roman_raw": text_eq_roman_raw,
            "bench_text_equals_manifest_text_roman_pct": pct(text_eq_text_roman, len(bench)),
        },
        "leakage_raw_manifest": {
            "train_rows_with_exact_bench_text": {**rc(tr_rows_exact_bench), "share_rows_pct": pct(len(tr_rows_exact_bench), len(tr_all))},
            "bench_rows_with_exact_text_in_train": {**rc(bench_rows_exact_train), "share_rows_pct": pct(len(bench_rows_exact_train), len(bench))},
            "shared_distinct_texts": len(shared_texts),
            "train_rows_sharing_13gram_with_bench": {**rc(tr_hit_bench), "share_rows_pct": pct(len(tr_hit_bench), len(tr_all))},
            "bench_rows_sharing_13gram_with_train": {**rc(bench_hit_train), "share_rows_pct": pct(len(bench_hit_train), len(bench))},
        },
        "note": "benchmark_urduSpeech_test.jsonl is exactly the manifest's test split (1,000 rows): text == text_roman, source == 'us-cs-test', no clip/roman_raw/split columns. It is NOT a held-out external test set relative to the manifest train split (see leakage).",
    }

    # ---------------- cleaning simulation ----------------
    res_default = C.clean_rows(rows, cfg, text_infos=infos)
    clean_sum = res_default["summary"]

    # hard-filter drops by split (primary + independent)
    hf_by_split: Dict[str, Any] = {}
    for sp in ("train", "test"):
        sub = [(r, i) for r, i in zip(rows, infos) if r["split"] == sp]
        ind: Dict[str, Dict[str, Any]] = collections.OrderedDict()
        prim: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
        for r, i in sub:
            flags = C.row_hard_flags(r, i, cfg)
            for f in flags:
                ind.setdefault(f, []).append(r)
            if flags:
                prim[flags[0]].append(r)
        hf_by_split[sp] = {
            "input": rc([r for r, _ in sub]),
            "flags_independent": {k: rc(v) for k, v in ind.items()},
            "drops_primary": {k: rc(v) for k, v in prim.items()},
            "dropped_total": rc([r for r, i in sub if C.row_hard_flags(r, i, cfg)]),
            "passed": rc([r for r, i in sub if not C.row_hard_flags(r, i, cfg)]),
        }

    # scenarios for dedup modes
    scenarios: Dict[str, Any] = {}
    for mode in ("off", "cross", "within", "all"):
        if mode == cfg.ngram_dedup:
            s = clean_sum
        else:
            s = C.clean_rows(rows, dataclasses_replace(cfg, ngram_dedup=mode), text_infos=infos)["summary"]
        scenarios[f"ngram_{mode}"] = {
            "train_rows": s["final"]["train"]["rows"], "train_hours": s["final"]["train"]["hours"],
            "test_rows": s["final"]["test"]["rows"], "test_hours": s["final"]["test"]["hours"],
            "total_rows": s["final"]["total"]["rows"], "total_hours": s["final"]["total"]["hours"],
            "within_train_removed_rows": s["ngram_dedup"]["within_train_removed"]["rows"],
            "within_train_removed_hours": s["ngram_dedup"]["within_train_removed"]["hours"],
            "residual_train_test_ngram_pairs_rows": {
                "train": s["ngram_dedup"]["train_rows_sharing_ngram_with_test_after"],
                "test": s["ngram_dedup"]["test_rows_sharing_ngram_with_train_after"],
            },
        }
    s_nod = C.clean_rows(rows, dataclasses_replace(cfg, exact_dedup=False), text_infos=infos)["summary"]
    scenarios["exact_off_ngram_cross"] = {
        "train_rows": s_nod["final"]["train"]["rows"], "train_hours": s_nod["final"]["train"]["hours"],
        "test_rows": s_nod["final"]["test"]["rows"], "test_hours": s_nod["final"]["test"]["hours"],
        "total_rows": s_nod["final"]["total"]["rows"], "total_hours": s_nod["final"]["total"]["hours"],
    }
    cleaned_apostrophe_rows = {
        "train": sum(1 for r in res_default["train"] if "'" in r["text"]),
        "test": sum(1 for r in res_default["test"] if "'" in r["text"]),
        "train_text_ne_text_roman": sum(1 for r in res_default["train"] if r["text"] != r["text_roman"]),
        "test_text_ne_text_roman": sum(1 for r in res_default["test"] if r["text"] != r["text_roman"]),
    }
    report["clean_simulation"] = {
        "summary": clean_sum,
        "hard_filter_by_split": hf_by_split,
        "scenarios": scenarios,
        "cleaned_apostrophes": cleaned_apostrophe_rows,
    }

    # ---------------- headline summary ----------------
    report["headline"] = {
        "rows": N, "hours": round(total_hours, 4),
        "train_rows": by_split["train"]["rows"], "train_hours": by_split["train"]["hours"],
        "test_rows": by_split["test"]["rows"], "test_hours": by_split["test"]["hours"],
        "duration_min": report["duration"]["overall"]["min"],
        "duration_median": report["duration"]["overall"]["median"],
        "duration_p90": report["duration"]["overall"]["p90"],
        "duration_max": report["duration"]["overall"]["max"],
        "gt_28s_rows": len(gt28), "gt_28s_hours": round(hrs(gt28), 4),
        "gt_30s_rows": len(gt30), "gt_30s_hours": round(hrs(gt30), 4),
        "le_28s_rows": N - len(gt28), "le_28s_hours": round(hrs([r for r in rows if r["duration_s"] <= 28.0]), 4),
        "speakers": len(spk_rows), "train_speakers": len(tr_spk), "test_speakers": len(te_spk),
        "nonascii_roman_raw_rows": mixed_raw["rows_with_nonascii"],
        "nonascii_text_roman_rows": mixed_txt["rows_with_nonascii"],
        "exact_dup_groups": dup_tr["dup_groups"], "exact_dup_redundant_rows": dup_tr["redundant_rows"],
        "cross_split_exact_shared_texts": dup_tr["cross_split"]["shared_distinct_texts"],
        "clean_train_rows": clean_sum["final"]["train"]["rows"], "clean_train_hours": clean_sum["final"]["train"]["hours"],
        "clean_test_rows": clean_sum["final"]["test"]["rows"], "clean_test_hours": clean_sum["final"]["test"]["hours"],
    }
    return report


def dataclasses_replace(obj: Any, **kw: Any) -> Any:
    import dataclasses
    return dataclasses.replace(obj, **kw)


# --------------------------------------------------------------------------------------
# Markdown rendering
# --------------------------------------------------------------------------------------


def render_markdown(rep: Dict[str, Any]) -> str:
    H = rep["headline"]
    meta = rep["meta"]
    L: List[str] = []
    A = L.append

    A("# WP-CS — UrduSpeech US-CS romanized manifest analysis")
    A("")
    A(f"Generated: {meta['generated_utc']} · script: `analyze_us_cs.py` · input: `data_backup/urduSpeech_roman.jsonl` "
      f"({meta['input']['bytes']:,} bytes, sha256 `{meta['input']['sha256'][:16]}…`) · "
      f"benchmark: `data_backup/benchmark_urduSpeech_test.jsonl` (sha256 `{meta['benchmark']['sha256'][:16]}…`)")
    A("")
    A("> Source: **UrduSpeech US-CS** (code-switched), license **CC-BY-4.0**, 16,021 rows / 67.529 h. "
      "All counts below come from the local manifest; machine-readable numbers are in `report.json`.")
    A("")

    # ---- TL;DR ----
    A("## TL;DR")
    A("")
    A(f"- **Inventory:** {H['rows']:,} rows / **{H['hours']:.3f} h**; train {H['train_rows']:,} rows / {H['train_hours']:.3f} h, "
      f"test {H['test_rows']:,} rows / {H['test_hours']:.3f} h; 12 categories; {H['speakers']:,} speakers "
      f"({H['train_speakers']:,} train / {H['test_speakers']:,} test, **0 overlap**).")
    A(f"- **Duration:** min {H['duration_min']:.2f} s, median {H['duration_median']:.2f} s, p90 {H['duration_p90']:.2f} s, "
      f"max {H['duration_max']:.2f} s. **>{28} s: {H['gt_28s_rows']:,} rows / {H['gt_28s_hours']:.3f} h**; "
      f"**>30 s: {H['gt_30s_rows']:,} rows / {H['gt_30s_hours']:.3f} h**. After the ≤28 s cap: {H['le_28s_rows']:,} rows / {H['le_28s_hours']:.3f} h.")
    A(f"- **Mixed script:** `roman_raw` has non-ASCII characters in **{H['nonascii_roman_raw_rows']} rows** "
      f"({rep['mixed_script']['roman_raw']['hours']:.3f} h): Arabic {rep['mixed_script']['roman_raw']['scripts'].get('Arabic', {}).get('rows', 0)} rows, "
      f"Devanagari {rep['mixed_script']['roman_raw']['scripts'].get('Devanagari', {}).get('rows', 0)}, "
      f"Cyrillic {rep['mixed_script']['roman_raw']['scripts'].get('Cyrillic', {}).get('rows', 0)}, "
      f"Latin-extended {rep['mixed_script']['roman_raw']['scripts'].get('Latin (extended)', {}).get('rows', 0)}, "
      f"plus CJK/Bengali. `text_roman` has **0** non-ASCII rows because it is a lossy ASCII fold "
      "(non-`[a-z0-9]` → space), which leaves broken fragments (e.g. `memوری` → `mem`).")
    D = rep["degeneration"]
    A(f"- **Degeneration (raw manifest):** short 1-word {D['short']['one_word']['rows']} rows; ≥200 words {D['long']['ge_200_words']['rows']} rows; "
      f"repetition loops {D['repetition']['hard_union']['rows']} rows / {D['repetition']['hard_union']['hours']:.3f} h; "
      f"numeric loops {D['numeric_loop']['hard_union']['rows']} rows / {D['numeric_loop']['hard_union']['hours']:.3f} h; "
      f"length-ratio outliers (<0.5 or >2.0) {D['length_ratio']['hard_union_lt0.5_or_gt2.0']['rows']} rows / {D['length_ratio']['hard_union_lt0.5_or_gt2.0']['hours']:.3f} h.")
    A(f"- **Hard text rules excluding duration (script + degeneration):** {D['union']['non_duration_rules_union']['rows']} rows / "
      f"{D['union']['non_duration_rules_union']['hours']:.3f} h ({D['union']['non_duration_rules_union']['share_rows_pct']:.2f}% of rows); "
      f"degeneration only (short/long/repetition/numeric/ratio, no script): {D['union']['degeneration_only_union']['rows']} rows / "
      f"{D['union']['degeneration_only_union']['hours']:.3f} h ({D['union']['degeneration_only_union']['share_rows_pct']:.2f}%).")
    DUP = rep["duplicates"]
    A(f"- **Exact duplicates (`text_roman`):** {DUP['exact_text_roman']['dup_groups']} groups, {DUP['exact_text_roman']['rows_in_dup_groups']} rows, "
      f"{DUP['exact_text_roman']['redundant_rows']} redundant rows ({DUP['exact_text_roman']['redundant_hours']:.3f} h); "
      f"**{DUP['exact_text_roman']['cross_split']['shared_distinct_texts']} texts are shared between train and test** "
      f"({DUP['exact_text_roman']['cross_split']['test_rows']} test rows / {DUP['exact_text_roman']['cross_split']['train_rows']} train rows).")
    AP = rep["apostrophes"]
    A(f"- **Apostrophes:** `roman_raw` contains an ASCII apostrophe in {AP['roman_raw']['rows_with_any_apostrophe']:,} rows "
      f"({AP['roman_raw']['hours_with_any_apostrophe']:.3f} h), with {AP['roman_raw']['apostrophe_tokens']:,} word-internal apostrophe tokens "
      f"({AP['roman_raw']['distinct_forms']} forms) in {AP['roman_raw']['rows_with_apostrophe']:,} rows; `text_roman` has **0 apostrophes** and "
      f"**{AP['text_roman']['rows_with_split_contraction']:,} rows with split contractions** (`it s`, `i m`, `don t`, `ma am`, …; "
      f"{AP['text_roman']['split_pairs_total']:,} pairs), all recoverable from `roman_raw`.")
    NUM = rep["numbers"]
    A(f"- **Numbers:** digits in {NUM['digits']['rows']:,} rows ({NUM['digits']['share_rows_pct']:.2f}%, {NUM['digits']['hours']:.3f} h), "
      f"{NUM['digits']['tokens']:,} digit tokens; English number words in {NUM['english_number_words']['rows']:,} rows; "
      f"Urdu number words in {NUM['urdu_number_words']['rows']:,} rows (dominated by `ek` 7,479 and `do` 945).")
    BO = rep["benchmark_overlap"]
    A(f"- **Benchmark overlap:** `benchmark_urduSpeech_test.jsonl` is **exactly the manifest test split** "
      f"({BO['matching']['bench_audio_found_in_manifest']:,}/{BO['benchmark_rows']:,} audio match, text == `text_roman` for "
      f"{BO['matching']['bench_text_equals_manifest_text_roman']:,}/{BO['benchmark_rows']:,}). It is not independent of train: "
      f"**{BO['leakage_raw_manifest']['bench_rows_sharing_13gram_with_train']['rows']} benchmark rows share a 13-gram with train** "
      f"and {BO['leakage_raw_manifest']['train_rows_sharing_13gram_with_bench']['rows']} train rows share a 13-gram with the benchmark.")
    CS = rep["clean_simulation"]["summary"]
    A(f"- **Cleaning simulation (`clean_us_cs.py` default: ≤28 s, script, degeneration, exact dedup, 13-gram cross-split):** "
      f"{CS['hard_filter']['dropped_total']['rows']:,} rows dropped by hard filters → {CS['hard_filter']['passed']['total']['rows']:,} rows / "
      f"{CS['hard_filter']['passed']['total']['hours']:.3f} h pass; final **train {CS['final']['train']['rows']:,} rows / {CS['final']['train']['hours']:.3f} h**, "
      f"**test {CS['final']['test']['rows']:,} rows / {CS['final']['test']['hours']:.3f} h**, total "
      f"**{CS['final']['total']['rows']:,} rows / {CS['final']['total']['hours']:.3f} h**, 0 exact/13-gram train↔test overlap, 0 speaker overlap.")
    A("")

    # ---- 1 inventory ----
    A("## 1. Rows and hours")
    A("")
    A("### 1.1 By split")
    A("")
    bs = rep["by_split"]
    A(md_table(
        ["split", "rows", "% rows", "hours", "% hours", "speakers", "max clips/speaker", "median s", "p90 s", "max s", ">28 s rows", ">28 s hours", ">30 s rows", ">30 s hours"],
        [[sp, bs[sp]["rows"], bs[sp]["share_rows_pct"], bs[sp]["hours"], bs[sp]["share_hours_pct"], bs[sp]["speakers"],
          bs[sp]["clips_per_speaker_max"], bs[sp]["duration_median"], bs[sp]["duration_p90"], bs[sp]["duration_max"],
          bs[sp]["gt_28s_rows"], bs[sp]["gt_28s_hours"], bs[sp]["gt_30s_rows"], bs[sp]["gt_30s_hours"]]
         for sp in ("train", "test", "total")]))
    A("")
    A("### 1.2 By category")
    A("")
    A(md_table(
        ["category", "rows", "% rows", "hours", "% hours", "speakers", "min s", "median s", "mean s", "p90 s", "max s", ">28 s rows", ">28 s hours", "≤28 s rows", "≤28 s hours"],
        [[c["category"], c["rows"], c["share_rows_pct"], c["hours"], c["share_hours_pct"], c["speakers"], c["duration_min"],
          c["duration_median"], c["duration_mean"], c["duration_p90"], c["duration_max"], c["gt_28s_rows"], c["gt_28s_hours"],
          c["le_28s_rows"], c["le_28s_hours"]] for c in rep["by_category"]]))
    A("")
    A("### 1.3 Split × category (rows / hours)")
    A("")
    A(md_table(
        ["category", "train rows", "train hours", "train >28 s rows", "test rows", "test hours", "test >28 s rows"],
        [[x["category"], x["train_rows"], x["train_hours"], x["train_gt_28s_rows"], x["test_rows"], x["test_hours"], x["test_gt_28s_rows"]]
         for x in rep["by_split_category"]]))
    A("")

    # ---- 2 duration ----
    A("## 2. Duration distribution")
    A("")
    dur = rep["duration"]
    A(md_table(
        ["scope", "n", "min", "p1", "p5", "median", "mean", "p90", "p95", "p99", "max"],
        [["all", dur["overall"]["n"], dur["overall"]["min"], dur["overall"]["p1"], dur["overall"]["p5"], dur["overall"]["median"],
          dur["overall"]["mean"], dur["overall"]["p90"], dur["overall"]["p95"], dur["overall"]["p99"], dur["overall"]["max"]],
         ["train", dur["by_split"]["train"]["n"], dur["by_split"]["train"]["min"], dur["by_split"]["train"]["p1"], dur["by_split"]["train"]["p5"],
          dur["by_split"]["train"]["median"], dur["by_split"]["train"]["mean"], dur["by_split"]["train"]["p90"], dur["by_split"]["train"]["p95"],
          dur["by_split"]["train"]["p99"], dur["by_split"]["train"]["max"]],
         ["test", dur["by_split"]["test"]["n"], dur["by_split"]["test"]["min"], dur["by_split"]["test"]["p1"], dur["by_split"]["test"]["p5"],
          dur["by_split"]["test"]["median"], dur["by_split"]["test"]["mean"], dur["by_split"]["test"]["p90"], dur["by_split"]["test"]["p95"],
          dur["by_split"]["test"]["p99"], dur["by_split"]["test"]["max"]]]))
    A("")
    A(f"- Rows exactly at 28.0 s: **{dur['exact_28_0_rows']}** (kept by the ≤28.0 s rule); exactly 30.0 s: **{dur['exact_30_0_rows']}**.")
    A(f"- **>28 s:** {dur['gt_28s']['rows']:,} rows / {dur['gt_28s']['hours']:.3f} h ({dur['gt_28s']['share_rows_pct']:.2f}% of rows, "
      f"{dur['gt_28s']['share_hours_pct']:.2f}% of hours) — train {dur['gt_28s']['by_split']['train']['rows']:,} rows / {dur['gt_28s']['by_split']['train']['hours']:.3f} h, "
      f"test {dur['gt_28s']['by_split']['test']['rows']} rows / {dur['gt_28s']['by_split']['test']['hours']:.3f} h.")
    A(f"- **>30 s:** {dur['gt_30s']['rows']:,} rows / {dur['gt_30s']['hours']:.3f} h ({dur['gt_30s']['share_rows_pct']:.2f}% of rows, "
      f"{dur['gt_30s']['share_hours_pct']:.2f}% of hours) — train {dur['gt_30s']['by_split']['train']['rows']:,} rows / {dur['gt_30s']['by_split']['train']['hours']:.3f} h, "
      f"test {dur['gt_30s']['by_split']['test']['rows']} rows / {dur['gt_30s']['by_split']['test']['hours']:.3f} h.")
    A(f"- ≤28 s: {dur['le_28s']['rows']:,} rows / {dur['le_28s']['hours']:.3f} h. Cutting >28 s alone removes "
      f"{dur['gt_28s']['share_hours_pct']:.2f}% of raw audio hours.")
    A("")
    A(md_table(["duration bin", "rows", "hours"], [[b["bin"], b["rows"], b["hours"]] for b in dur["bins"]]))
    A("")

    # ---- 3 mixed script ----
    A("## 3. Mixed script (roman_raw vs text_roman)")
    A("")
    mr = rep["mixed_script"]["roman_raw"]
    mt = rep["mixed_script"]["text_roman"]
    A(f"`roman_raw`: **{mr['rows_with_nonascii']} rows** ({mr['hours']:.3f} h, {mr['share_rows_pct']:.3f}% of rows) contain at least one non-ASCII character; "
      f"{mr['distinct_nonascii_chars']} distinct non-ASCII characters, {mr['nonascii_char_total']} character occurrences. "
      f"Split: train {mr['by_split']['train']['rows']} rows / {mr['by_split']['train']['hours']:.3f} h, test {mr['by_split']['test']['rows']} rows / {mr['by_split']['test']['hours']:.3f} h.")
    A("")
    A(md_table(
        ["script (roman_raw)", "distinct chars", "char occurrences", "rows", "hours", "train rows", "test rows", "characters"],
        [[sc, v["distinct_chars"], v["char_count"], v["rows"], v["hours"], v["by_split"]["train"]["rows"], v["by_split"]["test"]["rows"],
          " ".join(f"{ch}×{n}" for ch, n in list(v["chars"].items())[:12])]
         for sc, v in mr["scripts"].items()]))
    A("")
    A(f"`text_roman`: **{mt['rows_with_nonascii']} rows** with non-ASCII characters, {mt['distinct_nonascii_chars']} distinct characters. "
      f"This is structural: the fold rule `{mt['lossy_fold_rule']}` matches **all 16,021/16,021 rows** "
      f"(mismatches: {mt['lossy_fold_mismatches']}). Non-ASCII letters are replaced by spaces, so Arabic/Cyrillic words are deleted and leave fragments "
      "(e.g. `memوری` → `mem`, `aqlamندی` → `aqlam`, `mериyan` → `m yan`, `bандon` → `b on`, `fiancée` → `fianc e`). "
      "Cleaning must therefore inspect `roman_raw` and use it as the text base; checking only `text_roman` would miss all 68 rows. "
      "The non-ASCII rule drops all 68 rows (0.449 h) including the 22 Latin-extended rows (0.135 h, mostly French loanwords such as `sauté`, `clichéd`, `fiancée`); "
      "folding those diacritics to ASCII would be a safe alternative if WP-SPEC prefers to keep them.")
    A("")
    A("Examples (roman_raw → text_roman):")
    A("")
    A(md_table(
        ["clip", "split", "dur s", "script", "chars", "roman_raw excerpt", "text_roman excerpt"],
        [[e["clip"], e["split"], e["duration_s"], ",".join(e["scripts"]), "".join(e["nonascii_chars"])[:8],
          e["roman_raw_excerpt"], e["text_roman_excerpt"]] for e in mr["examples"]]))
    A("")
    src_note = rep["mixed_script"]["source_text_note"]["rows_by_script"]
    dev = src_note.get("Devanagari", {"rows": 0, "hours": 0.0})
    gur = src_note.get("Gurmukhi", {"rows": 0, "hours": 0.0})
    A(f"Side note — `source_text` is Urdu-script by design, but it also contains source-side script noise: "
      f"Devanagari in {dev['rows']} rows ({dev['hours']:.3f} h), Gurmukhi in {gur['rows']} rows, plus a few Bengali/Gujarati/Telugu/Hebrew characters. "
      "This is a property of the upstream UrduSpeech transcript, not of the romanizer; WP-VER should keep it in mind when back-transliterating.")
    A("")

    # ---- 4 degeneration ----
    A("## 4. Degeneration flags")
    A("")
    A("Definitions: *word run* = identical consecutive tokens; *n-gram run* = number of consecutive non-overlapping repeats "
      "(e.g. `j h j h j h` = bigram run 3; `ishq lara ishq lara ishq lara` = bigram/trigram run 3). "
      "Length ratio = `words(text_roman) / source_words(source_text)` with `[..]`/`(..)` annotations removed from source.")
    A("")
    A("### 4.1 Short and long")
    A("")
    S = D["short"]; LG = D["long"]
    A(md_table(
        ["flag", "rows", "hours", "% rows", "train rows", "test rows"],
        [["1 word (short hard)", S["one_word"]["rows"], S["one_word"]["hours"], S["one_word"]["share_rows_pct"], S["one_word"]["by_split"]["train"]["rows"], S["one_word"]["by_split"]["test"]["rows"]],
         ["≤2 words", S["le_2_words"]["rows"], S["le_2_words"]["hours"], S["le_2_words"]["share_rows_pct"], "", ""],
         ["≤3 words", S["le_3_words"]["rows"], S["le_3_words"]["hours"], S["le_3_words"]["share_rows_pct"], S["le_3_words"]["by_split"]["train"]["rows"], S["le_3_words"]["by_split"]["test"]["rows"]],
         ["≥150 words", LG["ge_150_words"]["rows"], LG["ge_150_words"]["hours"], LG["ge_150_words"]["share_rows_pct"], "", ""],
         ["≥200 words (long hard)", LG["ge_200_words"]["rows"], LG["ge_200_words"]["hours"], LG["ge_200_words"]["share_rows_pct"], LG["ge_200_words"]["by_split"]["train"]["rows"], LG["ge_200_words"]["by_split"]["test"]["rows"]],
         ["≥250 words", LG["ge_250_words"]["rows"], LG["ge_250_words"]["hours"], LG["ge_250_words"]["share_rows_pct"], "", ""]]))
    A("")
    wd = S["word_count_distribution"]
    A(f"Word-count distribution: min {wd['min']:.0f}, p1 {wd['p1']:.0f}, median {wd['median']:.0f}, mean {wd['mean']:.1f}, p90 {wd['p90']:.0f}, p99 {wd['p99']:.0f}, max {wd['max']:.0f}. "
      f"1-word examples: " + ", ".join(f"`{e['text_roman']}` ({e['clip']}, {e['duration_s']} s)" for e in S["one_word"]["examples"][:10]) + ".")
    A("")
    A("### 4.2 Repetition")
    A("")
    R = D["repetition"]
    A(md_table(
        ["flag", "rows", "hours"],
        [["word run ≥3 (soft when exactly 3)", R["word_run_ge_3"]["rows"], R["word_run_ge_3"]["hours"]],
         ["word run ≥4 (hard)", R["word_run_ge_4"]["rows"], R["word_run_ge_4"]["hours"]],
         ["word run ≥5", R["word_run_ge_5"]["rows"], R["word_run_ge_5"]["hours"]],
         ["bigram run ≥3 (hard)", R["bigram_run_ge_3"]["rows"], R["bigram_run_ge_3"]["hours"]],
         ["bigram run ≥4", R["bigram_run_ge_4"]["rows"], R["bigram_run_ge_4"]["hours"]],
         ["trigram run ≥3 (hard)", R["trigram_run_ge_3"]["rows"], R["trigram_run_ge_3"]["hours"]],
         ["trigram run ≥4", R["trigram_run_ge_4"]["rows"], R["trigram_run_ge_4"]["hours"]],
         ["**hard union** (word≥4 OR bigram≥3 OR trigram≥3)", R["hard_union"]["rows"], R["hard_union"]["hours"]],
         ["word run ==3 only (soft, kept)", R["soft_word_run_eq_3_only"]["rows"], R["soft_word_run_eq_3_only"]["hours"]]]))
    A("")
    A(f"Hard-union split: train {R['hard_union']['by_split']['train']['rows']} rows / {R['hard_union']['by_split']['train']['hours']:.3f} h, "
      f"test {R['hard_union']['by_split']['test']['rows']} rows / {R['hard_union']['by_split']['test']['hours']:.3f} h. "
      f"Longest word run in the corpus: {R['max_word_run']} tokens. "
      "For context, non-consecutive repeats are much broader and mostly natural (`you know`, `i think`): "
      f"any 2-gram ≥3× in {R['any_ngram_repeated_ge3_context']['2gram_anywhere_ge3']['rows']:,} rows, "
      f"3-gram ≥3× in {R['any_ngram_repeated_ge3_context']['3gram_anywhere_ge3']['rows']:,}, "
      f"4-gram ≥3× in {R['any_ngram_repeated_ge3_context']['4gram_anywhere_ge3']['rows']:,} — not used as a hard rule.")
    A("")
    A("Top repetition examples:")
    A("")
    A(md_table(
        ["clip", "split", "dur s", "words", "word run", "bigram run", "trigram run", "text excerpt"],
        [[e["clip"], e["split"], e["duration_s"], e["words"], f"{e['max_word_run']}×'{e['max_word_run_token']}'",
          f"{e['max_bigram_run']}×[{e['max_bigram']}]", f"{e['max_trigram_run']}×[{e['max_trigram']}]", e["text_excerpt"]]
         for e in R["examples"][:12]]))
    A("")
    A("### 4.3 Numeric loops")
    A("")
    NL = D["numeric_loop"]
    A(md_table(
        ["flag", "rows", "hours"],
        [["≥20-digit token", NL["giant_digit_token_ge20"]["rows"], NL["giant_digit_token_ge20"]["hours"]],
         ["same number repeated ≥4× consecutively", NL["same_num_run_ge4"]["rows"], NL["same_num_run_ge4"]["hours"]],
         ["constant-step numeric run ≥12 tokens", NL["arith_run_ge12"]["rows"], NL["arith_run_ge12"]["hours"]],
         ["≥50% digit tokens (≥8 tokens)", NL["digit_share_ge50pct_ge8_tokens"]["rows"], NL["digit_share_ge50pct_ge8_tokens"]["hours"]],
         ["**hard union**", NL["hard_union"]["rows"], NL["hard_union"]["hours"]],
         ["soft: 8–19-digit token", NL["soft_long_digit_8_19"]["rows"], NL["soft_long_digit_8_19"]["hours"]],
         ["soft: same number ×3", NL["soft_same_num_run_3"]["rows"], NL["soft_same_num_run_3"]["hours"]],
         ["soft: arithmetic run 5–11", NL["soft_arith_run_5_11"]["rows"], NL["soft_arith_run_5_11"]["hours"]]]))
    A("")
    A(f"Hard-union split: train {NL['hard_union']['by_split']['train']['rows']} rows / {NL['hard_union']['by_split']['train']['hours']:.3f} h, "
      f"test {NL['hard_union']['by_split']['test']['rows']} rows / {NL['hard_union']['by_split']['test']['hours']:.3f} h. All hard-union rows:")
    A("")
    A(md_table(
        ["clip", "split", "dur s", "words", "digit toks", "max len", "same run", "arith run", "excerpt"],
        [[x["clip"], x["split"], x["duration_s"], x["words"], x["digit_tokens"], x["max_digit_len"],
          f"{x['same_num_run']}×{x['same_num_token']}" if x["same_num_run"] else "", f"{x['arith_run']} (step {x['arith_step']})" if x["arith_run"] >= 5 else "",
          x["text_excerpt"]] for x in NL["rows"]]))
    A("")
    A("The soft cases are kept: `10000000` (crore) and `03366110002` (a phone number) are legitimate long numbers, and 5–11-token counts "
      "(e.g. `2 3 4 5 6 7 8 9 10 11 12 din baad`) are natural speech.")
    A("")
    A("### 4.4 Length-ratio outliers")
    A("")
    LR = D["length_ratio"]
    rd = LR["distribution"]
    A(f"Ratio distribution (n={rd['n']:,}): min {rd['min']}, p1 {rd['p1']}, p5 {rd['p5']}, median {rd['median']}, mean {rd['mean']}, p95 {rd['p95']}, p99 {rd['p99']}, max {rd['max']}.")
    A("")
    A(md_table(
        ["threshold", "rows", "hours"],
        [["< 0.4", LR["lt_0.4"]["rows"], LR["lt_0.4"]["hours"]],
         ["< 0.5 (hard)", LR["lt_0.5"]["rows"], LR["lt_0.5"]["hours"]],
         ["[0.5, 0.6) (soft)", LR["[0.5,0.6)"]["rows"], LR["[0.5,0.6)"]["hours"]],
         ["> 1.5 (soft)", LR["gt_1.5"]["rows"], LR["gt_1.5"]["hours"]],
         ["> 2.0 (hard)", LR["gt_2.0"]["rows"], LR["gt_2.0"]["hours"]],
         ["> 2.5", LR["gt_2.5"]["rows"], LR["gt_2.5"]["hours"]],
         ["> 3.0", LR["gt_3.0"]["rows"], LR["gt_3.0"]["hours"]],
         ["**hard union** (<0.5 or >2.0)", LR["hard_union_lt0.5_or_gt2.0"]["rows"], LR["hard_union_lt0.5_or_gt2.0"]["hours"]]]))
    A("")
    hu = LR["hard_union_lt0.5_or_gt2.0"]
    A(f"Hard union: {hu['rows']} rows / {hu['hours']:.3f} h — low (<0.5): {hu['low_lt_0.5']['rows']} rows / {hu['low_lt_0.5']['hours']:.3f} h; "
      f"high (>2.0): {hu['high_gt_2.0']['rows']} rows / {hu['high_gt_2.0']['hours']:.3f} h. "
      f"Split: train {hu['by_split']['train']['rows']} rows, test {hu['by_split']['test']['rows']} rows. "
      "Most high-ratio rows are already repetition/numeric loops; low-ratio rows are mostly 1-word clips whose source contains fillers "
      "(`Um`, `Oh`, `[laughter]`), plus a few genuinely truncated/mismatched transcripts.")
    A("")
    A("All length-ratio hard-union rows (clip, ratio, other hard flags, text excerpt):")
    A("")
    A(md_table(
        ["clip", "split", "dur s", "words", "source words", "ratio", "other hard flags", "text excerpt"],
        [[x["clip"], x["split"], x["duration_s"], x["words"], x["source_words"], x["ratio"], ",".join(x["other_hard_flags"]) or "-", x["text_excerpt"]]
         for x in LR["rows"]]))
    A("")
    A("### 4.5 Hard-rule unions (independent flags; rows can violate several)")
    A("")
    U = D["union"]
    A(f"- Non-duration rules union (script, short, long, repetition, numeric, ratio): **{U['non_duration_rules_union']['rows']} rows / {U['non_duration_rules_union']['hours']:.3f} h** "
      f"({U['non_duration_rules_union']['share_rows_pct']:.2f}% of rows) — train {U['non_duration_rules_union']['by_split']['train']['rows']} rows / {U['non_duration_rules_union']['by_split']['train']['hours']:.3f} h, "
      f"test {U['non_duration_rules_union']['by_split']['test']['rows']} rows / {U['non_duration_rules_union']['by_split']['test']['hours']:.3f} h.")
    A(f"- Degeneration only (short, long, repetition, numeric, ratio — excluding script and duration): **{U['degeneration_only_union']['rows']} rows / {U['degeneration_only_union']['hours']:.3f} h** "
      f"({U['degeneration_only_union']['share_rows_pct']:.2f}% of rows) — train {U['degeneration_only_union']['by_split']['train']['rows']} rows / {U['degeneration_only_union']['by_split']['train']['hours']:.3f} h, "
      f"test {U['degeneration_only_union']['by_split']['test']['rows']} rows / {U['degeneration_only_union']['by_split']['test']['hours']:.3f} h.")
    A(f"- Including duration >28 s (all hard rules): **{U['all_hard_rules_union_incl_duration']['rows']:,} rows / {U['all_hard_rules_union_incl_duration']['hours']:.3f} h** "
      f"({U['all_hard_rules_union_incl_duration']['share_rows_pct']:.2f}% of rows).")
    A(f"- Rows with ≥2 hard text flags: {U['multi_flag_rows']['text_rules']}; with ≥2 hard flags including duration: {U['multi_flag_rows']['all_rules']}.")
    A("")
    rules = ["duration_over_cap", "non_ascii_script", "short_lt_min_words", "long_ge_max_words", "repetition_loop", "numeric_loop", "length_ratio_outlier"]
    A("Pairwise overlap matrix (row counts):")
    A("")
    A(md_table(["rule"] + rules, [[a] + [U["pairwise_overlap_rows"][a][b] for b in rules] for a in rules]))
    A("")

    # ---- 5 duplicates ----
    A("## 5. Exact duplicate texts")
    A("")
    dt = DUP["exact_text_roman"]
    A(md_table(
        ["key", "unique texts", "dup groups", "rows in dup groups", "redundant rows", "redundant hours", "max group", "train dup groups (redundant)", "test dup groups (redundant)"],
        [["text_roman", dt["unique"], dt["dup_groups"], dt["rows_in_dup_groups"], dt["redundant_rows"], dt["redundant_hours"], dt["max_group_size"],
          f"{dt['by_split']['train']['dup_groups']} ({dt['by_split']['train']['redundant_rows']})", f"{dt['by_split']['test']['dup_groups']} ({dt['by_split']['test']['redundant_rows']})"],
         ["roman_raw", DUP["exact_roman_raw"]["unique"], DUP["exact_roman_raw"]["dup_groups"], DUP["exact_roman_raw"]["rows_in_dup_groups"],
          DUP["exact_roman_raw"]["redundant_rows"], DUP["exact_roman_raw"]["redundant_hours"], DUP["exact_roman_raw"]["max_group_size"],
          f"{DUP['exact_roman_raw']['by_split']['train']['dup_groups']} ({DUP['exact_roman_raw']['by_split']['train']['redundant_rows']})",
          f"{DUP['exact_roman_raw']['by_split']['test']['dup_groups']} ({DUP['exact_roman_raw']['by_split']['test']['redundant_rows']})"]]))
    A("")
    cs = dt["cross_split"]
    A(f"Cross-split exact overlap (`text_roman`): **{cs['shared_distinct_texts']} distinct texts** appear in both train and test, covering "
      f"**{cs['test_rows']} test rows ({cs['test_hours']:.3f} h)** and **{cs['train_rows']} train rows ({cs['train_hours']:.3f} h)**. "
      "These are different speakers saying the same line (drama dialogues such as `bye allah hafiz`), so they are content leakage even though speaker IDs are disjoint.")
    A("")
    A("Top duplicate groups (`text_roman`):")
    A("")
    A(md_table(
        ["count", "splits", "categories", "speakers", "text", "clips"],
        [[g["count"], ",".join(f"{k}:{v}" for k, v in sorted(g["splits"].items())), ",".join(g["categories"]), g["speakers"], excerpt(g["text"], 90), ", ".join(g["clips"][:4])]
         for g in dt["top_groups"][:12]]))
    A("")
    NG = DUP["ngram_13_raw_manifest"]
    A("13-gram content overlap on the raw manifest (train/test):")
    A("")
    A(md_table(
        ["measure", "rows", "hours", "% of split"],
        [["test rows sharing ≥1 13-gram with train", NG["test_rows_sharing_with_train"]["rows"], NG["test_rows_sharing_with_train"]["hours"], NG["test_rows_sharing_with_train"]["share_rows_pct"]],
         ["train rows sharing ≥1 13-gram with test", NG["train_rows_sharing_with_test"]["rows"], NG["train_rows_sharing_with_test"]["hours"], NG["train_rows_sharing_with_test"]["share_rows_pct"]],
         ["train rows sharing ≥1 13-gram with another train row", NG["train_rows_sharing_with_another_train_row"]["rows"], NG["train_rows_sharing_with_another_train_row"]["hours"], NG["train_rows_sharing_with_another_train_row"]["share_rows_pct"]],
         ["test rows sharing ≥1 13-gram with another test row", NG["test_rows_sharing_with_another_test_row"]["rows"], NG["test_rows_sharing_with_another_test_row"]["hours"], NG["test_rows_sharing_with_another_test_row"]["share_rows_pct"]],
         ["after ≤28 s only: test rows sharing with train", NG["after_le28s_filter"]["test_rows_sharing_with_train"]["rows"], NG["after_le28s_filter"]["test_rows_sharing_with_train"]["hours"], ""],
         ["after ≤28 s only: train rows sharing with test", NG["after_le28s_filter"]["train_rows_sharing_with_test"]["rows"], NG["after_le28s_filter"]["train_rows_sharing_with_test"]["hours"], ""]]))
    A("")

    # ---- 6 apostrophes ----
    A("## 6. Apostrophes and contractions")
    A("")
    ar = AP["roman_raw"]; at = AP["text_roman"]
    A(f"- `roman_raw`: **{ar['rows_with_any_apostrophe']:,} rows** ({ar['hours_with_any_apostrophe']:.3f} h, {ar['share_rows_with_any_apostrophe_pct']:.2f}%) contain any ASCII apostrophe; "
      f"word-internal apostrophes (`letter'letter`) occur in {ar['rows_with_apostrophe']:,} rows with {ar['apostrophe_tokens']:,} tokens and {ar['distinct_forms']} distinct forms. "
      f"Contraction-like forms: {ar['contraction_tokens']:,} tokens; possessive/other (`god's`, `pakistan's`, `ma'am`, …): {ar['possessive_or_other_tokens']} tokens. "
      f"Curly apostrophes: {ar['curly_apostrophe_rows']} rows. Uppercase letters in roman_raw: {at['rows_roman_raw_has_uppercase']} rows ({at['rows_roman_raw_has_uppercase_hours']:.3f} h).")
    A(f"- `text_roman`: **0 rows with any apostrophe**; **{at['rows_with_split_contraction']:,} rows ({at['share_rows_pct']:.2f}%, {at['hours_with_split_contraction']:.3f} h) contain split contractions** "
      f"({at['split_pairs_total']:,} pairs; train {at['by_split']['train']} rows, test {at['by_split']['test']} rows). "
      f"All **{at['rows_split_recovered_from_roman_raw']}/{at['rows_with_split_contraction']}** rows are recovered from `roman_raw`.")
    A(f"- `text_roman != lower(roman_raw)` in {at['rows_text_roman_ne_roman_raw_lower']:,} rows (apostrophes/punctuation/non-ASCII); "
      f"the cleaned manifest restores apostrophes in {rep['clean_simulation']['cleaned_apostrophes']['train']:,} train rows and {rep['clean_simulation']['cleaned_apostrophes']['test']} test rows.")
    A("")
    A("Top split-contraction patterns in `text_roman` (rows containing the pattern; one row can contain several):")
    A("")
    A(md_table(
        ["split form", "restored", "rows", "occurrences", "hours", "train rows", "test rows"],
        [[p["pattern"], p["replacement"], p["rows"], p["occurrences"], p["hours"], p["by_split"]["train"], p["by_split"]["test"]] for p in at["top_patterns"][:20]]))
    A("")
    A(f"`ma am` → `ma'am`: {at['patterns'].get('ma am', {}).get('rows', 0)} rows, {at['patterns'].get('ma am', {}).get('occurrences', 0)} occurrences "
      f"(train {at['patterns'].get('ma am', {}).get('by_split', {}).get('train', 0)}, test {at['patterns'].get('ma am', {}).get('by_split', {}).get('test', 0)}). "
      "Fragment tokens left in `text_roman`: " + ", ".join(f"`{k}` {v:,}" for k, v in at["fragment_token_counts"].items()) + ".")
    A("")
    A("Top apostrophe forms in `roman_raw`: " + ", ".join(f"`{w}` {n}" for w, n in ar["top_forms"][:20]) + ".")
    A("")

    # ---- 7 numbers ----
    A("## 7. Numbers and number words")
    A("")
    dg = NUM["digits"]
    A(f"- **Digits (`text_roman`):** {dg['rows']:,} rows ({dg['share_rows_pct']:.2f}%, {dg['hours']:.3f} h) contain at least one digit; "
      f"{dg['tokens']:,} digit tokens, {dg['distinct_tokens']} distinct. "
      f"Rows with ≥5 digit tokens: {dg['rows_ge_5_digit_tokens']}; ≥10: {dg['rows_ge_10_digit_tokens']}; ≥20: {dg['rows_ge_20_digit_tokens']} "
      f"(max {dg['max_digit_tokens_in_row']} in one row). Top tokens: " + ", ".join(f"`{t}` {n}" for t, n in dg["top_tokens"][:12]) + ".")
    A(f"- **English number words:** {NUM['english_number_words']['rows']:,} rows ({NUM['english_number_words']['share_rows_pct']:.2f}%, {NUM['english_number_words']['hours']:.3f} h), "
      f"{NUM['english_number_words']['tokens']:,} tokens, {NUM['english_number_words']['distinct']} distinct; top: "
      + ", ".join(f"`{t}` {n}" for t, n in NUM["english_number_words"]["top"][:12]) + ".")
    un = NUM["urdu_number_words"]
    A(f"- **Urdu number words:** {un['rows']:,} rows ({un['share_rows_pct']:.2f}%, {un['hours']:.3f} h), {un['tokens']:,} tokens, {un['distinct']} distinct. "
      f"These counts are dominated by `ek` (7,479) and `do` (945), which are ambiguous (indefinite article / English verb). "
      f"Excluding `ek, do, char, sau, lakh, crore`: {un['excluding_ambiguous_ek_do_char_sau_lakh_crore']['rows']:,} rows, "
      f"{un['excluding_ambiguous_ek_do_char_sau_lakh_crore']['tokens']:,} tokens; top: "
      + ", ".join(f"`{t}` {n}" for t, n in un["excluding_ambiguous_ek_do_char_sau_lakh_crore"]["top"][:10]) + ".")
    A(f"- **Any number signal** (digit, English or Urdu number word): {NUM['any_number_signal']['rows']:,} rows ({NUM['any_number_signal']['share_rows_pct']:.2f}%, {NUM['any_number_signal']['hours']:.3f} h).")
    sd = NUM["source_text_digits"]
    A(f"- **Source mismatch:** `source_text` has ASCII digits in only {sd['rows_ascii_digits']:,} rows (plus {sd['rows_urdu_extended_digits']} rows with Urdu-extended digits), "
      f"while **{sd['roman_digit_rows_without_source_ascii_digit']:,} rows ({sd['roman_digit_rows_without_source_ascii_digit_hours']:.3f} h) contain digits in `text_roman` that are not ASCII digits in `source_text`** — "
      "the romanizer converted many number words to digits (e.g. `do` → `2`, `pachas hazar` → `50000`). This is a major number-normalization drift to verify in WP-VER.")
    A(f"- Alphanumeric tokens (`24th`, `80s`, `9mm`, …): {NUM['alnum_tokens']['rows']} rows ({NUM['alnum_tokens']['hours']:.3f} h); examples: "
      + ", ".join(f"`{t}`" for t in NUM["alnum_tokens"]["examples"][:15]) + ".")
    A("")
    A(md_table(["combination", "rows", "hours"], [[k, v["rows"], v["hours"]] for k, v in NUM["combos"].items()]))
    A("")

    # ---- 8 speakers ----
    A("## 8. Speakers")
    A("")
    SP = rep["speakers"]
    A(f"**{SP['total_distinct']:,} distinct speakers** ({SP['train_distinct']:,} train, {SP['test_distinct']:,} test, **overlap {SP['train_test_overlap']}**). "
      f"Clips per speaker overall: min {SP['overall_clips_per_speaker']['min']}, median {SP['overall_clips_per_speaker']['median']}, "
      f"mean {SP['overall_clips_per_speaker']['mean']}, p90 {SP['overall_clips_per_speaker']['p90']}, max {SP['overall_clips_per_speaker']['max']}. "
      f"Buckets: {SP['overall_clips_per_speaker']['buckets']}.")
    A("")
    for sp in ("train", "test"):
        b = SP[sp]
        cps = b["clips_per_speaker"]
        A(f"**{sp}:** {b['speakers']:,} speakers, {b['rows']:,} rows, {b['hours']:.3f} h. Clips/speaker: min {cps['min']}, median {cps['median']}, mean {cps['mean']}, "
          f"p90 {cps['p90']}, p99 {cps['p99']}, max {cps['max']}. Speakers with >5 clips: {b['speakers_gt_5_clips']['speakers']} "
          f"({b['speakers_gt_5_clips']['rows']:,} rows / {b['speakers_gt_5_clips']['hours']:.3f} h, {b['speakers_gt_5_clips']['share_hours_pct']:.2f}% of {sp} hours). "
          f"Largest speaker share of {sp} hours: {b['max_speaker_hours_share_pct']:.2f}%.")
        A("")
        A(md_table(
            ["speaker", "rows", "hours", "% split hours", "categories"],
            [[t["speaker"], t["rows"], t["hours"], t["share_hours_pct"], ",".join(t["categories"])] for t in b["top_speakers"][:8]]))
        A("")
    TC = SP["test_constraints"]
    A(f"Test-set constraints vs blueprint: ≥120 speakers → **{TC['test_speakers']} speakers (pass)**; "
      f"≤5 clips/speaker → **fails** ({TC['speakers_gt_5_clips']} test speakers have >5 clips); "
      f"no speaker >5% of test hours → **fails** (largest speaker = {TC['max_speaker_hours_share_pct']:.2f}% of test hours). "
      "These are upstream split properties; WP-SPLIT must resplit by speaker/content components.")
    A("")

    # ---- 9 benchmark ----
    A("## 9. Overlap with `benchmark_urduSpeech_test.jsonl`")
    A("")
    M = BO["matching"]; LK = BO["leakage_raw_manifest"]
    A(f"- Benchmark: **{BO['benchmark_rows']:,} rows / {BO['benchmark_hours']:.3f} h**, {BO['benchmark_speakers']} speakers, "
      f"source `{list(BO['benchmark_sources'].keys())[0]}`, columns `{', '.join(BO['benchmark_columns'])}`.")
    A(f"- Matching: audio found in manifest **{M['bench_audio_found_in_manifest']:,}/{BO['benchmark_rows']:,}** (clip basename {M['bench_clip_basename_found_in_manifest']:,}/{BO['benchmark_rows']:,}); "
      f"all in manifest split `test` ({M['bench_rows_in_manifest_test_split']:,}/{BO['benchmark_rows']:,}); manifest test rows present in benchmark "
      f"**{M['manifest_test_rows_present_in_benchmark']:,}/{rep['by_split']['test']['rows']:,}**. "
      f"Fields equal: speaker {M['field_equal_counts']['speaker_eq']:,}, category {M['field_equal_counts']['category_eq']:,}, duration {M['field_equal_counts']['duration_eq']:,}, "
      f"source_text {M['field_equal_counts']['source_text_eq']:,} (all /{BO['benchmark_rows']:,}).")
    A(f"- Benchmark `text` == manifest `text_roman` for **{M['bench_text_equals_manifest_text_roman']:,}/{BO['benchmark_rows']:,}** rows "
      f"({M['bench_text_equals_manifest_text_roman_pct']:.2f}%); it equals `roman_raw` for only {M['bench_text_equals_manifest_roman_raw']:,}/{BO['benchmark_rows']:,} rows "
      "(so the benchmark ships the lossy apostrophe-split form, e.g. `it s` instead of `it's`).")
    bd = BO["benchmark_duration"]
    A(f"- Benchmark durations: min {bd['min']}, median {bd['median']}, p90 {bd['p90']}, max {bd['max']} s; "
      f"**>28 s: {BO['benchmark_gt_28s']['rows']} rows / {BO['benchmark_gt_28s']['hours']:.3f} h**; "
      f"**>30 s: {BO['benchmark_gt_30s']['rows']} rows / {BO['benchmark_gt_30s']['hours']:.3f} h** (the benchmark itself violates the 28 s cap for "
      f"{pct(BO['benchmark_gt_28s']['rows'], BO['benchmark_rows']):.1f}% of its rows).")
    A(f"- **Leakage in the raw manifest:** train rows with an exact benchmark text: **{LK['train_rows_with_exact_bench_text']['rows']} rows / {LK['train_rows_with_exact_bench_text']['hours']:.3f} h** "
      f"(after hard filters + within-train exact dedup, {CS['exact_dedup']['cross_split_train']['rows']} of these train rows remain and are removed by `clean_us_cs.py`); "
      f"benchmark rows whose exact text appears in train: **{LK['bench_rows_with_exact_text_in_train']['rows']} rows** ({LK['shared_distinct_texts']} distinct texts). "
      f"13-gram: **{LK['bench_rows_sharing_13gram_with_train']['rows']} benchmark rows ({LK['bench_rows_sharing_13gram_with_train']['hours']:.3f} h, "
      f"{LK['bench_rows_sharing_13gram_with_train']['share_rows_pct']:.1f}%) share a 13-gram with train**, and "
      f"**{LK['train_rows_sharing_13gram_with_bench']['rows']} train rows ({LK['train_rows_sharing_13gram_with_bench']['hours']:.3f} h) share a 13-gram with the benchmark**.")
    A(f"- **Conclusion:** the benchmark is the manifest's own test split, not an independent external benchmark. Keep the file untouched for comparability, "
      "but report scores on it as *in-distribution test with known content overlap*, and use the cleaned test manifest (781 rows / 2.045 h, 0 exact/13-gram train overlap) "
      "or a freshly human-verified test set for release claims.")
    A("")

    # ---- 10 clean simulation ----
    A("## 10. Cleaning simulation (`clean_us_cs.py` v" + CS["version"] + ")")
    A("")
    A("Rules applied in order (precedence for attribution): duration >28.0 s → non-ASCII script → short <2 words → long ≥200 words → repetition loop → numeric loop → "
      "length-ratio outlier (<0.5 or >2.0) → exact dedup (within split + cross-split train leak) → 13-gram cross-split dedup (train rows sharing a shingle with kept clean test rows).")
    A("")
    A(md_table(
        ["hard flag", "independent rows", "independent hours", "% rows", "dropped (primary)", "dropped hours"],
        [[k, v["rows"], v["hours"], pct(v["rows"], H["rows"]), CS["hard_filter"]["drops_primary"].get(k, {"rows": 0})["rows"],
          CS["hard_filter"]["drops_primary"].get(k, {"hours": 0.0})["hours"]] for k, v in CS["hard_filter"]["flags_independent"].items()]
        + [["**total dropped**", "", "", "", CS["hard_filter"]["dropped_total"]["rows"], CS["hard_filter"]["dropped_total"]["hours"]],
           ["**passed hard filters**", CS["hard_filter"]["passed"]["total"]["rows"], CS["hard_filter"]["passed"]["total"]["hours"],
            pct(CS["hard_filter"]["passed"]["total"]["rows"], H["rows"]), "", ""]]))
    A("")
    hf = rep["clean_simulation"]["hard_filter_by_split"]
    A("Hard-filter drops by split (primary reason):")
    A("")
    A(md_table(
        ["split", "input rows", "input hours", "dropped rows", "dropped hours", "passed rows", "passed hours"] + list(CS["hard_filter"]["drops_primary"].keys()),
        [[sp, hf[sp]["input"]["rows"], hf[sp]["input"]["hours"], hf[sp]["dropped_total"]["rows"], hf[sp]["dropped_total"]["hours"],
          hf[sp]["passed"]["rows"], hf[sp]["passed"]["hours"]] + [hf[sp]["drops_primary"].get(k, {"rows": 0})["rows"] for k in CS["hard_filter"]["drops_primary"]]
         for sp in ("train", "test")]))
    A("")
    ex = CS["exact_dedup"]; ng = CS["ngram_dedup"]
    A(f"**Exact dedup:** within-train −{ex['within_train']['rows']} rows / {ex['within_train']['hours']:.3f} h; within-test −{ex['within_test']['rows']} rows / {ex['within_test']['hours']:.3f} h; "
      f"cross-split train rows removed (text matches a kept clean test row) −{ex['cross_split_train']['rows']} rows / {ex['cross_split_train']['hours']:.3f} h. "
      f"Before dedup, {ex['train_rows_with_text_in_raw_test']} train rows and {ex['test_rows_with_text_in_raw_train']} test rows shared exact text across splits.")
    A("")
    A(f"**13-gram dedup (mode `{ng['mode']}`, n={ng['n']}):** before removal {ng['test_rows_sharing_ngram_with_train_before']} test rows and "
      f"{ng['train_rows_sharing_ngram_with_test_before']} train rows ({ng['train_rows_sharing_ngram_with_test_before_hours']:.3f} h) shared a 13-gram across splits; "
      f"removed **{ng['cross_split_train_removed']['rows']} train rows / {ng['cross_split_train_removed']['hours']:.3f} h**; residual after: "
      f"{ng['train_rows_sharing_ngram_with_test_after']} train rows, {ng['test_rows_sharing_ngram_with_train_after']} test rows. "
      f"Test rows still sharing a 13-gram with another test row (kept; test is never dropped for n-gram overlap): {ng['test_rows_sharing_ngram_with_another_test_row']}.")
    A("")
    fin = CS["final"]
    A("Final cleaned manifests (default run):")
    A("")
    A(md_table(
        ["split", "rows", "hours", "speakers", "speaker overlap"],
        [[sp, fin[sp]["rows"], fin[sp]["hours"], fin[sp]["speakers"], fin["speaker_overlap_train_test"] if sp == "train" else fin["speaker_overlap_train_test"]]
         for sp in ("train", "test")]
        + [["total", fin["total"]["rows"], fin["total"]["hours"], fin["total"]["speakers"], fin["speaker_overlap_train_test"]]]))
    A("")
    cats_final = sorted(fin["train"]["by_category"].keys())
    A(md_table(
        ["category", "clean train rows", "clean train hours", "clean test rows", "clean test hours"],
        [[c, fin["train"]["by_category"][c]["rows"], fin["train"]["by_category"][c]["hours"],
          fin["test"]["by_category"].get(c, {"rows": 0})["rows"], fin["test"]["by_category"].get(c, {"hours": 0.0})["hours"]] for c in cats_final]))
    A("")
    A("Retained soft QC flags in cleaned output: " + (", ".join(f"`{k}` {v}" for k, v in fin["qc_flags_retained"].items()) or "none") + ".")
    A("")
    A("Dedup scenarios (same hard filters):")
    A("")
    scenario_notes = {
        "ngram_off": "no 13-gram removal; 117 train rows (0.470 h) still share a 13-gram with test",
        "ngram_cross": "DEFAULT: drop train rows sharing a 13-gram with kept clean test rows (0 residual)",
        "ngram_within": "greedy 13-gram dedup within train only; cross-split leak remains",
        "ngram_all": "cross-split removal + greedy 13-gram dedup within train",
        "exact_off_ngram_cross": "exact dedup disabled; 13-gram cross-split removal still on",
    }
    A(md_table(
        ["scenario", "train rows", "train hours", "test rows", "test hours", "total rows", "total hours", "note"],
        [[k, v["train_rows"], v["train_hours"], v["test_rows"], v["test_hours"], v["total_rows"], v["total_hours"],
          scenario_notes.get(k, "")] for k, v in rep["clean_simulation"]["scenarios"].items()]))
    A("")
    A("Note: `ngram_cross` is the default and is what produced `cleaned_train.jsonl` / `cleaned_test.jsonl`. "
      "`ngram_within` and `ngram_all` trade additional train hours for within-train de-duplication; `ngram_off` keeps 117 train rows that leak test 13-grams. "
      "`clean_us_cs.py` writes `cleaned_train.jsonl`, `cleaned_test.jsonl`, `cleaned_dropped.jsonl`, and `clean_summary.json` in this folder.")
    A("")

    # ---- 11 recommendations ----
    A("## 11. Findings that change the plan")
    A("")
    A("1. **Use `roman_raw`, not `text_roman`, as the transcript base.** `text_roman` is a lossy ASCII fold: it splits every contraction "
      f"({at['rows_with_split_contraction']:,} rows) and silently deletes non-ASCII words (68 rows). `roman_raw` keeps apostrophes and exposes script problems.")
    A(f"2. **The 28 s cap removes {dur['gt_28s']['share_hours_pct']:.1f}% of US-CS hours** ({dur['gt_28s']['hours']:.3f} h of {H['hours']:.3f} h). "
      "Chunking >28 s clips at pauses (blueprint stage 2) would recover most of that audio; dropping them leaves ~38.5 h before dedup and ~35.4 h train / 2.0 h test after dedup. "
      "Budget US-CS at ~35–38 h for v1.0 unless chunking is implemented.")
    A(f"3. **The official test split is not content-disjoint from train.** {dt['cross_split']['shared_distinct_texts']} exact texts and "
      f"{NG['test_rows_sharing_with_train']['rows']} test rows (13-grams) overlap train. WP-SPLIT must resplit by speaker/content components; "
      "until then, use `clean_us_cs.py --ngram-dedup cross` (removes 117 train rows / 0.470 h) and do not call the test score an external benchmark.")
    bc = BO["benchmark_categories"]
    drama_n, news_n = bc.get("DRAMA", 0), bc.get("NEWS", 0)
    zero_test_cats = [c["category"] for c in rep["by_split_category"] if c["test_rows"] == 0]
    zero_test_desc = ", ".join(f"{c} ({next(x['train_rows'] for x in rep['by_split_category'] if x['category'] == c):,} train rows)" for c in zero_test_cats)
    A(f"4. **Test split is category- and speaker-skewed upstream:** {TC['test_speakers']} speakers is fine, but {TC['speakers_gt_5_clips']} test speakers have >5 clips and the largest speaker has "
      f"{TC['max_speaker_hours_share_pct']:.2f}% of test hours (both fail blueprint test constraints). DRAMA ({drama_n} rows) and NEWS ({news_n}) make up "
      f"{100.0 * (drama_n + news_n) / BO['benchmark_rows']:.1f}% of test rows, while {zero_test_desc} have **zero** test rows. "
      "Cap test clips per speaker at ≤5 and resplit stratified in WP-SPLIT.")
    A("5. **Number drift is large:** 2,173 rows contain digits in roman that have no ASCII digits in the Urdu source. WP-VER should check number tokens "
      "(and English islands) against `source_text` rather than trusting the single romanizer; the blueprint's K=4–5 multi-model consensus is needed.")
    A("6. **Duplicates are real dialogue repeats across speakers, not just noise:** 256 exact-duplicate groups (336 redundant rows) and 1,252 train rows sharing a 13-gram "
      "with another train row. Within-train dedup at 13-gram level is optional in `clean_us_cs.py` (`--ngram-dedup all`); decide with WP-SPLIT whether to drop or keep.")
    A("")
    return "\n".join(L)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="WP-CS analysis of urduSpeech_roman.jsonl")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--benchmark", type=Path, default=DEFAULT_BENCH)
    ap.add_argument("--out-dir", type=Path, default=HERE)
    args = ap.parse_args(argv)

    rows = load_jsonl(args.input)
    bench = load_jsonl(args.benchmark)
    rep = analyze(rows, bench, args.input, args.benchmark)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with open(args.out_dir / "report.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
        f.write("\n")
    md = render_markdown(rep)
    with open(args.out_dir / "report.md", "w", encoding="utf-8", newline="\n") as f:
        f.write(md + "\n")
    print(f"Wrote {args.out_dir / 'report.json'} and {args.out_dir / 'report.md'}")
    print(f"rows={rep['headline']['rows']} hours={rep['headline']['hours']} "
          f"gt28={rep['headline']['gt_28s_rows']} clean_train={rep['headline']['clean_train_rows']} clean_test={rep['headline']['clean_test_rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
