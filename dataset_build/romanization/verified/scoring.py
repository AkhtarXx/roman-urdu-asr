#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WP-VER -- verification, attested-token consensus and confidence scoring for
K=4-5 Roman-Urdu romanizer candidates per clip.

Owner: WP-VER (dataset_build/romanization/verified/, dataset_build/calibration/).
Design and thresholds: see plan.md (same folder) and
dataset_build/calibration/calibration_plan.md.

Pipeline per clip
-----------------
  A. candidate filters (script, refusal/meta/prompt-echo, length, repetition,
     numbers, English islands, truncation) -> hard (ineligible) / soft flags
  B. pairwise normalized token alignment -> medoid selection
  C. medoid-backbone attested-token consensus: every output token is copied
     verbatim from an eligible candidate (no character-level hybrids); family-
     balanced voting; conservative override (strict majority, >=2 candidates,
     >=2 model families); fallback to the medoid when mixing would be heavy
  D. deterministic Urdu<->Roman source alignment (phonological DP, monotone,
     merge-aware) + optional model back-transliteration (Urdu output compared
     to source_text with Urdu-normalized CER/WER)
  E. ASR cross-check features (Whisper turbo + Qwen3-ASR hypotheses; 2-system
     agreement is a feature, never an authority)
  F. clip-level flags -> targeted LLM-judge span repair on flagged spans only
     (select attested option first, rewrite allowed only for the flagged span,
     re-validated; full regeneration is impossible by construction)
  G. confidence model (prior-v0 until a calibrated model JSON is supplied via
     --model-json) + per-domain accept/repair/drop thresholds + label tier

Core is pure Python 3.9+ stdlib (runs on CPU anywhere). Optional GPU/transformers
backends are lazy-imported only when --backtranslit-model or --judge-model is
given. No network access, no token handling, no downloads.

Quick start
-----------
  python scoring.py --selftest
  python scoring.py --candidates candidates.jsonl --asr asr_hyps.jsonl \
      --out verified.jsonl --dropped dropped.jsonl \
      --repair-queue repair_queue.jsonl --human-queue human_queue.jsonl \
      --summary summary.json [--backtranslit bt.jsonl] [--model-json cal.json]

Input schemas (JSONL)
---------------------
candidates (grouped row):
  {"clip_id": "...", "source_text": "<Urdu script, may contain Latin islands>",
   "domain": "cs|pure_urdu|english" (optional; spec names accepted too),
   "duration_s": 8.2, "speaker_id": "...", "source_dataset": "...",
   "candidates": [
      {"model": "Qwen/Qwen3.5-9B", "family": "qwen3.5", "text": "...",
       "model_revision": "...", "prompt_id": "...", "prompt_sha256": "...",
       "temperature": 0.0, "seed": 0, "finish_reason": "stop"},
      ... K=4-5 entries ...],
   "backtranslit": {"consensus": "<Urdu>", "medoid": "<Urdu>"} (optional),
   ... any provenance fields (source_revision, source_file, source_license,
   source_split, original_transcript, license_attribution, audio_sha256,
   audio_fingerprint, split, original_speaker_id, content_component_id, ...)
  }
  Flat rows (one candidate per row, same clip_id, model, text, source_text) are
  also accepted and grouped by clip_id.

asr (JSONL):
  {"clip_id": "...", "whisper_turbo": "...", "qwen3_asr": "..."}
  or {"clip_id": "...", "asr": {"whisper_turbo": "...", "qwen3_asr": "..."}}
  or {"clip_id": "...", "hypotheses": [{"system": "whisper_turbo", "text": "..."}, ...]}

backtranslit (JSONL, optional):
  {"clip_id": "...", "consensus": "<Urdu>", "medoid": "<Urdu>"}

Outputs
-------
  --out           verified JSONL (accepted + repaired_accepted rows only)
  --dropped       dropped rows with reasons (audit/debug)
  --repair-queue  clips waiting for judge repair (when no judge backend is given)
  --human-queue   clips deferred to human audit (source_conflict, borderline...)
  --summary       JSON run summary (counts, rates, thresholds, versions)

Output rows follow dataset_build/spec/schema.json field names where applicable
(romanized_transcript, normalized_transcript, label_tier, confidence_features
with the 12 schema keys, romanization_models with schema entries, qc_status,
qc_flags, domain, english_ratio, number_flags) and add verifier detail blocks
(flags, consensus, source_alignment, backtransliteration, asr_crosscheck,
repair, confidence_features_full).
"""
from __future__ import annotations

import argparse
import collections
import functools
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------
SCORER_VERSION = "wp-ver-1.0.0"
SCORER_SCHEMA_VERSION = "1.0.0"
SPEC_VERSION = "spec-v1.0"
NORMALIZER_VERSION = "norm-v1.0"
NORMALIZER_IMPL = "wp-ver-eval-v1"  # must be diffed against spec/normalization_spec.md when published
CALIBRATION_VERSION_PRIOR = "cal-prior-v0.1"
THRESHOLDS_VERSION_PRIOR = "thr-prior-v0.1"

# ---------------------------------------------------------------------------
# Regexes and character maps
# ---------------------------------------------------------------------------
ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
# Letters from Pashto/Sindhi/Brahui/Hindko etc. that are not standard Urdu
# orthography. Built as: all Arabic-block letters minus standard Urdu letters
# (so standard Urdu letters can never be flagged by accident). Observed in
# US-CS drama clips (e.g. Pashto dialogue) -- maps to qc flag source_script_defect.
URDU_STD_LETTERS = set(
    "اآأإٱؤئءبتثٹپجچحخدڈذرڑزژسشصضطظعغفقکگلمنںوہھۂۃیےۓةﷲه"
)


def _build_non_urdu_re() -> "re.Pattern[str]":
    chars = []
    for cp in list(range(0x0600, 0x0700)) + list(range(0x0750, 0x0780)) + \
              list(range(0x07C0, 0x0800)) + list(range(0xFB50, 0xFE00)) + list(range(0xFE70, 0xFF00)):
        ch = chr(cp)
        if ch in URDU_STD_LETTERS:
            continue
        if unicodedata.category(ch).startswith("L"):
            chars.append(ch)
    return re.compile("[" + "".join(chars) + "]")


NON_URDU_ARABIC_RE = _build_non_urdu_re()
URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0610-\u061A\u0651-\u0655]")
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
# Tokens for mixed-script source text: Urdu letter runs (Arabic punctuation
# such as ۔ ؟ ، ؛ and Arabic-Indic digits are excluded), Latin/alnum words
# (with apostrophes; 'S3H' stays one token), and pure digit runs.
_ARABIC_LETTER_CLASS = (
    r"\u0621-\u063A\u0641-\u064A\u066E-\u066F\u0671-\u06D3\u06D5\u06EE\u06EF"
    r"\u06FA-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
)
MIXED_TOKEN_RE = re.compile(
    r"[" + _ARABIC_LETTER_CLASS + r"]+|[A-Za-z0-9]*[A-Za-z][A-Za-z0-9]*(?:'[A-Za-z0-9]+)*"
    r"|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
)
URDU_PUNCT = "۔؟،؛٪؍٭"
# Disfluency fillers: missing them is flagged as filler_omitted (soft), not as
# a mangled/missing English island (repair trigger).
FILLER_TOKENS = {
    "uh", "uhh", "uhhh", "um", "umm", "ummm", "hmm", "hm", "hmmm", "ah", "eh", "er", "erm",
    "mm", "mhm", "oh", "ooh", "aah", "haan", "han", "ha", "haha", "hah", "heh", "hehe", "hihi",
}
# Lexical Roman-Urdu spelling/speech variants used ONLY for source alignment
# equivalence (never for emitting tokens): e.g. پر -> par / pe.
LEXICAL_EQUIV = {
    "پر": {"par", "pe", "pae"}, "پہ": {"pe", "par", "pah", "p"}, "کے": {"ke", "kay", "k"},
    "کہ": {"ke", "kay", "k"}, "میں": {"mein", "main", "me", "mai", "mn"}, "ہے": {"hai", "hay", "he", "hae"},
    "ہیں": {"hain", "hen", "hay", "hein"}, "نہیں": {"nahi", "nahin", "nai", "nhi"},
    "کیا": {"kya", "kia", "kiya"}, "کوئی": {"koi", "koyi"}, "اور": {"aur", "or", "our"},
    "بھی": {"bhi", "bhe", "bh"}, "تو": {"to", "tu"}, "ہو": {"ho", "hu"}, "دو": {"do", "dau"},
    "یہ": {"ye", "yeh", "yah", "ya"}, "وہ": {"wo", "woh", "voh", "vo"}, "نے": {"ne", "nay", "nai"},
    "سے": {"se", "say"}, "کو": {"ko", "kou", "k"}, "کا": {"ka", "kaa"}, "کی": {"ki", "kee"},
    "میرے": {"mere", "meray"}, "تیرے": {"tere", "teray"}, "ہمارے": {"hamare", "humare", "hamaray"},
    "آپ": {"aap", "ap"}, "مجھے": {"mujhe", "muje", "mujhay", "mujhy"}, "اس": {"is", "us", "iss"},
    "اب": {"ab", "abb"}, "جب": {"jab", "jb"}, "سب": {"sab", "sb"}, "کر": {"kar", "kr"},
    "ہوں": {"hoon", "hun", "hon"}, "تھا": {"tha", "thaa"}, "تھی": {"thi", "thee"}, "تھے": {"the", "thay"},
    "گیا": {"gaya", "gya"}, "گئی": {"gayi", "gyi"}, "گئے": {"gaye", "gye"}, "لیے": {"liye", "liyay"},
    "دیں": {"dein", "den", "day"}, "لیں": {"lein", "len", "lay"}, "جائیں": {"jayein", "jayen"},
    "آئیں": {"aayein", "aayen"}, "کریں": {"karein", "karen"}, "ہی": {"hi", "hee"}, "بہت": {"bohat", "bohot", "bahut", "bohut"},
}
BAD_SYMBOL_RE = re.compile(r"[<>{}\[\]|\\@#$%^&*_=+~`¬§¤¥£€•◦▪▫■□▲△▶►✓✔✗✘★☆→←↑↓]")
DANGLING_ENDINGS = {
    "ke", "ka", "ki", "ko", "se", "mein", "par", "aur", "to", "bhi", "hi", "tha", "thi",
    "the", "hai", "hain", "ho", "kar", "ne", "liye", "wala", "wali", "wale", "jab", "tab",
    "kyunke", "lekin", "magar", "ya", "jo", "agar", "phir", "bhi", "tak", "sath", "sa",
}

REFUSAL_PATTERNS = [
    re.compile(p, re.I) for p in (
        r"\bi\s+cannot\b", r"\bi\s+can't\b", r"\bi\s+can not\b", r"\bi['’]?m\s+sorry\b",
        r"\bi\s+am\s+sorry\b", r"\bas\s+an\s+ai\b", r"\bi['’]?m\s+unable\b", r"\bi\s+am\s+unable\b",
        r"\b(i\s+)?apologi[sz]e\b", r"\bsorry,?\s+(i|but)\b",
        r"^\s*(sure|certainly|of\s+course)\s*[,!:]\s*",
        r"^\s*(here\s+is|here's|here\s+are|below\s+is)\b",
        r"\b(roman\s+urdu|transliteration|translation|output|explanation|note)\s*:",
        r"\b(in|into|the)\s+roman\s+urdu\b",
        r"\b(the\s+text|this\s+text|urdu\s+text|following\s+text)\b",
        r"\btranslated\s+(text|into|as|to)\b", r"\btransliterated\s+(text|into|as|to)\b",
        r"^\s*(urdu|roman\s+urdu|english)\s*[:\-]\s*",
    )
]
PROMPT_ECHO_PATTERNS = [
    re.compile(p, re.I) for p in (
        r"write\s+this\s+urdu", r"urdu\s+in\s+latin\s+letters", r"reply\s+with\s+the\s+roman",
        r"roman\s+urdu\s+only", r"the\s+way\s+pakistanis\s+type", r"transliterate\s+the\s+following",
        r"output\s+only\s+the\s+roman", r"<\|?(im_start|im_end|system|user|assistant)\|?>",
        r"^\s*#{1,6}\s", r"\n\s*[-*•]\s+",
    )
]
REFUSAL_BT_PATTERNS = [re.compile(p, re.I) for p in (
    r"\bi\s+cannot\b", r"\bi\s+can't\b", r"\bas\s+an\s+ai\b", r"\bi['’]?m\s+sorry\b",
    r"\bhere\s+is\b", r"\btranslation\b", r"\btransliteration\b", r"\broman\s+urdu\b",
)]

# Spelling variants used ONLY for alignment equivalence (substitution cost 0.25)
# and for normalize_eval canonicalisation. They never change a token emitted by
# the consensus step (voting always compares exact comparison keys).
SPELLING_VARIANTS = {
    "bohot": "bohat", "bohut": "bohat", "buhat": "bohat", "bahut": "bohat", "bht": "bohat",
    "mein": "main",
    "nahin": "nahi", "nai": "nahi", "nhi": "nahi",
    "hay": "hai", "hae": "hai", "hy": "hai",
    "yeh": "ye", "yah": "ye",
    "woh": "wo", "voh": "wo", "vo": "wo",
    "kia": "kya",
    "koyi": "koi", "koi": "koi",
    "muje": "mujhe", "mujhy": "mujhe", "mujhay": "mujhe",
    "tumhy": "tumhe", "tumhay": "tumhe",
    "humen": "humein", "hamein": "humein", "humen": "humein",
    "kutch": "kuch", "kch": "kuch",
    "aik": "ek", "ik": "ek",
    "chahie": "chahiye", "chaiye": "chahiye", "chahye": "chahiye",
    "krna": "karna", "krne": "karne", "krte": "karte", "krti": "karti", "krta": "karta",
    "rha": "raha", "rhi": "rahi", "rhe": "rahe",
    "gya": "gaya", "gyi": "gayi", "gye": "gaye",
    "kion": "kyun", "kyon": "kyun", "qyun": "kyun", "q kyun": "kyun",
    "kese": "kaise", "kesay": "kaise", "kaisay": "kaise",
    "aysa": "aisa", "esa": "aisa", "ayse": "aise", "ese": "aise",
    "jese": "jaise", "jaisay": "jaise", "jesay": "jaise",
    "wese": "waise", "waisay": "waise",
    "hamaysha": "hamesha", "hmesha": "hamesha",
    "lykin": "lekin", "lekin": "lekin",
    "fir": "phir", "phr": "phir",
    "kbhi": "kabhi", "kabhe": "kabhi",
    "loug": "log", "logg": "log",
    "ziyada": "zyada", "zyadah": "zyada", "ziada": "zyada",
    "thora": "thoda", "thoda": "thoda",
    "pta": "pata",
    "thik": "theek", "thek": "theek", "tik": "theek",
    "achha": "acha", "accha": "acha", "achcha": "acha",
    "srf": "sirf", "mtlb": "matlab",
    "yani": "yaani", "yane": "yaani",
    "vala": "wala", "wla": "wala", "vali": "wali", "wli": "wali", "vale": "wale", "wle": "wale",
    "hwa": "hua", "hwi": "hui", "hwe": "hue",
    "liyay": "liye", "liye": "liye",
    "bat": "baat", "baat": "baat", "batain": "baatein", "baatein": "baatein",
    "cheez": "cheez", "chiz": "cheez", "cheezein": "cheezein", "chizein": "cheezein",
    "aayega": "aayega", "ayega": "aayega", "ayegi": "aayegi", "aayegi": "aayegi",
    "hogi": "hogi", "hoga": "hoga", "hoge": "honge", "honge": "honge",
    "kro": "karo", "kro": "karo", "kren": "karein", "karein": "karein",
    "btao": "batao", "batao": "batao", "btaen": "batayein",
    "sakte": "sakte", "skte": "sakte", "sakta": "sakta", "skta": "sakta",
    "samjho": "samjho", "smjho": "samjho", "samjhao": "samjhao",
    "matlab": "matlab", "mtlab": "matlab",
    "shukriya": "shukriya", "shukria": "shukriya",
    "assalam": "assalam", "asalam": "assalam", "salam": "salam",
    "inshallah": "inshallah", "inshaallah": "inshallah", "insha allah": "inshallah",
    "mashallah": "mashallah", "mashaallah": "mashallah", "masha allah": "mashallah",
    "alhamdulillah": "alhamdulillah", "alhamdullilah": "alhamdulillah",
    "jazakallah": "jazakallah", "jazak allah": "jazakallah",
}
# Contraction joins for normalize_eval (mirrors the legacy cleaner + apostrophe spec).
CONTRACTION_JOINS = {
    "it s": "its", "i m": "im", "don t": "dont", "ma am": "maam", "let s": "lets",
    "that s": "thats", "you re": "youre", "you ve": "youve", "they re": "theyre",
    "i ve": "ive", "you ll": "youll", "he s": "hes", "she s": "shes",
    "what s": "whats", "there s": "theres", "here s": "heres", "who s": "whos",
    "isn t": "isnt", "aren t": "arent", "wasn t": "wasnt", "weren t": "werent",
    "doesn t": "doesnt", "didn t": "didnt", "couldn t": "couldnt", "wouldn t": "wouldnt",
    "shouldn t": "shouldnt", "can t": "cant", "won t": "wont", "haven t": "havent",
    "hasn t": "hasnt", "hadn t": "hadnt", "mustn t": "mustnt", "needn t": "neednt",
    "mightn t": "mightnt", "i d": "id", "you d": "youd", "we re": "were", "we ve": "weve",
    "we ll": "well", "they ve": "theyve", "they ll": "theyll", "i ll": "ill",
    "you d": "youd", "he d": "hed", "she d": "shed", "it ll": "itll", "that ll": "thatll",
}
NUMBER_WORD_HINTS = {
    "ek", "teen", "chaar", "char", "paanch", "panch", "chhe", "che", "chhah", "saat", "aath",
    "nau", "das", "gyarah", "barah", "bees", "tees", "chalees", "pachas", "pachaas", "saath",
    "sattar", "assi", "nabbe", "sau", "hazaar", "hazar", "lakh", "crore", "karor",
    "ek", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "hundred", "thousand", "million", "billion",
}

# ---------------------------------------------------------------------------
# Urdu letter -> allowed Latin realisations for phonological DP (costs)
# ---------------------------------------------------------------------------
CONS_COSTS: Dict[str, Dict[str, float]] = {
    "ب": {"b": 0.0}, "پ": {"p": 0.0}, "ت": {"t": 0.0}, "ٹ": {"t": 0.0}, "ط": {"t": 0.0},
    "ث": {"s": 0.0}, "س": {"s": 0.0}, "ص": {"s": 0.0}, "ج": {"j": 0.0}, "چ": {"c": 0.0, "h": 0.25},
    "ح": {"h": 0.0}, "ہ": {"h": 0.0, "a": 0.3, "e": 0.3, "i": 0.3, "o": 0.3, "u": 0.3},
    "ه": {"h": 0.0}, "ھ": {"h": 0.0, "": 0.0},
    "خ": {"k": 0.25, "h": 0.25, "x": 0.3}, "غ": {"g": 0.0, "h": 0.25},
    "ش": {"s": 0.0, "h": 0.2}, "ژ": {"z": 0.0, "h": 0.2},
    "ذ": {"z": 0.0}, "ز": {"z": 0.0}, "ض": {"z": 0.0}, "ظ": {"z": 0.0},
    "د": {"d": 0.0}, "ڈ": {"d": 0.0}, "ر": {"r": 0.0}, "ڑ": {"r": 0.0},
    "ع": {"a": 0.15, "e": 0.15, "i": 0.15, "o": 0.15, "u": 0.15, "": 0.15},
    "ف": {"f": 0.0}, "ق": {"k": 0.0, "q": 0.0}, "ک": {"k": 0.0}, "ك": {"k": 0.0},
    "گ": {"g": 0.0}, "ل": {"l": 0.0}, "م": {"m": 0.0}, "ن": {"n": 0.0}, "ں": {"n": 0.0},
    "و": {"o": 0.0, "u": 0.0, "w": 0.0, "v": 0.0}, "ؤ": {"o": 0.0, "u": 0.0},
    "ی": {"i": 0.0, "y": 0.0, "e": 0.0}, "ي": {"i": 0.0, "y": 0.0, "e": 0.0},
    "ئ": {"i": 0.0, "y": 0.0, "e": 0.0}, "ے": {"e": 0.0, "y": 0.2},
    "ا": {"a": 0.0, "e": 0.2, "i": 0.2, "o": 0.2, "u": 0.2}, "آ": {"a": 0.0},
    "أ": {"a": 0.0}, "إ": {"i": 0.0, "e": 0.0}, "ء": {"": 0.0}, "ٔ": {"": 0.0},
    "ة": {"t": 0.0, "h": 0.2}, "ﷲ": {"a": 0.3, "l": 0.3, "h": 0.3},
}
URDU_SKEL_MAP = {
    "ب": "b", "پ": "p", "ت": "t", "ٹ": "t", "ط": "t", "ث": "s", "س": "s", "ص": "s", "ج": "j",
    "چ": "c", "ح": "h", "ہ": "h", "ه": "h", "ھ": "", "خ": "k", "غ": "g", "ش": "s", "ژ": "z",
    "ذ": "z", "ز": "z", "ض": "z", "ظ": "z", "د": "d", "ڈ": "d", "ر": "r", "ڑ": "r", "ع": "",
    "ف": "f", "ق": "k", "ک": "k", "ك": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n", "ں": "n",
    "و": "w", "ؤ": "w", "ی": "y", "ي": "y", "ئ": "y", "ے": "y", "ا": "", "آ": "", "أ": "",
    "إ": "", "ء": "", "ٔ": "", "ة": "t",
}
VOWELISH = set("اآأإویيےعءٔھؤئ")
VOWELS = set("aeiou")

# ---------------------------------------------------------------------------
# Prior confidence model (replaced by calibrated model JSON after calibration)
# ---------------------------------------------------------------------------
PRIOR_BASELINES = {
    "n_eligible": 4.0, "family_diversity": 2.0,
    "medoid_mean_sim": 0.78, "mean_pairwise_sim": 0.72, "unanimity": 0.70,
    "contested_frac": 0.15, "spelling_entropy": 0.15, "consensus_shift": 0.05,
    "src_aligned_frac": 0.88, "src_coverage": 0.90, "src_mean_sim": 0.82,
    "src_tail_coverage": 0.85, "src_english_match": 0.95, "src_number_match": 1.0,
    "bt_cer": 0.15, "bt_gain": 0.0, "asr_best_wer": 0.30, "asr_disagree": 0.35,
    "asr_gain": 0.0, "speech_rate_dev": 0.30, "soft_flag_count": 0.0,
    "repair_token_frac": 0.0, "repair_applied": 0.0,
}
PRIOR_WEIGHTS = {
    "n_eligible": 0.3, "family_diversity": 0.5,
    "medoid_mean_sim": 5.0, "mean_pairwise_sim": 1.5, "unanimity": 1.8,
    "contested_frac": -2.5, "spelling_entropy": -1.5, "consensus_shift": -1.5,
    "src_aligned_frac": 3.0, "src_coverage": 1.5, "src_mean_sim": 3.0,
    "src_tail_coverage": 1.5, "src_english_match": 1.2, "src_number_match": 0.8,
    "bt_cer": -3.0, "bt_gain": 1.0, "asr_best_wer": -1.5, "asr_disagree": -0.5,
    "asr_gain": 1.0, "speech_rate_dev": -0.5, "soft_flag_count": -0.8,
    "repair_token_frac": -1.5, "repair_applied": -0.25,
}
PRIOR_MISSING_PENALTIES = {
    "bt_cer": -0.20, "asr_best_wer": -0.30, "bt_gain": 0.0, "asr_gain": 0.0,
    "asr_disagree": 0.0, "speech_rate_dev": 0.0,
}
# Domain keys follow spec/schema.json: code_switched | pure_urdu | pakistani_english.
THRESHOLDS_PRIOR = {
    "code_switched": {"accept": 0.80, "repair_min": 0.45, "audit_margin": 0.07},
    "pure_urdu": {"accept": 0.75, "repair_min": 0.42, "audit_margin": 0.07},
    "pakistani_english": {"accept": 0.88, "repair_min": 0.55, "audit_margin": 0.05},
    "default": {"accept": 0.80, "repair_min": 0.45, "audit_margin": 0.07},
}
DOMAIN_ALIASES = {
    "cs": "code_switched", "code_switched": "code_switched", "code-switched": "code_switched",
    "codeswitched": "code_switched", "mixed": "code_switched",
    "pure_urdu": "pure_urdu", "pure-urdu": "pure_urdu", "pureurdu": "pure_urdu",
    "urdu": "pure_urdu", "std": "pure_urdu", "us-std": "pure_urdu", "us_std": "pure_urdu",
    "english": "pakistani_english", "eng": "pakistani_english", "engpk": "pakistani_english",
    "pakistani_english": "pakistani_english", "pakistani-english": "pakistani_english",
    "us_engpk": "pakistani_english", "us-engpk": "pakistani_english",
}
HARD_DROP_FLAGS = {
    "no_consensus", "source_empty", "source_placeholder", "source_non_urdu",
    "audio_over_28s", "consensus_degenerate", "insufficient_candidates",
}
DEFER_FLAGS = {"source_conflict", "low_candidate_support", "english_domain_requires_audit"}
REPAIRABLE_FLAGS = {
    "number_missing", "number_extra", "english_mismatch", "src_unaligned", "src_low_sim",
    "contested_spans", "repetition_soft", "truncation_tail",
}
RELEASE_LEGAL_QC_FLAGS = {
    "chunked_from_long", "silence_trimmed", "resampled", "downmixed_mono", "gain_normalized",
    "low_snr_warn", "short_clip_lt_1s", "long_clip_gt_27s", "fingerprint_missing",
    "speaker_unknown", "source_label_repaired", "human_audit_sample", "human_audit_passed",
    "fleurs_locked_test", "azizkhan_original_val",
}
INTERNAL_TO_QC_FLAG = {
    "non_latin_script": "non_ascii_script", "bad_chars": "non_ascii_script",
    "refusal_or_meta": "refusal_or_explanation", "prompt_echo": "refusal_or_explanation",
    "repetition_hard": "repetition_loop", "repetition_soft": "repetition_loop",
    "numeric_loop": "numeric_loop", "length_hard": "length_ratio_outlier",
    "length_minor": "length_ratio_outlier", "truncation": "source_label_quality_flag",
    "truncation_suspect": "source_label_quality_flag", "truncation_tail": "source_label_quality_flag",
    "number_mismatch": "number_rewrite", "english_mangled": "english_island_misspelling",
    "english_missing": "english_island_misspelling", "english_omitted": "filler_omitted",
    "source_non_urdu": "source_script_defect", "source_placeholder": "non_speech_marker",
    "source_conflict": "source_label_quality_flag", "src_unaligned": "source_label_quality_flag",
    "src_low_sim": "source_label_quality_flag",
}

JUDGE_SYSTEM_PROMPT = (
    "You are a bilingual Pakistani Urdu-English linguist verifying a Roman-Urdu "
    "transliteration of an Urdu-script transcript. You NEVER translate and you NEVER "
    "rewrite the whole transcript. For each flagged span you must repair only that span:\n"
    "1. Prefer action 'select' with the index of the attested candidate option that is the "
    "most faithful transliteration of the Urdu source span. Option 0 is the current text.\n"
    "2. Only if no option is a faithful transliteration, use action 'rewrite' and give a "
    "short replacement for the flagged span in standard Pakistani Roman-Urdu spelling "
    "(lowercase ASCII, no punctuation; keep English words in standard English spelling; "
    "keep digits as digits).\n"
    "3. Use action 'drop_span' only to delete a span that is a spurious repetition or an "
    "insertion not present in the source span.\n"
    "Reply with JSON only, no prose, no markdown:\n"
    '{"repairs":[{"span_id":<int>,"action":"select"|"rewrite"|"drop_span"|"keep",'
    '"choice":<int|null>,"text":<string|null>,"reason":<string|null>}]}'
)
BACKTRANSLIT_PROMPT = (
    "Write the following Roman Urdu text in Urdu script (transliterate, do not translate, "
    "do not explain, keep the same words and order). Reply with the Urdu text only.\n\n{}"
)


# ===========================================================================
# 1. Normalisation and tokenisation
# ===========================================================================
def to_ascii_digits(text: str) -> str:
    return (text or "").translate(URDU_DIGITS)


def normalize_surface(text: str) -> str:
    """Canonical surface form (spec schema `romanized_transcript` pattern):
    lowercase ASCII letters/digits, single spaces, ASCII apostrophes only inside
    words (English contractions/possessives). No sentence punctuation."""
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").replace("\u00b4", "'")
    t = to_ascii_digits(t).lower()
    # leading/trailing apostrophes (quotes) -> space; internal apostrophes kept for now
    t = re.sub(r"(?<![a-z0-9])'+|'+(?![a-z0-9])", " ", t)
    t = re.sub(r"[^a-z0-9'\s]", " ", t)
    t = re.sub(r"'{2,}", "'", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def comparison_tokens(text: str) -> List[str]:
    """Aggressive comparison key tokens: apostrophes removed without a space
    ('it's' -> 'its'), other non-alnum -> space, lowercase."""
    t = normalize_surface(text).replace("'", "")
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return t.split()


def surface_tokens(text: str) -> List[str]:
    return normalize_surface(text).split()


def variant_key(tok: str) -> str:
    return SPELLING_VARIANTS.get(tok, tok)


def normalize_eval(text: str, canonicalize: bool = True) -> str:
    """Evaluation normal form (spec `normalized_transcript`, norm-v1.0):
    lowercase, apostrophes removed, split contractions joined, spelling variants
    mapped, no non-ASCII, single spaces. Used for WER/CER and dedup."""
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("\u2019", "'").replace("\u2018", "'").lower()
    t = to_ascii_digits(t)
    t = re.sub(r"(?<![a-z0-9])'+|'+(?![a-z0-9])", " ", t)
    t = re.sub(r"[^a-z0-9'\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for phrase, joined in CONTRACTION_JOINS.items():
        t = re.sub(r"\b" + re.escape(phrase) + r"\b", joined, t)
    toks = t.replace("'", "").split()
    if canonicalize:
        toks = [variant_key(x) for x in toks]
    return " ".join(toks)


@functools.lru_cache(maxsize=300000)
def normalize_urdu(text: str) -> str:
    """NFC, strip diacritics/zero-width, unify Arabic/Persian letter variants."""
    t = unicodedata.normalize("NFC", text or "")
    t = DIACRITICS_RE.sub("", t)
    t = ZERO_WIDTH_RE.sub("", t)
    t = (t.replace("ي", "ی").replace("ك", "ک").replace("ﻻ", "لا").replace("أ", "ا")
          .replace("إ", "ا").replace("ؤ", "و").replace("ئ", "ی").replace("ۓ", "ے")
          .replace("ۂ", "ہ").replace("ۀ", "ہ").replace("ة", "ہ"))
    for p in URDU_PUNCT:
        t = t.replace(p, "")
    return t


def urdu_letters_only(text: str) -> str:
    return "".join(ch for ch in normalize_urdu(text) if ARABIC_RE.match(ch))


def tokenize_mixed(text: str) -> List[Tuple[str, str]]:
    """Tokenise source text into [('ur'|'en'|'num', surface_token), ...]."""
    t = unicodedata.normalize("NFKC", text or "")
    t = t.replace("\u2019", "'").replace("\u2018", "'")
    t = to_ascii_digits(t)
    out: List[Tuple[str, str]] = []
    for m in MIXED_TOKEN_RE.finditer(t):
        tok = m.group(0)
        if ARABIC_RE.match(tok):
            out.append(("ur", normalize_urdu(tok)))
        elif tok[0].isdigit() and not re.search(r"[A-Za-z]", tok):
            # numbers: '30,000' -> num '30000'; '2.5' -> num '2', num '5'
            # (surface normalization drops the decimal point, so digits are compared as groups)
            clean = tok.replace(",", "")
            if "." in clean:
                for part in clean.split("."):
                    if part:
                        out.append(("num", part))
            else:
                out.append(("num", clean))
        else:
            out.append(("en", tok.lower()))
    return out


def build_source_info(text: str) -> Dict[str, Any]:
    raw = text or ""
    tokens = tokenize_mixed(raw)
    ur = [t for k, t in tokens if k == "ur"]
    en = [t for k, t in tokens if k == "en"]
    num = [t for k, t in tokens if k == "num"]
    urdu_chars = sum(len(t) for t in ur)
    latin_chars = sum(len(re.sub(r"[^a-z]", "", t)) for t in en)
    non_urdu = sorted(set(NON_URDU_ARABIC_RE.findall("".join(ur))))
    placeholder = bool(re.search(r"\?\?|\ufffd", raw)) or len(tokens) == 0
    alpha_chars = max(1, urdu_chars + latin_chars)
    return {
        "raw": raw,
        "tokens": tokens,
        "n_tokens": len(tokens),
        "n_ur": len(ur), "n_en": len(en), "n_num": len(num),
        "urdu_chars": urdu_chars, "latin_chars": latin_chars, "alpha_chars": alpha_chars,
        "english_ratio_src": round(latin_chars / alpha_chars, 4),
        "non_urdu_letters": non_urdu,
        "placeholder": placeholder,
        "digits": [t for t in num],
        "en_tokens": en,
        "en_content_tokens": [t for t in en if t not in FILLER_TOKENS],
        "ur_tokens": ur,
    }


def infer_domain(row: Dict[str, Any], src: Dict[str, Any]) -> str:
    d = row.get("domain") or row.get("domain_hint")
    if d:
        key = str(d).strip().lower()
        if key in DOMAIN_ALIASES:
            return DOMAIN_ALIASES[key]
    sd = str(row.get("source_dataset") or row.get("source") or "").lower()
    if "engpk" in sd or "eng_pk" in sd or "pakistani_english" in sd:
        return "pakistani_english"
    if "us-std" in sd or "us_std" in sd or "pure" in sd:
        return "pure_urdu"
    if src["english_ratio_src"] >= 0.85:
        return "pakistani_english"
    if src["english_ratio_src"] >= 0.08 or src["n_en"] >= 2:
        return "code_switched"
    return "pure_urdu"


def original_script_of(src: Dict[str, Any], row: Optional[Dict[str, Any]] = None) -> str:
    if row and row.get("original_script") in ("arabic", "roman", "mixed"):
        return row["original_script"]
    has_ar = src["n_ur"] > 0
    has_lat = src["n_en"] > 0
    if has_ar and src["english_ratio_src"] >= 0.25:
        return "mixed"
    if has_ar:
        return "arabic"
    return "roman"


# ===========================================================================
# 2. Similarity and alignment primitives
# ===========================================================================
@functools.lru_cache(maxsize=600000)
def lev(a: str, b: str) -> int:
    if a == b:
        return 0
    n, m = len(a), len(b)
    if n == 0:
        return m
    if m == 0:
        return n
    if n < m:
        a, b = b, a
        n, m = m, n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        ca = a[i - 1]
        for j in range(1, m + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != b[j - 1]))
        prev = cur
    return prev[m]


@functools.lru_cache(maxsize=300000)
def _roman_skel(r: str) -> str:
    r = (r or "").lower()
    out = []
    i, n = 0, len(r)
    while i < n:
        ch = r[i]
        if ch in VOWELS:
            i += 1
            continue
        if ch == "h" and out and i > 0 and r[i - 1] not in VOWELS:
            i += 1  # aspiration h (kh, gh, sh, th, bh, ph, dh, jh, ch)
            continue
        if ch == "c" and i + 1 < n and r[i + 1] == "h":
            out.append("c")
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


@functools.lru_cache(maxsize=200000)
def _urdu_skel(u: str) -> str:
    return "".join(URDU_SKEL_MAP.get(ch, "") for ch in normalize_urdu(u))


@functools.lru_cache(maxsize=1000000)
def _ur_sim_core(U: str, R: str) -> float:
    """Phonological similarity [0,1] between normalised Urdu letters U and
    lowercase Latin letters R via letter-class DP (vowels/aspiration cheap)."""
    if not U or not R:
        return 0.0
    n, m = len(U), len(R)
    prev = [0.0] * (m + 1)
    for j in range(1, m + 1):
        ch = R[j - 1]
        prev[j] = prev[j - 1] + (0.2 if (ch in VOWELS or ch == "h") else (0.3 if ch in "yw" else 0.7))
    for i in range(1, n + 1):
        uch = U[i - 1]
        allowed = CONS_COSTS.get(uch)
        if allowed is None:
            allowed = {"": 0.5}
        dele = 0.25 if uch in VOWELISH else 0.85
        cur = [prev[0] + dele] + [0.0] * m
        for j in range(1, m + 1):
            ch = R[j - 1]
            if ch in allowed:
                sub = allowed[ch]
            elif ch in VOWELS and uch in VOWELISH:
                sub = 0.3
            elif ch == "h" and uch not in VOWELISH:
                sub = 0.25
            elif ch in "yw" and uch in VOWELISH:
                sub = 0.3
            else:
                sub = 1.0
            ins = 0.2 if (ch in VOWELS or ch == "h") else (0.3 if ch in "yw" else 0.7)
            v = prev[j - 1] + sub
            pv = prev[j] + dele
            if pv < v:
                v = pv
            lv = cur[j - 1] + ins
            if lv < v:
                v = lv
            cur[j] = v
        prev = cur
    return max(0.0, min(1.0, 1.0 - prev[m] / max(n, m)))


@functools.lru_cache(maxsize=1000000)
def _ur_sim_lex(U: str, R: str) -> float:
    """Phonological similarity with a small lexical-variant equivalence table
    (e.g. پر <-> par/pe). U is normalised Urdu, R lowercase Latin letters."""
    eq = LEXICAL_EQUIV.get(U)
    if eq and R in eq:
        return 1.0
    return _ur_sim_core(U, R)


def urdu_roman_sim(urdu_tok: str, roman_tok: str) -> float:
    """Phonological similarity [0,1] between an Urdu-script token and a Latin token."""
    U = normalize_urdu(urdu_tok)
    R = re.sub(r"[^a-z]", "", (roman_tok or "").lower())
    return _ur_sim_lex(U, R)


def fast_ur_sim(src_urdu: str, cand_roman: str) -> float:
    """Cheap compatibility gate + cached phonological DP. Returns 0.0 for pairs
    that cannot be transliterations (length / first-consonant gate)."""
    U = normalize_urdu(src_urdu)
    R = re.sub(r"[^a-z]", "", (cand_roman or "").lower())
    if not U or not R:
        return 0.0
    lu, lr = len(U), len(R)
    if abs(lu - lr) > max(4, int(0.8 * max(lu, lr))):
        return 0.0
    sk_u = _urdu_skel(U)
    sk_r = _roman_skel(R)
    if sk_u and sk_r:
        if sk_u[0] != sk_r[0] and len(sk_u) >= 2 and len(sk_r) >= 2:
            return 0.0
        if 1.0 - lev(sk_u, sk_r) / max(len(sk_u), len(sk_r)) < 0.34:
            return 0.0
    return _ur_sim_lex(U, R)


@functools.lru_cache(maxsize=800000)
def _eng_sim_core(a2: str, b2: str) -> float:
    if not a2 or not b2:
        return 0.0
    if a2 == b2:
        return 1.0
    return 1.0 - lev(a2, b2) / max(len(a2), len(b2))


def eng_norm(tok: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (tok or "").lower())


def eng_sim(a: str, b: str) -> float:
    return _eng_sim_core(eng_norm(a), eng_norm(b))


def token_sub_cost(a: str, b: str) -> float:
    if a == b:
        return 0.0
    if variant_key(a) == variant_key(b):
        return 0.25
    if min(len(a), len(b)) >= 5 and lev(a, b) <= 1:
        return 0.5
    return 1.0


_VG = SPELLING_VARIANTS.get


def align_token_lists(ref: Sequence[str], hyp: Sequence[str], gap: float = 0.8):
    """Levenshtein alignment between two comparison-token lists.
    Returns (ops, distance, sim) where ops = [(ref_idx|None, hyp_idx|None), ...].
    Substitution costs: 0 exact, 0.25 spelling variant, 0.5 near-match (len>=5,
    edit distance 1), 1.0 otherwise. Inlined for speed; fast paths for
    identical lists."""
    n, m = len(ref), len(hyp)
    if n == 0 and m == 0:
        return [], 0.0, 1.0
    if n == m and list(ref) == list(hyp):
        return [(i, i) for i in range(n)], 0.0, 1.0
    if n == 0:
        return [(None, j) for j in range(m)], m * gap, 0.0
    if m == 0:
        return [(i, None) for i in range(n)], n * gap, 0.0
    vg = _VG
    ref_v = [vg(t, t) for t in ref]
    hyp_v = [vg(t, t) for t in hyp]
    hyp_len = [len(t) for t in hyp]
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]
    row0 = dp[0]
    for j in range(1, m + 1):
        row0[j] = j * gap
        bt[0][j] = 2
    for i in range(1, n + 1):
        ri = ref[i - 1]
        rv = ref_v[i - 1]
        rlen = len(ri)
        dpi, dpp, bti = dp[i], dp[i - 1], bt[i]
        dpi[0] = i * gap
        bti[0] = 1
        for j in range(1, m + 1):
            hj = hyp[j - 1]
            if ri == hj:
                sub = 0.0
            elif rv == hyp_v[j - 1]:
                sub = 0.25
            elif rlen >= 5 and hyp_len[j - 1] >= 5 and abs(rlen - hyp_len[j - 1]) <= 1 and lev(ri, hj) <= 1:
                sub = 0.5
            else:
                sub = 1.0
            best = dpp[j - 1] + sub
            b = 3
            v = dpp[j] + gap
            if v < best - 1e-12:
                best, b = v, 1
            v = dpi[j - 1] + gap
            if v < best - 1e-12:
                best, b = v, 2
            dpi[j] = best
            bti[j] = b
    ops: List[Tuple[Optional[int], Optional[int]]] = []
    i, j = n, m
    while i > 0 or j > 0:
        if i == 0:
            ops.append((None, j - 1)); j -= 1
        elif j == 0:
            ops.append((i - 1, None)); i -= 1
        else:
            b = bt[i][j]
            if b == 3:
                ops.append((i - 1, j - 1)); i -= 1; j -= 1
            elif b == 1:
                ops.append((i - 1, None)); i -= 1
            else:
                ops.append((None, j - 1)); j -= 1
    ops.reverse()
    dist = dp[n][m]
    return ops, dist, max(0.0, 1.0 - dist / max(n, m))


