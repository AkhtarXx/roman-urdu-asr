#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_us_std.py  --  WP-STD ingest parser for ASLP-lab/UrduSpeech corpus/US-Std.

Walks /content/UrduSpeech/corpus/US-Std (short/ and long/ x 12 categories),
reads every ``*_final_transcription.jsonl``, resolves each ``Audio_Clip`` to its
WAV file, probes the WAV header (duration is ALWAYS measured, never trusted from
the JSONL), applies hard ingest gates (existence, integrity, <=28 s, Urdu-script
purity, lexical content, dedup) and writes:

    <out-dir>/us_std_manifest.jsonl   accepted clips  (tier S_candidate)
    <out-dir>/us_std_rejects.jsonl    every rejected clip / duplicate row, with reason
    <out-dir>/us_std_audio_orphans.jsonl  audio files on disk with no usable transcript row
    <out-dir>/us_std_stats.json       counts, hours, flags, snapshot reconciliation

Pure standard library (no pip installs needed on Colab). Header-only WAV reads
(~64 bytes/file), so a full 36k-clip run takes a few seconds.

Usage on Colab:
    python parse_us_std.py --root /content/UrduSpeech --out-dir /content/work/us_std

Replay / smoke tests:
    python parse_us_std.py --root /tmp/fake_us_std --out-dir /tmp/out --no-snapshot-check
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime as _dt
import json
import os
import re
import struct
import sys
import tempfile
import unicodedata
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

# --------------------------------------------------------------------------- #
# Source constants (provenance is stamped on every manifest row)
# --------------------------------------------------------------------------- #
SOURCE = "US-Std"
SOURCE_TAG = "us_std"
SOURCE_DATASET = "UrduSpeech/US-Std"  # canonical ID per spec/schema.json enum (HF repo: ASLP-lab/UrduSpeech)
SOURCE_URL = "https://huggingface.co/datasets/ASLP-lab/UrduSpeech"
SOURCE_LICENSE = "CC-BY-4.0"
SOURCE_PAPER = "arXiv:2605.17846"
SOURCE_REVISION_SNAPSHOT = "16dd380cfd9049a3db7f06a98e878086916bf833"  # main @ 2026-06-04
ATTRIBUTION = (
    "UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic "
    "Annotations (Attia Nafees ul Haq et al., ASLP-lab; arXiv:2605.17846), CC-BY-4.0"
)
DOMAIN = "pure_urdu"
LABEL_TIER = "S_candidate"  # source transcript is model-generated + spot-validated, not human gold
ORIGINAL_SCRIPT = "arabic"  # spec/schema.json enum: "arabic" = Urdu script (may contain Latin islands)
DEFAULT_ROOT = "/content/UrduSpeech"
DEFAULT_OUT_DIR = "/content/work/us_std"
DEFAULT_MAX_DUR = 28.0
DEFAULT_MIN_DUR = 0.30
DEFAULT_CONF_LOW = 0.90
DEFAULT_DUR_MISMATCH_TOL = 0.75
TRANSCRIPT_SUFFIX = "_final_transcription.jsonl"

CANONICAL_CATEGORIES = (
    "comedy_show", "drama", "film", "food", "interview", "news", "podcast",
    "poetry", "proses", "roadside_interview", "vlogs", "youtube_review",
)

# Soft flags that may be passed to --exclude-flags
SOFT_FLAGS = (
    "dup_source_rows", "dup_text_conflict", "latin_tokens", "has_digits",
    "urdu_indic_digits", "inline_nonlexical_tags", "newline_collapsed",
    "non_nfc_fixed", "low_confidence", "accuracy_not_high", "very_short",
    "single_word", "reported_duration_mismatch", "over_limit_format_tag",
)

# Hard-reject priority (first matching reason is the primary ``reason``)
REJECT_PRIORITY = (
    "missing_audio", "corrupt_audio", "truncated_audio", "empty_transcription",
    "over_max_duration", "too_short", "non_urdu_script_contamination",
    "nonlexical_only", "no_urdu_letters", "cross_split_duplicate",
    "excluded_flag", "malformed_row",
)

# --------------------------------------------------------------------------- #
# Character / script helpers
# --------------------------------------------------------------------------- #
_ARABIC_RANGES = (
    (0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF), (0xFE70, 0xFEFF),
)
_EXTRA_ALLOWED = {0x00A0, 0x00AB, 0x00BB, 0x2018, 0x2019, 0x201C, 0x201D,
                  0x2026, 0x2013, 0x2014, 0x200C, 0x200D, 0x200E, 0x200F,
                  0xFEFF}
_ASCII_DIGITS = re.compile(r"[0-9]")
_URDU_INDIC_DIGITS = re.compile(r"[\u0660-\u0669\u06F0-\u06F9]")
_LATIN_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9'\-]*")
_NONLEXICAL_TAG = re.compile(r"\[[^\]]*\]|\([^)]*\)|\{[^}]*\}")
_WS = re.compile(r"\s+")
_SCRIPT_RANGES = (
    ("devanagari", 0x0900, 0x097F), ("bengali", 0x0980, 0x09FF),
    ("gurmukhi", 0x0A00, 0x0A7F), ("gujarati", 0x0A80, 0x0AFF),
    ("oriya", 0x0B00, 0x0B7F), ("tamil", 0x0B80, 0x0BFF),
    ("telugu", 0x0C00, 0x0C7F), ("kannada", 0x0C80, 0x0CFF),
    ("malayalam", 0x0D00, 0x0D7F), ("sinhala", 0x0D80, 0x0DFF),
    ("thai", 0x0E00, 0x0E7F), ("lao", 0x0E80, 0x0EFF),
    ("tibetan", 0x0F00, 0x0FFF), ("myanmar", 0x1000, 0x109F),
    ("georgian", 0x10A0, 0x10FF), ("hangul", 0xAC00, 0xD7AF),
    ("ethiopic", 0x1200, 0x137F), ("cherokee", 0x13A0, 0x13FF),
    ("khmer", 0x1780, 0x17FF), ("mongolian", 0x1800, 0x18AF),
    ("hebrew", 0x0590, 0x05FF), ("syriac", 0x0700, 0x074F),
    ("thaana", 0x0780, 0x07BF), ("cyrillic", 0x0400, 0x04FF),
    ("greek", 0x0370, 0x03FF), ("armenian", 0x0530, 0x058F),
    ("cjk", 0x4E00, 0x9FFF), ("hiragana", 0x3040, 0x309F),
    ("katakana", 0x30A0, 0x30FF), ("arabic-math", 0x1EE00, 0x1EEFF),
)