@functools.lru_cache(maxsize=300000)
def _align_sim_cached(ref: Tuple[str, ...], hyp: Tuple[str, ...]) -> float:
    return align_token_lists(ref, hyp)[2]


def token_alignment_sim(ref: Sequence[str], hyp: Sequence[str]) -> float:
    a, b = tuple(ref), tuple(hyp)
    if a == b:
        return 1.0
    return _align_sim_cached(a, b)


def wer_distance(ref: Sequence[str], hyp: Sequence[str]) -> float:
    """Weighted token edit distance (variant-equivalent substitutions cheap)."""
    n, m = len(ref), len(hyp)
    if n == 0 and m == 0:
        return 0.0
    if n == 0:
        return float(m)
    if m == 0:
        return float(n)
    if n == m and list(ref) == list(hyp):
        return 0.0
    vg = _VG
    hyp_v = [vg(t, t) for t in hyp]
    hyp_len = [len(t) for t in hyp]
    prev = [float(j) for j in range(m + 1)]
    for i in range(1, n + 1):
        ri = ref[i - 1]
        rv = vg(ri, ri)
        rlen = len(ri)
        cur = [float(i)] + [0.0] * m
        for j in range(1, m + 1):
            hj = hyp[j - 1]
            if ri == hj:
                sub = 0.0
            elif rv == hyp_v[j - 1]:
                sub = 0.25
            elif rlen >= 5 and hyp_len[j - 1] >= 5 and abs(rlen - hyp_len[j - 1]) <= 1 and lev(ri, hj) <= 1:
                sub = 0.5
            else:
                sub = 1.0
            v = prev[j - 1] + sub
            d = prev[j] + 1.0
            if d < v:
                v = d
            ins = cur[j - 1] + 1.0
            if ins < v:
                v = ins
            cur[j] = v
        prev = cur
    return prev[m]


@functools.lru_cache(maxsize=300000)
def _wer_cached(ref: Tuple[str, ...], hyp: Tuple[str, ...]) -> float:
    return wer_distance(ref, hyp)


def token_wer(ref: Sequence[str], hyp: Sequence[str]) -> float:
    if not ref:
        return 0.0 if not hyp else 1.0
    return _wer_cached(tuple(ref), tuple(hyp)) / len(ref)


def lev_banded(a: str, b: str, band: int) -> int:
    """Levenshtein distance capped at band+1 (Ukkonen band)."""
    n, m = len(a), len(b)
    if abs(n - m) > band:
        return band + 1
    INF = band + 1
    prev = [INF] * (m + 1)
    for j in range(0, min(m, band) + 1):
        prev[j] = j
    for i in range(1, n + 1):
        cur = [INF] * (m + 1)
        if i <= band:
            cur[0] = i
        lo = max(1, i - band)
        hi = min(m, i + band)
        row_best = INF
        ca = a[i - 1]
        for j in range(lo, hi + 1):
            v = prev[j - 1] + (ca != b[j - 1])
            pv = prev[j] + 1
            if pv < v:
                v = pv
            lv = cur[j - 1] + 1
            if lv < v:
                v = lv
            cur[j] = v
            if v < row_best:
                row_best = v
        if row_best > band:
            return INF
        prev = cur
    return prev[m]


def char_cer(ref: str, hyp: str, max_band_frac: float = 0.10) -> float:
    """Character error rate; exact for close strings, banded (clamped near
    max_band_frac) for long dissimilar strings. Diagnostic only."""
    if not ref:
        return 0.0 if not hyp else 1.0
    L = max(len(ref), len(hyp))
    band = max(8, int(max_band_frac * L))
    d = lev_banded(ref, hyp, band)
    return min(1.0, d / L)


def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-min(z, 60.0)))
    ez = math.exp(max(z, -60.0))
    return ez / (1.0 + ez)


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


# ===========================================================================
# 3. Candidate filters
# ===========================================================================
def _repetition_profile(tokens: Sequence[str], max_n: int = 8):
    """Return (max_run, max_ngram_count[n], examples) for a token sequence."""
    n_tok = len(tokens)
    max_run = 1
    run = 1
    for i in range(1, n_tok):
        if tokens[i] == tokens[i - 1]:
            run += 1
            max_run = max(max_run, run)
        else:
            run = 1
    counts: Dict[int, int] = {n: 0 for n in range(1, max_n + 1)}
    grams_by_n: Dict[int, Dict[Tuple[str, ...], int]] = {n: {} for n in range(1, max_n + 1)}
    for n in range(1, max_n + 1):
        if n_tok < n:
            continue
        d = grams_by_n[n]
        best = 0
        for i in range(0, n_tok - n + 1):
            g = tuple(tokens[i:i + n])
            c = d.get(g, 0) + 1
            d[g] = c
            if c > best:
                best = c
        counts[n] = best
    counts[1] = max_run
    return max_run, counts, grams_by_n


def repetition_metrics(cand_cmp: Sequence[str], src_info: Dict[str, Any]) -> Dict[str, Any]:
    """Excess repetition vs source: candidate loops that the source does not
    explain. Natural repeats (source 'abhi abhi', 'aap ko' twice, repeated
    phrases in the transcript) must NOT fire; LLM loops and duplicated long
    spans that the source does not contain must fire.

    Source-side structural allowance: src_counts[n] = max count of any n-gram
    in the source token sequence. Because source Urdu words are in Arabic script
    while candidates are Roman, exact n-gram matching only applies to pure-ASCII
    (English/number) n-grams; Urdu-derived repeats use the structural allowance.
    """
    n_tok = len(cand_cmp)
    if n_tok == 0:
        return {"hard": [], "soft": [], "max_run": 0, "excess": 0.0, "examples": []}
    src_syms: List[str] = []
    for k, t in src_info["tokens"]:
        if k == "en":
            src_syms.append(re.sub(r"[^a-z0-9]", "", t.lower()))
        else:
            src_syms.append(t)
    max_run, counts, grams_by_n = _repetition_profile(cand_cmp, max_n=9)
    src_run, src_counts, src_grams = _repetition_profile(src_syms, max_n=9)
    hard: List[str] = []
    soft: List[str] = []
    examples: List[str] = []
    excess = 0.0
    # ---- word run -----------------------------------------------------------
    allow_run = max(1, src_run)
    if max_run >= 8 or (max_run >= 5 and max_run - allow_run >= 2):
        hard.append("repeat_word_run")
        examples.append(f"word_run_x{max_run}")
        excess = max(excess, max_run - allow_run)
    elif max_run >= 4 and max_run - allow_run >= 2:
        soft.append("repeat_word_run_minor")
        excess = max(excess, max_run - allow_run)
    # ---- numeric loop: >= 6 consecutive ascending integers or digit >= 6x ---
    nums = [int(t) for t in cand_cmp if t.isdigit() and len(t) <= 4]
    consec = 1
    for i in range(1, len(nums)):
        if nums[i] == nums[i - 1] + 1:
            consec += 1
            if consec >= 6:
                hard.append("numeric_loop")
                examples.append("ascending_digits")
                break
        else:
            consec = 1
    num_counts = collections.Counter(t for t in cand_cmp if t.isdigit())
    if num_counts and max(num_counts.values()) >= 6:
        hard.append("numeric_loop")
        examples.append("repeated_digit")
    # ---- n-gram loops -------------------------------------------------------
    for n in range(2, 9):
        if n_tok < n:
            continue
        for g, c in grams_by_n[n].items():
            if c < 2:
                continue
            all_ascii = all(re.fullmatch(r"[a-z0-9]+", x) for x in g)
            src_exact = src_grams[n].get(g, 0) if all_ascii else 0
            if all_ascii and src_exact >= c:
                continue  # repeated verbatim in the source -> explained
            # n+-1 allowance tolerates tokenisation shifts (e.g. 'جے' -> 'j k')
            allowance = max(1, src_counts[n], src_counts.get(n - 1, 0), src_counts.get(n + 1, 0), src_exact)
            ex = c - allowance
            if ex <= 0:
                continue
            fired = False
            if n in (2, 3):
                if c >= 4 and ex >= 2:
                    hard.append("repeat_phrase_loop")
                    fired = True
                elif c >= 3 and ex >= 2:
                    soft.append("repeat_phrase_minor")
                    fired = True
            elif n in (4, 5):
                if c >= 3 and ex >= 1:
                    hard.append("repeat_long_span")
                    fired = True
                elif c == 2 and ex >= 1:
                    soft.append("repeat_long_span_minor")
                    fired = True
            else:  # n >= 6: any duplicated long span absent from the source
                if c >= 2 and ex >= 1:
                    hard.append("repeat_long_span")
                    fired = True
            if fired:
                examples.append(" ".join(g))
                excess = max(excess, float(ex))
    return {"hard": sorted(set(hard)), "soft": sorted(set(soft)), "max_run": max_run,
            "excess": round(excess, 3), "examples": examples[:4]}


def _has_non_latin_letter(raw: str) -> Tuple[bool, str]:
    """Detect Arabic/Devanagari/other-script letters in raw output."""
    if ARABIC_RE.search(raw):
        return True, "arabic"
    if DEVANAGARI_RE.search(raw):
        return True, "devanagari"
    for ch in raw:
        if ord(ch) > 127 and unicodedata.category(ch).startswith("L"):
            return True, "other_script"
    return False, ""