def is_arabic_block(ch: str) -> bool:
    o = ord(ch)
    return any(lo <= o <= hi for lo, hi in _ARABIC_RANGES)


def is_urdu_letter(ch: str) -> bool:
    """True for Arabic-script letters/marks (Urdu alphabet lives in these blocks)."""
    return is_arabic_block(ch) and unicodedata.category(ch)[0] in ("L", "M")


def is_allowed_char(ch: str) -> bool:
    """Characters allowed in an Urdu-script US-Std transcript."""
    o = ord(ch)
    if 0x20 <= o <= 0x7E:            # printable ASCII (Latin letters, digits, punct)
        return True
    if is_arabic_block(ch):          # Urdu letters, ۔ ، ؟ ؛ ٪ and Arabic-Indic digits
        return True
    if o in _EXTRA_ALLOWED:          # curly quotes, dashes, ellipsis, ZWNJ/ZWJ, NBSP
        return True
    return False


def script_name(ch: str) -> str:
    o = ord(ch)
    for name, lo, hi in _SCRIPT_RANGES:
        if lo <= o <= hi:
            return name
    cat = unicodedata.category(ch)
    if cat in ("Cc", "Cf"):
        return "control"
    if cat == "So" or o >= 0x1F000:
        return "symbol/emoji"
    try:
        return unicodedata.name(ch).split()[0].lower()
    except ValueError:
        return "unknown"


def foreign_scripts(text: str) -> Dict[str, int]:
    """Count characters that are outside the allowlist, grouped by script name."""
    out: Dict[str, int] = collections.Counter()
    for ch in text:
        if not is_allowed_char(ch):
            out[script_name(ch)] += 1
    return dict(out)


def strip_nonlexical_tags(text: str) -> str:
    return _NONLEXICAL_TAG.sub(" ", text)


def has_lexical_content(text: str) -> bool:
    stripped = strip_nonlexical_tags(text)
    return any(is_urdu_letter(ch) or ("A" <= ch <= "Z" or "a" <= ch <= "z") for ch in stripped)


def has_urdu_letters(text: str) -> bool:
    return any(is_urdu_letter(ch) for ch in text)