def check_candidate(raw_text: str, src_info: Dict[str, Any], meta: Optional[Dict[str, Any]] = None,
                    cfg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Run all candidate-level filters. Returns flags + metrics + token lists."""
    cfg = cfg or {}
    meta = meta or {}
    raw = raw_text or ""
    surface = normalize_surface(raw)
    surf_toks = surface.split()
    cmp_toks = comparison_tokens(raw)
    if len(surf_toks) != len(cmp_toks):  # safety: keep surfaces aligned with comparison keys
        surf_toks = list(cmp_toks)
    hard: List[str] = []
    soft: List[str] = []
    notes: List[str] = []

    # --- script / characters -------------------------------------------------
    non_latin, kind = _has_non_latin_letter(raw)
    if non_latin:
        hard.append("non_latin_script")
        notes.append(f"script:{kind}")
    if BAD_SYMBOL_RE.search(raw) or re.search(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]", raw):
        hard.append("bad_chars")
    if ZERO_WIDTH_RE.search(raw):
        hard.append("bad_chars")
        notes.append("zero_width_or_bidi")
    # --- refusal / meta / prompt echo (checked on raw, before normalisation) -
    low_raw = raw.lower()
    if any(p.search(raw) for p in REFUSAL_PATTERNS):
        hard.append("refusal_or_meta")
    if any(p.search(raw) for p in PROMPT_ECHO_PATTERNS):
        hard.append("prompt_echo")
    # --- empty ---------------------------------------------------------------
    if not cmp_toks:
        hard.append("empty")
    # --- length vs source ----------------------------------------------------
    n_c = len(cmp_toks)
    n_s = max(1, src_info["n_tokens"])
    word_ratio = n_c / n_s
    char_ratio = len("".join(cmp_toks)) / max(1, src_info["alpha_chars"])
    if src_info["n_tokens"] <= 2:
        if n_c > 3 * n_s + 3:
            hard.append("length_hard")
        elif n_c != src_info["n_tokens"]:
            soft.append("length_minor")
    else:
        if word_ratio < 0.45 or word_ratio > 1.70 or char_ratio < 0.45 or char_ratio > 1.95:
            hard.append("length_hard")
        elif word_ratio < 0.68 or word_ratio > 1.38 or char_ratio < 0.62 or char_ratio > 1.55:
            soft.append("length_minor")
    # --- repetition / numeric loop ------------------------------------------
    rep = repetition_metrics(cmp_toks, src_info)
    if rep["hard"]:
        hard.append("repetition_hard")
        if "numeric_loop" in rep["hard"]:
            hard.append("numeric_loop")
        soft.extend(rep["soft"])
    elif rep["soft"]:
        soft.append("repetition_soft")
    # --- numbers (soft at candidate level; clip-level blocks accept) --------
    src_digits = list(src_info["digits"])
    cand_digits = [t for t in cmp_toks if t.isdigit()]
    num_matched = sum((collections.Counter(src_digits) & collections.Counter(cand_digits)).values())
    num_missing = len(src_digits) - num_matched
    num_extra = len(cand_digits) - num_matched
    if src_digits and (len(cand_digits) == 0 or num_matched < 0.5 * len(src_digits)):
        soft.append("number_mismatch")
    elif num_missing > 0 or num_extra > 0:
        soft.append("number_mismatch")
    # --- English islands -----------------------------------------------------
    src_en = src_info["en_tokens"]
    src_en_content = src_info["en_content_tokens"]
    en_missing: List[str] = []
    en_missing_content: List[str] = []
    if src_en:
        cand_norm = [eng_norm(t) for t in cmp_toks]
        cand_norm = [t for t in cand_norm if t and re.search(r"[a-z]", t)]
        cand_lens = [len(t) for t in cand_norm]
        for et in src_en:
            key = eng_norm(et)
            if not key:
                continue
            lk = len(key)
            tol = max(2, lk // 2)
            best = 0.0
            for ct, lc in zip(cand_norm, cand_lens):
                if abs(lk - lc) > tol:
                    continue
                s = _eng_sim_core(key, ct)
                if s > best:
                    best = s
                    if best >= 0.999:
                        break
            if best < 0.85:
                en_missing.append(et)
                if et not in FILLER_TOKENS:
                    en_missing_content.append(et)
        miss_frac = len(en_missing_content) / max(1, len(src_en_content)) if src_en_content else 0.0
        if len(src_en_content) >= 2 and miss_frac >= 0.5:
            hard.append("english_mangled")
        elif en_missing_content:
            soft.append("english_omitted")
        elif en_missing:
            soft.append("filler_omitted")
    else:
        miss_frac = 0.0
    # --- truncation ----------------------------------------------------------
    finish = str(meta.get("finish_reason") or meta.get("stop_reason") or "").lower()
    hit_max = bool(meta.get("hit_max_tokens") or finish in ("length", "max_tokens", "max_new_tokens"))
    if hit_max:
        hard.append("truncation")
        notes.append("hit_max_tokens")
    if src_info["n_tokens"] > 2 and word_ratio < 0.58:
        hard.append("truncation")
    last_tok = cmp_toks[-1] if cmp_toks else ""
    if last_tok in DANGLING_ENDINGS and src_info["n_tokens"] > 2:
        if word_ratio < 0.72:
            hard.append("truncation")
        elif word_ratio < 0.88:
            soft.append("truncation_suspect")
    # --- odd tokens ----------------------------------------------------------
    if any(len(t) > 25 or re.search(r"(.)\1{3,}", t) for t in cmp_toks):
        soft.append("odd_token")

    hard = sorted(set(hard))
    soft = sorted(set(x for x in set(soft) if x not in hard))
    return {
        "raw": raw,
        "surface": surface,
        "surface_tokens": surf_toks,
        "cmp": cmp_toks,
        "hard_flags": hard,
        "soft_flags": soft,
        "eligible": len(hard) == 0,
        "notes": notes,
        "metrics": {
            "n_words": n_c,
            "word_ratio": round(word_ratio, 4),
            "char_ratio": round(char_ratio, 4),
            "rep_max_run": rep["max_run"],
            "rep_excess": rep["excess"],
            "rep_examples": rep["examples"],
            "num_src": len(src_digits), "num_cand": len(cand_digits),
            "num_missing": num_missing, "num_extra": num_extra,
            "n_src_en": len(src_en), "n_src_en_content": len(src_en_content),
            "en_missing": en_missing, "en_missing_content": en_missing_content,
            "en_missing_frac": round(miss_frac, 4),
            "hit_max_tokens": hit_max,
            "last_token": last_tok,
        },
    }


# ===========================================================================
# 4. Source alignment (Urdu source -> Roman candidate/consensus)
# ===========================================================================
def source_alignment(src_info: Dict[str, Any], cand_cmp: Sequence[str], tau: float = 0.60) -> Dict[str, Any]:
    """Monotone merge-aware alignment of candidate Roman tokens to source tokens.
    Source tokens are (kind, text) with kind in {ur, en, num}. Returns pairs and
    coverage metrics. Pairs only count if sim > tau (gain = sim - tau)."""
    src = src_info["tokens"]
    cand = list(cand_cmp)
    n, m = len(src), len(cand)
    empty = {
        "pairs": [], "src_aligned": [False] * n, "cand_aligned": [False] * m,
        "cand_pair_sim": [0.0] * m,
        "metrics": {
            "n_src": n, "n_cand": m, "src_coverage": 0.0, "src_aligned_frac": 0.0,
            "src_mean_sim": 0.0, "src_urdu_coverage": 0.0, "src_english_match": 1.0 if src_info["n_en"] == 0 else 0.0,
            "src_number_match": 1.0 if src_info["n_num"] == 0 else 0.0,
            "src_tail_coverage": 0.0, "src_prefix_coverage": 0.0,
            "unaligned_src": [(i, k, t) for i, (k, t) in enumerate(src)][:16],
            "unaligned_cand": [(j, cand[j]) for j in range(m)][:16],
            "n_unaligned_src": n, "n_unaligned_cand": m,
        },
    }
    if n == 0 or m == 0:
        return empty

    # Precompute per-token normalised forms for the cheap compatibility gate.
    src_u = [normalize_urdu(t) if k == "ur" else "" for k, t in src]
    src_sk = [_urdu_skel(u) if u else "" for u in src_u]
    src_en = [re.sub(r"[^a-z0-9]", "", t.lower()) if k == "en" else "" for k, t in src]
    cand_alpha = [re.sub(r"[^a-z]", "", t.lower()) for t in cand]
    cand_norm = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in cand]
    cand_sk = [_roman_skel(r) for r in cand_alpha]
    cand_alpha_len = [len(r) for r in cand_alpha]
    cand_norm_len = [len(r) for r in cand_norm]
    cand_norm_set: Dict[str, List[int]] = {}
    for j, cn in enumerate(cand_norm):
        if cn:
            cand_norm_set.setdefault(cn, []).append(j)

    sim_rows: List[Dict[int, float]] = [dict() for _ in range(n)]
    ur_core = _ur_sim_lex
    en_core = _eng_sim_core
    for i, (k, t) in enumerate(src):
        row = sim_rows[i]
        if k == "ur":
            u = src_u[i]
            lu, sku = len(u), src_sk[i]
            sku0 = sku[0] if sku else ""
            for j in range(m):
                lr = cand_alpha_len[j]
                if lr == 0:
                    continue
                if abs(lu - lr) > max(4, int(0.8 * max(lu, lr))):
                    continue
                skr = cand_sk[j]
                if sku0 and skr and sku0 != skr[0] and len(sku) >= 2 and len(skr) >= 2:
                    continue
                s = ur_core(u, cand_alpha[j])
                if s > tau:
                    row[j] = s
        elif k == "en":
            e = src_en[i]
            le = len(e)
            if not le:
                continue
            for j in range(m):
                ln = cand_norm_len[j]
                if ln == 0 or abs(le - ln) > max(2, le // 2 + 1):
                    continue
                s = en_core(e, cand_norm[j])
                if s > tau:
                    row[j] = s
        else:  # num
            for j in cand_norm_set.get(t, ()):
                row[j] = 1.0

    # Precompute merge similarities outside the DP (gated: length + first consonant).
    # merge12[i][j]: src[i] <-> cand[j-2],cand[j-1] (j is 1-based end index, j>=2)
    # merge21[j][i]: src[i-2],src[i-1] <-> cand[j] (i is 1-based end index, i>=2)
    merge12: List[Dict[int, float]] = [dict() for _ in range(n)]
    for i, (k, t) in enumerate(src):
        if k == "ur":
            u, lu = src_u[i], len(src_u[i])
            for j in range(2, m + 1):
                a1, a2 = cand_alpha[j - 2], cand_alpha[j - 1]
                if not a1 or not a2:
                    continue
                lr = cand_alpha_len[j - 2] + cand_alpha_len[j - 1]
                if abs(lu - lr) > max(2, int(0.5 * max(lu, lr))):
                    continue
                s = ur_core(u, a1 + a2)
                if s > tau:
                    merge12[i][j] = s
        elif k == "en":
            e, le = src_en[i], len(src_en[i])
            if not le:
                continue
            e0 = e[:1]
            for j in range(2, m + 1):
                n1, n2 = cand_norm[j - 2], cand_norm[j - 1]
                if not n1 or not n2:
                    continue
                if n1[:1] != e0 and n2[:1] != e0:
                    continue
                ln = cand_norm_len[j - 2] + cand_norm_len[j - 1]
                if abs(le - ln) > max(1, le // 3 + 1):
                    continue
                s = en_core(e, n1 + n2)
                if s > tau:
                    merge12[i][j] = s
    merge21: List[Dict[int, float]] = [dict() for _ in range(m)]
    for j in range(m):
        cn, ca, lc = cand_norm[j], cand_alpha[j], cand_norm_len[j]
        if not cn:
            continue
        lca = cand_alpha_len[j]
        skc0 = cand_sk[j][:1]
        cn0 = cn[:1]
        for i in range(2, n + 1):
            k1, k2 = src[i - 2][0], src[i - 1][0]
            if k1 == "en" and k2 == "en":
                e = src_en[i - 2] + src_en[i - 1]
                le = len(e)
                if not le or e[:1] != cn0 or abs(le - lc) > max(1, le // 3 + 1):
                    continue
                s = en_core(e, cn)
                if s > tau:
                    merge21[j][i] = s
            elif k1 == "ur" and k2 == "ur":
                u = src_u[i - 2] + src_u[i - 1]
                lu = len(u)
                if not lu or not lca or abs(lu - lca) > max(2, int(0.5 * max(lu, lca))):
                    continue
                s = ur_core(u, ca)
                if s > tau:
                    merge21[j][i] = s

    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dpi, dpp, bti = dp[i], dp[i - 1], bt[i]
        row = sim_rows[i - 1]
        m12 = merge12[i - 1]
        for j in range(1, m + 1):
            best = dpp[j]
            b = 1
            if dpi[j - 1] > best:
                best = dpi[j - 1]
                b = 2
            s = row.get(j - 1, 0.0)
            if s > 0.0 and dpp[j - 1] + s - tau > best + 1e-12:
                best = dpp[j - 1] + s - tau
                b = 3
            if j >= 2:
                sj = m12.get(j, 0.0)
                if sj > 0.0 and dpp[j - 2] + sj - tau > best + 1e-12:
                    best = dpp[j - 2] + sj - tau
                    b = 4 if src[i - 1][0] == "ur" else 6
            if i >= 2:
                sj = merge21[j - 1].get(i, 0.0)
                if sj > 0.0 and dp[i - 2][j - 1] + sj - tau > best + 1e-12:
                    best = dp[i - 2][j - 1] + sj - tau
                    b = 5 if src[i - 1][0] == "en" else 7
            dpi[j] = best
            bti[j] = b

    pairs: List[Tuple[Tuple[int, ...], Tuple[int, ...], float]] = []
    i, j = n, m
    while i > 0 and j > 0:
        b = bt[i][j]
        if b == 1:
            i -= 1
        elif b == 2:
            j -= 1
        elif b == 3:
            pairs.append(((i - 1,), (j - 1,), sim_rows[i - 1].get(j - 1, 0.0)))
            i -= 1; j -= 1
        elif b in (4, 6):
            pairs.append(((i - 1,), (j - 2, j - 1), merge12[i - 1].get(j, 0.0)))
            i -= 1; j -= 2
        elif b in (5, 7):
            pairs.append(((i - 2, i - 1), (j - 1,), merge21[j - 1].get(i, 0.0)))
            i -= 2; j -= 1
    pairs.reverse()

    src_aligned = [False] * n
    cand_aligned = [False] * m
    cand_pair_sim = [0.0] * m
    for si, ci, s in pairs:
        for x in si:
            src_aligned[x] = True
        for x in ci:
            cand_aligned[x] = True
            cand_pair_sim[x] = s
    k_tail = max(1, math.ceil(0.25 * n))
    aligned_ur = sum(1 for x, (k, _) in enumerate(src) if k == "ur" and src_aligned[x])
    aligned_en = sum(1 for x, (k, _) in enumerate(src) if k == "en" and src_aligned[x])
    aligned_num = sum(1 for x, (k, _) in enumerate(src) if k == "num" and src_aligned[x])
    metrics = {
        "n_src": n, "n_cand": m,
        "src_coverage": round(sum(src_aligned) / n, 4),
        "src_aligned_frac": round(sum(cand_aligned) / m, 4),
        "src_mean_sim": round(statistics.mean([p[2] for p in pairs]), 4) if pairs else 0.0,
        "src_urdu_coverage": round(aligned_ur / src_info["n_ur"], 4) if src_info["n_ur"] else 1.0,
        "src_english_match": round(aligned_en / src_info["n_en"], 4) if src_info["n_en"] else 1.0,
        "src_number_match": round(aligned_num / src_info["n_num"], 4) if src_info["n_num"] else 1.0,
        "src_tail_coverage": round(sum(src_aligned[n - k_tail:]) / k_tail, 4),
        "src_prefix_coverage": round(sum(src_aligned[:k_tail]) / k_tail, 4),
        "unaligned_src": [(x, src[x][0], src[x][1]) for x in range(n) if not src_aligned[x]][:16],
        "unaligned_cand": [(x, cand[x]) for x in range(m) if not cand_aligned[x]][:16],
        "n_unaligned_src": n - sum(src_aligned),
        "n_unaligned_cand": m - sum(cand_aligned),
    }
    return {"pairs": pairs, "src_aligned": src_aligned, "cand_aligned": cand_aligned,
            "cand_pair_sim": cand_pair_sim, "metrics": metrics}


# ===========================================================================
# 5. Medoid + attested-token consensus
# ===========================================================================
def _norm_token(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def _cand_family(c: Dict[str, Any]) -> str:
    fam = c.get("family") or c.get("model_family")
    if fam:
        return str(fam).lower()
    model = str(c.get("model") or c.get("model_id") or "unknown").lower()
    for hint, fam_name in (("qwen3.5", "qwen3.5"), ("qwen3-", "qwen3"), ("qwen", "qwen"),
                           ("mistral", "mistral"), ("gemma", "gemma3"), ("gpt-oss", "gpt-oss"),
                           ("llama", "llama"), ("aya", "aya")):
        if hint in model:
            return fam_name
    return model.split("/")[0] if "/" in model else model


def assign_weights(eligible: Sequence[Dict[str, Any]], cfg: Dict[str, Any]) -> List[float]:
    """Family-balanced voter weights: each model family gets a total budget of
    1.0, split equally among its eligible candidates; multiplied by a small
    quality factor (1.0 clean, 0.85 if soft flags) and any manifest family
    prior. Two qwen3.5 candidates therefore cannot outvote the other families."""
    fams = [_cand_family(c) for c in eligible]
    counts = collections.Counter(fams)
    fam_prior = (cfg.get("family_weights") or {})
    weights = []
    for c, fam in zip(eligible, fams):
        w = float(fam_prior.get(fam, 1.0)) / max(1, counts[fam])
        if c["check"]["soft_flags"]:
            w *= 0.85
        weights.append(w)
    return weights


def pairwise_stats(eligible: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(eligible)
    sim = [[1.0] * n for _ in range(n)]
    for i in range(n):
        ci = eligible[i]["check"]["cmp"]
        for j in range(i + 1, n):
            s = token_alignment_sim(ci, eligible[j]["check"]["cmp"])
            sim[i][j] = sim[j][i] = s
    return {"sim": sim}


def choose_medoid(eligible: Sequence[Dict[str, Any]], weights: Sequence[float],
                  pstats: Dict[str, Any]) -> int:
    """Medoid = candidate with highest mean alignment similarity to the other
    eligible candidates. Tie-break: voter weight, then model id (deterministic)."""
    n = len(eligible)
    sim = pstats["sim"]
    best_idx, best_key = 0, None
    for i in range(n):
        others = [j for j in range(n) if j != i]
        mean_sim = statistics.mean(sim[i][j] for j in others) if others else 1.0
        key = (round(mean_sim, 6), round(weights[i], 6), str(eligible[i].get("model", "")))
        if best_key is None or key > best_key:
            best_idx, best_key = i, key
    return best_idx


def build_consensus(eligible: Sequence[Dict[str, Any]], weights: Sequence[float],
                    medoid_idx: int, medoid_src_aligned: Sequence[bool],
                    pstats: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Medoid-backbone attested-token consensus. Every emitted token is copied
    verbatim from an eligible candidate at an aligned slot (or a >=2-candidate,
    >=2-family attested insertion). No character-level mixing ever happens."""
    med = eligible[medoid_idx]
    L = len(med["check"]["cmp"])
    n = len(eligible)
    total_w = sum(weights)
    fams = [_cand_family(c) for c in eligible]
    # slot_votes[k][i] = (cmp, surface) or None (gap)
    slot_votes: List[List[Optional[Tuple[str, str]]]] = [[None] * n for _ in range(L)]
    gap_ins: Dict[int, Dict[int, List[Tuple[str, str]]]] = collections.defaultdict(dict)
    for i in range(L):
        slot_votes[i][medoid_idx] = (med["check"]["cmp"][i], med["check"]["surface_tokens"][i])
    for ci, c in enumerate(eligible):
        if ci == medoid_idx:
            continue
        ops, _, _ = align_token_lists(med["check"]["cmp"], c["check"]["cmp"])
        last_ref = -1
        for ri, hj in ops:
            if ri is not None and hj is not None:
                slot_votes[ri][ci] = (c["check"]["cmp"][hj], c["check"]["surface_tokens"][hj])
                last_ref = ri
            elif ri is not None and hj is None:
                last_ref = ri
            elif ri is None and hj is not None:
                gap_ins[last_ref + 1].setdefault(ci, []).append(
                    (c["check"]["cmp"][hj], c["check"]["surface_tokens"][hj]))

    def _group(votes: Dict[str, Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
        return sorted(votes.items(), key=lambda kv: (-kv[1]["w"], kv[0]))

    # ---- per-slot voting ----------------------------------------------------
    slot_records: List[Dict[str, Any]] = []
    contested_slot_flags: List[bool] = []
    for k in range(L):
        votes: Dict[str, Dict[str, Any]] = {}
        gap_w = 0.0
        for ci in range(n):
            v = slot_votes[k][ci]
            w = weights[ci]
            if v is None:
                gap_w += w
                continue
            cmp_t, surf_t = v
            d = votes.setdefault(cmp_t, {"w": 0.0, "surf": collections.Counter(), "models": [],
                                         "fams": set(), "members": []})
            d["w"] += w
            d["surf"][surf_t] += w
            d["models"].append(eligible[ci].get("model", ""))
            d["fams"].add(fams[ci])
            d["members"].append(ci)
        med_cmp, med_surf = slot_votes[k][medoid_idx]  # type: ignore
        med_w = votes[med_cmp]["w"] if med_cmp in votes else 0.0
        ranked = _group(votes)
        alt_cmp = None
        for cmp_t, d in ranked:
            if cmp_t != med_cmp:
                alt_cmp = cmp_t
                break
        winner_cmp = med_cmp
        overridden = False
        if alt_cmp is not None:
            ad = votes[alt_cmp]
            if (ad["w"] > total_w / 2.0 + 1e-9 and ad["w"] > med_w + 1e-9
                    and len(set(ad["models"])) >= 2 and len(ad["fams"]) >= 2):
                winner_cmp = alt_cmp
                overridden = True
        win_d = votes[winner_cmp]
        support_frac = win_d["w"] / total_w if total_w > 0 else 0.0
        contested = support_frac <= 0.5 + 1e-9
        # surface: medoid's surface if medoid token wins; else the highest-weight voter's surface
        if winner_cmp == med_cmp:
            surface = med_surf
        else:
            surface = win_d["surf"].most_common(1)[0][0]
        # deletion of a spurious medoid insertion (not supported by source)
        delete = False
        if winner_cmp == med_cmp and gap_w > 0.60 * total_w and not medoid_src_aligned[k]:
            delete = True
        alts = [{"text": cmp_t, "weight": round(d["w"], 4),
                 "families": sorted(d["fams"]), "models": sorted(set(d["models"]))}
                for cmp_t, d in ranked if cmp_t != winner_cmp][:4]
        slot_records.append({
            "slot": k, "cmp": winner_cmp, "surface": surface, "medoid_cmp": med_cmp,
            "support_frac": round(support_frac, 4), "gap_weight_frac": round(gap_w / total_w, 4) if total_w else 0.0,
            "contested": contested, "overridden": overridden, "deleted": delete,
            "inserted": False, "models": sorted(set(win_d["models"])),
            "families": sorted(win_d["fams"]), "alternatives": alts,
        })
        contested_slot_flags.append(contested)

    # ---- insertion voting ---------------------------------------------------
    insertions_at: Dict[int, Dict[str, Any]] = {}
    for g in sorted(gap_ins.keys()):
        groups: Dict[Tuple[str, ...], Dict[str, Any]] = {}
        for ci, toks in gap_ins[g].items():
            key = tuple(t[0] for t in toks)
            d = groups.setdefault(key, {"w": 0.0, "models": [], "fams": set(), "surf": toks,
                                        "members": []})
            d["w"] += weights[ci]
            d["models"].append(eligible[ci].get("model", ""))
            d["fams"].add(fams[ci])
            d["members"].append(ci)
        ranked = sorted(groups.items(), key=lambda kv: (-kv[1]["w"], kv[0]))
        key, d = ranked[0]
        if (d["w"] > total_w / 2.0 + 1e-9 and len(set(d["models"])) >= 2 and len(d["fams"]) >= 2):
            insertions_at[g] = d
        # else: insertion dropped (not attested by enough independent candidates)

    # ---- assemble token sequence -------------------------------------------
    tokens: List[Dict[str, Any]] = []
    slot_to_out: Dict[int, int] = {}
    for k in range(L):
        if k in insertions_at:
            d = insertions_at[k]
            for cmp_t, surf_t in d["surf"]:
                tokens.append({
                    "cmp": cmp_t, "surface": surf_t, "slot": None, "inserted": True,
                    "support_frac": round(d["w"] / total_w, 4), "contested": False,
                    "overridden": False, "models": sorted(set(d["models"])),
                    "families": sorted(d["fams"]), "alternatives": [],
                })
        rec = slot_records[k]
        if rec["deleted"]:
            continue
        slot_to_out[k] = len(tokens)
        tokens.append({
            "cmp": rec["cmp"], "surface": rec["surface"], "slot": k, "inserted": False,
            "support_frac": rec["support_frac"], "contested": rec["contested"],
            "overridden": rec["overridden"], "models": rec["models"],
            "families": rec["families"], "alternatives": rec["alternatives"],
            "gap_weight_frac": rec["gap_weight_frac"],
        })
    if L in insertions_at:
        d = insertions_at[L]
        for cmp_t, surf_t in d["surf"]:
            tokens.append({
                "cmp": cmp_t, "surface": surf_t, "slot": None, "inserted": True,
                "support_frac": round(d["w"] / total_w, 4), "contested": False,
                "overridden": False, "models": sorted(set(d["models"])),
                "families": sorted(d["fams"]), "alternatives": [],
            })

    # ---- metrics ------------------------------------------------------------
    n_slots = max(1, L)
    unanimity = sum(1 for r in slot_records if r["support_frac"] >= 0.999) / n_slots
    majority_frac = sum(1 for r in slot_records if r["support_frac"] > 0.5 + 1e-9) / n_slots
    contested_frac = sum(1 for r in slot_records if r["contested"]) / n_slots
    entropies = []
    for k in range(L):
        ws = []
        for ci in range(n):
            if slot_votes[k][ci] is not None:
                ws.append(weights[ci])
        tot = sum(ws)
        if tot <= 0:
            continue
        by_tok: Dict[str, float] = collections.defaultdict(float)
        for ci in range(n):
            v = slot_votes[k][ci]
            if v is not None:
                by_tok[v[0]] += weights[ci] / tot
        if len(by_tok) <= 1:
            entropies.append(0.0)
            continue
        h = -sum(p * math.log(p) for p in by_tok.values() if p > 0)
        entropies.append(h / math.log(max(2, len(by_tok))))
    spelling_entropy = statistics.mean(entropies) if entropies else 0.0

    # candidate option sequences over medoid slots (for judge repair options)
    slot_seq_by_cand: List[List[Optional[str]]] = []
    for ci in range(n):
        slot_seq_by_cand.append([slot_votes[k][ci][0] if slot_votes[k][ci] is not None else None
                                 for k in range(L)])
    slot_surface_by_cand: List[List[Optional[str]]] = []
    for ci in range(n):
        slot_surface_by_cand.append([slot_votes[k][ci][1] if slot_votes[k][ci] is not None else None
                                     for k in range(L)])

    consensus_cmp = [t["cmp"] for t in tokens]
    _, _, shift = align_token_lists(med["check"]["cmp"], consensus_cmp)
    fallback = False
    if shift > 0.20 or contested_frac > 0.35:
        fallback = True
        tokens = [{
            "cmp": med["check"]["cmp"][k], "surface": med["check"]["surface_tokens"][k],
            "slot": k, "inserted": False, "support_frac": slot_records[k]["support_frac"],
            "contested": slot_records[k]["contested"], "overridden": False,
            "models": sorted(set(slot_records[k]["models"])), "families": slot_records[k]["families"],
            "alternatives": slot_records[k]["alternatives"], "fallback_medoid": True,
        } for k in range(L)]
        slot_to_out = {k: k for k in range(L)}
        consensus_cmp = [t["cmp"] for t in tokens]
        shift = 0.0

    # contested spans in output-token indices (contiguous contested slots)
    contested_spans: List[Dict[str, Any]] = []
    k = 0
    while k < L:
        if slot_records[k]["contested"] and k in slot_to_out:
            a = k
            while k + 1 < L and slot_records[k + 1]["contested"] and (k + 1) in slot_to_out:
                k += 1
            contested_spans.append({"slot_start": a, "slot_end": k + 1,
                                    "token_start": slot_to_out[a], "token_end": slot_to_out[k] + 1})
        k += 1

    return {
        "tokens": tokens,
        "text": " ".join(t["surface"] for t in tokens),
        "medoid_idx": medoid_idx,
        "medoid_model": med.get("model", ""),
        "medoid_text": med["check"]["surface"],
        "medoid_surface_tokens": med["check"]["surface_tokens"],
        "medoid_cmp": med["check"]["cmp"],
        "slot_to_out": slot_to_out,
        "slot_seq_by_cand": slot_seq_by_cand,
        "slot_surface_by_cand": slot_surface_by_cand,
        "slot_records": slot_records,
        "contested_spans": contested_spans,
        "fallback_medoid": fallback,
        "metrics": {
            "n_eligible": n, "n_slots": L, "unanimity": round(unanimity, 4),
            "majority_frac": round(majority_frac, 4), "contested_frac": round(contested_frac, 4),
            "spelling_entropy": round(spelling_entropy, 4), "consensus_shift": round(shift, 4),
            "overrides": 0 if fallback else sum(1 for r in slot_records if r["overridden"]),
            "deletions": 0 if fallback else sum(1 for r in slot_records if r["deleted"]),
            "insertions": 0 if fallback else sum(1 for t in tokens if t["inserted"]),
            "fallback_medoid": fallback,
        },
    }


def options_for_slots(cons: Dict[str, Any], weights: Sequence[float], eligible: Sequence[Dict[str, Any]],
                      slot_start: int, slot_end: int, current_text: str) -> List[Dict[str, Any]]:
    """Group candidate token sequences over medoid slots [slot_start, slot_end)."""
    fams = [_cand_family(c) for c in eligible]
    groups: Dict[Tuple[str, ...], Dict[str, Any]] = {}
    for ci in range(len(eligible)):
        toks = []
        for k in range(slot_start, slot_end):
            t = cons["slot_seq_by_cand"][ci][k]
            if t is not None:
                toks.append(t)
        key = tuple(toks)
        d = groups.setdefault(key, {"w": 0.0, "models": [], "fams": set()})
        d["w"] += weights[ci]
        d["models"].append(eligible[ci].get("model", ""))
        d["fams"].add(fams[ci])
    total_w = sum(weights) or 1.0
    ranked = sorted(groups.items(), key=lambda kv: (-kv[1]["w"], kv[0]))
    options: List[Dict[str, Any]] = [{"text": current_text, "weight_frac": None, "current": True,
                                      "models": [], "families": []}]
    seen = {tuple(current_text.split())}
    for key, d in ranked:
        if key in seen:
            continue
        seen.add(key)
        options.append({"text": " ".join(key), "weight_frac": round(d["w"] / total_w, 4),
                        "current": False, "models": sorted(set(d["models"])),
                        "families": sorted(d["fams"])})
    return options[:4]


# ===========================================================================
# 6. ASR cross-check and back-transliteration features
# ===========================================================================
ASR_ALIASES = {
    "whisper": "whisper_turbo", "whisper_turbo": "whisper_turbo", "whisper-turbo": "whisper_turbo",
    "whisper_large_v3_turbo": "whisper_turbo", "ours_whisper": "whisper_turbo",
    "qwen": "qwen3_asr", "qwen3_asr": "qwen3_asr", "qwen3-asr": "qwen3_asr",
    "qwen3_asr_1.7b": "qwen3_asr", "ours_qwen": "qwen3_asr",
}


def normalize_asr_map(obj: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not isinstance(obj, dict):
        return out
    for k, v in obj.items():
        key = ASR_ALIASES.get(str(k).lower())
        if key and isinstance(v, str) and v.strip():
            out.setdefault(key, v.strip())
    asr = obj.get("asr")
    if isinstance(asr, dict):
        for k, v in asr.items():
            key = ASR_ALIASES.get(str(k).lower())
            if key and isinstance(v, str) and v.strip():
                out.setdefault(key, v.strip())
    hyps = obj.get("hypotheses") or obj.get("hyp")
    if isinstance(hyps, list):
        for h in hyps:
            if isinstance(h, dict):
                key = ASR_ALIASES.get(str(h.get("system") or h.get("model") or "").lower())
                txt = h.get("text") or h.get("hypothesis")
                if key and isinstance(txt, str) and txt.strip():
                    out.setdefault(key, txt.strip())
    return out


def check_asr_hyp(text: str, src_info: Dict[str, Any]) -> Dict[str, Any]:
    raw = text or ""
    non_latin, _ = _has_non_latin_letter(raw)
    cmp_toks = comparison_tokens(raw)
    reason = ""
    if non_latin:
        reason = "non_latin_script"
    elif not cmp_toks:
        reason = "empty"
    elif any(p.search(raw) for p in REFUSAL_PATTERNS[:9]):
        reason = "refusal"
    else:
        rep = repetition_metrics(cmp_toks, {"tokens": []})
        if rep["hard"]:
            reason = "degenerate_repetition"
        elif src_info["n_tokens"] > 2 and not (0.25 <= len(cmp_toks) / src_info["n_tokens"] <= 2.5):
            reason = "length_outlier"
    return {"valid": reason == "", "reason": reason, "cmp": cmp_toks, "surface": normalize_surface(raw)}


def compute_asr_features(consensus_cmp: Sequence[str], medoid_cmp: Sequence[str],
                         asr_map: Dict[str, str], src_info: Dict[str, Any]) -> Dict[str, Any]:
    systems = ["whisper_turbo", "qwen3_asr"]
    valid: Dict[str, List[str]] = {}
    detail: Dict[str, Any] = {}
    for s in systems:
        raw = asr_map.get(s)
        if not raw:
            detail[s] = {"present": False, "valid": False, "reason": "missing"}
            continue
        chk = check_asr_hyp(raw, src_info)
        detail[s] = {"present": True, "valid": chk["valid"], "reason": chk["reason"],
                     "n_words": len(chk["cmp"])}
        if chk["valid"]:
            valid[s] = chk["cmp"]
            wer = token_wer(consensus_cmp, chk["cmp"])
            detail[s]["wer"] = round(wer, 4)
            detail[s]["cer"] = None
            detail[s]["wer_medoid"] = round(wer if list(medoid_cmp) == list(consensus_cmp)
                                            else token_wer(medoid_cmp, chk["cmp"]), 4)
    n_valid = len(valid)
    out: Dict[str, Any] = {
        "n_valid": n_valid,
        "systems": detail,
        "asr_wer_whisper": detail["whisper_turbo"].get("wer"),
        "asr_wer_qwen": detail["qwen3_asr"].get("wer"),
        "asr_best_wer": None, "asr_mean_wer": None, "asr_disagree": None, "asr_gain": None,
        "asr_cer_best": None,
    }
    if n_valid == 0:
        return out
    wers = [detail[s]["wer"] for s in valid]
    out["asr_best_wer"] = round(min(wers), 4)
    out["asr_mean_wer"] = round(statistics.mean(wers), 4)
    # CER is diagnostic: compute only for the best-agreeing ASR system, and only
    # when it agrees reasonably (skips the banded DP on hopeless disagreements).
    best_sys = min(valid, key=lambda s: detail[s]["wer"])
    if detail[best_sys]["wer"] <= 0.30:
        detail[best_sys]["cer"] = round(char_cer("".join(consensus_cmp), "".join(valid[best_sys])), 4)
    out["asr_cer_best"] = detail[best_sys]["cer"]
    med_best = min(detail[s]["wer_medoid"] for s in valid)
    out["asr_gain"] = round(med_best - min(wers), 4)
    if n_valid == 2:
        out["asr_disagree"] = round(token_wer(valid["whisper_turbo"], valid["qwen3_asr"]), 4)
    return out


def bt_urdu_compare(bt_text: str, src_info: Dict[str, Any], ref_words: int) -> Dict[str, Any]:
    """Validate a back-transliteration (Urdu script) and compare to source."""
    raw = (bt_text or "").strip()
    if not raw:
        return {"valid": False, "reason": "empty"}
    if any(p.search(raw) for p in REFUSAL_BT_PATTERNS):
        return {"valid": False, "reason": "refusal_or_meta"}
    letters = urdu_letters_only(raw)
    if len(letters) < 2:
        return {"valid": False, "reason": "not_urdu_script"}
    non_space = len(re.sub(r"\s", "", raw))
    if len(letters) / max(1, non_space) < 0.5:
        return {"valid": False, "reason": "too_little_urdu"}
    bt_toks = [normalize_urdu(m.group(0)) for m in re.finditer(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]+", raw)]
    if ref_words > 2 and not (0.35 * ref_words <= len(bt_toks) <= 2.2 * ref_words + 3):
        return {"valid": False, "reason": "length_outlier"}
    src_toks = [t for t in src_info["ur_tokens"]]
    if not src_toks:
        return {"valid": False, "reason": "no_urdu_source"}
    # English islands: the source has them in Latin script; a back-transliteration
    # legitimately renders them in Urdu script (e.g. strategy -> سٹریٹیجی). Remove
    # BT tokens that are phonological renderings of source English tokens so they
    # do not count as Urdu CER errors.
    bt_used = [False] * len(bt_toks)
    for et in src_info["en_content_tokens"]:
        if len(et) < 3:
            continue
        best_j, best_s = -1, 0.0
        for j, bt in enumerate(bt_toks):
            if bt_used[j]:
                continue
            s = urdu_roman_sim(bt, et)
            if s > best_s:
                best_s, best_j = s, j
        if best_j >= 0 and best_s >= 0.72:
            bt_used[best_j] = True
    bt_cmp_toks = [t for j, t in enumerate(bt_toks) if not bt_used[j]]
    if not bt_cmp_toks:
        return {"valid": False, "reason": "no_urdu_after_english_removal"}
    a = "".join(urdu_letters_only(t) for t in bt_cmp_toks)
    b = "".join(urdu_letters_only(t) for t in src_toks)
    cer = lev(a, b) / max(1, len(a), len(b))
    # token-level Urdu WER with fuzzy (spelling-variant tolerant) matching
    src_joined = [urdu_letters_only(t) for t in src_toks]
    bt_joined = [urdu_letters_only(t) for t in bt_cmp_toks]
    n, m = len(src_joined), len(bt_joined)
    prev = [float(j) for j in range(m + 1)]
    for i in range(1, n + 1):
        cur = [float(i)] + [0.0] * m
        si = src_joined[i - 1]
        for j in range(1, m + 1):
            bj = bt_joined[j - 1]
            sim = 1.0 - lev(si, bj) / max(1, len(si), len(bj))
            sub = 0.0 if sim >= 0.6 else 1.0
            cur[j] = min(prev[j - 1] + sub, prev[j] + 1.0, cur[j - 1] + 1.0)
        prev = cur
    wer = prev[m] / max(1, n)
    return {"valid": True, "reason": "", "bt_cer": round(cer, 4), "bt_wer": round(wer, 4),
            "n_bt_tokens": len(bt_cmp_toks), "n_english_removed": sum(bt_used)}


def compute_bt_features(bt_obj: Optional[Dict[str, Any]], src_info: Dict[str, Any],
                        consensus_words: int, medoid_words: int) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "bt_cer": None, "bt_wer": None, "bt_cer_medoid": None, "bt_gain": None,
        "bt_valid": False, "bt_reason": "missing", "bt_medoid_reason": "missing",
        "bt_source": None,
    }
    if not isinstance(bt_obj, dict):
        return out
    bt_c = bt_obj.get("consensus")
    bt_m = bt_obj.get("medoid")
    out["bt_source"] = bt_obj.get("source") or bt_obj.get("model")
    if isinstance(bt_c, str) and bt_c.strip():
        r = bt_urdu_compare(bt_c, src_info, consensus_words)
        out["bt_valid"] = r["valid"]
        out["bt_reason"] = r["reason"]
        if r["valid"]:
            out["bt_cer"] = r["bt_cer"]
            out["bt_wer"] = r["bt_wer"]
    if isinstance(bt_m, str) and bt_m.strip():
        r2 = bt_urdu_compare(bt_m, src_info, medoid_words)
        out["bt_medoid_reason"] = r2["reason"]
        if r2["valid"]:
            out["bt_cer_medoid"] = r2["bt_cer"]
    if out["bt_cer"] is not None and out["bt_cer_medoid"] is not None:
        out["bt_gain"] = round(out["bt_cer_medoid"] - out["bt_cer"], 4)
    return out


# ===========================================================================
# 7. Clip-level flags, repair request construction, judge application
# ===========================================================================
def _find_unaligned_gap_for_cand(src_info: Dict[str, Any], sa: Dict[str, Any], ci: int) -> Tuple[int, int]:
    """Source index range that corresponds to an unaligned consensus token ci:
    between the previous and next aligned source anchors."""
    prev_anchor, next_anchor = -1, len(src_info["tokens"])
    for si, cidx, _ in sa["pairs"]:
        if max(cidx) < ci:
            prev_anchor = max(prev_anchor, max(si))
        elif min(cidx) > ci:
            next_anchor = min(next_anchor, min(si))
    return prev_anchor + 1, next_anchor


def build_repair_spans(cons: Dict[str, Any], sa: Dict[str, Any], src_info: Dict[str, Any],
                       weights: Sequence[float], eligible: Sequence[Dict[str, Any]],
                       asr_map: Dict[str, str]) -> List[Dict[str, Any]]:
    """Build targeted repair spans (token index ranges over consensus tokens)."""
    tokens = cons["tokens"]
    n_tok = len(tokens)
    spans: List[Dict[str, Any]] = []
    used_ranges: List[Tuple[int, int]] = []

    def _overlaps(a: int, b: int) -> bool:
        return any(not (b <= x or a >= y) for x, y in used_ranges)

    def _add(span_type: str, t_start: int, t_end: int, s_start: int, s_end: int, issue: str,
             slot_start: Optional[int] = None, slot_end: Optional[int] = None,
             allow_delete: bool = False, source_tokens: Optional[List[str]] = None):
        t_start = max(0, t_start); t_end = min(n_tok, t_end)
        if t_end <= t_start or _overlaps(t_start, t_end):
            return
        if slot_start is None or slot_end is None:
            slots = [tokens[x]["slot"] for x in range(t_start, t_end) if tokens[x]["slot"] is not None]
            slot_start = min(slots) if slots else 0
            slot_end = (max(slots) + 1) if slots else 0
        cur_text = " ".join(tokens[x]["surface"] for x in range(t_start, t_end))
        options = options_for_slots(cons, weights, eligible, slot_start, slot_end, cur_text) \
            if slot_end > slot_start else [{"text": cur_text, "weight_frac": None, "current": True, "models": [], "families": []}]
        src_span = source_tokens if source_tokens is not None else \
            [src_info["tokens"][x][1] for x in range(max(0, s_start), min(src_info["n_tokens"], s_end))]
        spans.append({
            "span_id": len(spans) + 1, "type": span_type, "issue": issue,
            "token_start": t_start, "token_end": t_end, "slot_start": slot_start, "slot_end": slot_end,
            "consensus_span": cur_text, "source_span": " ".join(src_span),
            "source_token_start": s_start, "source_token_end": s_end,
            "options": options, "allow_delete": allow_delete,
        })
        used_ranges.append((t_start, t_end))

    # 1. contested spans (length >= 2 slots, or any contested span if frac high)
    for cs in cons["contested_spans"]:
        if cs["token_end"] - cs["token_start"] >= 2 or len(cons["contested_spans"]) <= 3:
            _add("contested", cs["token_start"], cs["token_end"], 0, 0,
                 "Candidates disagree on this span; no strict majority. Choose the faithful attested option.",
                 cs["slot_start"], cs["slot_end"])

    # 2. consensus tokens unaligned / low-similarity to source
    bad_cand = [ci for ci in range(n_tok) if not sa["cand_aligned"][ci] or sa["cand_pair_sim"][ci] < 0.68]
    # group contiguous bad tokens
    groups: List[List[int]] = []
    for ci in bad_cand:
        if groups and ci == groups[-1][-1] + 1:
            groups[-1].append(ci)
        else:
            groups.append([ci])
    for g in groups[:3]:
        a, b = g[0], g[-1] + 1
        s_a, s_b = _find_unaligned_gap_for_cand(src_info, sa, a)
        # include the source tokens aligned to the neighbouring bad tokens as well
        s_lo = s_a
        s_hi = max(s_b, _find_unaligned_gap_for_cand(src_info, sa, b - 1)[1])
        if s_lo >= s_hi and 0 < a:
            s_lo = max(0, s_lo - 1)
        src_span = [src_info["tokens"][x][1] for x in range(s_lo, min(s_hi, src_info["n_tokens"]))]
        if not src_span and s_lo < src_info["n_tokens"]:
            src_span = [src_info["tokens"][s_lo][1]]
            s_hi = s_lo + 1
        _add("source_mismatch", max(0, a - 1), min(n_tok, b + 1), s_lo, s_hi,
             "Consensus span does not align well with the Urdu source span. Choose the option that matches the source.",
             source_tokens=src_span)

    # 3. missing tail (source tokens at the end unaligned)
    n_src = src_info["n_tokens"]
    if n_src > 0 and sa["metrics"]["src_tail_coverage"] < 0.75:
        tail_start = None
        for x in range(n_src - 1, -1, -1):
            if sa["src_aligned"][x]:
                tail_start = x + 1
                break
        if tail_start is None:
            tail_start = 0
        if tail_start < n_src:
            t_start = max(0, n_tok - 3)
            _add("tail_missing", t_start, n_tok, tail_start, n_src,
                 "The end of the source transcript is missing from the consensus. Repair the last span so it covers the source tail (select an option or rewrite).",
                 source_tokens=[src_info["tokens"][x][1] for x in range(tail_start, n_src)])

    # 4. missing / mangled English islands and numbers (source tokens unaligned)
    for kind, stype, issue in (
        ("en", "english_missing", "Source English island is missing or mangled. Use standard English spelling from the source span."),
        ("num", "number_missing", "Source digit(s) missing or changed. Keep digits exactly as in the source span."),
    ):
        idxs = [x for x, (k, _) in enumerate(src_info["tokens"]) if k == kind and not sa["src_aligned"][x]]
        if not idxs:
            continue
        s_a, s_b = min(idxs), max(idxs) + 1
        # nearest consensus token anchors
        prev_t, next_t = 0, n_tok
        for si, cidx, _ in sa["pairs"]:
            if max(si) < s_a:
                prev_t = max(prev_t, max(cidx) + 1)
            elif min(si) >= s_b:
                next_t = min(next_t, min(cidx))
                break
        a = max(0, min(prev_t, n_tok - 1) - 1) if n_tok else 0
        b = min(n_tok, max(next_t, a + 1) + 1) if n_tok else 0
        _add(stype, a, b, s_a, s_b, issue,
             source_tokens=[src_info["tokens"][x][1] for x in range(s_a, s_b)])

    # 5. soft repetition in consensus (delete second occurrence)
    rep = repetition_metrics([t["cmp"] for t in tokens], src_info)
    if rep["soft"] and not rep["hard"]:
        for ex in rep["examples"][:1]:
            ex_toks = ex.split()
            if len(ex_toks) < 2:
                continue
            seq = [t["cmp"] for t in tokens]
            pos = None
            for i in range(len(seq) - len(ex_toks), -1, -1):
                if seq[i:i + len(ex_toks)] == ex_toks:
                    pos = i
                    break
            if pos is not None and pos > 0:
                _add("repetition", pos, pos + len(ex_toks), 0, 0,
                     "Repeated span not present in the source. Select the empty option or drop_span to delete the duplicate.",
                     allow_delete=True, source_tokens=[])
                spans[-1]["options"].append({"text": "", "weight_frac": None, "current": False,
                                             "models": [], "families": [], "delete": True})
    return spans


def parse_judge_output(raw: str) -> Optional[Dict[str, Any]]:
    """Parse judge JSON strictly; returns dict or None."""
    if not raw:
        return None
    t = raw.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        obj = json.loads(t[a:b + 1])
    except Exception:
        return None
    if not isinstance(obj, dict) or not isinstance(obj.get("repairs"), list):
        return None
    out = []
    for r in obj["repairs"]:
        if not isinstance(r, dict):
            continue
        try:
            sid = int(r.get("span_id"))
        except Exception:
            continue
        action = str(r.get("action") or "keep").lower().strip()
        if action not in ("select", "rewrite", "drop_span", "keep"):
            action = "keep"
        choice = r.get("choice")
        try:
            choice = int(choice) if choice is not None else None
        except Exception:
            choice = None
        text = r.get("text")
        out.append({"span_id": sid, "action": action, "choice": choice,
                    "text": text if isinstance(text, str) else None,
                    "reason": r.get("reason") if isinstance(r.get("reason"), str) else None})
    return {"repairs": out}


def apply_judge_repairs(cons: Dict[str, Any], spans: List[Dict[str, Any]],
                        judge_response: Optional[Dict[str, Any]], src_info: Dict[str, Any],
                        max_token_frac: float = 0.35) -> Dict[str, Any]:
    """Apply a parsed judge response to flagged spans only. Returns
    {applied: bool, text, tokens, record, errors}. Every replacement is
    validated; the judge can never regenerate the full transcript because only
    listed spans are spliced back."""
    tokens = cons["tokens"]
    n_tok = len(tokens)
    record: Dict[str, Any] = {"spans_before": [], "spans_after": [], "actions": [],
                              "rewrites": 0, "rejected": [], "accepted": False}
    if not spans:
        return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                "errors": ["no_spans"]}
    if not judge_response:
        record["rejected"].append("no_valid_judge_json")
        return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                "errors": ["no_valid_judge_json"]}
    by_id = {s["span_id"]: s for s in spans}
    replacements: Dict[int, Tuple[int, int, str]] = {}
    for rep in judge_response.get("repairs", []):
        sid = rep["span_id"]
        if sid not in by_id:
            record["rejected"].append(f"unknown_span_{sid}")
            continue
        sp = by_id[sid]
        a, b = sp["token_start"], sp["token_end"]
        cur = " ".join(tokens[x]["surface"] for x in range(a, b))
        action = rep["action"]
        new_text: Optional[str] = None
        if action == "keep":
            new_text = cur
        elif action == "select":
            ch = rep.get("choice")
            if ch is not None and 0 <= ch < len(sp["options"]):
                new_text = sp["options"][ch]["text"]
            else:
                record["rejected"].append(f"span_{sid}_bad_choice")
                continue
        elif action == "drop_span":
            if sp.get("allow_delete") or not sp.get("source_span"):
                new_text = ""
            else:
                record["rejected"].append(f"span_{sid}_drop_not_allowed")
                continue
        elif action == "rewrite":
            txt = (rep.get("text") or "").strip()
            if not txt:
                record["rejected"].append(f"span_{sid}_empty_rewrite")
                continue
            # span-local validation: Latin only, no meta, bounded length, digits preserved
            non_latin, _ = _has_non_latin_letter(txt)
            if non_latin or any(p.search(txt) for p in REFUSAL_PATTERNS) or any(p.search(txt) for p in PROMPT_ECHO_PATTERNS):
                record["rejected"].append(f"span_{sid}_rewrite_invalid_chars")
                continue
            src_digits = collections.Counter(t for k, t in src_info["tokens"] if k == "num")
            span_src_digits = collections.Counter(re.findall(r"\d+", sp.get("source_span") or ""))
            new_digits = collections.Counter(re.findall(r"\d+", txt))
            cur_digits = collections.Counter(re.findall(r"\d+", cur))
            # a rewrite may not invent digits, and must keep any digit already in the current span
            if any(d not in (src_digits + cur_digits) for d in new_digits):
                record["rejected"].append(f"span_{sid}_rewrite_invented_digits")
                continue
            if any(d not in new_digits for d in cur_digits if d in span_src_digits):
                record["rejected"].append(f"span_{sid}_rewrite_dropped_digits")
                continue
            n_new = len(comparison_tokens(txt))
            src_span_words = max(1, len(sp.get("source_span", "").split()))
            if n_new == 0 or n_new > max(6, 3 * src_span_words + 3):
                record["rejected"].append(f"span_{sid}_rewrite_length")
                continue
            new_text = normalize_surface(txt)
            record["rewrites"] += 1
        if new_text is None:
            continue
        replacements[sid] = (a, b, new_text)
    # splice replacements (non-overlapping by construction of build_repair_spans)
    if not replacements:
        return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                "errors": record["rejected"] or ["no_replacements"]}
    changed_tokens = 0
    out_tokens: List[Dict[str, Any]] = []
    idx = 0
    rep_sorted = sorted(replacements.items(), key=lambda kv: kv[1][0])
    while idx < n_tok:
        hit = None
        for sid, (a, b, txt) in rep_sorted:
            if a == idx:
                hit = (sid, a, b, txt)
                break
        if hit is None:
            out_tokens.append(tokens[idx])
            idx += 1
            continue
        sid, a, b, txt = hit
        sp = by_id[sid]
        old = " ".join(tokens[x]["surface"] for x in range(a, b))
        new_toks = normalize_surface(txt).split() if txt else []
        old_cmp = [tokens[x]["cmp"] for x in range(a, b)]
        new_cmp = comparison_tokens(txt) if txt else []
        if new_cmp != old_cmp:
            changed_tokens += max(len(old_cmp), len(new_cmp))
        for st in new_toks:
            out_tokens.append({
                "cmp": re.sub(r"[^a-z0-9]", "", st), "surface": st, "slot": None, "inserted": True,
                "repaired": True, "support_frac": None, "contested": False, "overridden": False,
                "models": [], "families": [], "alternatives": [],
            })
        record["spans_before"].append({"span_id": sid, "type": sp["type"], "text": old,
                                       "source_span": sp["source_span"]})
        record["spans_after"].append({"span_id": sid, "type": sp["type"], "text": txt})
        record["actions"].append({"span_id": sid, "type": sp["type"], "action": rep["action"],
                                  "old": old, "new": txt, "reason": rep.get("reason")})
        idx = b
    new_text_full = " ".join(t["surface"] for t in out_tokens)
    new_cmp_full = [t["cmp"] for t in out_tokens]
    frac = changed_tokens / max(1, max(n_tok, len(new_cmp_full)))
    record["token_frac"] = round(frac, 4)
    record["changed_tokens"] = changed_tokens
    if frac > max_token_frac:
        record["rejected"].append("repair_token_frac_exceeds_cap")
        return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                "errors": ["repair_token_frac_exceeds_cap"]}
    # full-text validation (script, meta, length, numbers, source alignment non-regression)
    chk = check_candidate(new_text_full, src_info)
    hard_bad = [f for f in chk["hard_flags"] if f not in ("truncation",)]
    if hard_bad:
        record["rejected"].append("post_repair_hard_flags:" + ",".join(hard_bad))
        return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                "errors": ["post_repair_hard_flags"]}
    # numbers must now match the source exactly (missing or extra -> reject)
    if src_info["digits"]:
        c = collections.Counter(src_info["digits"])
        nc = collections.Counter(t for t in new_cmp_full if t.isdigit())
        if c != nc:
            record["rejected"].append("post_repair_number_mismatch")
            return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                    "errors": ["post_repair_number_mismatch"]}
    old_sa = source_alignment(src_info, [t["cmp"] for t in tokens])
    new_sa = source_alignment(src_info, new_cmp_full)
    old_cov = old_sa["metrics"]["src_coverage"]
    new_cov = new_sa["metrics"]["src_coverage"]
    record["reverify"] = {
        "src_coverage_before": old_cov, "src_coverage_after": new_cov,
        "src_mean_sim_before": old_sa["metrics"]["src_mean_sim"],
        "src_mean_sim_after": new_sa["metrics"]["src_mean_sim"],
    }
    if new_cov + 0.02 < old_cov and new_sa["metrics"]["src_mean_sim"] + 0.02 < old_sa["metrics"]["src_mean_sim"]:
        record["rejected"].append("post_repair_source_alignment_regressed")
        return {"applied": False, "text": cons["text"], "tokens": tokens, "record": record,
                "errors": ["post_repair_source_alignment_regressed"]}
    record["accepted"] = True
    return {"applied": True, "text": new_text_full, "tokens": out_tokens, "record": record,
            "errors": [], "sa": new_sa}