# --------------------------------------------------------------------------- #
# Value coercion (JSONL mixes strings and numbers)
# --------------------------------------------------------------------------- #
def to_float(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f


def to_int(v: Any) -> Optional[int]:
    f = to_float(v)
    return None if f is None else int(round(f))


# --------------------------------------------------------------------------- #
# WAV header probing (stdlib only)
# --------------------------------------------------------------------------- #
class CorruptAudio(Exception):
    pass


@dataclasses.dataclass
class WavInfo:
    sample_rate: int
    channels: int
    bits: int
    fmt_tag: int
    data_bytes: int
    declared_data_bytes: int
    duration_s: float
    truncated: bool
    file_size: int

    @property
    def byte_rate(self) -> int:
        return self.sample_rate * self.channels * (self.bits // 8)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sample_rate": self.sample_rate, "channels": self.channels,
            "bits": self.bits, "data_bytes": self.data_bytes,
            "duration_s": self.duration_s, "truncated": self.truncated,
            "file_size": self.file_size,
        }

    @classmethod
    def from_metadata(cls, file_size: int, sample_rate: int = 44100,
                      channels: int = 2, bits: int = 16, header_bytes: int = 44,
                      declared_data_bytes: Optional[int] = None) -> "WavInfo":
        """Build a WavInfo from known size/format metadata (used by replay tests)."""
        data_bytes = max(0, int(file_size) - header_bytes)
        byte_rate = sample_rate * channels * (bits // 8)
        if declared_data_bytes is None:
            declared_data_bytes = data_bytes
        return cls(sample_rate=sample_rate, channels=channels, bits=bits, fmt_tag=1,
                   data_bytes=data_bytes, declared_data_bytes=declared_data_bytes,
                   duration_s=round(data_bytes / byte_rate, 3), truncated=False,
                   file_size=int(file_size))


def probe_wav(path: str) -> WavInfo:
    """Read only the RIFF header + chunk table of a WAV file. Never decodes audio."""
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        raise CorruptAudio(f"stat failed: {exc}") from exc
    if size < 44:
        raise CorruptAudio(f"file too small ({size} bytes)")
    try:
        with open(path, "rb") as fh:
            hdr = fh.read(12)
            if len(hdr) < 12 or hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
                raise CorruptAudio("not RIFF/WAVE")
            pos = 12
            fmt = None
            data_off = data_size = None
            while pos + 8 <= size:
                fh.seek(pos)
                ch = fh.read(8)
                if len(ch) < 8:
                    break
                cid, csz = ch[:4], struct.unpack("<I", ch[4:8])[0]
                if cid == b"fmt ":
                    body = fh.read(min(csz, 16))
                    if len(body) < 16:
                        raise CorruptAudio("short fmt chunk")
                    fmt_tag, chans, sr, byte_rate, _align, bits = struct.unpack("<HHIIHH", body)
                    fmt = (fmt_tag, chans, sr, byte_rate, bits)
                    pos += 8 + csz + (csz & 1)
                    continue
                if cid == b"data":
                    data_off, data_size = pos + 8, csz
                    break
                pos += 8 + csz + (csz & 1)
    except OSError as exc:
        raise CorruptAudio(f"read failed: {exc}") from exc
    if fmt is None:
        raise CorruptAudio("no fmt chunk")
    if data_off is None:
        raise CorruptAudio("no data chunk")
    fmt_tag, chans, sr, byte_rate, bits = fmt
    if chans <= 0 or sr <= 0 or bits <= 0:
        raise CorruptAudio(f"bad fmt (channels={chans}, rate={sr}, bits={bits})")
    if byte_rate <= 0:
        byte_rate = sr * chans * max(1, bits // 8)
    available = max(0, size - data_off)
    declared = data_size
    if declared in (0, 0xFFFFFFFF) or declared > available:
        # streaming header or truncated file: declared size not usable
        declared_for_check = declared if declared not in (0, 0xFFFFFFFF) else available
    else:
        declared_for_check = declared
    actual = min(declared, available) if declared not in (0, 0xFFFFFFFF) else available
    if actual <= 0:
        raise CorruptAudio("empty data chunk")
    duration = actual / byte_rate
    truncated = bool(declared not in (0, 0xFFFFFFFF) and actual < declared * 0.98)
    return WavInfo(sample_rate=sr, channels=chans, bits=bits, fmt_tag=fmt_tag,
                   data_bytes=actual, declared_data_bytes=declared_for_check,
                   duration_s=round(duration, 3), truncated=truncated, file_size=size)


# --------------------------------------------------------------------------- #
# Revision detection
# --------------------------------------------------------------------------- #
def detect_revision(root: str, repo_snapshot: Optional[dict], cli_revision: Optional[str]) -> Tuple[str, str]:
    """Return (revision, source). Priority: --revision > local git clone > snapshot."""
    if cli_revision:
        return cli_revision, "cli"
    cur = os.path.abspath(root)
    for _ in range(5):
        git = os.path.join(cur, ".git")
        if os.path.isdir(git):
            try:
                head = open(os.path.join(git, "HEAD"), encoding="utf-8", errors="replace").read().strip()
                if head.startswith("ref:"):
                    ref = head.split(" ", 1)[1].strip()
                    ref_path = os.path.join(git, *ref.split("/"))
                    if os.path.isfile(ref_path):
                        return open(ref_path, encoding="utf-8").read().strip(), "git"
                    packed = os.path.join(git, "packed-refs")
                    if os.path.isfile(packed):
                        for ln in open(packed, encoding="utf-8", errors="replace"):
                            if ln.strip().endswith(" " + ref):
                                return ln.split()[0], "git"
                elif re.fullmatch(r"[0-9a-f]{40}", head):
                    return head, "git"
            except OSError:
                pass
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    if repo_snapshot and repo_snapshot.get("repo", {}).get("revision"):
        return repo_snapshot["repo"]["revision"], "snapshot"
    return SOURCE_REVISION_SNAPSHOT, "snapshot-constant"


# --------------------------------------------------------------------------- #
# Discovery
# --------------------------------------------------------------------------- #
@dataclasses.dataclass
class Group:
    split: str
    category: str
    dir: str
    transcript_path: Optional[str]
    audio_dir: Optional[str]

    @property
    def key(self) -> str:
        return f"{self.split}/{self.category}"


def locate_us_std_root(root: str) -> str:
    """Accept /content/UrduSpeech, .../corpus, or .../corpus/US-Std."""
    root = os.path.abspath(root)
    cand = os.path.join(root, "corpus", "US-Std")
    if os.path.isdir(cand):
        return cand
    if os.path.isdir(os.path.join(root, "US-Std", "corpus", "US-Std")):
        return os.path.join(root, "US-Std", "corpus", "US-Std")
    base = os.path.basename(root.rstrip("\\/"))
    if base == "US-Std" or os.path.isdir(os.path.join(root, "short")) or os.path.isdir(os.path.join(root, "long")):
        return root
    raise SystemExit(
        f"[parse_us_std] cannot find corpus/US-Std under {root!r}. "
        "Pass --root /content/UrduSpeech (or the US-Std folder itself)."
    )


def discover_groups(root: str) -> List[Group]:
    groups: List[Group] = []
    for split in sorted(os.listdir(root)):
        sp_dir = os.path.join(root, split)
        if not os.path.isdir(sp_dir):
            continue
        for cat in sorted(os.listdir(sp_dir)):
            gdir = os.path.join(sp_dir, cat)
            if not os.path.isdir(gdir):
                continue
            tx = os.path.join(gdir, f"{cat}{TRANSCRIPT_SUFFIX}")
            audio_dir = os.path.join(gdir, "audio")
            groups.append(Group(split=split, category=cat, dir=gdir,
                                transcript_path=tx if os.path.isfile(tx) else None,
                                audio_dir=audio_dir if os.path.isdir(audio_dir) else None))
    return groups


# --------------------------------------------------------------------------- #
# Row processing
# --------------------------------------------------------------------------- #
@dataclasses.dataclass
class Row:
    order: int
    split: str
    category: str
    source_file: str
    raw: Dict[str, Any]

    @property
    def clip_raw(self) -> str:
        return str(self.raw.get("Audio_Clip") or "")

    @property
    def clip_key(self) -> str:
        return os.path.basename(self.clip_raw.replace("\\", "/")).lower()

    @property
    def clip(self) -> str:
        return os.path.basename(self.clip_raw.replace("\\", "/"))

    @property
    def speaker_raw(self) -> str:
        s = str(self.raw.get("Speaker_id") or "UNKNOWN").strip()
        return s or "UNKNOWN"


def _normalize_text(raw_text: str) -> Tuple[str, List[str]]:
    flags: List[str] = []
    t = raw_text
    if unicodedata.normalize("NFC", t) != t:
        flags.append("non_nfc_fixed")
    t = unicodedata.normalize("NFC", t)
    if "\n" in t or "\r" in t or "\t" in t:
        flags.append("newline_collapsed")
    t = _WS.sub(" ", t).strip()
    return t, flags


def _row_sort_key(row: Row) -> Tuple[float, int, int]:
    """keep-best key: higher Confidence_score, then longer text, then earlier row."""
    conf = to_float(row.raw.get("Confidence_score"))
    conf = -1.0 if conf is None else conf
    text = str(row.raw.get("Transcription") or "")
    return (conf, len(text), -row.order)


def _primary_reason(reasons: Iterable[str]) -> str:
    rs = set(reasons)
    for r in REJECT_PRIORITY:
        if r in rs:
            return r
        for x in rs:
            if x.startswith(r + ":"):
                return x
    return sorted(rs)[0] if rs else "unknown"


def _rel_repo_path(split: str, category: str, *parts: str) -> str:
    return "/".join(("corpus", "US-Std", split, category, *parts))


def _iter_transcript_lines(path: str) -> Iterable[Tuple[int, str]]:
    with open(path, "rb") as fh:
        data = fh.read()
    text = data.decode("utf-8-sig", errors="replace")
    for ln_no, line in enumerate(text.splitlines(), 1):
        if line.strip():
            yield ln_no, line


def parse_groups(
    groups: Sequence[Group],
    root: str,
    *,
    revision: str,
    ingest_date: str,
    max_dur: float = DEFAULT_MAX_DUR,
    min_dur: float = DEFAULT_MIN_DUR,
    conf_low: float = DEFAULT_CONF_LOW,
    dur_mismatch_tol: float = DEFAULT_DUR_MISMATCH_TOL,
    exclude_flags: Sequence[str] = (),
    limit_rows: Optional[int] = None,
    exists_fn: Callable[[str], bool] = os.path.isfile,
    probe_fn: Callable[[str], WavInfo] = probe_wav,
    listdir_fn: Callable[[str], List[str]] = os.listdir,
) -> Dict[str, Any]:
    """Core ingest. Returns dict with manifest, rejects, orphans, stats."""
    exclude_flags = tuple(sorted(set(exclude_flags)))
    unknown = [f for f in exclude_flags if f not in SOFT_FLAGS]
    if unknown:
        raise SystemExit(f"unknown --exclude-flags value(s): {unknown}; allowed: {list(SOFT_FLAGS)}")

    manifest: List[dict] = []
    rejects: List[dict] = []
    orphans: List[dict] = []
    bad_json_lines: List[dict] = []

    groups_meta: List[dict] = []
    missing_transcript_groups: List[dict] = []
    rows: List[Row] = []
    order = 0

    # ---- 1. read transcript files -----------------------------------------
    for g in groups:
        meta = {"split": g.split, "category": g.category, "transcript_file": None,
                "rows": 0, "bad_json_lines": 0, "malformed_rows": 0}
        if g.transcript_path is None:
            missing_transcript_groups.append({"group": g.key, "audio_dir": g.audio_dir is not None})
            groups_meta.append(meta)
            continue
        meta["transcript_file"] = _rel_repo_path(g.split, g.category, f"{g.category}{TRANSCRIPT_SUFFIX}")
        if limit_rows is not None and len(rows) >= limit_rows:
            groups_meta.append(meta)
            continue
        for ln_no, line in _iter_transcript_lines(g.transcript_path):
            if limit_rows is not None and len(rows) >= limit_rows:
                break
            try:
                obj = json.loads(line)
            except Exception as exc:  # corrupt JSON line -> skip, keep ledger
                meta["bad_json_lines"] += 1
                bad_json_lines.append({"file": meta["transcript_file"], "line": ln_no,
                                       "error": str(exc)[:200], "snippet": line[:200]})
                continue
            if not isinstance(obj, dict) or not obj.get("Audio_Clip") or "Transcription" not in obj:
                meta["malformed_rows"] += 1
                order += 1
                clip = os.path.basename(str((obj or {}).get("Audio_Clip") or "").replace("\\", "/")) if isinstance(obj, dict) else ""
                rejects.append({
                    "clip_id": f"{SOURCE_TAG}:{clip or f'malformed_line_{ln_no}'}",
                    "source": SOURCE, "source_file": meta["transcript_file"], "source_split": g.split,
                    "category": g.category, "clip": clip, "speaker": None, "original_speaker_id": None,
                    "reason": "malformed_row", "all_reasons": ["malformed_row"],
                    "duration_s": None, "source_text": None, "qc_flags": [],
                })
                continue
            rows.append(Row(order=order, split=g.split, category=g.category,
                            source_file=meta["transcript_file"], raw=obj))
            meta["rows"] += 1
            order += 1
        groups_meta.append(meta)

    rows_total = len(rows)

    # ---- 2. dedupe rows inside each (split, category) ----------------------
    by_clip: "collections.OrderedDict[Tuple[str, str, str], List[Row]]" = collections.OrderedDict()
    for r in rows:
        by_clip.setdefault((r.split, r.category, r.clip_key), []).append(r)

    kept: List[Row] = []
    dup_rows_rejected = 0
    dup_clip_count = 0
    dup_conflict_clips = 0
    for key, rs in by_clip.items():
        if len(rs) > 1:
            dup_clip_count += 1
            best = max(rs, key=_row_sort_key)
            texts = {_normalize_text(str(x.raw.get("Transcription") or ""))[0] for x in rs}
            conflict = len(texts) > 1
            if conflict:
                dup_conflict_clips += 1
            best._dup_count = len(rs)          # type: ignore[attr-defined]
            best._dup_conflict = conflict      # type: ignore[attr-defined]
            for x in rs:
                if x is best:
                    continue
                dup_rows_rejected += 1
                rejects.append({
                    "clip_id": f"{SOURCE_TAG}:{os.path.splitext(x.clip)[0]}",
                    "source": SOURCE, "source_file": x.source_file, "source_split": x.split,
                    "category": x.category, "clip": x.clip,
                    "speaker": f"{SOURCE_TAG}:{x.category}/{x.speaker_raw}",
                    "original_speaker_id": x.speaker_raw,
                    "reason": "duplicate_row", "all_reasons": ["duplicate_row"],
                    "duplicate_of": f"{SOURCE_TAG}:{os.path.splitext(best.clip)[0]}",
                    "kept_row_confidence": to_float(best.raw.get("Confidence_score")),
                    "row_confidence": to_float(x.raw.get("Confidence_score")),
                    "duration_s": None, "source_text": str(x.raw.get("Transcription") or ""),
                    "qc_flags": ["dup_text_conflict"] if conflict else [],
                })
        else:
            best = rs[0]
            best._dup_count = 1                # type: ignore[attr-defined]
            best._dup_conflict = False         # type: ignore[attr-defined]
        kept.append(best)
    kept.sort(key=lambda r: r.order)

    # ---- 3. cross-split duplicate basenames (same category) ----------------
    by_cat_clip: Dict[Tuple[str, str], List[Row]] = collections.defaultdict(list)
    for r in kept:
        by_cat_clip[(r.category, r.clip_key)].append(r)
    cross_split_losers: Dict[int, Row] = {}
    cross_split_winners: Dict[int, str] = {}
    for (cat, ck), rs in by_cat_clip.items():
        if len({r.split for r in rs}) > 1:
            rs_sorted = sorted(rs, key=lambda r: (0 if r.split == "short" else 1, r.split, r.order))
            win = rs_sorted[0]
            for x in rs_sorted[1:]:
                cross_split_losers[x.order] = x
                cross_split_winners[x.order] = win.clip

    # ---- 4. audio directory indexes ----------------------------------------
    audio_index: Dict[str, Dict[str, str]] = {}
    audio_dirs: Dict[str, Optional[str]] = {}
    group_by_key = {g.key: g for g in groups}
    for g in groups:
        audio_dirs[g.key] = g.audio_dir
        if g.audio_dir is not None:
            try:
                names = listdir_fn(g.audio_dir)
            except OSError:
                names = []
            audio_index[g.key] = {n.lower(): n for n in names}

    # ---- 5. per-clip gates -------------------------------------------------
    reject_stats = collections.Counter()
    reject_hours = collections.Counter()
    reject_any = collections.Counter()
    reject_any_hours = collections.Counter()
    flag_counts = collections.Counter()
    flag_hours = collections.Counter()
    metadata_danger = 0
    metadata_overdrop = 0
    referenced_audio: Dict[str, set] = collections.defaultdict(set)  # group key -> lower basenames
    accepted_audio_paths: set = set()

    for r in kept:
        gkey = f"{r.split}/{r.category}"
        clip_id = f"{SOURCE_TAG}:{os.path.splitext(r.clip)[0]}"
        speaker_ns = f"{SOURCE_TAG}:{r.category}/{r.speaker_raw}"  # e.g. us_std:poetry/SPEAKER_0001 (schema-valid)
        raw_text = str(r.raw.get("Transcription") or "")
        text, text_flags = _normalize_text(raw_text)
        conf = to_float(r.raw.get("Confidence_score"))
        dur_rep = to_float(r.raw.get("Duration_seconds"))
        acc_level = r.raw.get("Accuracy_level")
        audio_format = r.raw.get("Audio_format")

        reasons: List[str] = []
        flags: List[str] = list(text_flags)
        wav: Optional[WavInfo] = None
        audio_path: Optional[str] = None
        clip_resolved: Optional[str] = None

        # audio resolution
        idx = audio_index.get(gkey, {})
        actual_name = idx.get(r.clip_key)
        if actual_name is None or audio_dirs.get(gkey) is None:
            reasons.append("missing_audio")
        else:
            clip_resolved = actual_name
            audio_path = os.path.join(audio_dirs[gkey], actual_name)
            referenced_audio[gkey].add(r.clip_key)
            if not exists_fn(audio_path):
                reasons.append("missing_audio")
            else:
                try:
                    wav = probe_fn(audio_path)
                except CorruptAudio as exc:
                    reasons.append("corrupt_audio")
                    flags.append(f"corrupt:{str(exc)[:60]}")
                except Exception as exc:  # noqa: BLE001 - any probe failure = corrupt
                    reasons.append("corrupt_audio")
                    flags.append(f"corrupt:{type(exc).__name__}")

        dur = wav.duration_s if wav is not None else None
        if wav is not None and wav.truncated:
            reasons.append("truncated_audio")
        if wav is not None and wav.fmt_tag != 1:
            flags.append(f"non_pcm_fmt_{wav.fmt_tag}")

        # duration gates (measured)
        if dur is not None:
            if dur > max_dur:
                reasons.append("over_max_duration")
            if dur < min_dur:
                reasons.append("too_short")
            if dur_rep is not None:
                if abs(dur_rep - dur) > dur_mismatch_tol:
                    flags.append("reported_duration_mismatch")
                if dur_rep <= max_dur < dur:
                    metadata_danger += 1
                    flags.append("reported_le_max_but_measured_over")
                if dur_rep > max_dur >= dur:
                    metadata_overdrop += 1
            if audio_format == "over-limit":
                flags.append("over_limit_format_tag")

        # text gates
        if not text:
            reasons.append("empty_transcription")
        else:
            fs = foreign_scripts(text)
            if fs:
                reasons.append("non_urdu_script_contamination")
                flags.append("foreign_scripts:" + ",".join(f"{k}={v}" for k, v in sorted(fs.items())))
            if not has_lexical_content(text):
                reasons.append("nonlexical_only")
            elif not has_urdu_letters(text):
                reasons.append("no_urdu_letters")

        # dedupe gates
        if r.order in cross_split_losers:
            reasons.append("cross_split_duplicate")
            flags.append(f"duplicate_of_split_copy:{cross_split_winners[r.order]}")

        # text-derived soft flags
        latin_tokens = _LATIN_TOKEN.findall(text) if text else []
        n_ascii_digits = len(_ASCII_DIGITS.findall(text)) if text else 0
        n_urdu_digits = len(_URDU_INDIC_DIGITS.findall(text)) if text else 0
        inline_tags = bool(_NONLEXICAL_TAG.search(text)) if text else False
        if r._dup_count > 1:               # type: ignore[attr-defined]
            flags.append("dup_source_rows")
            if r._dup_conflict:            # type: ignore[attr-defined]
                flags.append("dup_text_conflict")
        if latin_tokens:
            flags.append("latin_tokens")
        if n_ascii_digits or n_urdu_digits:
            flags.append("has_digits")
        if n_urdu_digits:
            flags.append("urdu_indic_digits")
        if inline_tags:
            flags.append("inline_nonlexical_tags")
        if conf is not None and conf < conf_low:
            flags.append("low_confidence")
        if acc_level is not None and acc_level != "Highly Accurate":
            flags.append("accuracy_not_high")
        if dur is not None and dur < 1.0:
            flags.append("very_short")
        if text and len(text.split()) <= 1:
            flags.append("single_word")

        # optional exclusion by soft flag
        hit_excl = [f for f in exclude_flags if f in flags]
        if hit_excl:
            reasons.extend(f"excluded_flag:{f}" for f in hit_excl)

        # bookkeeping for any-reason stats (excluding duplicate_row / excluded flags)
        core_reasons = [x for x in reasons if not x.startswith("excluded_flag:")]
        for x in set(core_reasons):
            reject_any[x] += 1
            if dur is not None:
                reject_any_hours[x] += dur

        if reasons:
            primary = _primary_reason(reasons)
            reject_stats[primary] += 1
            if dur is not None:
                reject_hours[primary] += dur
            rejects.append({
                "clip_id": clip_id, "source": SOURCE, "source_file": r.source_file,
                "source_split": r.split, "category": r.category, "clip": clip_resolved or r.clip,
                "speaker": speaker_ns, "original_speaker_id": r.speaker_raw,
                "audio": (audio_path.replace("\\", "/") if audio_path else None),
                "reason": primary, "all_reasons": sorted(set(reasons)),
                "duration_s": dur, "duration_reported_s": dur_rep,
                "confidence_source": conf, "accuracy_level": acc_level,
                "source_text": raw_text, "qc_flags": sorted(set(flags)),
            })
            continue

        assert wav is not None and audio_path is not None and clip_resolved is not None and dur is not None
        audio_posix = audio_path.replace("\\", "/")
        accepted_audio_paths.add(os.path.normcase(os.path.abspath(audio_path)))
        flags = sorted(set(flags))
        for f in flags:
            flag_counts[f] += 1
            flag_hours[f] += dur
        manifest.append({
            "clip_id": clip_id,
            "source": SOURCE,
            "source_dataset": SOURCE_DATASET,
            "source_subset": "US-Std",
            "source_revision": revision,
            "source_license": SOURCE_LICENSE,
            "source_url": SOURCE_URL,
            "source_file": r.source_file,
            "source_split": r.split,
            "category": r.category,
            "domain": DOMAIN,
            "clip": clip_resolved,
            "audio": audio_posix,
            "audio_relpath": _rel_repo_path(r.split, r.category, "audio", clip_resolved),
            "duration_s": dur,
            "duration_reported_s": dur_rep,
            "sample_rate": wav.sample_rate,
            "channels": wav.channels,
            "bits": wav.bits,
            "speaker": speaker_ns,
            "original_speaker_id": r.speaker_raw,
            "source_text": text,
            "original_script": ORIGINAL_SCRIPT,
            "label_tier": LABEL_TIER,
            "confidence_source": conf,
            "accuracy_level": acc_level,
            "word_count": len(text.split()),
            "char_count": len(text),
            "latin_token_count": len(latin_tokens),
            "english_tokens": latin_tokens,
            "has_digits": bool(n_ascii_digits or n_urdu_digits),
            "has_nonlexical_tags": inline_tags,
            "qc_flags": flags,
            "license_attribution": ATTRIBUTION,
            "ingest_date": ingest_date,
        })

    # ---- 6. audio files never referenced by any kept transcript row --------
    for g in groups:
        if g.audio_dir is None:
            continue
        gkey = g.key
        ref = referenced_audio.get(gkey, set())
        for low, actual in sorted(audio_index.get(gkey, {}).items()):
            if low in ref:
                continue
            apath = os.path.join(g.audio_dir, actual)
            wav_info: Dict[str, Any] = {}
            dur = None
            try:
                w = probe_fn(apath)
                dur = w.duration_s
                wav_info = {"sample_rate": w.sample_rate, "channels": w.channels, "bits": w.bits}
            except Exception as exc:  # noqa: BLE001
                wav_info = {"error": str(exc)[:120]}
            orphans.append({
                "audio": apath.replace("\\", "/"),
                "audio_relpath": _rel_repo_path(g.split, g.category, "audio", actual),
                "split": g.split, "category": g.category, "clip": actual,
                "duration_s": dur, **wav_info,
                "note": ("group_has_no_transcript_file" if g.transcript_path is None
                         else "not_referenced_by_transcript"),
            })

    # ---- 7. stats ----------------------------------------------------------
    def _hours(rows: Iterable[dict]) -> float:
        return sum(float(x["duration_s"] or 0.0) for x in rows) / 3600.0

    acc_hours = _hours(manifest)
    by_split: Dict[str, dict] = {}
    for sp in sorted({m["source_split"] for m in manifest}):
        rs = [m for m in manifest if m["source_split"] == sp]
        by_split[sp] = {"clips": len(rs), "hours": round(_hours(rs), 3),
                        "speakers": len({m["speaker"] for m in rs})}
    by_cat: Dict[str, dict] = {}
    for cat in sorted({m["category"] for m in manifest}):
        rs = [m for m in manifest if m["category"] == cat]
        by_cat[cat] = {"clips": len(rs), "hours": round(_hours(rs), 3),
                       "speakers": len({m["speaker"] for m in rs})}
    by_split_cat: Dict[str, dict] = {}
    for k in sorted({(m["source_split"], m["category"]) for m in manifest}):
        rs = [m for m in manifest if (m["source_split"], m["category"]) == k]
        by_split_cat[f"{k[0]}/{k[1]}"] = {"clips": len(rs), "hours": round(_hours(rs), 3)}

    spk_clips = collections.Counter(m["speaker"] for m in manifest)
    spk_hours = collections.Counter()
    for m in manifest:
        spk_hours[m["speaker"]] += m["duration_s"] / 3600.0
    top10_hours = sum(h for _, h in spk_hours.most_common(10))
    durs = sorted(m["duration_s"] for m in manifest)

    def _q(p: float) -> Optional[float]:
        if not durs:
            return None
        return round(durs[min(len(durs) - 1, int(round(p * (len(durs) - 1))))], 3)

    # raw audio accounting (on disk)
    audio_files_on_disk = sum(len(v) for v in audio_index.values())
    audio_hours_on_disk = 0.0
    for g in groups:
        if g.audio_dir is None:
            continue
        for low, actual in audio_index.get(g.key, {}).items():
            try:
                audio_hours_on_disk += probe_fn(os.path.join(g.audio_dir, actual)).duration_s
            except Exception:  # noqa: BLE001
                pass

    orphan_hours = sum(float(o["duration_s"] or 0.0) for o in orphans) / 3600.0
    orphan_by_group = collections.Counter(o["split"] + "/" + o["category"] for o in orphans)
    orphan_hours_by_group = collections.Counter()
    for o in orphans:
        orphan_hours_by_group[o["split"] + "/" + o["category"]] += float(o["duration_s"] or 0.0)

    rejects_total_hours = sum(float(x.get("duration_s") or 0.0) for x in rejects) / 3600.0
    dup_rejects = [x for x in rejects if x["reason"] == "duplicate_row"]

    stats: Dict[str, Any] = {
        "generated_at_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ingest_date": ingest_date,
        "parser": "parse_us_std.py",
        "source": SOURCE,
        "source_url": SOURCE_URL,
        "source_revision": revision,
        "source_license": SOURCE_LICENSE,
        "root": root,
        "policy": {
            "max_duration_s": max_dur, "min_duration_s": min_dur,
            "conf_low": conf_low, "duration_mismatch_tol_s": dur_mismatch_tol,
            "exclude_flags": list(exclude_flags),
            "duration_source": "measured_from_wav_header",
            "dedupe_rule": "per (split,category,clip): keep highest Confidence_score, then longer text, then first row",
            "cross_split_rule": "same category+basename in short & long: keep short copy, reject long copy",
        },
        "transcript_files_found": sum(1 for g in groups if g.transcript_path is not None),
        "groups_found": len(groups),
        "groups_without_transcript": [
            {"group": m["group"], "audio_files": orphan_by_group.get(m["group"], 0),
             "hours": round(orphan_hours_by_group.get(m["group"], 0.0) / 3600.0, 3)}
            for m in sorted(missing_transcript_groups, key=lambda x: x["group"])
        ],
        "rows_total": rows_total,
        "bad_json_lines": len(bad_json_lines),
        "bad_json_line_examples": bad_json_lines[:20],
        "unique_clip_keys": len(by_clip),
        "duplicate_rows_rejected": dup_rows_rejected,
        "duplicate_clips": dup_clip_count,
        "duplicate_clips_text_conflict": dup_conflict_clips,
        "cross_split_duplicates": len(cross_split_losers),
        "cross_split_duplicate_clips": sorted(x.clip for x in cross_split_losers.values()),
        "accepted_clips": len(manifest),
        "accepted_hours": round(acc_hours, 3),
        "accepted_by_split": by_split,
        "accepted_by_category": by_cat,
        "accepted_by_split_category": by_split_cat,
        "speakers_accepted": len(spk_clips),
        "speaker_clip_counts": {
            "speakers_with_1_clip": sum(1 for v in spk_clips.values() if v == 1),
            "speakers_with_le_3_clips": sum(1 for v in spk_clips.values() if v <= 3),
            "max_clips_for_one_speaker": max(spk_clips.values()) if spk_clips else 0,
            "top10_speaker_share_of_hours": round(top10_hours / acc_hours, 4) if acc_hours else 0.0,
        },
        "accepted_duration_s": {
            "min": durs[0] if durs else None, "p25": _q(0.25), "median": _q(0.5),
            "p75": _q(0.75), "p95": _q(0.95), "max": durs[-1] if durs else None,
            "mean": round(sum(durs) / len(durs), 3) if durs else None,
            "clips_lt_1s": sum(1 for d in durs if d < 1.0),
        },
        "rejects": {
            "total_records": len(rejects),
            "clip_rejects": len(rejects) - len(dup_rejects),
            "duplicate_row_rejects": len(dup_rejects),
            "by_reason": {k: {"clips": v, "hours": round(reject_hours[k] / 3600.0, 3)}
                          for k, v in sorted(reject_stats.items(), key=lambda kv: (-kv[1], kv[0]))},
            "by_reason_any": {k: {"clips": v, "hours": round(reject_any_hours[k] / 3600.0, 3)}
                              for k, v in sorted(reject_any.items(), key=lambda kv: (-kv[1], kv[0]))},
        },
        "soft_flags_accepted": {k: {"clips": v, "hours": round(flag_hours[k] / 3600.0, 3)}
                                for k, v in sorted(flag_counts.items(), key=lambda kv: (-kv[1], kv[0]))},
        "duration_metadata_audit": {
            "reported_le_max_but_measured_over": metadata_danger,
            "reported_gt_max_but_measured_ok": metadata_overdrop,
            "accepted_with_reported_duration_mismatch": flag_counts.get("reported_duration_mismatch", 0),
        },
        "audio_on_disk": {
            "files": audio_files_on_disk,
            "hours_measured": round(audio_hours_on_disk / 3600.0, 3),
            "files_with_transcript_row": audio_files_on_disk - len(orphans),
            "files_without_transcript_row": len(orphans),
            "hours_without_transcript_row": round(orphan_hours, 3),
            "orphans_by_group": {k: {"clips": orphan_by_group[k],
                                     "hours": round(orphan_hours_by_group[k] / 3600.0, 3)}
                                 for k in sorted(orphan_by_group)},
        },
        "groups": groups_meta,
    }

    return {"manifest": manifest, "rejects": rejects, "orphans": orphans,
            "bad_json_lines": bad_json_lines, "stats": stats, "groups": groups}


# --------------------------------------------------------------------------- #
# Snapshot reconciliation
# --------------------------------------------------------------------------- #
def check_against_snapshot(stats: dict, snapshot: dict) -> dict:
    """Compare run stats with the checked-in repo_snapshot.json expectations."""
    exp = snapshot.get("expected_after_hard_gates", {})
    measured = snapshot.get("measured", {})
    checks: List[dict] = []

    def add(name: str, expected: Any, actual: Any) -> None:
        ok = expected == actual
        checks.append({"name": name, "expected": expected, "actual": actual, "ok": ok})

    add("audio_on_disk.files", measured.get("audio_files_total"), stats["audio_on_disk"]["files"])
    add("transcript_files_found", measured.get("transcript_files"), stats["transcript_files_found"])
    add("rows_total", measured.get("transcript_rows"), stats["rows_total"])
    add("bad_json_lines", measured.get("bad_json_lines"), stats["bad_json_lines"])
    add("unique_clip_keys", measured.get("unique_clip_keys"), stats["unique_clip_keys"])
    add("duplicate_clips", measured.get("duplicate_clips"), stats["duplicate_clips"])
    add("accepted_clips", exp.get("accepted_clips"), stats["accepted_clips"])
    add("speakers_accepted", exp.get("speakers_accepted"), stats["speakers_accepted"])
    add("accepted_hours", exp.get("accepted_hours"), stats["accepted_hours"])
    add("audio_on_disk.files_without_transcript_row",
        measured.get("audio_files_without_transcript"), stats["audio_on_disk"]["files_without_transcript_row"])
    for sp, v in (exp.get("by_split") or {}).items():
        got = stats["accepted_by_split"].get(sp, {})
        add(f"by_split.{sp}.clips", v.get("clips"), got.get("clips"))
        add(f"by_split.{sp}.hours", v.get("hours"), got.get("hours"))
    for reason, v in (exp.get("rejects_by_reason") or {}).items():
        got = stats["rejects"]["by_reason"].get(reason, {}).get("clips")
        add(f"rejects.{reason}.clips", v.get("clips", v) if isinstance(v, dict) else v, got)
    for reason, v in (exp.get("rejects_by_reason_any") or {}).items():
        got = stats["rejects"]["by_reason_any"].get(reason, {}).get("clips")
        add(f"rejects_any.{reason}.clips", v.get("clips", v) if isinstance(v, dict) else v, got)
    for cat, v in (exp.get("by_category") or {}).items():
        got = stats["accepted_by_category"].get(cat, {})
        add(f"by_category.{cat}.clips", v.get("clips"), got.get("clips"))
        add(f"by_category.{cat}.hours", v.get("hours"), got.get("hours"))
        add(f"by_category.{cat}.speakers", v.get("speakers"), got.get("speakers"))
    for flag, v in (exp.get("soft_flags_accepted") or {}).items():
        got = stats["soft_flags_accepted"].get(flag, {}).get("clips")
        add(f"soft_flags.{flag}.clips", v.get("clips", v) if isinstance(v, dict) else v, got)
    failed = [c for c in checks if not c["ok"]]
    return {"snapshot_date": snapshot.get("snapshot_date"),
            "checked": len(checks), "failed": len(failed), "ok": not failed,
            "failures": failed, "checks": checks}


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
def _atomic_write(path: str, writer: Callable[[Any], None], mode: str = "w") -> None:
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=d)
    try:
        with os.fdopen(fd, mode, encoding="utf-8", newline="\n") as fh:
            writer(fh)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _write_jsonl(path: str, rows: Sequence[dict]) -> None:
    def w(fh):
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    _atomic_write(path, w)


def _write_json(path: str, obj: dict) -> None:
    _atomic_write(path, lambda fh: fh.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n"))


def run(args: argparse.Namespace) -> dict:
    root = locate_us_std_root(args.root)
    ingest_date = args.date or _dt.date.today().isoformat()
    snapshot = None
    snap_path = args.snapshot
    if snap_path is None:
        cand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo_snapshot.json")
        if os.path.isfile(cand):
            snap_path = cand
    if snap_path and os.path.isfile(snap_path):
        with open(snap_path, encoding="utf-8") as fh:
            snapshot = json.load(fh)
    revision, rev_src = detect_revision(root, snapshot, args.revision)
    groups = discover_groups(root)
    res = parse_groups(
        groups, root, revision=revision, ingest_date=ingest_date,
        max_dur=args.max_dur, min_dur=args.min_dur, conf_low=args.conf_low,
        dur_mismatch_tol=args.dur_mismatch_tol, exclude_flags=args.exclude_flags or (),
        limit_rows=args.limit_rows,
    )
    stats = res["stats"]
    stats["source_revision_detected_from"] = rev_src
    stats["snapshot_file"] = os.path.basename(snap_path) if snap_path and os.path.isfile(snap_path) else None
    if snapshot is not None and not args.no_snapshot_check and args.limit_rows is None and not args.exclude_flags:
        stats["snapshot_check"] = check_against_snapshot(stats, snapshot)

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    paths = {
        "manifest": os.path.join(out_dir, "us_std_manifest.jsonl"),
        "rejects": os.path.join(out_dir, "us_std_rejects.jsonl"),
        "orphans": os.path.join(out_dir, "us_std_audio_orphans.jsonl"),
        "stats": os.path.join(out_dir, "us_std_stats.json"),
    }
    _write_jsonl(paths["manifest"], res["manifest"])
    _write_jsonl(paths["rejects"], res["rejects"])
    _write_jsonl(paths["orphans"], res["orphans"])
    _write_json(paths["stats"], stats)
    stats["_output_paths"] = paths
    return res


def _print_summary(stats: dict, paths: Dict[str, str]) -> None:
    # ASCII-only on purpose: never dump Urdu text to a cp1252 console.
    print("== US-Std ingest summary ==")
    print(f"root:                 {stats['root']}")
    print(f"revision:             {stats['source_revision']} ({stats.get('source_revision_detected_from')})")
    print(f"transcript files:     {stats['transcript_files_found']} / {stats['groups_found']} groups")
    print(f"rows parsed:          {stats['rows_total']}  (bad json lines: {stats['bad_json_lines']})")
    print(f"unique clips:         {stats['unique_clip_keys']}  (duplicate rows dropped: {stats['duplicate_rows_rejected']})")
    print(f"audio on disk:        {stats['audio_on_disk']['files']} files, {stats['audio_on_disk']['hours_measured']:.2f} h measured")
    print(f"audio w/o transcript: {stats['audio_on_disk']['files_without_transcript_row']} files, "
          f"{stats['audio_on_disk']['hours_without_transcript_row']:.2f} h")
    print(f"ACCEPTED:             {stats['accepted_clips']} clips, {stats['accepted_hours']:.2f} h, "
          f"{stats['speakers_accepted']} speakers")
    for sp, v in stats["accepted_by_split"].items():
        print(f"   {sp:5s}: {v['clips']} clips, {v['hours']:.2f} h, {v['speakers']} speakers")
    print("rejects (primary reason):")
    for k, v in stats["rejects"]["by_reason"].items():
        print(f"   {k:30s} {v['clips']:5d} clips  {v['hours']:6.2f} h")
    print("soft flags on accepted clips:")
    for k, v in stats["soft_flags_accepted"].items():
        print(f"   {k:30s} {v['clips']:5d} clips  {v['hours']:6.2f} h")
    dm = stats["duration_metadata_audit"]
    print(f"metadata audit: reported<=28s but measured>28s: {dm['reported_le_max_but_measured_over']}; "
          f"reported>28s but measured<=28s: {dm['reported_gt_max_but_measured_ok']}")
    sc = stats.get("snapshot_check")
    if sc:
        print(f"snapshot check: {'PASS' if sc['ok'] else 'FAIL'} ({sc['checked'] - sc['failed']}/{sc['checked']})")
        for f in sc["failures"][:10]:
            print(f"   MISMATCH {f['name']}: expected {f['expected']!r}, got {f['actual']!r}")
    print("outputs:")
    for k, p in paths.items():
        print(f"   {k:9s} {p}")


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Parse ASLP-lab/UrduSpeech corpus/US-Std into a clean manifest JSONL.")
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help=f"UrduSpeech repo root or US-Std folder (default: {DEFAULT_ROOT})")
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR,
                    help=f"output directory on Colab (default: {DEFAULT_OUT_DIR})")
    ap.add_argument("--max-dur", type=float, default=DEFAULT_MAX_DUR, help="hard cap in seconds, measured (default 28.0)")
    ap.add_argument("--min-dur", type=float, default=DEFAULT_MIN_DUR, help="drop clips shorter than this (default 0.30)")
    ap.add_argument("--conf-low", type=float, default=DEFAULT_CONF_LOW, help="low_confidence flag threshold (default 0.90)")
    ap.add_argument("--dur-mismatch-tol", type=float, default=DEFAULT_DUR_MISMATCH_TOL,
                    help="flag when |reported - measured| exceeds this (default 0.75 s)")
    ap.add_argument("--exclude-flags", nargs="*", default=[], metavar="FLAG",
                    help="also reject accepted clips carrying any of these soft flags (e.g. dup_text_conflict low_confidence)")
    ap.add_argument("--revision", default=None, help="override source revision (HF commit sha)")
    ap.add_argument("--date", default=None, help="ingest_date stamped on rows (default: today)")
    ap.add_argument("--snapshot", default=None, help="path to repo_snapshot.json (default: next to script)")
    ap.add_argument("--no-snapshot-check", action="store_true", help="skip reconciliation against repo_snapshot.json")
    ap.add_argument("--limit-rows", type=int, default=None, help="debug: stop after N transcript rows")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout summary")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    res = run(args)
    if not args.quiet:
        _print_summary(res["stats"], res["stats"]["_output_paths"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