# ===========================================================================
# 8. Confidence model, thresholds, feature vectors
# ===========================================================================
FULL_FEATURE_NAMES = [
    "n_eligible", "family_diversity",
    "medoid_mean_sim", "mean_pairwise_sim", "unanimity", "contested_frac",
    "spelling_entropy", "consensus_shift",
    "src_aligned_frac", "src_coverage", "src_mean_sim", "src_tail_coverage",
    "src_english_match", "src_number_match",
    "bt_cer", "bt_gain", "asr_best_wer", "asr_disagree", "asr_gain",
    "speech_rate_dev", "soft_flag_count", "repair_token_frac", "repair_applied",
]


def prior_model() -> Dict[str, Any]:
    return {
        "version": CALIBRATION_VERSION_PRIOR,
        "calibrated": False,
        "baselines": dict(PRIOR_BASELINES),
        "weights": dict(PRIOR_WEIGHTS),
        "missing_penalties": dict(PRIOR_MISSING_PENALTIES),
        "bias": 0.0,
        "calibrator": None,
        "thresholds": {k: dict(v) for k, v in THRESHOLDS_PRIOR.items()},
        "thresholds_version": THRESHOLDS_VERSION_PRIOR,
        "family_weights": {},
        "g_tier_confidence": 0.95,
    }


def load_confidence_model(path: Optional[str]) -> Dict[str, Any]:
    model = prior_model()
    if not path:
        return model
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("model JSON must be an object")
    for k in ("version", "calibrated", "baselines", "weights", "missing_penalties", "bias",
              "calibrator", "thresholds", "thresholds_version", "family_weights",
              "g_tier_confidence"):
        if k in data:
            model[k] = data[k]
    # accept domain aliases (cs / english) in calibrated threshold files
    th = {}
    for k, v in (model.get("thresholds") or {}).items():
        th[DOMAIN_ALIASES.get(str(k).lower(), str(k))] = v
    if th:
        model["thresholds"] = th
    return model


def apply_calibrator(p: float, calibrator: Optional[Dict[str, Any]]) -> float:
    if not calibrator:
        return p
    ctype = calibrator.get("type")
    if ctype == "platt":
        logit = math.log(max(1e-6, min(1 - 1e-6, p)) / max(1e-6, min(1 - 1e-6, 1 - p)))
        return sigmoid(calibrator.get("a", 1.0) * logit + calibrator.get("b", 0.0))
    if ctype == "isotonic":
        xs = calibrator.get("x") or []
        ys = calibrator.get("y") or []
        if not xs:
            return p
        if p <= xs[0]:
            return float(ys[0])
        for i in range(1, len(xs)):
            if p <= xs[i]:
                t = (p - xs[i - 1]) / max(1e-12, xs[i] - xs[i - 1])
                return float(ys[i - 1] + t * (ys[i] - ys[i - 1]))
        return float(ys[-1])
    return p


def score_confidence(features: Dict[str, Any], model: Dict[str, Any]) -> Tuple[float, Dict[str, float]]:
    base = model.get("baselines") or {}
    z = float(model.get("bias") or 0.0)
    contrib: Dict[str, float] = {}
    for name, w in (model.get("weights") or {}).items():
        v = features.get(name)
        if v is None:
            pen = float((model.get("missing_penalties") or {}).get(name, 0.0))
            if pen:
                z += pen
                contrib["missing:" + name] = round(pen, 4)
            continue
        c = float(w) * (float(v) - float(base.get(name, 0.0)))
        z += c
        contrib[name] = round(c, 4)
    p_raw = sigmoid(z)
    p = apply_calibrator(p_raw, model.get("calibrator"))
    p = max(0.0, min(1.0, p))
    contrib["_z"] = round(z, 4)
    contrib["_p_raw"] = round(p_raw, 4)
    return p, contrib


def decide_status(clip_flags: Sequence[str], repairable: Sequence[str], p: float, domain: str,
                  thresholds: Dict[str, Any], repair_applied: bool, repair_ok: bool,
                  judge_available: bool, cfg: Dict[str, Any]) -> Tuple[str, str]:
    """Returns (status, reason). status in accepted|repaired_accepted|dropped|
    needs_repair|deferred_repair|deferred_human."""
    th = thresholds.get(domain, thresholds.get("default", THRESHOLDS_PRIOR["default"]))
    hard = [f for f in clip_flags if f in HARD_DROP_FLAGS]
    if hard:
        return "dropped", "hard:" + hard[0]
    defer = [f for f in clip_flags if f in DEFER_FLAGS]
    if defer:
        return "deferred_human", defer[0]
    if p < th["repair_min"]:
        return "dropped", "low_confidence"
    pending = [f for f in repairable if not (repair_applied and repair_ok)]
    if pending:
        if judge_available and not repair_applied:
            return "needs_repair", pending[0]
        return "deferred_repair", pending[0]
    if p >= th["accept"]:
        if repair_applied and repair_ok:
            return "repaired_accepted", "confidence_after_repair"
        return "accepted", "confidence"
    if p >= th["accept"] - th["audit_margin"]:
        return "deferred_human", "borderline_confidence"
    if repair_applied and repair_ok:
        return "dropped", "repaired_but_below_accept"
    if judge_available:
        return "needs_repair", "low_margin"
    return "deferred_repair", "low_margin"


def calibration_bucket(p: float) -> str:
    lo = min(0.95, math.floor(max(0.0, min(0.999999, p)) * 20) / 20.0)
    return f"{lo:.2f}-{lo + 0.05:.2f}"


def make_schema_confidence_features(features: Dict[str, Any], p: float, cal_version: str,
                                    n_candidates_schema: int, n_families_schema: int,
                                    judge_repair_spans: int, n_verifier_flags: int) -> Dict[str, Any]:
    """The 12 fixed keys required by spec/schema.json -> confidence_features."""
    bt_cer = features.get("bt_cer")
    asr_best = features.get("asr_best_wer")
    lr = features.get("length_ratio")
    return {
        "calibration_version": cal_version,
        "n_candidates": int(n_candidates_schema),
        "n_model_families": int(n_families_schema),
        "agreement_score": _round_or_none(features.get("mean_pairwise_sim")),
        "medoid_similarity": _round_or_none(features.get("medoid_mean_sim")),
        "backtransliteration_similarity": _round_or_none(None if bt_cer is None else max(0.0, 1.0 - bt_cer)),
        "asr_crosscheck_agreement": _round_or_none(None if asr_best is None else max(0.0, 1.0 - min(1.0, asr_best))),
        "length_ratio": _round_or_none(None if lr is None else max(0.0, min(10.0, lr))),
        "judge_repair_spans": int(judge_repair_spans),
        "n_verifier_flags": int(n_verifier_flags),
        "calibrated_probability": round(float(p), 4),
        "calibration_bucket": calibration_bucket(p),
    }


def _round_or_none(x: Any, nd: int = 4) -> Optional[float]:
    if x is None:
        return None
    return round(float(x), nd)


def number_flags_of(text: str) -> List[str]:
    flags = set()
    toks = comparison_tokens(text)
    if any(t.isdigit() for t in toks):
        flags.add("ascii_digits")
    for t in toks:
        if t.isdigit() and len(t) == 4 and 1900 <= int(t) <= 2100:
            flags.add("year_like")
        if t in NUMBER_WORD_HINTS:
            flags.add("spelled_number")
    return sorted(flags)


def english_ratio_of_final(final_surface_tokens: Sequence[str], src_info: Dict[str, Any]) -> float:
    """Proxy for spec english_ratio (English-tagged tokens / all tokens): tokens
    that match a source Latin token (eng_sim >= 0.85). WP-SPEC classifier owns
    the authoritative value; this proxy is used for domain monitoring only."""
    if not final_surface_tokens:
        return 0.0
    src_en = [eng_norm(t) for t in src_info["en_tokens"]]
    src_en = [e for e in src_en if e]
    if not src_en:
        return 0.0
    n_en = 0
    n_words = 0
    for t in final_surface_tokens:
        key = eng_norm(t)
        if not key or key.isdigit():
            continue
        n_words += 1
        lk = len(key)
        for e in src_en:
            if abs(len(e) - lk) > max(2, lk // 2):
                continue
            if _eng_sim_core(key, e) >= 0.85:
                n_en += 1
                break
    return round(n_en / max(1, n_words), 4)


# ===========================================================================
# 9. Per-clip orchestration
# ===========================================================================
def _norm_candidate_entries(row: Dict[str, Any], model_manifest: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Normalise candidate entries to a common shape and fill provenance from
    the WP-ROM model_manifest.json when available."""
    raw = row.get("candidates") or []
    manifest_by_id: Dict[str, Dict[str, Any]] = {}
    if model_manifest:
        for v in model_manifest.get("voters", []) + model_manifest.get("fallback_models", []):
            mid = v.get("model_id") or v.get("voter_id") or v.get("candidate_id")
            if mid:
                manifest_by_id[str(mid)] = v
            if v.get("voter_id"):
                manifest_by_id[str(v["voter_id"])] = v
    out: List[Dict[str, Any]] = []
    for i, c in enumerate(raw):
        if isinstance(c, str):
            c = {"text": c}
        if not isinstance(c, dict):
            continue
        model = str(c.get("model") or c.get("model_id") or c.get("voter_id") or f"candidate_{i + 1}")
        m = manifest_by_id.get(model) or manifest_by_id.get(str(c.get("voter_id") or "")) or {}
        text = c.get("text")
        if text is None:
            text = c.get("output") or c.get("roman") or c.get("roman_raw") or c.get("candidate_text") or ""
        entry = {
            "model": str(c.get("model_id") or m.get("model_id") or model),
            "voter_id": c.get("voter_id") or m.get("voter_id"),
            "family": str(c.get("family") or c.get("model_family") or m.get("family") or "").lower() or None,
            "text": str(text),
            "model_revision": c.get("model_revision") or m.get("model_revision") or m.get("base_model_revision"),
            "prompt_id": c.get("prompt_id") or m.get("prompt_id"),
            "prompt_sha256": c.get("prompt_sha256") or (sha256_text(c["prompt"]) if isinstance(c.get("prompt"), str) else None),
            "temperature": c.get("temperature", (m.get("generation") or {}).get("temperature", 0.0)),
            "seed": c.get("seed", (m.get("generation") or {}).get("seed", 0)),
            "output_sha256": c.get("output_sha256") or sha256_text(str(text)),
            "finish_reason": c.get("finish_reason") or c.get("stop_reason"),
            "hit_max_tokens": bool(c.get("hit_max_tokens", False)),
            "raw_meta": {k: c.get(k) for k in ("raw_output", "tokens_out", "latency_ms") if k in c},
        }
        if not entry["family"]:
            entry["family"] = _cand_family(entry)
        out.append(entry)
    return out


def _schema_model_entry(role: str, model_id: str, family: str, revision: Any = None,
                        prompt_id: Any = None, prompt_sha256: Any = None,
                        temperature: Any = 0.0, seed: Any = 0, output_sha256: Any = None) -> Dict[str, Any]:
    return {
        "role": role, "model_id": str(model_id), "model_family": str(family or "unknown"),
        "model_revision": revision if isinstance(revision, str) and revision else None,
        "prompt_id": prompt_id if isinstance(prompt_id, str) and prompt_id else None,
        "prompt_sha256": prompt_sha256 if isinstance(prompt_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", prompt_sha256 or "") else None,
        "temperature": float(temperature) if isinstance(temperature, (int, float)) else None,
        "seed": int(seed) if isinstance(seed, int) else None,
        "output_sha256": output_sha256 if isinstance(output_sha256, str) and re.fullmatch(r"[0-9a-f]{64}", output_sha256 or "") else None,
    }


def _mean(xs: Iterable[float]) -> float:
    xs = list(xs)
    return statistics.mean(xs) if xs else 0.0


def process_clip(row: Dict[str, Any], cfg: Dict[str, Any], asr_map: Dict[str, str],
                 bt_obj: Optional[Dict[str, Any]], judge_backend: Any = None,
                 bt_backend: Any = None, model: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Process one clip. Returns {'bucket': ..., 'row': ...} where bucket is
    'verified' | 'dropped' | 'repair_queue' | 'human_queue'."""
    model = model or prior_model()
    thresholds = model.get("thresholds") or THRESHOLDS_PRIOR
    cal_version = model.get("version") or CALIBRATION_VERSION_PRIOR
    if bt_obj is None and isinstance(row.get("backtranslit"), dict):
        bt_obj = row["backtranslit"]
    if not asr_map:
        asr_map = normalize_asr_map(row)
    clip_id = str(row.get("clip_id") or row.get("id") or row.get("clip") or "")
    source_text = row.get("source_text") or row.get("original_transcript") or ""
    src = build_source_info(source_text)
    domain = infer_domain(row, src)
    duration = row.get("duration_s", row.get("duration_sec"))
    try:
        duration = float(duration) if duration is not None else None
    except Exception:
        duration = None
    candidates = _norm_candidate_entries(row, cfg.get("model_manifest"))
    human_origin = bool(row.get("human_origin") or str(row.get("label_tier_hint") or "").upper() == "G")

    base_out: Dict[str, Any] = {
        "clip_id": clip_id,
        "scorer_version": SCORER_VERSION,
        "schema_version": SCORER_SCHEMA_VERSION,
        "spec_version": SPEC_VERSION,
        "normalizer_version": NORMALIZER_VERSION,
        "normalizer_impl": NORMALIZER_IMPL,
        "calibration_version": cal_version,
        "domain": domain,
        "source_dataset": row.get("source_dataset"),
        "source_revision": row.get("source_revision"),
        "source_file": row.get("source_file"),
        "source_split": row.get("source_split"),
        "source_license": row.get("source_license"),
        "source_clip_id": row.get("source_clip_id") or row.get("clip"),
        "license_attribution": row.get("license_attribution"),
        "original_transcript": source_text,
        "original_script": original_script_of(src, row),
        "duration_sec": duration,
        "sample_rate": row.get("sample_rate", 16000),
        "channels": row.get("channels", 1),
        "bits_per_sample": row.get("bits_per_sample", 16),
        "audio_format": row.get("audio_format", "flac"),
        "audio_sha256": row.get("audio_sha256"),
        "pcm_sha256": row.get("pcm_sha256"),
        "audio_fingerprint": row.get("audio_fingerprint"),
        "speaker_id": row.get("speaker_id") or row.get("speaker"),
        "original_speaker_id": row.get("original_speaker_id") or row.get("speaker"),
        "split": row.get("split"),
        "content_component_id": row.get("content_component_id"),
        "speaker_component_id": row.get("speaker_component_id"),
        "audio_component_id": row.get("audio_component_id"),
        "model_list": [c["model"] for c in candidates],
        "n_candidates_total": len(candidates),
        "n_model_families_total": len({c["family"] for c in candidates}),
    }

    # ---------------- source-level pre-checks -------------------------------
    clip_flags: List[str] = []
    drop_reason = None
    if duration is not None and duration > 28.0:
        clip_flags.append("audio_over_28s")
    if src["placeholder"]:
        clip_flags.append("source_placeholder")
    if src["non_urdu_letters"]:
        clip_flags.append("source_non_urdu")
    if src["n_tokens"] == 0:
        clip_flags.append("source_empty")
    if src["n_tokens"] == 0:
        clip_flags.append("source_placeholder")

    # ---------------- candidate analysis ------------------------------------
    cand_checks = [check_candidate(c["text"], src, c, cfg) for c in candidates]
    for c, chk in zip(candidates, cand_checks):
        c["check"] = chk
    eligible = [c for c in candidates if c["check"]["eligible"]]
    n_elig = len(eligible)
    elig_fams = sorted({c["family"] for c in eligible})
    n_fams = len(elig_fams)
    all_fams = sorted({c["family"] for c in candidates})

    cand_summary = [{
        "model": c["model"], "family": c["family"], "eligible": c["check"]["eligible"],
        "hard_flags": c["check"]["hard_flags"], "soft_flags": c["check"]["soft_flags"],
        "notes": c["check"]["notes"], "metrics": c["check"]["metrics"],
        "text_sha256": c["output_sha256"],
    } for c in candidates]

    def _finish(status: str, reason: str, extra: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(base_out)
        out.update(extra)
        out["status"] = status
        out["decision_reason"] = reason
        out["flags"] = {"clip": sorted(set(clip_flags)), "repairable": sorted(set(extra.pop("_repairable", []))),
                        "soft": sorted(set(extra.pop("_soft", []))), "candidates": cand_summary}
        bucket = {"accepted": "verified", "repaired_accepted": "verified", "dropped": "dropped",
                  "needs_repair": "repair_queue", "deferred_repair": "repair_queue",
                  "deferred_human": "human_queue"}.get(status, "dropped")
        return {"bucket": bucket, "row": out}

    # hard source drops before consensus
    if any(f in HARD_DROP_FLAGS for f in clip_flags):
        hard = [f for f in clip_flags if f in HARD_DROP_FLAGS]
        return _finish("dropped", "hard:" + hard[0], {
            "final_text": None, "romanized_transcript": None, "normalized_transcript": None,
            "label_tier": None, "confidence": 0.0, "qc_status": "dropped", "qc_flags": [],
            "verifier_flags": sorted(set(clip_flags)), "confidence_features": None,
            "confidence_features_full": None, "romanization_models": [],
        })

    # ---------------- human-origin (tier G) pass-through ---------------------
    if human_origin:
        htext_raw = row.get("human_text") or row.get("text") or row.get("romanized_transcript") or ""
        hchk = check_candidate(htext_raw, src)
        h_flags = hchk["hard_flags"]
        h_soft = hchk["soft_flags"]
        probe: Dict[str, Any] = {}
        if eligible and len(candidates) >= 1:
            # calibration probe: score candidate consensus against human label (not used as label)
            w = assign_weights(eligible, cfg)
            ps = pairwise_stats(eligible)
            mi = choose_medoid(eligible, w, ps)
            msa = source_alignment(src, eligible[mi]["check"]["cmp"])
            cons = build_consensus(eligible, w, mi, msa["cand_aligned"], ps)
            probe = {
                "consensus_text": cons["text"],
                "consensus_vs_human_wer": round(token_wer(comparison_tokens(htext_raw), comparison_tokens(cons["text"])), 4),
                "medoid_model": cons["medoid_model"],
            }
        if h_flags:
            return _finish("dropped", "hard:human_text_" + h_flags[0], {
                "final_text": None, "romanized_transcript": None, "normalized_transcript": None,
                "label_tier": "G", "confidence": 0.0, "qc_status": "dropped", "qc_flags": [],
                "verifier_flags": h_flags + h_soft, "confidence_features": None,
                "confidence_features_full": None, "romanization_models": [],
                "calibration_probe": probe or None,
            })
        htext = normalize_surface(htext_raw)
        return _finish("accepted", "human_origin_tier_g", {
            # Tier G: original_transcript is the human-origin Roman label; the
            # Urdu-script reference stays in source_reference_transcript.
            "original_transcript": row.get("human_text") or row.get("text") or row.get("romanized_transcript") or htext_raw,
            "original_script": "roman",
            "source_reference_transcript": source_text,
            "english_ratio": english_ratio_of_final(htext.split(), src),
            "number_flags": number_flags_of(htext),
            "final_text": htext, "romanized_transcript": htext,
            "normalized_transcript": normalize_eval(htext), "label_tier": "G",
            "human_verified": False, "reviewer_id": row.get("reviewer_id"),
            "romanization_source": "human_original", "romanization_models": [],
            "confidence": round(float(model.get("g_tier_confidence", 0.95)), 4),
            "confidence_semantics": "diagnostic_only_tier_g_release_uses_audit_wave_estimate",
            "confidence_features": {
                "calibration_version": cal_version, "n_candidates": 0, "n_model_families": 0,
                "agreement_score": None, "medoid_similarity": None,
                "backtransliteration_similarity": None, "asr_crosscheck_agreement": None,
                "length_ratio": round(len(htext.split()) / max(1, src["n_tokens"]), 4),
                "judge_repair_spans": 0, "n_verifier_flags": len(h_soft),
                "calibrated_probability": round(float(model.get("g_tier_confidence", 0.95)), 4),
                "calibration_bucket": calibration_bucket(float(model.get("g_tier_confidence", 0.95))),
            },
            "confidence_features_full": None, "qc_status": "accepted",
            "qc_flags": [], "verifier_flags": h_soft, "calibration_probe": probe or None,
            "_soft": h_soft,
        })

    # ---------------- consensus requires >=2 eligible; tier S needs K>=4 and >=3 families
    if n_elig < 2:
        clip_flags.append("no_consensus")
        return _finish("dropped", "hard:no_consensus", {
            "final_text": None, "romanized_transcript": None, "normalized_transcript": None,
            "label_tier": None, "confidence": 0.0, "qc_status": "dropped", "qc_flags": [],
            "verifier_flags": sorted(set(clip_flags)), "confidence_features": None,
            "confidence_features_full": None, "romanization_models": [],
            "flags": {"clip": sorted(set(clip_flags)), "repairable": [], "soft": [], "candidates": cand_summary},
        })

    weights = assign_weights(eligible, cfg)
    pstats = pairwise_stats(eligible)
    medoid_idx = choose_medoid(eligible, weights, pstats)
    medoid_sa = source_alignment(src, eligible[medoid_idx]["check"]["cmp"])
    cons = build_consensus(eligible, weights, medoid_idx, medoid_sa["cand_aligned"], pstats)

    # consensus validation + fallback to medoid if slot mixing broke a hard filter
    cons_chk = check_candidate(cons["text"], src)
    if cons_chk["hard_flags"] and cons["text"] != cons["medoid_text"]:
        # Slot mixing broke a hard filter (e.g. length): fall back to the medoid
        # text, which is 100% attested (the medoid itself passed all filters).
        med = eligible[medoid_idx]
        L_med = len(med["check"]["cmp"])
        prev_cons = cons
        cons = {
            "tokens": [{"cmp": med["check"]["cmp"][k], "surface": med["check"]["surface_tokens"][k],
                        "slot": k, "inserted": False, "support_frac": 1.0, "contested": False,
                        "overridden": False, "models": [med["model"]], "families": [med["family"]],
                        "alternatives": [], "fallback_medoid": True}
                       for k in range(L_med)],
            "text": med["check"]["surface"], "medoid_idx": medoid_idx, "medoid_model": med["model"],
            "medoid_text": med["check"]["surface"], "medoid_surface_tokens": med["check"]["surface_tokens"],
            "medoid_cmp": med["check"]["cmp"], "slot_to_out": {k: k for k in range(L_med)},
            "slot_seq_by_cand": prev_cons["slot_seq_by_cand"],
            "slot_surface_by_cand": prev_cons["slot_surface_by_cand"],
            "slot_records": prev_cons["slot_records"], "contested_spans": prev_cons["contested_spans"],
            "fallback_medoid": True,
            "metrics": dict(prev_cons["metrics"], fallback_medoid=True, consensus_shift=0.0, overrides=0,
                            deletions=0, insertions=0),
        }
        cons_chk = check_candidate(cons["text"], src)
        clip_flags.append("consensus_fallback_medoid")
    if cons_chk["hard_flags"]:
        clip_flags.append("consensus_degenerate")

    # final text state (may be replaced by judge repair)
    final_text = normalize_surface(cons["text"])
    final_tokens = cons["tokens"]
    # Reuse the medoid alignment when consensus == medoid (common case; saves one DP)
    if [t["cmp"] for t in final_tokens] == cons["medoid_cmp"]:
        sa = medoid_sa
    else:
        sa = source_alignment(src, [t["cmp"] for t in final_tokens])
    repair_record: Dict[str, Any] = {"applied": False, "spans_before": [], "spans_after": [],
                                     "actions": [], "token_frac": 0.0, "judge_model": None}
    repair_applied = False
    repair_ok = False

    def _apply_english_surface(tokens_out: List[Dict[str, Any]], alignment: Dict[str, Any]) -> Tuple[int, bool]:
        """Restore standard English spelling from source Latin tokens for aligned
        English tokens: 1-1 (candidate 'its' aligned to source 'it's') and 1->2
        splits (candidate 'he s' aligned to source 'he's', collapsed to one token).
        Mutates tokens_out in place. Returns (n_fixed, deleted_any)."""
        n_fix = 0
        deleted = False
        for si, ci, sim in alignment["pairs"]:
            if len(si) != 1 or src["tokens"][si[0]][0] != "en":
                continue
            src_surf = normalize_surface(src["tokens"][si[0]][1])
            if not src_surf:
                continue
            if len(ci) == 1:
                ci0 = ci[0]
                if ci0 < len(tokens_out) and not tokens_out[ci0].get("deleted"):
                    cur = tokens_out[ci0].get("surface", "")
                    if cur != src_surf and _eng_sim_core(eng_norm(src_surf), eng_norm(cur)) >= 0.9:
                        tokens_out[ci0] = dict(tokens_out[ci0], surface=src_surf,
                                               english_surface_from_source=True)
                        n_fix += 1
            elif len(ci) == 2 and ci[1] < len(tokens_out):
                a, b = ci
                if tokens_out[a].get("deleted") or tokens_out[b].get("deleted"):
                    continue
                joined = tokens_out[a].get("surface", "") + tokens_out[b].get("surface", "")
                if (_eng_sim_core(eng_norm(src_surf), eng_norm(joined)) >= 0.9
                        and normalize_surface(joined) != src_surf):
                    tokens_out[a] = dict(tokens_out[a], surface=src_surf,
                                         cmp=eng_norm(src_surf), english_surface_from_source=True)
                    tokens_out[b] = dict(tokens_out[b], deleted=True)
                    n_fix += 1
                    deleted = True
        if deleted:
            tokens_out[:] = [t for t in tokens_out if not t.get("deleted")]
        return n_fix, deleted

    en_fixed, en_deleted = _apply_english_surface(final_tokens, sa)
    if en_fixed:
        final_text = " ".join(t["surface"] for t in final_tokens)
    if en_deleted:
        # token count changed (contraction collapse): recompute source alignment
        sa = source_alignment(src, [t["cmp"] for t in final_tokens])

    # ---------------- back-transliteration + ASR features -------------------
    bt_feats = compute_bt_features(bt_obj, src, len(final_tokens), len(cons["medoid_cmp"]))
    asr_feats = compute_asr_features([t["cmp"] for t in final_tokens], cons["medoid_cmp"], asr_map, src)

    # ---------------- clip-level flags --------------------------------------
    repairable: List[str] = []
    soft_flags: List[str] = [f for c in candidates for f in c["check"]["soft_flags"]]
    if n_elig < 3 or n_fams < 3:
        clip_flags.append("low_candidate_support")
    if len(candidates) < 4 or len(all_fams) < 3:
        clip_flags.append("insufficient_candidates")

    sm = sa["metrics"]
    n_unaligned_src = sm["n_unaligned_src"]
    # source vs consensus conflict: strong internal agreement but poor source match
    med_mean_sim = _mean(pstats["sim"][medoid_idx][j] for j in range(n_elig) if j != medoid_idx) if n_elig > 1 else 1.0
    mean_pair = _mean(pstats["sim"][i][j] for i in range(n_elig) for j in range(i + 1, n_elig)) if n_elig > 1 else 1.0
    min_pair = min((pstats["sim"][i][j] for i in range(n_elig) for j in range(i + 1, n_elig)), default=1.0)
    if sm["src_coverage"] < 0.60 and med_mean_sim >= 0.80:
        clip_flags.append("source_conflict")

    def _compute_repairable(tokens_now: Sequence[Dict[str, Any]], sa_now: Dict[str, Any],
                            cons_now: Dict[str, Any]) -> Tuple[List[str], List[str]]:
        """Deterministic repairable-flag computation (used before and after judge repair)."""
        flags: List[str] = []
        soft_extra: List[str] = []
        m = sa_now["metrics"]
        n_src_tok = src["n_tokens"]
        # numbers: source digits must be preserved verbatim; digits absent from
        # the source (e.g. number words rewritten as digits) are flagged separately
        s_dig = collections.Counter(src["digits"])
        f_dig = collections.Counter(t for t in (x["cmp"] for x in tokens_now) if t.isdigit())
        if s_dig - f_dig:
            flags.append("number_missing")
        if f_dig - s_dig:
            flags.append("number_extra")
        # English islands: content words missing/mangled -> repair; fillers -> soft only
        en_missing_content = [t for x, (k, t) in enumerate(src["tokens"])
                              if k == "en" and not sa_now["src_aligned"][x] and t not in FILLER_TOKENS]
        en_missing_fillers = [t for x, (k, t) in enumerate(src["tokens"])
                              if k == "en" and not sa_now["src_aligned"][x] and t in FILLER_TOKENS]
        if en_missing_content:
            flags.append("english_mismatch")
        if en_missing_fillers:
            soft_extra.append("filler_omitted")
        k_tail = max(1, math.ceil(0.25 * n_src_tok)) if n_src_tok else 1
        n_unaligned_content = sum(1 for x, (k, t) in enumerate(src["tokens"])
                                  if not sa_now["src_aligned"][x] and not (k == "en" and t in FILLER_TOKENS))
        tail_unaligned_content = [t for x in range(max(0, n_src_tok - k_tail), n_src_tok)
                                  for k, t in [src["tokens"][x]]
                                  if not sa_now["src_aligned"][x] and not (k == "en" and t in FILLER_TOKENS)]
        if m["src_coverage"] < 0.85 or (n_unaligned_content >= 3 and m["src_coverage"] < 0.92):
            flags.append("src_unaligned")
        if m["src_mean_sim"] < 0.80:
            flags.append("src_low_sim")
        # contested spans: multi-token disagreements, widespread contest, or a
        # very weak winner (<40% weight) trigger repair; a single 40-50% slot
        # only lowers confidence (contested_frac / unanimity features)
        slot_recs = cons_now.get("slot_records") or []
        n_contested = sum(1 for r in slot_recs if r.get("contested"))
        weak_winner = any(r.get("contested") and r.get("support_frac", 1.0) < 0.40 for r in slot_recs)
        if (any((cs["slot_end"] - cs["slot_start"]) >= 2 for cs in cons_now.get("contested_spans", []))
                or (n_contested >= 2 and cons_now.get("metrics", {}).get("contested_frac", 0.0) > 0.12)
                or weak_winner):
            flags.append("contested_spans")
        cons_rep = repetition_metrics([t["cmp"] for t in tokens_now], src)
        if cons_rep["soft"] and not cons_rep["hard"]:
            flags.append("repetition_soft")
        if (tail_unaligned_content and m["src_tail_coverage"] < 0.85) or \
                (len(tokens_now) / max(1, n_src_tok)) < 0.72:
            flags.append("truncation_tail")
        return sorted(set(flags)), soft_extra

    repairable, extra_soft = _compute_repairable(final_tokens, sa, cons)
    soft_flags.extend(extra_soft)
    if domain == "pakistani_english" and not row.get("english_orthography_verified"):
        # US-EngPk source is Urdu script transliterating English speech; English
        # orthography must be recovered and audited (WP-ENG) before release.
        # Never auto-accept: route to the human/English audit queue.
        clip_flags.append("english_domain_requires_audit")

    repairable = sorted(set(repairable))
    clip_flags = sorted(set(clip_flags))

    # ---------------- feature vector + confidence ---------------------------
    def _build_features(tokens_now: List[Dict[str, Any]], sa_now: Dict[str, Any],
                        bt_now: Dict[str, Any], asr_now: Dict[str, Any],
                        repair_applied_flag: bool, repair_frac: float) -> Dict[str, Any]:
        m = sa_now["metrics"]
        n_words = len(tokens_now)
        wps = (n_words / duration) if (duration and duration > 1.0) else None
        speech_dev = (abs(wps - 2.6) / 2.6) if wps is not None else None
        return {
            "n_eligible": n_elig,
            "family_diversity": n_fams,
            "medoid_mean_sim": round(med_mean_sim, 4),
            "mean_pairwise_sim": round(mean_pair, 4),
            "min_pairwise_sim": round(min_pair, 4),
            "unanimity": cons["metrics"]["unanimity"],
            "majority_frac": cons["metrics"]["majority_frac"],
            "contested_frac": cons["metrics"]["contested_frac"],
            "spelling_entropy": cons["metrics"]["spelling_entropy"],
            "consensus_shift": cons["metrics"]["consensus_shift"],
            "src_aligned_frac": m["src_aligned_frac"],
            "src_coverage": m["src_coverage"],
            "src_mean_sim": m["src_mean_sim"],
            "src_tail_coverage": m["src_tail_coverage"],
            "src_english_match": m["src_english_match"],
            "src_number_match": m["src_number_match"],
            "length_ratio": round(n_words / max(1, src["n_tokens"]), 4),
            "bt_cer": bt_now.get("bt_cer"),
            "bt_wer": bt_now.get("bt_wer"),
            "bt_gain": bt_now.get("bt_gain"),
            "asr_best_wer": asr_now.get("asr_best_wer"),
            "asr_mean_wer": asr_now.get("asr_mean_wer"),
            "asr_disagree": asr_now.get("asr_disagree"),
            "asr_gain": asr_now.get("asr_gain"),
            "speech_rate_dev": None if speech_dev is None else round(speech_dev, 4),
            "soft_flag_count": len(set(soft_flags)),
            "repair_token_frac": round(repair_frac, 4),
            "repair_applied": 1.0 if repair_applied_flag else 0.0,
        }

    features = _build_features(final_tokens, sa, bt_feats, asr_feats, False, 0.0)
    p, contrib = score_confidence(features, model)

    # ---------------- judge repair (flagged spans only) ---------------------
    judge_available = judge_backend is not None
    status, reason = decide_status(clip_flags, repairable, p, domain, thresholds,
                                   False, False, judge_available, cfg)
    repair_attempted = False
    spans_for_repair: List[Dict[str, Any]] = []
    if status in ("needs_repair", "deferred_repair") and repairable:
        spans_for_repair = build_repair_spans(cons, sa, src, weights, eligible, asr_map)
        # cap: at most 3 spans and <= 35% of tokens in flagged spans
        flagged_frac = sum(sp["token_end"] - sp["token_start"] for sp in spans_for_repair) / max(1, len(final_tokens))
        if len(spans_for_repair) > 3 or flagged_frac > 0.35:
            spans_for_repair = spans_for_repair[:3]
        if judge_available and spans_for_repair:
            repair_attempted = True
            request = {
                "clip_id": clip_id, "domain": domain, "source_text": source_text,
                "consensus_text": final_text, "medoid_text": cons["medoid_text"],
                "asr": {"whisper_turbo": asr_map.get("whisper_turbo"), "qwen3_asr": asr_map.get("qwen3_asr")},
                "spans": spans_for_repair,
            }
            try:
                raw_resp = judge_backend.repair(request) if hasattr(judge_backend, "repair") else judge_backend(request)
                parsed = parse_judge_output(raw_resp) if isinstance(raw_resp, str) else raw_resp
            except Exception as exc:  # judge failure must never crash the batch
                parsed = None
                repair_record["judge_error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            applied = apply_judge_repairs(cons, spans_for_repair, parsed, src, cfg.get("max_repair_token_frac", 0.35))
            repair_record.update(applied["record"])
            repair_record["judge_model"] = getattr(judge_backend, "model_id", str(judge_backend))
            repair_record["judge_model_revision"] = getattr(judge_backend, "model_revision", None)
            repair_record["judge_prompt_sha256"] = getattr(judge_backend, "prompt_sha256", sha256_text(JUDGE_SYSTEM_PROMPT))
            repair_record["judge_output_sha256"] = sha256_text(raw_resp) if isinstance(raw_resp, str) else None
            repair_record["spans_requested"] = [{"span_id": sp["span_id"], "type": sp["type"],
                                                 "consensus_span": sp["consensus_span"],
                                                 "source_span": sp["source_span"],
                                                 "options": [o["text"] for o in sp["options"]]}
                                                for sp in spans_for_repair]
            if applied["applied"]:
                repair_applied = True
                final_text = applied["text"]
                final_tokens = applied["tokens"]
                sa = applied.get("sa") or source_alignment(src, [t["cmp"] for t in final_tokens])
                _, en_del2 = _apply_english_surface(final_tokens, sa)
                if en_del2:
                    sa = source_alignment(src, [t["cmp"] for t in final_tokens])
                final_text = " ".join(t["surface"] for t in final_tokens)
                # recompute deterministic features; ASR WER recomputed on repaired text.
                asr_after = compute_asr_features([t["cmp"] for t in final_tokens], cons["medoid_cmp"], asr_map, src)
                bt_after = dict(bt_feats)
                if bt_backend is not None and hasattr(bt_backend, "translate"):
                    try:
                        bt_c = bt_backend.translate(final_text)
                        bt_after = compute_bt_features({"consensus": bt_c, "medoid": bt_obj.get("medoid") if isinstance(bt_obj, dict) else None,
                                                        "source": getattr(bt_backend, "model_id", "bt_backend")},
                                                       src, len(final_tokens), len(cons["medoid_cmp"]))
                    except Exception:
                        bt_after = dict(bt_feats, bt_cer=None, bt_gain=None, bt_stale=True)
                else:
                    # BT of pre-repair text is stale once tokens changed
                    bt_after = dict(bt_feats, bt_cer=None, bt_gain=None, bt_stale=True,
                                    bt_reason="stale_after_repair")
                asr_feats = asr_after
                bt_feats = bt_after
                # post-repair flags: recompute deterministic checks; contested spans
                # were the repair target and are not re-triggered after repair
                repairable, extra_soft2 = _compute_repairable(
                    final_tokens, sa, {"slot_records": [], "contested_spans": [], "metrics": {}})
                soft_flags.extend(extra_soft2)
                repair_ok = True
                features = _build_features(final_tokens, sa, bt_feats, asr_feats, True, repair_record.get("token_frac", 0.0))
                p, contrib = score_confidence(features, model)
                repair_record["reverify"].update({
                    "asr_best_wer_before": asr_feats.get("asr_best_wer"),
                    "post_repair_remaining_repairable": repairable,
                })
            status, reason = decide_status(clip_flags, repairable, p, domain, thresholds,
                                           repair_applied, repair_ok, judge_available, cfg)

    # ---------------- output assembly ---------------------------------------
    final_text = normalize_surface(final_text)
    final_cmp = comparison_tokens(final_text)
    final_surf = final_text.split()
    n_verifier_flags = len(set(clip_flags) | set(repairable) | set(soft_flags))

    # schema romanization_models: all K candidates + medoid (+ judge/bt/asr roles)
    rom_models = [
        _schema_model_entry("candidate", c["model"], c["family"], c["model_revision"], c["prompt_id"],
                            c["prompt_sha256"], c["temperature"], c["seed"], c["output_sha256"])
        for c in candidates
    ]
    rom_models.append(_schema_model_entry(
        "consensus_medoid", "consensus-medoid-attested-v1", "algorithmic", SCORER_VERSION,
        "attested-consensus-v1", sha256_text("attested-consensus-v1"), None, None,
        sha256_text(cons["text"])))
    if repair_applied:
        rom_models.append(_schema_model_entry(
            "llm_judge_repair", repair_record.get("judge_model") or "judge", "llm-judge",
            repair_record.get("judge_model_revision"), "judge-span-repair-v1",
            repair_record.get("judge_prompt_sha256"), 0.0, 0,
            repair_record.get("judge_output_sha256")))
    if bt_feats.get("bt_cer") is not None:
        bt_rev = (bt_obj.get("model_revision") if isinstance(bt_obj, dict) else None) or cfg.get("backtranslit_model_revision")
        rom_models.append(_schema_model_entry(
            "backtransliteration", (bt_feats.get("bt_source") or cfg.get("backtranslit_model_id") or "backtransliteration-model"),
            cfg.get("backtranslit_family") or "llm", bt_rev, "backtranslit-v1",
            sha256_text(BACKTRANSLIT_PROMPT), 0.0, 0,
            sha256_text(str(bt_obj.get("consensus"))) if isinstance(bt_obj, dict) and bt_obj.get("consensus") else None))
    if asr_feats.get("n_valid", 0) > 0:
        asr_cfg = cfg.get("asr_models") or {}
        for sysname, mid in (("whisper_turbo", asr_cfg.get("whisper_turbo", "openai/whisper-large-v3-turbo")),
                             ("qwen3_asr", asr_cfg.get("qwen3_asr", "Qwen/Qwen3-ASR-1.7B"))):
            if asr_feats["systems"].get(sysname, {}).get("valid"):
                rom_models.append(_schema_model_entry(
                    "asr_crosscheck", mid, "whisper" if "whisper" in sysname else "qwen3-asr",
                    asr_cfg.get(sysname + "_revision"), "asr-crosscheck-v1", None, 0.0, 0,
                    sha256_text(asr_map.get(sysname, ""))))

    n_cand_schema = len(candidates)
    n_fam_schema = len(all_fams)
    schema_cf = make_schema_confidence_features(
        features, p, cal_version, n_cand_schema, n_fam_schema,
        len(repair_record.get("spans_after") or []) if repair_applied else 0, n_verifier_flags)
    # G-like invariants are never emitted here (human_origin handled above).
    tier = "S"
    qc_flags: List[str] = []
    if repair_applied:
        qc_flags.append("source_label_repaired")
    if duration is not None and 27.0 < duration <= 28.0:
        qc_flags.append("long_clip_gt_27s")
    if row.get("human_audit_sample"):
        qc_flags.append("human_audit_sample")
    if row.get("flez_locked") or (str(row.get("source_dataset") or "") == "google/fleurs_ur_pk" and row.get("source_split") == "test"):
        qc_flags.append("fleurs_locked_test")

    consensus_block = {
        "medoid_model": cons["medoid_model"], "medoid_text": cons["medoid_text"],
        "n_candidates": len(candidates), "n_eligible": n_elig,
        "eligible_models": [c["model"] for c in eligible],
        "eligible_families": elig_fams, "family_diversity_eligible": n_fams,
        "weights": {c["model"]: round(w, 4) for c, w in zip(eligible, weights)},
        "unanimity": cons["metrics"]["unanimity"], "majority_frac": cons["metrics"]["majority_frac"],
        "contested_frac": cons["metrics"]["contested_frac"],
        "spelling_entropy": cons["metrics"]["spelling_entropy"],
        "consensus_shift": cons["metrics"]["consensus_shift"],
        "overrides": cons["metrics"]["overrides"], "insertions": cons["metrics"]["insertions"],
        "deletions": cons["metrics"]["deletions"],
        "fallback_medoid": cons["metrics"]["fallback_medoid"],
        "english_surface_from_source": en_fixed,
        "attested_only": True,
        "contributing_models": sorted({m for t in final_tokens for m in (t.get("models") or [])}),
        "contested_spans": cons["contested_spans"][:10],
        "token_support": [
            {"surface": t.get("surface"), "support_frac": t.get("support_frac"),
             "contested": t.get("contested"), "overridden": t.get("overridden"),
             "inserted": t.get("inserted"), "repaired": t.get("repaired", False)}
            for t in final_tokens
        ] if cfg.get("include_token_support", False) else None,
    }
    sa_block = dict(sa["metrics"])
    sa_block["unaligned_src"] = [{"index": i, "kind": k, "token": t} for i, k, t in sa["metrics"]["unaligned_src"]]
    sa_block["unaligned_cand"] = [{"index": i, "token": t} for i, t in sa["metrics"]["unaligned_cand"]]
    asr_block = dict(asr_feats)
    bt_block = dict(bt_feats)
    if bt_block.get("bt_cer") is not None:
        bt_block["bt_similarity"] = round(1.0 - bt_block["bt_cer"], 4)

    out_row: Dict[str, Any] = dict(base_out)
    out_row.update({
        "status": status,
        "decision_reason": reason,
        "final_text": final_text,
        "romanized_transcript": final_text,
        "normalized_transcript": normalize_eval(final_text),
        "label_tier": tier,
        "human_verified": False,
        "reviewer_id": None,
        "romanization_source": "model_repaired" if repair_applied else "model_selected",
        "romanization_models": rom_models,
        "confidence": round(float(p), 4),
        "confidence_model": {"version": cal_version, "calibrated": bool(model.get("calibrated")),
                             "thresholds_version": model.get("thresholds_version")},
        "confidence_features": schema_cf,
        "confidence_features_full": features,
        "confidence_contributions": contrib,
        "flags": {
            "clip": clip_flags, "repairable": repairable, "soft": sorted(set(soft_flags)),
            "candidates": cand_summary,
        },
        "qc_flags": sorted(set(qc_flags)),
        "qc_status": "repaired" if repair_applied and status == "repaired_accepted" else "accepted",
        "qc_notes": None,
        "verifier_flags": sorted(set(clip_flags) | set(repairable) | set(soft_flags)),
        "n_verifier_flags": n_verifier_flags,
        "english_ratio": english_ratio_of_final(final_surf, src),
        "number_flags": number_flags_of(final_text),
        "consensus": consensus_block,
        "source_alignment": sa_block,
        "backtransliteration": bt_block,
        "asr_crosscheck": asr_block,
        "repair": repair_record if repair_attempted else None,
        "repair_candidate_spans": [
            {"span_id": sp["span_id"], "type": sp["type"], "consensus_span": sp["consensus_span"],
             "source_span": sp["source_span"],
             "options": [{"text": o["text"], "weight_frac": o.get("weight_frac"), "current": o.get("current", False)}
                         for o in sp["options"]]}
            for sp in spans_for_repair
        ] if (spans_for_repair and status in ("needs_repair", "deferred_repair", "deferred_human")) else None,
        "thresholds": thresholds.get(domain, thresholds.get("default")),
        "domain_source": "input" if row.get("domain") else "inferred",
    })
    # non-accepted rows are not released labels: no label tier
    if status not in ("accepted", "repaired_accepted"):
        out_row["label_tier"] = None
        out_row["human_verified"] = False
        out_row["reviewer_id"] = None
    # drop rows: strip label fields (never release empty transcripts as labels)
    if status == "dropped":
        out_row.update({
            "final_text": None, "romanized_transcript": None, "normalized_transcript": None,
            "label_tier": None, "romanization_source": None, "romanization_models": [],
            "qc_status": "dropped", "qc_flags": [],
        })
    return {"bucket": {
        "accepted": "verified", "repaired_accepted": "verified", "dropped": "dropped",
        "needs_repair": "repair_queue", "deferred_repair": "repair_queue",
        "deferred_human": "human_queue"}.get(status, "dropped"), "row": out_row}


# ===========================================================================
# 10. Calibration helpers (importable; used by the calibration worker)
# ===========================================================================
def compute_ece(probs: Sequence[float], labels: Sequence[int], n_bins: int = 10,
                strategy: str = "quantile") -> Dict[str, Any]:
    """Expected calibration error + reliability table. labels: 1 = acceptable
    (normalized WER <= 5% and no semantic error), 0 = not acceptable."""
    n = len(probs)
    if n == 0:
        return {"ece": None, "mce": None, "brier": None, "bins": [], "n": 0}
    order = sorted(range(n), key=lambda i: probs[i])
    bins: List[List[int]] = []
    if strategy == "quantile":
        for b in range(n_bins):
            lo = int(round(b * n / n_bins))
            hi = int(round((b + 1) * n / n_bins))
            if hi > lo:
                bins.append(order[lo:hi])
    else:
        for b in range(n_bins):
            lo, hi = b / n_bins, (b + 1) / n_bins
            idx = [i for i in range(n) if lo <= probs[i] < hi or (b == n_bins - 1 and probs[i] == 1.0)]
            if idx:
                bins.append(idx)
    ece = 0.0
    mce = 0.0
    rows = []
    for idx in bins:
        conf = sum(probs[i] for i in idx) / len(idx)
        acc = sum(labels[i] for i in idx) / len(idx)
        gap = abs(acc - conf)
        ece += (len(idx) / n) * gap
        mce = max(mce, gap)
        rows.append({"n": len(idx), "conf_mean": round(conf, 4), "acc_mean": round(acc, 4),
                     "gap": round(gap, 4), "conf_min": round(min(probs[i] for i in idx), 4),
                     "conf_max": round(max(probs[i] for i in idx), 4)})
    brier = sum((probs[i] - labels[i]) ** 2 for i in range(n)) / n
    return {"ece": round(ece, 4), "mce": round(mce, 4), "brier": round(brier, 4),
            "bins": rows, "n": n, "strategy": strategy, "n_bins": n_bins}


def fit_platt(logits: Sequence[float], labels: Sequence[int], l2: float = 1e-4,
              max_iter: int = 200) -> Tuple[float, float]:
    """Fit Platt scaling p = sigmoid(a*logit + b) by Newton iterations."""
    a, b = 1.0, 0.0
    n = max(1, len(logits))
    for _ in range(max_iter):
        g_a = g_b = 0.0
        h_aa = h_ab = h_bb = l2
        for z, y in zip(logits, labels):
            p = sigmoid(a * z + b)
            g_a += (p - y) * z
            g_b += (p - y)
            w = max(1e-9, p * (1 - p))
            h_aa += w * z * z
            h_ab += w * z
            h_bb += w
        det = h_aa * h_bb - h_ab * h_ab
        if abs(det) < 1e-12:
            break
        da = (h_bb * g_a - h_ab * g_b) / det
        db = (-h_ab * g_a + h_aa * g_b) / det
        a -= da
        b -= db
        if abs(da) + abs(db) < 1e-9:
            break
    return float(a), float(b)


def risk_coverage(probs: Sequence[float], bad: Sequence[int]) -> List[Dict[str, Any]]:
    """Risk-coverage curve: accept clips with p >= t; bad[i]=1 if clip is bad.
    Used to pick per-domain accept thresholds at a target error rate."""
    n = len(probs)
    order = sorted(range(n), key=lambda i: -probs[i])
    out = []
    cum_bad = 0
    for k, i in enumerate(order, start=1):
        cum_bad += bad[i]
        out.append({"coverage": round(k / n, 4), "threshold": round(probs[i], 4),
                    "accepted": k, "errors": cum_bad, "error_rate": round(cum_bad / k, 4)})
    return out


# ===========================================================================
# 11. Optional lazy GPU backends (only used when flags are passed)
# ===========================================================================
class HFGenerator:
    """Minimal lazy-loading HF causal-LM generator for --backtranslit-model /
    --judge-model. Never imported or instantiated unless requested."""

    def __init__(self, model_id: str, max_new_tokens: int = 256, revision: Optional[str] = None,
                 batch_size: int = 8):
        import torch  # noqa: F401  (lazy)
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.model_id = model_id
        self.model_revision = revision
        self.max_new_tokens = max_new_tokens
        self.batch_size = batch_size
        kwargs = {}
        if revision:
            kwargs["revision"] = revision
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, **kwargs)
        dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
        try:
            self.model = AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype, device_map="auto", **kwargs).eval()
        except TypeError:  # older transformers use torch_dtype
            self.model = AutoModelForCausalLM.from_pretrained(model_id, torch_dtype=dtype, device_map="auto", **kwargs).eval()
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "left"

    def _chat(self, system: Optional[str], user: str) -> str:
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
        try:
            return self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                                      enable_thinking=False)
        except TypeError:
            return self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    def generate(self, prompts: Sequence[Tuple[Optional[str], str]]) -> List[str]:
        outs: List[str] = []
        for start in range(0, len(prompts), self.batch_size):
            chunk = prompts[start:start + self.batch_size]
            texts = [self._chat(s, u) for s, u in chunk]
            enc = self.tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=4096).to(self.model.device)
            with self.torch.inference_mode():
                gen = self.model.generate(**enc, max_new_tokens=self.max_new_tokens, do_sample=False)
            new = gen[:, enc.input_ids.shape[1]:]
            outs.extend(self.tokenizer.batch_decode(new, skip_special_tokens=True))
        return outs


class BacktranslitBackend:
    def __init__(self, gen: HFGenerator):
        self.gen = gen
        self.model_id = gen.model_id
        self.model_revision = gen.model_revision

    def translate(self, roman_text: str) -> str:
        return self.gen.generate([(None, BACKTRANSLIT_PROMPT.format(roman_text))])[0].strip()


class JudgeBackend:
    def __init__(self, gen: HFGenerator):
        self.gen = gen
        self.model_id = gen.model_id
        self.model_revision = gen.model_revision
        self.prompt_sha256 = sha256_text(JUDGE_SYSTEM_PROMPT)

    def repair(self, request: Dict[str, Any]) -> str:
        payload = {
            "clip_id": request.get("clip_id"), "domain": request.get("domain"),
            "source_text": request.get("source_text"), "consensus_text": request.get("consensus_text"),
            "asr": request.get("asr"),
            "spans": [{"span_id": sp["span_id"], "type": sp["type"], "issue": sp["issue"],
                       "consensus_span": sp["consensus_span"], "source_span": sp["source_span"],
                       "options": [{"index": i, "text": o["text"], "current": o.get("current", False),
                                    "weight_frac": o.get("weight_frac")}
                                   for i, o in enumerate(sp["options"])],
                       "allow_delete": sp.get("allow_delete", False)} for sp in request.get("spans", [])],
        }
        user = "Repair the flagged spans only. Reply with JSON only.\n" + json.dumps(payload, ensure_ascii=False)
        return self.gen.generate([(JUDGE_SYSTEM_PROMPT, user)])[0]


# ===========================================================================
# 12. I/O helpers
# ===========================================================================
def load_jsonl(path: Optional[str]) -> List[Dict[str, Any]]:
    if not path:
        return []
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def group_candidates(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group grouped/flat candidate rows by clip_id, preserving order."""
    grouped: "collections.OrderedDict[str, Dict[str, Any]]" = collections.OrderedDict()
    for idx, row in enumerate(rows):
        cid = str(row.get("clip_id") or row.get("id") or row.get("clip") or f"clip_{idx}")
        if "candidates" in row and isinstance(row["candidates"], list):
            base = dict(row)
            base["clip_id"] = cid
            if cid in grouped:
                # merge candidate lists if the same clip appears twice
                grouped[cid]["candidates"].extend(base["candidates"])
            else:
                grouped[cid] = base
            continue
        # flat row: one candidate
        model = row.get("model") or row.get("model_id") or row.get("voter_id") or "unknown"
        text = row.get("text")
        if text is None:
            text = row.get("output") or row.get("roman") or row.get("roman_raw") or row.get("candidate_text") or ""
        cand = {k: row.get(k) for k in ("model", "model_id", "voter_id", "family", "model_family",
                                         "model_revision", "prompt_id", "prompt_sha256", "prompt",
                                         "temperature", "seed", "output_sha256", "finish_reason",
                                         "stop_reason", "hit_max_tokens") if k in row}
        cand["model"] = model
        cand["text"] = text
        if cid not in grouped:
            base = {k: v for k, v in row.items() if k not in ("text", "output", "roman", "roman_raw", "model", "model_id")}
            base["clip_id"] = cid
            base["candidates"] = []
            grouped[cid] = base
        else:
            for k in ("source_text", "domain", "duration_s", "duration_sec", "speaker_id", "source_dataset"):
                if not grouped[cid].get(k) and row.get(k) is not None:
                    grouped[cid][k] = row[k]
        grouped[cid]["candidates"].append(cand)
    return list(grouped.values())


def index_by_clip(rows: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out = {}
    for r in rows:
        cid = str(r.get("clip_id") or r.get("id") or r.get("clip") or "")
        if cid:
            out[cid] = r
    return out


def extract_asr(row: Optional[Dict[str, Any]], asr_index: Dict[str, Dict[str, Any]], clip_id: str) -> Dict[str, str]:
    merged: Dict[str, str] = {}
    if row is not None:
        merged.update(normalize_asr_map(row))
    ext = asr_index.get(clip_id)
    if ext is not None:
        merged.update(normalize_asr_map(ext))
    return merged


def extract_bt(row: Optional[Dict[str, Any]], bt_index: Dict[str, Dict[str, Any]], clip_id: str) -> Optional[Dict[str, Any]]:
    ext = bt_index.get(clip_id)
    if ext is not None:
        return ext
    if row is not None and isinstance(row.get("backtranslit"), dict):
        return row["backtranslit"]
    return None


def write_jsonl(path: Optional[str], rows: Iterable[Dict[str, Any]]) -> int:
    if not path:
        return 0
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n")
            n += 1
    return n


# ===========================================================================
# 13. CLI driver
# ===========================================================================
def run(args: argparse.Namespace) -> Dict[str, Any]:
    t0 = time.time()
    model = load_confidence_model(args.model_json)
    model_manifest = None
    if args.model_manifest:
        with open(args.model_manifest, encoding="utf-8") as fh:
            model_manifest = json.load(fh)
    cfg: Dict[str, Any] = {
        "model_manifest": model_manifest,
        "family_weights": model.get("family_weights") or {},
        "max_repair_token_frac": args.max_repair_token_frac,
        "include_token_support": args.include_token_support,
        "asr_models": {
            "whisper_turbo": args.whisper_model_id, "qwen3_asr": args.qwen_model_id,
            "whisper_turbo_revision": args.whisper_model_revision,
            "qwen3_asr_revision": args.qwen_model_revision,
        },
        "backtranslit_model_id": args.backtranslit_model_id or args.backtranslit_model,
        "backtranslit_model_revision": args.backtranslit_model_revision or args.backtranslit_revision,
    }
    cand_rows = group_candidates(load_jsonl(args.candidates))
    if args.limit:
        cand_rows = cand_rows[:args.limit]
    asr_index = index_by_clip(load_jsonl(args.asr))
    bt_index = index_by_clip(load_jsonl(args.backtranslit))

    bt_backend = None
    judge_backend = None
    if args.backtranslit_model:
        bt_backend = BacktranslitBackend(HFGenerator(args.backtranslit_model, max_new_tokens=args.bt_max_new_tokens,
                                                     revision=args.backtranslit_revision, batch_size=args.batch_size))
        cfg["backtranslit_model_id"] = args.backtranslit_model
        cfg["backtranslit_model_revision"] = args.backtranslit_revision
    if args.judge_model:
        judge_backend = JudgeBackend(HFGenerator(args.judge_model, max_new_tokens=args.judge_max_new_tokens,
                                                 revision=args.judge_revision, batch_size=args.batch_size))

    # Optional batch back-transliteration of consensus/medoid before scoring
    if bt_backend is not None and args.bt_precompute:
        # lightweight pre-pass: consensus is approximated by the medoid of eligible
        # candidates; exact post-consensus BT is computed in a second pass only for
        # clips whose text differs (kept simple: BT the medoid here, re-BT after repair).
        prompts = []
        for row in cand_rows:
            if row.get("backtranslit"):
                continue
            src = build_source_info(row.get("source_text") or "")
            cs = _norm_candidate_entries(row, model_manifest)
            chks = [check_candidate(c["text"], src, c, cfg) for c in cs]
            for c, chk in zip(cs, chks):
                c["check"] = chk
            elig = [c for c in cs if c["check"]["eligible"]]
            if not elig:
                continue
            w = assign_weights(elig, cfg)
            ps = pairwise_stats(elig)
            mi = choose_medoid(elig, w, ps)
            msa = source_alignment(src, elig[mi]["check"]["cmp"])
            cons = build_consensus(elig, w, mi, msa["cand_aligned"], ps)
            prompts.append((row["clip_id"], cons["text"], cons["medoid_text"]))
        if prompts:
            texts = [p[1] for p in prompts] + [p[2] for p in prompts]
            outs = bt_backend.gen.generate([(None, BACKTRANSLIT_PROMPT.format(t)) for t in texts])
            n = len(prompts)
            for i, (cid, _, _) in enumerate(prompts):
                bt_index[cid] = {"consensus": outs[i], "medoid": outs[n + i],
                                 "source": args.backtranslit_model}

    verified, dropped, repair_q, human_q = [], [], [], []
    counts = collections.Counter()
    domain_counts = collections.defaultdict(collections.Counter)
    reason_counts = collections.Counter()
    conf_sum = collections.defaultdict(list)
    for row in cand_rows:
        cid = str(row.get("clip_id"))
        asr_map = extract_asr(row, asr_index, cid)
        bt_obj = extract_bt(row, bt_index, cid)
        res = process_clip(row, cfg, asr_map, bt_obj, judge_backend=judge_backend,
                           bt_backend=bt_backend, model=model)
        out = res["row"]
        b = res["bucket"]
        counts[b] += 1
        status = out.get("status")
        counts["status:" + str(status)] += 1
        domain_counts[out.get("domain")][b] += 1
        reason_counts[out.get("decision_reason") or "?"] += 1
        if out.get("confidence") is not None:
            conf_sum[b].append(float(out["confidence"]))
        if b == "verified":
            verified.append(out)
        elif b == "dropped":
            dropped.append(out)
        elif b == "repair_queue":
            repair_q.append(out)
        else:
            human_q.append(out)

    n_total = len(cand_rows)
    summary = {
        "scorer_version": SCORER_VERSION,
        "calibration_version": model.get("version"),
        "calibrated": bool(model.get("calibrated")),
        "thresholds_version": model.get("thresholds_version"),
        "thresholds": model.get("thresholds"),
        "inputs": {
            "candidates": args.candidates, "asr": args.asr, "backtranslit": args.backtranslit,
            "model_json": args.model_json, "model_manifest": args.model_manifest,
            "judge_model": args.judge_model, "backtranslit_model": args.backtranslit_model,
        },
        "n_clips": n_total,
        "buckets": {k: counts[k] for k in ("verified", "dropped", "repair_queue", "human_queue")},
        "status_counts": {k.split(":", 1)[1]: v for k, v in counts.items() if k.startswith("status:")},
        "verified_rate": round(counts["verified"] / n_total, 4) if n_total else 0.0,
        "by_domain": {d: dict(c) for d, c in domain_counts.items()},
        "top_decision_reasons": reason_counts.most_common(20),
        "confidence_mean_by_bucket": {k: round(statistics.mean(v), 4) for k, v in conf_sum.items() if v},
        "judge_enabled": judge_backend is not None,
        "backtranslit_enabled": bt_backend is not None or bool(bt_index),
        "elapsed_sec": round(time.time() - t0, 2),
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
    }
    write_jsonl(args.out, verified)
    write_jsonl(args.dropped, dropped)
    write_jsonl(args.repair_queue, repair_q)
    write_jsonl(args.human_queue, human_q)
    if args.summary:
        os.makedirs(os.path.dirname(os.path.abspath(args.summary)), exist_ok=True)
        with open(args.summary, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
    return summary


# ===========================================================================
# 14. Self-test
# ===========================================================================
def _selftest() -> int:
    import tempfile
    checks = 0

    def ok(cond, msg):
        nonlocal checks
        if not cond:
            raise AssertionError("SELFTEST FAILED: " + msg)
        checks += 1

    # normalisation
    ok(normalize_surface("I’m fine -- don’t worry, ma’am!") == "i'm fine don't worry ma'am", "surface apostrophes")
    ok(normalize_surface("Hello, WORLD. 2.5 %") == "hello world 2 5", "surface punctuation/digits")
    ok(normalize_eval("it's don't  bohat") == "its dont bohat", "eval normalizer")
    ok(normalize_eval("it s good") == "its good", "contraction join")
    ok(normalize_eval("bohot acha") == "bohat acha", "variant canonicalisation")
    ok(normalize_surface("اس کو") == "", "arabic stripped from surface")
    ok(comparison_tokens("it's good-time") == ["its", "good", "time"], "comparison tokens")

    # phonological similarity
    ok(urdu_roman_sim("بہت", "bohat") > 0.85, "bohat sim")
    ok(urdu_roman_sim("بہرحال", "behar") < 0.75, "truncated behar sim")
    ok(urdu_roman_sim("بہرحال", "beharhaal") > 0.85, "beharhaal sim")
    ok(urdu_roman_sim("لڑکا", "larka") > urdu_roman_sim("لڑکا", "ladka"), "retroflex")
    ok(eng_sim("it's", "its") == 1.0, "eng_sim apostrophe")

    # candidate filters
    src = build_source_info("بہت اچھا ہے آپ کیسے ہیں؟")
    ok(check_candidate("bohat acha hai aap kaise hain", src)["eligible"], "clean candidate eligible")
    ok("non_latin_script" in check_candidate("بہت اچھا hai", src)["hard_flags"], "script filter")
    ok("refusal_or_meta" in check_candidate("I cannot transliterate this text", src)["hard_flags"], "refusal filter")
    ok("prompt_echo" in check_candidate("Write this Urdu text in Roman Urdu: bohat acha", src)["hard_flags"], "prompt echo")
    ok("length_hard" in check_candidate("bohat", src)["hard_flags"], "length filter")
    ok("repetition_hard" in check_candidate("bohat acha hai aap kaise hain bohat acha hai aap kaise hain bohat acha hai aap kaise hain", src)["hard_flags"], "repetition filter")
    ok("truncation" in check_candidate("bohat acha hai aap kaise hain", src, {"finish_reason": "length"})["hard_flags"], "finish_reason length")
    src_num = build_source_info("میرے پاس 25 سال کا تجربہ ہے")
    chk_num = check_candidate("mere paas years ka tajurba hai", src_num)
    ok("number_mismatch" in chk_num["soft_flags"], "number mismatch soft flag")
    src_en = build_source_info("یہ strategy بہت اچھی ہے")
    ok("english_omitted" in check_candidate("ye satraji bohat achi hai", src_en)["soft_flags"], "single english island omitted (soft)")
    src_en2 = build_source_info("یہ strategy اور planning بہت اچھی ہے")
    ok("english_mangled" in check_candidate("ye satraji aur planin bohat achi hai", src_en2)["hard_flags"], "english mangled")
    ok(check_candidate("ye strategy aur planning bohat achi hai", src_en2)["eligible"], "english islands preserved")

    # source alignment
    src2 = build_source_info("یہ strategy بہت اچھی ہے اور 25 لوگ آئے")
    sa = source_alignment(src2, comparison_tokens("ye strategy bohat achi hai aur 25 log aaye"))
    ok(sa["metrics"]["src_coverage"] == 1.0, "source alignment full coverage")
    ok(sa["metrics"]["src_english_match"] == 1.0 and sa["metrics"]["src_number_match"] == 1.0, "en/num alignment")
    sa_bad = source_alignment(src2, comparison_tokens("ye bohat achi hai"))
    ok(sa_bad["metrics"]["src_coverage"] < 0.8, "missing tokens lower coverage")

    # consensus: attested tokens only, no invented hybrids, family balancing
    def mk(model, family, text):
        c = {"model": model, "family": family, "text": text}
        c["check"] = check_candidate(text, src2)
        return c
    cands = [
        mk("m1", "qwen3.5", "ye strategy bohat achi hai aur 25 log aaye"),
        mk("m2", "qwen3.5", "ye strategy bohot achi hai aur 25 log aaye"),
        mk("m3", "mistral", "ye strategy bohat achi hai aur 25 log aaye"),
        mk("m4", "gemma3", "ye strategy bohat achi hai aur 25 log aaye"),
        mk("m5", "gpt-oss", "ye strategy bohat achi hai aur 25 log aaye"),
    ]
    elig = [c for c in cands if c["check"]["eligible"]]
    w = assign_weights(elig, {})
    ok(abs(sum(w) - 4.0) < 1e-9, "family-balanced total weight = 4 families")
    ps = pairwise_stats(elig)
    mi = choose_medoid(elig, w, ps)
    msa = source_alignment(src2, elig[mi]["check"]["cmp"])
    cons = build_consensus(elig, w, mi, msa["cand_aligned"], ps)
    ok(cons["text"] == "ye strategy bohat achi hai aur 25 log aaye", "consensus majority spelling: " + cons["text"])
    all_tokens = {t for c in elig for t in c["check"]["cmp"]}
    ok(all(t["cmp"] in all_tokens for t in cons["tokens"]), "every consensus token attested")
    ok(cons["metrics"]["unanimity"] > 0.8, "high unanimity")

    # a candidate with an odd unique spelling must not inject a hybrid
    cands2 = [
        mk("m1", "qwen3.5", "ye strategy bohat achi hai aur 25 log aaye"),
        mk("m2", "qwen3.5", "ye strategy bohat achi hai aur 25 log aaye"),
        mk("m3", "mistral", "ye strategy bohat achhi hai aur 25 log aaye"),
        mk("m4", "gemma3", "ye strategy bohat achi hai aur 25 log aaye"),
        mk("m5", "gpt-oss", "ye strategy bohat achi hai aur 25 log aaye"),
    ]
    elig2 = [c for c in cands2 if c["check"]["eligible"]]
    w2 = assign_weights(elig2, {})
    ps2 = pairwise_stats(elig2)
    mi2 = choose_medoid(elig2, w2, ps2)
    msa2 = source_alignment(src2, elig2[mi2]["check"]["cmp"])
    cons2 = build_consensus(elig2, w2, mi2, msa2["cand_aligned"], ps2)
    ok(cons2["text"].split()[3] in ("achi", "achhi"), "winner spelling attested")
    ok(cons2["text"].split()[3] == "achi", "majority spelling wins")

    # repair request + judge application (selection)
    spans = [{"span_id": 1, "type": "source_mismatch", "issue": "x", "token_start": 1, "token_end": 2,
              "slot_start": 1, "slot_end": 2, "consensus_span": "wrong", "source_span": "بہت",
              "options": [{"text": "wrong", "current": True, "weight_frac": None},
                          {"text": "bohat", "current": False, "weight_frac": 0.6}],
              "allow_delete": False}]
    cons_fake = {"tokens": [{"cmp": t, "surface": t} for t in "ye wrong achi hai aur 25 log aaye".split()],
                 "text": "ye wrong achi hai aur 25 log aaye"}
    resp = {"repairs": [{"span_id": 1, "action": "select", "choice": 1, "text": None, "reason": "attested"}]}
    applied = apply_judge_repairs(cons_fake, spans, resp, src2)
    ok(applied["applied"], "judge select applied: " + str(applied["errors"]))
    ok("bohat" in applied["text"].split(), "judge select text")
    # judge cannot rewrite a clean span into Urdu script
    resp_bad = {"repairs": [{"span_id": 1, "action": "rewrite", "choice": None, "text": "بہت", "reason": None}]}
    ok(not apply_judge_repairs(cons_fake, spans, resp_bad, src2)["applied"], "judge rewrite rejects non-Latin")
    # unknown span ignored
    resp_unknown = {"repairs": [{"span_id": 99, "action": "select", "choice": 0, "text": None, "reason": None}]}
    ok(not apply_judge_repairs(cons_fake, spans, resp_unknown, src2)["applied"], "judge unknown span ignored")
    ok(parse_judge_output('```json\n{"repairs":[{"span_id":1,"action":"keep"}]}\n```') is not None, "judge JSON parse")

    # end-to-end on synthetic rows: clean clip accepted, degenerate dropped, number flagged
    row_clean = {
        "clip_id": "t_clean", "source_text": src2["raw"], "domain": "cs", "duration_s": 4.0,
        "candidates": [{"model": c["model"], "family": c["family"], "text": c["text"],
                        "model_revision": "r1", "prompt_id": "p1", "prompt_sha256": "a" * 64,
                        "temperature": 0.0, "seed": 0} for c in cands],
        "asr": {"whisper_turbo": "ye strategy bohat achi hai aur 25 log aaye",
                "qwen3_asr": "ye strategy bohat achi hai aur 25 log aaye"},
        "backtranslit": {"consensus": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے",
                         "medoid": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے"},
    }
    res = process_clip(row_clean, {"model_manifest": None, "family_weights": {}}, {}, None, model=prior_model())
    ok(res["bucket"] == "verified", f"clean clip verified (got {res['bucket']}, {res['row'].get('decision_reason')}, p={res['row'].get('confidence')})")
    ok(res["row"]["label_tier"] == "S", "clean clip tier S")
    ok(len(res["row"]["confidence_features"]) == 12, "12 schema confidence keys")
    ok(res["row"]["normalized_transcript"] == normalize_eval(res["row"]["romanized_transcript"]), "normalized_transcript")
    ok(res["row"]["romanized_transcript"] == "ye strategy bohat achi hai aur 25 log aaye", "final text")

    row_bad = dict(row_clean, clip_id="t_bad", candidates=[
        {"model": "m1", "family": "qwen3.5", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m2", "family": "mistral", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m3", "family": "gemma3", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m4", "family": "gpt-oss", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m5", "family": "qwen3.5", "text": "ye strategy bohat achi hai aur 25 log aaye"},
    ])
    # remove one family -> 4 candidates, 3 families is still ok; test insufficient families instead
    row_bad2 = dict(row_clean, clip_id="t_bad2", candidates=[
        {"model": "m1", "family": "qwen3.5", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m2", "family": "qwen3.5", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m3", "family": "mistral", "text": "ye strategy bohat achi hai aur 25 log aaye"},
        {"model": "m4", "family": "mistral", "text": "ye strategy bohat achi hai aur 25 log aaye"},
    ])
    res_bad2 = process_clip(row_bad2, {"model_manifest": None, "family_weights": {}}, {}, None, model=prior_model())
    ok(res_bad2["bucket"] != "verified", "2 families never verified")
    row_g = dict(row_clean, clip_id="t_g", human_origin=True, human_text="ye strategy bohat achi hai aur 25 log aaye")
    res_g = process_clip(row_g, {"model_manifest": None, "family_weights": {}}, {}, None, model=prior_model())
    ok(res_g["row"]["label_tier"] == "G" and res_g["row"]["romanization_models"] == [], "tier G pass-through")

    # ECE / Platt helpers
    ece = compute_ece([0.9, 0.8, 0.3, 0.2], [1, 1, 0, 0], n_bins=2)
    ok(ece["ece"] is not None and 0.0 <= ece["ece"] <= 1.0, "ECE computes")
    a, b = fit_platt([2.0, 1.0, -1.0, -2.0], [1, 1, 0, 0])
    ok(a > 0.5, "Platt slope positive")

    # CLI round-trip on a tiny synthetic file in a temp dir
    with tempfile.TemporaryDirectory() as td:
        cand_path = os.path.join(td, "cand.jsonl")
        with open(cand_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(row_clean, ensure_ascii=False) + "\n")
        out_p = os.path.join(td, "verified.jsonl")
        ns = argparse.Namespace(
            candidates=cand_path, asr=None, backtranslit=None, model_json=None, model_manifest=None,
            out=out_p, dropped=os.path.join(td, "dropped.jsonl"), repair_queue=os.path.join(td, "repair.jsonl"),
            human_queue=os.path.join(td, "human.jsonl"), summary=os.path.join(td, "summary.json"),
            judge_model=None, judge_revision=None, judge_max_new_tokens=256,
            backtranslit_model=None, backtranslit_revision=None, bt_max_new_tokens=256, bt_precompute=False,
            backtranslit_model_id=None, backtranslit_model_revision=None,
            batch_size=8, limit=0, max_repair_token_frac=0.35, include_token_support=False,
            whisper_model_id="openai/whisper-large-v3-turbo", qwen_model_id="Qwen/Qwen3-ASR-1.7B",
            whisper_model_revision=None, qwen_model_revision=None,
        )
        summ = run(ns)
        ok(summ["buckets"]["verified"] == 1, "CLI round-trip verified 1")
        ok(os.path.exists(out_p), "CLI output exists")

    print(f"selftest OK ({checks} checks)")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="WP-VER Roman-Urdu verification & confidence scoring")
    p.add_argument("--candidates", help="candidates JSONL (grouped or flat)")
    p.add_argument("--asr", help="ASR hypotheses JSONL (whisper_turbo + qwen3_asr)")
    p.add_argument("--backtranslit", help="precomputed back-transliteration JSONL (consensus/medoid Urdu)")
    p.add_argument("--out", help="verified JSONL output (accepted + repaired_accepted)")
    p.add_argument("--dropped", help="dropped rows JSONL")
    p.add_argument("--repair-queue", help="clips needing judge repair JSONL")
    p.add_argument("--human-queue", help="clips deferred to human audit JSONL")
    p.add_argument("--summary", help="summary JSON")
    p.add_argument("--model-json", help="calibrated confidence model + thresholds JSON (default: prior-v0.1)")
    p.add_argument("--model-manifest", help="WP-ROM model_manifest.json for model revision/family/prompt lookup")
    p.add_argument("--judge-model", help="optional HF causal LM for targeted span repair (GPU)")
    p.add_argument("--judge-revision", help="pinned revision for --judge-model")
    p.add_argument("--judge-max-new-tokens", type=int, default=384)
    p.add_argument("--backtranslit-model", help="optional HF causal LM for back-transliteration (GPU)")
    p.add_argument("--backtranslit-revision", help="pinned revision for --backtranslit-model")
    p.add_argument("--bt-max-new-tokens", type=int, default=320)
    p.add_argument("--bt-precompute", action="store_true", help="precompute consensus/medoid BT with --backtranslit-model")
    p.add_argument("--backtranslit-model-id", default=None,
                   help="model id recorded in romanization_models for precomputed --backtranslit rows")
    p.add_argument("--backtranslit-model-revision", default=None,
                   help="model revision recorded for precomputed --backtranslit rows")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--max-repair-token-frac", type=float, default=0.35)
    p.add_argument("--include-token-support", action="store_true", help="emit per-token support in consensus block")
    p.add_argument("--whisper-model-id", default="openai/whisper-large-v3-turbo")
    p.add_argument("--qwen-model-id", default="Qwen/Qwen3-ASR-1.7B")
    p.add_argument("--whisper-model-revision", default=None)
    p.add_argument("--qwen-model-revision", default=None)
    p.add_argument("--selftest", action="store_true", help="run built-in unit checks and exit")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.selftest:
        return _selftest()
    if not args.candidates or not args.out:
        parser.error("--candidates and --out are required (or use --selftest)")
    summary = run(args)
    print(json.dumps({k: summary[k] for k in ("n_clips", "buckets", "status_counts", "verified_rate",
                                               "elapsed_sec", "calibration_version", "calibrated")},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
