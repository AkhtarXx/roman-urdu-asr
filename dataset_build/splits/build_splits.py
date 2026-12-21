#!/usr/bin/env python3
"""WP-SPLIT: leakage-proof split builder for the Pakistani Roman-Urdu ASR dataset.

Reads a verified manifest, WP-AUDIO near-duplicate pairs, and a speaker map.
Builds a union-find graph over speaker, exact-text, normalized 13-word shingle,
MinHash/LSH near-duplicate, and audio edges. Whole connected components are
assigned to train/dev/test_pool. FLEURS official test is locked separately.

No network access, no downloads, no external Python packages (stdlib only).
Outputs are deterministic for fixed inputs + config: no wall-clock timestamps.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

BUILDER_VERSION = "1.0.0"
FREEZE_FORMAT = "romanurdu-split-freeze-v1"
RELEASE_FREEZE_FORMAT = "split_freeze:v1"
REPORT_FORMAT = "romanurdu-split-report-v1"
# Quota strata (internal + report). Release `domain` uses SCHEMA_DOMAINS.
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
SPLIT_FILES = (
    "train.jsonl",
    "dev.jsonl",
    "test_pool.jsonl",
    "external_fleurs_test.jsonl",
    "leakage_report.md",
)
FROZEN_FILES = SPLIT_FILES  # freeze.sha256 itself is not self-hashed

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

DEFAULT_SOURCE_ALIASES: Dict[str, str] = {
    # UrduSpeech US-CS
    "us_cs": "us_cs",
    "us-cs": "us_cs",
    "urdu_speech_us_cs": "us_cs",
    "urduspeech_us_cs": "us_cs",
    "urduspeech_corpus_us_cs": "us_cs",
    "urdu_speech_corpus_us_cs": "us_cs",
    # UrduSpeech US-Std
    "us_std": "us_std",
    "us-std": "us_std",
    "urdu_speech_us_std": "us_std",
    "urduspeech_us_std": "us_std",
    "urduspeech_corpus_us_std": "us_std",
    # UrduSpeech US-EngPk
    "us_engpk": "us_engpk",
    "us-engpk": "us_engpk",
    "us_eng_pk": "us_engpk",
    "urdu_speech_us_engpk": "us_engpk",
    "urduspeech_us_engpk": "us_engpk",
    # Azizkhan22/roman-urdu-cs-asr
    "azizkhan": "azizkhan",
    "azizkhan22": "azizkhan",
    "azizkhan22_roman_urdu_cs_asr": "azizkhan",
    "roman_urdu_cs_asr": "azizkhan",
    # google/fleurs ur_pk
    "fleurs": "fleurs",
    "google_fleurs": "fleurs",
    "fleurs_ur_pk": "fleurs",
    "google_fleurs_ur_pk": "fleurs",
    # Mozilla Common Voice (phase 2; accepted if present in a future manifest)
    "common_voice": "common_voice",
    "common_voice_ur": "common_voice",
    "mozilla_common_voice": "common_voice",
    "cv_ur": "common_voice",
}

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
    "source_namespace_aliases": DEFAULT_SOURCE_ALIASES,
}

# ---------------------------------------------------------------------------
# Errors and small utilities
# ---------------------------------------------------------------------------


class SplitError(Exception):
    """Expected, user-actionable failure (exit code 2)."""


class ValidationError(SplitError):
    pass


class ConstraintError(SplitError):
    pass


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def read_text_utf8(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise ValidationError(f"input file not found: {path}") from exc
    except UnicodeDecodeError as exc:
        raise ValidationError(f"input is not valid UTF-8: {path}: {exc}") from exc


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
                raise ValidationError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValidationError(f"{path}:{lineno}: expected a JSON object")
            rows.append((lineno, obj))
    return rows


def write_text_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def write_jsonl_atomic(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
            f.write("\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Config validation
# ---------------------------------------------------------------------------


def validate_config(cfg: Dict[str, Any]) -> None:
    try:
        frac = cfg["target_fractions"]
        if abs(sum(float(frac[k]) for k in ("train", "dev", "test_pool")) - 1.0) > 1e-6:
            raise ValidationError("target_fractions must sum to 1.0")
        if not (0 < float(frac["dev"]) < 1 and 0 < float(frac["test_pool"]) < 1):
            raise ValidationError("dev/test_pool target fractions must be in (0, 1)")
        quotas = cfg["domain_quotas"]
        if set(quotas.keys()) != set(DOMAINS):
            raise ValidationError(f"domain_quotas must have exactly keys {DOMAINS}")
        if abs(sum(float(quotas[d]) for d in DOMAINS) - 1.0) > 1e-6:
            raise ValidationError("domain_quotas must sum to 1.0")
        if any(float(quotas[d]) < 0 for d in DOMAINS):
            raise ValidationError("domain_quotas must be non-negative")
        content = cfg["content"]
        if int(content["shingle_words"]) != 13:
            raise ValidationError("content.shingle_words is fixed at 13 by the WP-SPLIT spec")
        if int(content["minhash_bands"]) * int(content["minhash_rows_per_band"]) != int(content["minhash_num_perm"]):
            raise ValidationError("minhash_bands * minhash_rows_per_band must equal minhash_num_perm")
        if int(content["minhash_num_perm"]) <= 0 or int(content["minhash_bands"]) <= 0:
            raise ValidationError("MinHash parameters must be positive")
        if not (0.0 < float(content["near_dup_jaccard"]) <= 1.0):
            raise ValidationError("content.near_dup_jaccard must be in (0, 1]")
        if not (0.0 < float(content["short_text_edit_similarity"]) <= 1.0):
            raise ValidationError("content.short_text_edit_similarity must be in (0, 1]")
        if int(content["short_text_min_tokens"]) < 1 or int(content["short_text_min_tokens"]) >= int(content["shingle_words"]):
            raise ValidationError("content.short_text_min_tokens must be in [1, shingle_words)")
        if int(cfg["max_clips_per_speaker_test"]) < 1 or int(cfg["max_clips_per_speaker_dev"]) < 1:
            raise ValidationError("max clips per speaker caps must be >= 1")
        if not (0.0 < float(cfg["max_test_category_clip_share"]) <= 1.0):
            raise ValidationError("max_test_category_clip_share must be in (0, 1]")
        if int(cfg["min_dev_speakers"]) < 0 or int(cfg["min_dev_clips"]) < 0:
            raise ValidationError("min_dev_speakers/min_dev_clips must be non-negative")
        if not (0.0 < float(cfg["max_speaker_hours_share_test"]) <= 1.0):
            raise ValidationError("max_speaker_hours_share_test must be in (0, 1]")
        if not (0.0 < float(cfg["max_speaker_hours_share_dev"]) <= 1.0):
            raise ValidationError("max_speaker_hours_share_dev must be in (0, 1]")
        if float(cfg["fraction_tolerance_abs"]) < 0 or float(cfg["domain_quota_tolerance"]) < 0 or float(cfg["dev_domain_quota_tolerance"]) < 0:
            raise ValidationError("tolerances must be non-negative")
        di = cfg["domain_inference"]
        if not (0.0 <= float(di["cs_min_ratio"]) <= float(di["english_heavy_min_ratio"]) <= 1.0):
            raise ValidationError("domain_inference thresholds must satisfy 0 <= cs_min_ratio <= english_heavy_min_ratio <= 1")
        if float(cfg["train_share_floor"]) > float(cfg["train_share_ceiling"]):
            raise ValidationError("train_share_floor > train_share_ceiling")
        if float(cfg["min_test_hours"]) <= 0 or float(cfg["max_test_hours"]) <= 0:
            raise ValidationError("min_test_hours/max_test_hours must be positive")
        if int(cfg["min_test_speakers"]) < 0 or int(cfg["min_test_clips"]) < 0:
            raise ValidationError("min_test_speakers/min_test_clips must be non-negative")
        if not isinstance(cfg["source_namespace_aliases"], dict) or not cfg["source_namespace_aliases"]:
            raise ValidationError("source_namespace_aliases must be a non-empty object")
    except KeyError as exc:
        raise ValidationError(f"missing config key: {exc}") from exc
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"invalid config value: {exc}") from exc


def load_config(path: Optional[Path], overrides: Dict[str, Any]) -> Dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path is not None:
        try:
            user = json.loads(read_text_utf8(path))
        except json.JSONDecodeError as exc:
            raise ValidationError(f"invalid config JSON {path}: {exc}") from exc
        if not isinstance(user, dict):
            raise ValidationError("config file must contain a JSON object")
        cfg = deep_merge(cfg, user)
    for dotted, value in overrides.items():
        if value is None:
            continue
        cur = cfg
        parts = dotted.split(".")
        for p in parts[:-1]:
            if p not in cur or not isinstance(cur[p], dict):
                raise ValidationError(f"unknown config path: {dotted}")
            cur = cur[p]
        if parts[-1] not in cur:
            raise ValidationError(f"unknown config path: {dotted}")
        cur[parts[-1]] = value
    validate_config(cfg)
    return cfg


# ---------------------------------------------------------------------------
# Namespace / speaker normalization
# ---------------------------------------------------------------------------


def _norm_ns_token(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s)).strip().casefold()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def build_ns_alias_map(aliases: Dict[str, Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in aliases.items():
        kn = _norm_ns_token(k)
        vn = _norm_ns_token(v)
        if not kn or not vn:
            raise ValidationError("empty source namespace alias key/value")
        if kn in out and out[kn] != vn:
            raise ValidationError(f"conflicting source namespace alias for {k!r}: {out[kn]} vs {vn}")
        out[kn] = vn
    return out


def canonical_namespace(name: Any, alias_map: Dict[str, str]) -> str:
    key = _norm_ns_token(str(name))
    if not key:
        raise ValidationError("empty source dataset / namespace")
    return alias_map.get(key, key)


_CATEGORY_ALIASES = {
    "INTERVIEWS": "INTERVIEW",
    "INTERVIEW": "INTERVIEW",
    "COMEDY_SHOWS": "COMEDY_SHOW",
    "COMEDY_SHOW": "COMEDY_SHOW",
    "FILMS": "FILM",
    "FILM": "FILM",
    "DRAMAS": "DRAMA",
    "DRAMA": "DRAMA",
    "NEWS": "NEWS",
    "SPEECHES": "SPEECH",
    "SPEECH": "SPEECH",
}


def _norm_member(s: Any) -> str:
    """WP-SPEC speaker key normalization: uppercase, strip zero padding, normalize category aliases."""
    s = unicodedata.normalize("NFKC", str(s))
    s = s.replace("\u200b", "").replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = s.strip().upper()
    # Category aliases: e.g. INTERVIEWS/SPEAKER_0001 -> INTERVIEW/SPEAKER_1.
    parts = s.split("/")
    parts = [_CATEGORY_ALIASES.get(p.strip(), p.strip()) for p in parts]
    s = "/".join(parts)
    # Strip leading zeros at the start of numeric runs (SPEAKER_0001 -> SPEAKER_1; 000 -> 0).
    # Digits inside/at the end of a number are preserved (100 stays 100).
    s = re.sub(r"(?<![0-9])0+([0-9]+)", r"\1", s)
    # Release speaker_id pattern allows only [A-Za-z0-9_.-] in the member part.
    s = re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("_")
    if len(s) > 64:
        # Keep release IDs within schema maxLength 64 while remaining deterministic.
        digest = sha256_bytes(s.encode("utf-8"))[:12]
        s = s[: 64 - 1 - len(digest)] + "_" + digest
    return s


def extract_speaker_category(row: Dict[str, Any], raw_speaker: str, original_speaker_id: str) -> Optional[str]:
    """Best-effort speaker category for the WP-SPEC <=35% test-clip category cap.

    Uses explicit speaker_category/category if present, else the prefix before '/' in
    original_speaker_id or raw speaker (e.g. COMEDY_SHOW/SPEAKER_0001 -> COMEDY_SHOW).
    Returns None when no category is encoded (cap is then not applicable).
    """
    raw = row.get("speaker_category") or row.get("category")
    if raw is None or str(raw).strip() == "":
        raw = None
        for cand in (original_speaker_id, raw_speaker):
            if cand and "/" in cand:
                prefix = cand.split("/", 1)[0].strip()
                if prefix and not prefix.upper().startswith("SPEAKER"):
                    raw = prefix
                    break
    if raw is None or str(raw).strip() == "":
        return None
    s = unicodedata.normalize("NFKC", str(raw)).strip().upper()
    s = _CATEGORY_ALIASES.get(s, s)
    s = re.sub(r"[^A-Z0-9_.-]+", "_", s).strip("_")
    return s or None


def make_namespaced_speaker(raw_speaker: Any, source_ns: Optional[str], alias_map: Dict[str, str]) -> str:
    s = unicodedata.normalize("NFKC", str(raw_speaker)).strip()
    if not s:
        raise ValidationError("empty speaker id")
    if ":" in s:
        ns_part, member_part = s.split(":", 1)
        ns = canonical_namespace(ns_part, alias_map)
    else:
        if not source_ns:
            raise ValidationError(f"speaker id {raw_speaker!r} has no namespace and no source_dataset was supplied")
        ns = source_ns
        member_part = s
    member = _norm_member(member_part)
    if not member:
        raise ValidationError(f"speaker id {raw_speaker!r} has an empty member part")
    return f"{ns}:{member}"


def normalize_canonical_speaker(target: Any, alias_map: Dict[str, str]) -> str:
    s = unicodedata.normalize("NFKC", str(target)).strip()
    if not s:
        raise ValidationError("empty canonical speaker id")
    if ":" in s:
        ns_part, member_part = s.split(":", 1)
        ns = canonical_namespace(ns_part, alias_map)
        member = _norm_member(member_part)
        if not member:
            raise ValidationError(f"empty canonical speaker member in {target!r}")
        return f"{ns}:{member}"
    # Canonical speaker IDs are always namespaced for the release schema.
    member = _norm_member(s)
    if not member:
        raise ValidationError(f"empty canonical speaker id {target!r}")
    return f"global:{member}"


class SpeakerResolver:
    """Union-find over speaker aliases from the optional speaker map."""

    def __init__(self) -> None:
        self.parent: Dict[str, str] = {}
        self.size: Dict[str, int] = {}
        self.aliases: Set[str] = set()
        self.targets: Set[str] = set()
        self.label_by_root: Dict[str, str] = {}
        self.members_by_root: Dict[str, List[str]] = {}
        self.mapping_count = 0

    def _add(self, x: str) -> None:
        if x not in self.parent:
            self.parent[x] = x
            self.size[x] = 1

    def find(self, x: str) -> str:
        self._add(x)
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != x:
            nxt = self.parent[x]
            self.parent[x] = root
            x = nxt
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.size[ra] < self.size[rb] or (self.size[ra] == self.size[rb] and ra > rb):
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]

    def add_mapping(self, alias: str, target: str) -> None:
        self._add(alias)
        self._add(target)
        self.aliases.add(alias)
        self.targets.add(target)
        self.union(alias, target)
        self.mapping_count += 1

    def finalize(self) -> None:
        groups: Dict[str, List[str]] = defaultdict(list)
        for node in sorted(self.parent):
            groups[self.find(node)].append(node)
        self.label_by_root = {}
        self.members_by_root = {}
        for root, nodes in groups.items():
            nodes_sorted = sorted(nodes)
            self.members_by_root[root] = nodes_sorted
            final_targets = sorted(n for n in nodes if n in self.targets and n not in self.aliases)
            if final_targets:
                label = final_targets[0]
            else:
                targets = sorted(n for n in nodes if n in self.targets)
                label = targets[0] if targets else nodes_sorted[0]
            self.label_by_root[root] = label

    def canonical(self, namespaced: str) -> str:
        if namespaced in self.parent:
            return self.label_by_root[self.find(namespaced)]
        return namespaced

    def component_id(self, namespaced: str) -> str:
        """Stable speaker-component ID (sp_<12hex>) for the alias group containing namespaced."""
        if namespaced in self.parent:
            root = self.find(namespaced)
            members = self.members_by_root.get(root, [namespaced])
        else:
            members = [namespaced]
        return "sp_" + sha256_bytes("\n".join(sorted(members)).encode("utf-8"))[:12]


def _first_present(obj: Dict[str, Any], keys: Sequence[str]) -> Any:
    for k in keys:
        if k in obj and obj[k] is not None and obj[k] != "":
            return obj[k]
    return None


def load_speaker_map(path: Path, alias_map: Dict[str, str]) -> SpeakerResolver:
    resolver = SpeakerResolver()
    text = read_text_utf8(path).strip()
    if not text:
        resolver.finalize()
        return resolver

    entries: List[Tuple[str, str]] = []
    suffix = path.suffix.lower()
    try:
        if suffix == ".json":
            data = json.loads(text)
            _collect_speaker_entries(data, alias_map, entries, default_source=None)
        else:
            lines = [ln for ln in text.splitlines() if ln.strip()]
            if lines and lines[0].lstrip().startswith(("{", "[")):
                for lineno, line in enumerate(lines, 1):
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ValidationError(f"{path}: JSONL line {lineno}: {exc}") from exc
                    _collect_speaker_entries(obj, alias_map, entries, default_source=None)
            else:
                delim = "\t" if "\t" in lines[0] else ","
                reader = csv.DictReader(io.StringIO(text), delimiter=delim)
                for row in reader:
                    if not any((v or "").strip() for v in row.values()):
                        continue
                    _collect_speaker_entries(dict(row), alias_map, entries, default_source=None)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"invalid speaker map {path}: {exc}") from exc

    for alias, target in entries:
        resolver.add_mapping(alias, target)
    resolver.finalize()
    return resolver


def _collect_speaker_entries(
    obj: Any,
    alias_map: Dict[str, str],
    entries: List[Tuple[str, str]],
    default_source: Optional[str],
) -> None:
    if isinstance(obj, list):
        for item in obj:
            _collect_speaker_entries(item, alias_map, entries, default_source)
        return
    if not isinstance(obj, dict):
        raise ValidationError("speaker map entries must be JSON objects")

    # Cluster form: {"canonical_speaker_id": "...", "members": [...]}
    if isinstance(obj.get("members"), list):
        canon_raw = _first_present(obj, ("canonical_speaker_id", "canonical", "target", "to"))
        if canon_raw is None:
            raise ValidationError("speaker map cluster missing canonical_speaker_id")
        canon = normalize_canonical_speaker(canon_raw, alias_map)
        src_default = obj.get("source_dataset", default_source)
        for m in obj["members"]:
            if isinstance(m, dict):
                raw = _first_present(m, ("speaker_id", "original_speaker_id", "member", "id", "alias"))
                if raw is None:
                    raise ValidationError("speaker map cluster member missing speaker id")
                msrc = m.get("source_dataset", src_default)
            else:
                raw = m
                msrc = src_default
            ns_src = canonical_namespace(msrc, alias_map) if msrc not in (None, "") else None
            entries.append((make_namespaced_speaker(raw, ns_src, alias_map), canon))
        return

    # Container form with aliases/map/speaker_map/mapping objects.
    container_found = False
    src = obj.get("source_dataset", default_source)
    for key in ("aliases", "map", "speaker_map", "mapping"):
        val = obj.get(key)
        if isinstance(val, dict):
            container_found = True
            for k, v in val.items():
                _collect_mapping_pair(k, v, src, alias_map, entries)
    if container_found:
        return

    # Single row form.
    raw = _first_present(obj, ("speaker_id", "original_speaker_id", "member", "alias", "from", "source_speaker_id"))
    if raw is not None:
        canon_raw = _first_present(obj, ("canonical_speaker_id", "canonical", "target", "to", "canonical_id"))
        if canon_raw is None:
            raise ValidationError("speaker map row missing canonical_speaker_id")
        ns_src = canonical_namespace(src, alias_map) if src not in (None, "") else None
        entries.append(
            (
                make_namespaced_speaker(raw, ns_src, alias_map),
                normalize_canonical_speaker(canon_raw, alias_map),
            )
        )
        return

    # Flat mapping object (ignore obvious metadata keys).
    meta_keys = {"format", "version", "description", "notes", "metadata", "schema_version"}
    flat = {k: v for k, v in obj.items() if k not in meta_keys and not str(k).startswith("_")}
    if not flat:
        return
    for k, v in flat.items():
        _collect_mapping_pair(k, v, src, alias_map, entries)


def _collect_mapping_pair(
    raw_key: Any,
    value: Any,
    default_source: Optional[str],
    alias_map: Dict[str, str],
    entries: List[Tuple[str, str]],
) -> None:
    if isinstance(value, list):
        # {"canonical": ["alias1", "alias2"]}
        canon = normalize_canonical_speaker(raw_key, alias_map)
        for m in value:
            _collect_mapping_pair(m, canon, default_source, alias_map, entries)
        return
    if isinstance(value, dict):
        canon_raw = _first_present(value, ("canonical_speaker_id", "canonical", "target", "to", "canonical_id"))
        if canon_raw is None:
            raise ValidationError(f"speaker map value for {raw_key!r} missing canonical_speaker_id")
        src = value.get("source_dataset", default_source)
        canon = normalize_canonical_speaker(canon_raw, alias_map)
    else:
        src = default_source
        canon = normalize_canonical_speaker(value, alias_map)
    ns_src = canonical_namespace(src, alias_map) if src not in (None, "") else None
    entries.append((make_namespaced_speaker(raw_key, ns_src, alias_map), canon))


# ---------------------------------------------------------------------------
# Transcript normalization and phonetic shingles
# ---------------------------------------------------------------------------

_APOSTROPHE_TRANS = str.maketrans(
    {
        "\u2019": "'",
        "\u2018": "'",
        "\u02bc": "'",
        "\u201b": "'",
        "\u2032": "'",
        "\u00b4": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": " ",
        "\u2014": " ",
        "\u2212": " ",
        "\u00a0": " ",
        "\u200b": "",
        "\u200c": "",
        "\u200d": "",
        "\ufeff": "",
    }
)
_DIGIT_TRANS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_ARABIC_SCRIPT_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_NON_ASCII_LETTER_RE = re.compile(r"[^\W\d_a-z]", re.UNICODE)

# High-frequency Roman-Urdu spelling variants. Maps variant -> canonical spelling.
# Only spelling/phonetic variants belong here, never translations or distinct words
# (e.g. "kiya" = did and "kya" = what are deliberately not merged).
WORD_VARIANTS: Dict[str, str] = {
    # function words / copulas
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
    "karna": "karna", "karnaa": "karna", "krna": "karna", "karna": "karna",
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
    "alaikum": "alaikum", "alaykum": "alaikum", "alaikom": "alaikum", "alaikum": "alaikum",
    # common English-loan spellings in Roman Urdu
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

# Ordered digraph/letter substitutions. Placeholders are uppercase letters that
# are lowercased after single-letter substitutions so they are not remapped.
_PHONETIC_REPLACEMENTS: List[Tuple[str, str]] = [
    ("chh", "C"),
    ("ch", "C"),
    ("sh", "S"),
    ("kh", "K"),
    ("gh", "G"),
    ("ph", "F"),
    ("th", "T"),
    ("dh", "D"),
    ("jh", "J"),
    ("zh", "Z"),
    ("bh", "B"),
    ("rh", "R"),
    ("lh", "L"),
    ("nh", "N"),
]
_VOWEL_SEQ_REPLACEMENTS: List[Tuple[str, str]] = [
    ("aa", "a"),
    ("ee", "i"),
    ("ii", "i"),
    ("oo", "u"),
    ("uu", "u"),
    ("ai", "e"),
    ("ay", "e"),
    ("au", "o"),
    ("aw", "o"),
    ("ei", "e"),
    ("ey", "e"),
    ("ou", "o"),
    ("ow", "o"),
    ("ie", "i"),
]


def normalize_transcript(text: Any) -> Tuple[str, str, List[str]]:
    """Return (clean_text, exact_key, tokens) using the WP-SPEC norm-v1.0 output alphabet.

    clean_text: lowercase ASCII, digits, and dots inside decimal numbers; apostrophes are
                joined into the token (it's -> its); no other punctuation; single spaces.
                Pattern: ^(?:[a-z0-9.]+(?: [a-z0-9.]+)*)?$ (schema normalized_transcript).
    exact_key:  same as clean_text (apostrophes already removed).
    tokens:     clean_text.split().
    Raises ValidationError for empty, non-Latin, or letter-less text.
    """
    if not isinstance(text, str):
        raise ValidationError("transcript is not a string")
    s = unicodedata.normalize("NFKC", text).translate(_DIGIT_TRANS).translate(_APOSTROPHE_TRANS)
    if _ARABIC_SCRIPT_RE.search(s):
        raise ValidationError("transcript contains Arabic/Urdu script characters (non-Latin label)")
    s = s.casefold()
    if _NON_ASCII_LETTER_RE.search(s):
        bad = sorted(set(_NON_ASCII_LETTER_RE.findall(s)))[:5]
        raise ValidationError(f"transcript contains non-ASCII letters {bad!r}")
    s = s.replace("'", "")
    s = re.sub(r"[^a-z0-9.]+", " ", s)
    raw_tokens = s.split()
    tokens: List[str] = []
    for t in raw_tokens:
        t = t.strip(".")
        if not t:
            continue
        if not re.search(r"[a-z0-9]", t):
            continue
        # Collapse accidental repeated dots (e.g. "30..9" -> "30.9").
        t = re.sub(r"\.{2,}", ".", t)
        tokens.append(t)
    if not tokens:
        raise ValidationError("transcript has no alphanumeric tokens")
    clean = " ".join(tokens)
    if not re.search(r"[a-z]", clean):
        raise ValidationError("transcript has no Latin letters")
    return clean, clean, tokens


def phonetic_token(token: str) -> str:
    """Deterministic phonetic/spelling-variant key for one normalized token."""
    if re.fullmatch(r"[0-9.]+", token):
        return token
    tok = token.replace("'", "")
    if not tok:
        return tok
    tok = WORD_VARIANTS.get(tok, tok)
    if re.fullmatch(r"[0-9.]+", tok):
        return tok
    s = tok
    # digraphs -> placeholders
    for src, dst in _PHONETIC_REPLACEMENTS:
        s = s.replace(src, dst)
    # single-letter equivalences (lowercase input; placeholders are uppercase)
    s = s.replace("q", "k").replace("x", "ks").replace("c", "k").replace("w", "v")
    s = s.lower()
    # vowel-sequence normalizations
    for src, dst in _VOWEL_SEQ_REPLACEMENTS:
        s = s.replace(src, dst)
    # collapse repeated letters (never collapse digits: spk5 != spk55)
    s = re.sub(r"([a-z])\1+", r"\1", s)
    # Soundex-like skeleton: keep first character, drop short vowels afterwards.
    if len(s) > 1:
        s = s[0] + re.sub(r"[aeiou]", "", s[1:])
    return s or tok


def canonical_tokens(tokens: Sequence[str]) -> List[str]:
    return [phonetic_token(t) for t in tokens]


def content_shingles(tokens: Sequence[str], cfg: Dict[str, Any]) -> Set[Tuple[str, ...]]:
    """13-word shingles over canonical tokens; short utterances use a whole-utterance key."""
    k = int(cfg["content"]["shingle_words"])
    ct = canonical_tokens(tokens)
    if len(ct) >= k:
        return {tuple(ct[i : i + k]) for i in range(len(ct) - k + 1)}
    if cfg["content"]["short_text_fallback"] and ct:
        return {("__short__",) + tuple(ct)}
    return set()


def shingle_to_text(shingle: Tuple[str, ...]) -> str:
    if shingle and shingle[0] == "__short__":
        return "[short] " + " ".join(shingle[1:])
    return " ".join(shingle)


# ---------------------------------------------------------------------------
# MinHash / LSH (pure stdlib, deterministic)
# ---------------------------------------------------------------------------

_MINHASH_PRIME = (1 << 61) - 1
_MASK64 = (1 << 64) - 1


def _splitmix64(x: int) -> int:
    x = (x + 0x9E3779B97F4A7C15) & _MASK64
    z = x
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
    return (z ^ (z >> 31)) & _MASK64


def make_minhash_permutations(num_perm: int, seed: int) -> Tuple[List[int], List[int]]:
    a: List[int] = []
    b: List[int] = []
    base = (int(seed) & _MASK64) ^ 0xD1B54A32D192ED03
    for i in range(num_perm):
        av = (_splitmix64((base + 2 * i + 1) & _MASK64) % (_MINHASH_PRIME - 1)) + 1
        bv = _splitmix64((base + 2 * i + 2) & _MASK64) % _MINHASH_PRIME
        a.append(av)
        b.append(bv)
    return a, b


def shingle_base_hash(shingle: Tuple[str, ...]) -> int:
    payload = shingle_to_text(shingle).encode("utf-8")
    return int.from_bytes(hashlib.blake2b(payload, digest_size=8, person=b"ru-shing").digest(), "big")


def minhash_signature(
    shingles: Iterable[Tuple[str, ...]],
    a: Sequence[int],
    b: Sequence[int],
) -> Tuple[int, ...]:
    base_hashes = sorted({shingle_base_hash(sh) for sh in shingles})
    if not base_hashes:
        return tuple([0] * len(a))
    p = _MINHASH_PRIME
    sig: List[int] = []
    for ai, bi in zip(a, b):
        best: Optional[int] = None
        for x in base_hashes:
            v = (ai * x + bi) % p
            if best is None or v < best:
                best = v
        sig.append(best if best is not None else 0)
    return tuple(sig)


def jaccard(a: Set[Tuple[str, ...]], b: Set[Tuple[str, ...]]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / (len(a) + len(b) - inter)


# ---------------------------------------------------------------------------
# Union-find over clip ids
# ---------------------------------------------------------------------------


class ClipDSU:
    def __init__(self, items: Iterable[str]) -> None:
        self.parent: Dict[str, str] = {}
        self.size: Dict[str, int] = {}
        for x in items:
            self.parent[x] = x
            self.size[x] = 1

    def find(self, x: str) -> str:
        parent = self.parent
        root = x
        while parent[root] != root:
            root = parent[root]
        while parent[x] != x:
            nxt = parent[x]
            parent[x] = root
            x = nxt
        return root

    def union(self, a: str, b: str) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb] or (self.size[ra] == self.size[rb] and ra > rb):
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        return True


# ---------------------------------------------------------------------------
# Clip model, manifest validation, dedup, audio pairs
# ---------------------------------------------------------------------------


@dataclass
class Clip:
    row: Dict[str, Any]
    clip_id: str
    source_dataset: str
    source_ns: str
    source_split: str
    raw_speaker: str
    original_speaker_id: str
    namespaced_speaker: str
    speaker_id: str
    speaker_component_id: str
    exact_key: str
    clean_text: str
    tokens: List[str]
    shingles: Set[Tuple[str, ...]]
    domain: str          # release schema domain: code_switched | pure_urdu | pakistani_english
    quota_domain: str    # split quota stratum: cs | pure_urdu | english_heavy
    english_ratio: Optional[float]
    category: Optional[str]
    duration_sec: float
    hours: float
    label_tier: str
    is_fleurs_test: bool
    audio_component_id: str = ""
    signature: Optional[Tuple[int, ...]] = None


def normalize_domain(raw: Any) -> Optional[str]:
    """Return (schema_domain, quota_domain_hint) encoded as a tuple? No: return schema domain.

    Legacy/alias input values map to the release schema domain. Quota stratum is derived by
    quota_domain_for() using english_ratio (code_switched + ratio >= 0.50 -> english_heavy).
    """
    s = _norm_ns_token(str(raw))
    if s in {"cs", "code_switched", "codeswitched", "mixed", "urdu_english", "roman_urdu_cs", "code_switch"}:
        return "code_switched"
    if s in {"pure_urdu", "pureurdu", "urdu", "urdu_only", "std", "urdu_std", "pure"}:
        return "pure_urdu"
    if s in {"english_heavy", "englishheavy", "engpk", "english", "pakistani_english", "eng_pk", "eng"}:
        return "pakistani_english"
    return None


def quota_domain_for(schema_domain: str, english_ratio: Optional[float], cfg: Dict[str, Any], raw_domain: Any = None) -> str:
    """Map release domain + english_ratio to the 50/30/20 quota stratum."""
    if schema_domain == "pure_urdu":
        return "pure_urdu"
    if schema_domain == "pakistani_english":
        return "english_heavy"
    # code_switched: English-heavy CS (ratio >= threshold) joins the English-heavy stratum.
    raw = _norm_ns_token(str(raw_domain)) if raw_domain is not None else ""
    if raw in {"english_heavy", "englishheavy", "engpk", "eng_pk", "eng", "english"}:
        return "english_heavy"
    if english_ratio is not None and english_ratio >= float(cfg["domain_inference"]["english_heavy_min_ratio"]):
        return "english_heavy"
    return "cs"


def _parse_float(value: Any, what: str) -> float:
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{what} is missing or boolean")
    try:
        v = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{what} is not numeric: {value!r}") from exc
    if not math.isfinite(v):
        raise ValidationError(f"{what} is not finite: {value!r}")
    return v


def _source_split_from_row(row: Dict[str, Any]) -> Optional[str]:
    for k in ("source_split", "fleurs_split", "original_split", "split"):
        v = row.get(k)
        if v is not None and str(v).strip() != "":
            return str(v)
    return None


def is_fleurs_official_test(row: Dict[str, Any], source_ns: str) -> bool:
    if source_ns != "fleurs":
        return False
    explicit = row.get("is_fleurs_official_test")
    if explicit is True:
        return True
    split_val = _source_split_from_row(row)
    if split_val is None:
        raise ValidationError("FLEURS row has no split field; cannot determine whether it is official test")
    norm = _norm_ns_token(split_val)
    return norm in {"test", "official_test", "test_official"}


def resolve_domain(row: Dict[str, Any], source_ns: str, is_external: bool, cfg: Dict[str, Any]) -> Tuple[str, str, Optional[float], str]:
    """Return (schema_domain, quota_domain, english_ratio, source)."""
    er: Optional[float] = None
    raw_er = row.get("english_ratio")
    if raw_er is not None and str(raw_er).strip() != "":
        er = _parse_float(raw_er, "english_ratio")
        if not (0.0 <= er <= 1.0):
            raise ValidationError(f"english_ratio outside [0,1]: {er}")
    raw = row.get("domain")
    if raw is not None and str(raw).strip() != "":
        d = normalize_domain(raw)
        if d is None:
            raise ValidationError(f"unknown domain {raw!r}")
        qd = quota_domain_for(d, er, cfg, raw_domain=raw)
        return d, qd, er, "manifest"
    if er is not None:
        di = cfg["domain_inference"]
        if er >= float(di["english_heavy_min_ratio"]):
            # English-matrix content is pakistani_english only for audited US-EngPk; other
            # sources are English-heavy code-switched (still in the english_heavy stratum).
            d = "pakistani_english" if source_ns == "us_engpk" else "code_switched"
            return d, "english_heavy", er, "english_ratio"
        if er >= float(di["cs_min_ratio"]):
            return "code_switched", "cs", er, "english_ratio"
        return "pure_urdu", "pure_urdu", er, "english_ratio"
    if is_external:
        return "pure_urdu", "pure_urdu", None, "default_fleurs_ur_pk"
    raise ValidationError("missing domain (and no english_ratio fallback)")


def resolve_label_tier(row: Dict[str, Any], is_external: bool, cfg: Dict[str, Any]) -> Tuple[str, str]:
    raw = row.get("label_tier")
    allowed = {str(x).strip().upper() for x in cfg["validation"]["allowed_label_tiers"]}
    if raw is None or str(raw).strip() == "":
        if is_external and cfg["validation"]["allow_missing_external_metadata"]:
            return "S", "default_external"
        raise ValidationError("missing label_tier")
    tier = str(raw).strip().upper()
    if tier in {"P", "PSEUDO", "PSEUDO_LABEL"}:
        raise ValidationError(f"pseudo-label tier {tier!r} is not allowed in v1.0 splits")
    if tier not in allowed:
        raise ValidationError(f"label_tier {tier!r} not in allowed tiers {sorted(allowed)}")
    return tier, "manifest"


def build_clip(
    row: Dict[str, Any],
    cfg: Dict[str, Any],
    alias_map: Dict[str, str],
    resolver: SpeakerResolver,
) -> Clip:
    clip_id_raw = row.get("clip_id")
    if clip_id_raw is None or str(clip_id_raw).strip() == "":
        raise ValidationError("missing clip_id")
    clip_id = str(clip_id_raw).strip()
    if clip_id != str(clip_id_raw):
        raise ValidationError(f"clip_id {clip_id_raw!r} has leading/trailing whitespace")

    source_raw = row.get("source_dataset")
    if source_raw is None or str(source_raw).strip() == "":
        raise ValidationError(f"{clip_id}: missing source_dataset")
    source_dataset = str(source_raw).strip()
    source_ns = canonical_namespace(source_dataset, alias_map)
    try:
        is_external = is_fleurs_official_test(row, source_ns) and bool(cfg["fleurs"]["lock_official_test"])
    except ValidationError as exc:
        raise ValidationError(f"{clip_id}: {exc}") from exc

    src_split = _source_split_from_row(row)
    source_split = "unknown" if src_split is None else (str(src_split).strip() or "unknown")

    raw_spk = row.get("speaker_id")
    if raw_spk is None or str(raw_spk).strip() == "":
        raw_spk = row.get("original_speaker_id")
    if raw_spk is None or str(raw_spk).strip() == "":
        raise ValidationError(f"{clip_id}: missing speaker_id")
    raw_speaker = str(raw_spk).strip()
    try:
        namespaced = make_namespaced_speaker(raw_speaker, source_ns, alias_map)
    except ValidationError as exc:
        raise ValidationError(f"{clip_id}: {exc}") from exc
    canonical_speaker = resolver.canonical(namespaced)
    speaker_component_id = resolver.component_id(namespaced)
    orig_spk = row.get("original_speaker_id")
    original_speaker_id = str(orig_spk).strip() if orig_spk not in (None, "") else raw_speaker

    raw_text = _first_present(row, ("normalized_transcript", "romanized_transcript", "transcript", "text", "original_transcript"))
    if raw_text is None:
        raise ValidationError(f"{clip_id}: missing transcript")
    try:
        clean_text, exact_key, tokens = normalize_transcript(raw_text)
    except ValidationError as exc:
        raise ValidationError(f"{clip_id}: {exc}") from exc

    try:
        domain, quota_domain, english_ratio, _domain_source = resolve_domain(row, source_ns, is_external, cfg)
        tier, _tier_source = resolve_label_tier(row, is_external, cfg)
    except ValidationError as exc:
        raise ValidationError(f"{clip_id}: {exc}") from exc

    dur_raw = row.get("duration_sec")
    if dur_raw is None or str(dur_raw).strip() == "":
        raise ValidationError(f"{clip_id}: missing duration_sec")
    try:
        duration_sec = _parse_float(dur_raw, "duration_sec")
    except ValidationError as exc:
        raise ValidationError(f"{clip_id}: {exc}") from exc
    max_dur = float(cfg["validation"]["max_duration_sec"])
    if duration_sec <= 0:
        raise ValidationError(f"{clip_id}: duration_sec must be > 0 (got {duration_sec})")
    if duration_sec > max_dur + 1e-9:
        raise ValidationError(f"{clip_id}: duration_sec {duration_sec:.3f} exceeds hard cap {max_dur:.3f}s")

    shingles = content_shingles(tokens, cfg)
    return Clip(
        row=dict(row),
        clip_id=clip_id,
        source_dataset=source_dataset,
        source_ns=source_ns,
        source_split=source_split,
        raw_speaker=raw_speaker,
        original_speaker_id=original_speaker_id,
        namespaced_speaker=namespaced,
        speaker_id=canonical_speaker,
        speaker_component_id=speaker_component_id,
        exact_key=exact_key,
        clean_text=clean_text,
        tokens=tokens,
        shingles=shingles,
        domain=domain,
        quota_domain=quota_domain,
        english_ratio=english_ratio,
        category=extract_speaker_category(row, raw_speaker, original_speaker_id),
        duration_sec=duration_sec,
        hours=duration_sec / 3600.0,
        label_tier=tier,
        is_fleurs_test=is_external,
    )


def load_manifest(path: Path, cfg: Dict[str, Any], alias_map: Dict[str, str], resolver: SpeakerResolver) -> Tuple[List[Clip], List[Clip]]:
    rows = read_jsonl(path)
    if not rows:
        raise ValidationError(f"manifest is empty: {path}")
    clips: List[Clip] = []
    seen: Set[str] = set()
    for lineno, row in rows:
        try:
            clip = build_clip(row, cfg, alias_map, resolver)
        except ValidationError as exc:
            raise ValidationError(f"{path}:{lineno}: {exc}") from exc
        if clip.clip_id in seen:
            raise ValidationError(f"{path}:{lineno}: duplicate clip_id {clip.clip_id!r}")
        seen.add(clip.clip_id)
        clips.append(clip)
    core = [c for c in clips if not c.is_fleurs_test]
    external = [c for c in clips if c.is_fleurs_test]
    bad_external_tiers = [(c.clip_id, c.label_tier) for c in external if c.label_tier != "S"]
    if bad_external_tiers:
        raise ValidationError(f"FLEURS official test rows must be label_tier S (external_test); found {bad_external_tiers[:5]}")
    if cfg["fleurs"]["lock_official_test"] and cfg["fleurs"]["require_test_rows"] and not external:
        raise ValidationError(
            "no FLEURS official test rows found in manifest; expected google/fleurs ur_pk official test "
            "(set fleurs.require_test_rows=false only for non-FLEURS experiments)"
        )
    return core, external


def _tier_rank(tier: str) -> int:
    return {"H": 4, "G": 3, "S": 2}.get(tier, 0)


def _confidence_rank(row: Dict[str, Any]) -> float:
    v = row.get("confidence")
    if v is None or isinstance(v, bool):
        return -1e18
    try:
        f = float(v)
        return f if math.isfinite(f) else -1e18
    except (TypeError, ValueError):
        return -1e18


def dedup_exact_text(core: List[Clip], cfg: Dict[str, Any]) -> Tuple[List[Clip], List[Tuple[Clip, str]]]:
    """Drop exact normalized-text duplicates among core rows, keeping one canonical clip per key."""
    if not cfg["dedup"]["drop_exact_text_duplicates"]:
        return sorted(core, key=lambda c: c.clip_id), []
    groups: Dict[str, List[Clip]] = defaultdict(list)
    for c in core:
        groups[c.exact_key].append(c)
    kept: List[Clip] = []
    dropped: List[Tuple[Clip, str]] = []
    for key in sorted(groups):
        group = groups[key]
        if len(group) == 1:
            kept.append(group[0])
            continue
        group_sorted = sorted(
            group,
            key=lambda c: (_tier_rank(c.label_tier), _confidence_rank(c.row), c.duration_sec, c.clip_id),
            reverse=True,
        )
        canonical = group_sorted[0]
        kept.append(canonical)
        for dup in group_sorted[1:]:
            dropped.append((dup, canonical.clip_id))
    kept.sort(key=lambda c: c.clip_id)
    dropped.sort(key=lambda t: t[0].clip_id)
    return kept, dropped


# Audio pair parsing ---------------------------------------------------------

_AUDIO_ENDPOINT_KEYS = (
    ("clip_id_a", "clip_id_b"),
    ("a", "b"),
    ("left", "right"),
    ("clip_a", "clip_b"),
    ("id_a", "id_b"),
    ("clip_id_1", "clip_id_2"),
    ("source_clip_id", "target_clip_id"),
)
_AUDIO_POS_DECISIONS = {
    "duplicate", "dup", "match", "matched", "same", "same_audio", "near_duplicate", "near_duplicates",
    "yes", "true", "1", "positive", "accept", "accepted", "merge",
}
_AUDIO_NEG_DECISIONS = {
    "non_duplicate", "nonduplicate", "distinct", "different", "no", "false", "0", "negative", "reject", "rejected", "keep_separate",
}
# WP-AUDIO pairs.jsonl schema (audio_dedup.pairs.v1): clip_a, clip_b, method, score, tier, role, details.
# Duplicate roles are merged; speaker_similarity is NOT an audio duplicate edge and is never merged here.
_AUDIO_DUP_ROLES = {
    "exact_duplicate", "near_duplicate", "near_duplicates", "candidate_duplicate", "duplicate", "dup", "same_audio",
}
_AUDIO_SKIP_ROLES = {"speaker_similarity", "speaker", "speaker_embedding"}


@dataclass
class AudioPairStats:
    total: int = 0
    included: int = 0
    included_strong: int = 0
    included_review: int = 0
    included_score_or_undecided: int = 0
    excluded_decision: int = 0
    excluded_role: int = 0
    excluded_tier_weak: int = 0
    excluded_tier_review: int = 0
    excluded_threshold: int = 0
    excluded_undecided: int = 0
    self_pairs: int = 0
    unknown_endpoints: int = 0
    inactive_endpoints: int = 0
    active_edges: int = 0
    unions: int = 0


def load_audio_pairs(path: Path, manifest_clip_ids: Set[str], cfg: Dict[str, Any]) -> Tuple[List[Tuple[str, str]], AudioPairStats]:
    stats = AudioPairStats()
    rows = read_jsonl(path)
    stats.total = len(rows)
    included: List[Tuple[str, str]] = []
    threshold = float(cfg["audio"]["pair_similarity_threshold"])
    allow_unknown = bool(cfg["audio"]["allow_unknown_clip_ids"])
    include_undecided = bool(cfg["audio"]["include_undecided_pairs"])
    include_review = bool(cfg["audio"].get("include_review_tier", True))

    for lineno, obj in rows:
        a = b = None
        for ka, kb in _AUDIO_ENDPOINT_KEYS:
            if obj.get(ka) not in (None, "") and obj.get(kb) not in (None, ""):
                a, b = str(obj[ka]).strip(), str(obj[kb]).strip()
                break
        if a is None or b is None:
            raise ValidationError(f"{path}:{lineno}: audio pair missing endpoint fields (e.g. clip_a/clip_b or clip_id_a/clip_id_b)")
        if a == b:
            stats.self_pairs += 1
            continue
        if a not in manifest_clip_ids or b not in manifest_clip_ids:
            if allow_unknown:
                stats.unknown_endpoints += 1
                continue
            unknown = [x for x in (a, b) if x not in manifest_clip_ids]
            raise ValidationError(f"{path}:{lineno}: audio pair references unknown clip_id(s) {unknown}")

        # WP-AUDIO role: speaker_similarity is not an audio duplicate edge.
        raw_role = _first_present(obj, ("role", "edge_role"))
        if raw_role is not None:
            role = _norm_ns_token(str(raw_role))
            if role in _AUDIO_SKIP_ROLES:
                stats.excluded_role += 1
                continue
            if role not in _AUDIO_DUP_ROLES:
                raise ValidationError(f"{path}:{lineno}: unknown audio pair role {raw_role!r}")

        # WP-AUDIO tier: strong/review are calibrated duplicate bands; weak is never auto-merged.
        raw_tier = _first_present(obj, ("tier", "band"))
        tier: Optional[str] = None
        if raw_tier is not None:
            tier = _norm_ns_token(str(raw_tier))
            if tier == "weak":
                stats.excluded_tier_weak += 1
                continue
            if tier not in {"strong", "review"}:
                raise ValidationError(f"{path}:{lineno}: unknown audio pair tier {raw_tier!r}")

        decision: Optional[str] = None
        for bf in ("is_duplicate", "duplicate", "same_audio", "near_duplicate", "match"):
            if bf in obj and isinstance(obj[bf], bool):
                decision = "positive" if obj[bf] else "negative"
                break
        if decision is None:
            raw_dec = _first_present(obj, ("decision", "label", "status", "match_decision", "verdict"))
            if raw_dec is not None:
                s = _norm_ns_token(str(raw_dec))
                if s in _AUDIO_POS_DECISIONS:
                    decision = "positive"
                elif s in _AUDIO_NEG_DECISIONS:
                    decision = "negative"
                else:
                    raise ValidationError(f"{path}:{lineno}: unknown audio pair decision {raw_dec!r}")
        score: Optional[float] = None
        raw_score = _first_present(obj, ("similarity", "score", "jaccard", "cosine", "chromaprint_similarity", "confidence"))
        if raw_score is not None:
            score = _parse_float(raw_score, f"{path}:{lineno}: audio pair score")

        include = False
        if decision == "negative":
            stats.excluded_decision += 1
            continue
        if tier == "strong":
            include = True
            stats.included_strong += 1
        elif tier == "review":
            if include_review:
                include = True
                stats.included_review += 1
            else:
                stats.excluded_tier_review += 1
        elif decision == "positive":
            include = True
            stats.included_score_or_undecided += 1
        elif score is not None:
            if score >= threshold:
                include = True
                stats.included_score_or_undecided += 1
            else:
                stats.excluded_threshold += 1
        elif include_undecided:
            include = True
            stats.included_score_or_undecided += 1
        else:
            stats.excluded_undecided += 1
        if include:
            included.append((a, b))
    included.sort()
    stats.included = len(included)
    return included, stats


# ---------------------------------------------------------------------------
# Graph / components
# ---------------------------------------------------------------------------


@dataclass
class GraphStats:
    exact_text_groups: int = 0
    exact_text_unions: int = 0
    speaker_groups: int = 0
    speaker_unions: int = 0
    shingle_index_size: int = 0
    shingle_match_events: int = 0
    shingle_unions: int = 0
    lsh_buckets: int = 0
    lsh_candidate_pairs: int = 0
    lsh_verified_edges: int = 0
    lsh_unions: int = 0
    lsh_signature_rows: int = 0
    short_edit_candidates: int = 0
    short_edit_verified_edges: int = 0
    short_edit_unions: int = 0
    exact_audio_sha_groups: int = 0
    exact_audio_sha_unions: int = 0
    exact_audio_pcm_groups: int = 0
    exact_audio_pcm_unions: int = 0
    exact_audio_fp_groups: int = 0
    exact_audio_fp_unions: int = 0
    audio_active_edges: int = 0
    audio_unions: int = 0
    max_lsh_bucket: int = 0


@dataclass
class Component:
    id: str
    clip_ids: List[str]
    is_locked_fleurs: bool
    external_clip_ids: List[str] = field(default_factory=list)
    quarantined_core_clip_ids: List[str] = field(default_factory=list)
    clips: int = 0
    hours: float = 0.0
    domain_hours: Dict[str, float] = field(default_factory=lambda: {d: 0.0 for d in DOMAINS})
    domain_clips: Dict[str, int] = field(default_factory=lambda: {d: 0 for d in DOMAINS})
    speaker_ids: Set[str] = field(default_factory=set)
    speaker_clip_counts: Dict[str, int] = field(default_factory=dict)
    speaker_hours: Dict[str, float] = field(default_factory=dict)
    max_speaker_clips: int = 0
    max_speaker_clips_speaker: str = ""
    max_speaker_hours: float = 0.0
    max_speaker_hours_speaker: str = ""
    sources: Counter = field(default_factory=Counter)
    tiers: Counter = field(default_factory=Counter)
    category_clips: Counter = field(default_factory=Counter)
    has_azizkhan_val: bool = False


def make_component_id(clip_ids: Sequence[str]) -> str:
    payload = "\n".join(sorted(clip_ids)).encode("utf-8")
    return "cc_" + sha256_bytes(payload)[:12]


def token_edit_similarity(a: Sequence[str], b: Sequence[str]) -> float:
    """Normalized Levenshtein similarity on canonical token sequences: 1 - dist / max(len)."""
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


def _is_azizkhan_val(c: Clip) -> bool:
    return c.source_ns == "azizkhan" and _norm_ns_token(c.source_split) in {"validation", "val", "valid", "dev"}


def build_graph(
    clips_by_id: Dict[str, Clip],
    all_clip_ids: Sequence[str],
    core_clip_ids: Sequence[str],
    audio_pairs: List[Tuple[str, str]],
    cfg: Dict[str, Any],
    audio_stats: AudioPairStats,
) -> Tuple[ClipDSU, List[Component], GraphStats]:
    stats = GraphStats()
    sorted_ids = sorted(all_clip_ids)
    dsu = ClipDSU(sorted_ids)
    audio_dsu = ClipDSU(sorted_ids)

    def union_audio(a_id: str, b_id: str) -> bool:
        audio_dsu.union(a_id, b_id)
        return dsu.union(a_id, b_id)

    # 1) Speaker edges (canonical speaker groups already include speaker-map merges).
    spk_groups: Dict[str, List[str]] = defaultdict(list)
    for cid in sorted_ids:
        spk_groups[clips_by_id[cid].speaker_id].append(cid)
    for spk in sorted(spk_groups):
        members = sorted(spk_groups[spk])
        if len(members) > 1:
            stats.speaker_groups += 1
            first = members[0]
            for other in members[1:]:
                if dsu.union(first, other):
                    stats.speaker_unions += 1

    # 2) Exact normalized text edges (across core + FLEURS test; detects cross-external duplicates).
    text_groups: Dict[str, List[str]] = defaultdict(list)
    for cid in sorted_ids:
        text_groups[clips_by_id[cid].exact_key].append(cid)
    for key in sorted(text_groups):
        members = sorted(text_groups[key])
        if len(members) > 1:
            stats.exact_text_groups += 1
            first = members[0]
            for other in members[1:]:
                if dsu.union(first, other):
                    stats.exact_text_unions += 1

    # 3) Exact normalized 13-word shingle edges (short-utterance fallback included).
    shingle_index: Dict[Tuple[str, ...], str] = {}
    for cid in sorted_ids:
        for sh in sorted(clips_by_id[cid].shingles):
            prev = shingle_index.get(sh)
            if prev is None:
                shingle_index[sh] = cid
            else:
                stats.shingle_match_events += 1
                if dsu.union(prev, cid):
                    stats.shingle_unions += 1
    stats.shingle_index_size = len(shingle_index)

    # 4) MinHash / LSH near-duplicate edges (128 perms, 32x4, verified Jaccard >= 0.80).
    content = cfg["content"]
    num_perm = int(content["minhash_num_perm"])
    bands = int(content["minhash_bands"])
    rows_per_band = int(content["minhash_rows_per_band"])
    threshold = float(content["near_dup_jaccard"])
    max_pairs = int(content["max_candidate_pairs"])
    a_perm, b_perm = make_minhash_permutations(num_perm, int(cfg["seed"]))
    signatures: Dict[str, Tuple[int, ...]] = {}
    for cid in sorted_ids:
        sh = clips_by_id[cid].shingles
        if len(sh) >= 2:
            sig = minhash_signature(sh, a_perm, b_perm)
            clips_by_id[cid].signature = sig
            signatures[cid] = sig
    stats.lsh_signature_rows = len(signatures)

    buckets: Dict[Tuple[int, Tuple[int, ...]], List[str]] = defaultdict(list)
    for cid in sorted(signatures):
        sig = signatures[cid]
        for b in range(bands):
            key = (b, sig[b * rows_per_band : (b + 1) * rows_per_band])
            buckets[key].append(cid)
    stats.lsh_buckets = len(buckets)
    candidate_pairs: Set[Tuple[str, str]] = set()
    for key in sorted(buckets):
        members = buckets[key]
        stats.max_lsh_bucket = max(stats.max_lsh_bucket, len(members))
        if len(members) < 2:
            continue
        for i in range(len(members)):
            mi = members[i]
            for j in range(i + 1, len(members)):
                mj = members[j]
                pair = (mi, mj) if mi < mj else (mj, mi)
                candidate_pairs.add(pair)
                if len(candidate_pairs) > max_pairs:
                    raise ConstraintError(
                        f"MinHash/LSH produced more than max_candidate_pairs={max_pairs} candidate pairs; "
                        "inspect overly common shingles/buckets or raise the cap explicitly"
                    )
    stats.lsh_candidate_pairs = len(candidate_pairs)
    for a_id, b_id in sorted(candidate_pairs):
        jac = jaccard(clips_by_id[a_id].shingles, clips_by_id[b_id].shingles)
        if jac + 1e-12 >= threshold:
            stats.lsh_verified_edges += 1
            if dsu.union(a_id, b_id):
                stats.lsh_unions += 1

    # 5) Short-text near-duplicate rule (WP-SPEC): 8..12 tokens, normalized token
    #    edit similarity >= 0.90. Deletion-neighborhood blocking finds all edit-distance-1 pairs.
    short_min_tokens = int(content["short_text_min_tokens"])
    short_sim_threshold = float(content["short_text_edit_similarity"])
    short_k = int(content["shingle_words"])
    short_tokens: Dict[str, Tuple[str, ...]] = {}
    for cid in sorted_ids:
        if short_min_tokens <= len(clips_by_id[cid].tokens) < short_k:
            short_tokens[cid] = tuple(canonical_tokens(clips_by_id[cid].tokens))
    del_index: Dict[Tuple[str, ...], List[str]] = defaultdict(list)
    for cid in sorted(short_tokens):
        ct = short_tokens[cid]
        variants: Set[Tuple[str, ...]] = {ct}
        for i in range(len(ct)):
            variants.add(ct[:i] + ct[i + 1 :])
        for v in sorted(variants):
            del_index[v].append(cid)
    short_candidates: Set[Tuple[str, str]] = set()
    for v in sorted(del_index):
        members = del_index[v]
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                x, y = members[i], members[j]
                short_candidates.add((x, y) if x < y else (y, x))
                if len(short_candidates) > max_pairs:
                    raise ConstraintError(f"short-text edit-similarity candidate pairs exceed max_candidate_pairs={max_pairs}")
    stats.short_edit_candidates = len(short_candidates)
    for a_id, b_id in sorted(short_candidates):
        # Pairs already in one component (same speaker / exact shingle) need no verification.
        if dsu.find(a_id) == dsu.find(b_id):
            continue
        sim = token_edit_similarity(short_tokens[a_id], short_tokens[b_id])
        if sim + 1e-12 >= short_sim_threshold:
            stats.short_edit_verified_edges += 1
            if dsu.union(a_id, b_id):
                stats.short_edit_unions += 1

    # 6) Exact audio edges: audio_sha256, pcm_sha256, audio_fingerprint equality.
    #    These feed both the audio-only sub-component DSU and the full content DSU.
    for row_key, group_attr, union_attr in (
        ("audio_sha256", "exact_audio_sha_groups", "exact_audio_sha_unions"),
        ("pcm_sha256", "exact_audio_pcm_groups", "exact_audio_pcm_unions"),
        ("audio_fingerprint", "exact_audio_fp_groups", "exact_audio_fp_unions"),
    ):
        key_groups: Dict[str, List[str]] = defaultdict(list)
        for cid in sorted_ids:
            val = clips_by_id[cid].row.get(row_key)
            if val is not None and str(val).strip() != "":
                key_groups[str(val)].append(cid)
        for key in sorted(key_groups):
            members = sorted(key_groups[key])
            if len(members) < 2:
                continue
            setattr(stats, group_attr, getattr(stats, group_attr) + 1)
            first = members[0]
            for other in members[1:]:
                if union_audio(first, other):
                    setattr(stats, union_attr, getattr(stats, union_attr) + 1)

    # 7) Audio near-duplicate edges from WP-AUDIO pairs.
    active_audio_edges = 0
    for a_id, b_id in sorted(set(audio_pairs)):
        if a_id not in clips_by_id or b_id not in clips_by_id:
            audio_stats.inactive_endpoints += 1
            continue
        active_audio_edges += 1
        if union_audio(a_id, b_id):
            audio_stats.unions += 1
    audio_stats.active_edges = active_audio_edges
    stats.audio_active_edges = active_audio_edges
    stats.audio_unions = audio_stats.unions

    # Audio-only component IDs (ac_<12hex>).
    audio_groups: Dict[str, List[str]] = defaultdict(list)
    for cid in sorted_ids:
        audio_groups[audio_dsu.find(cid)].append(cid)
    for _root, ids in audio_groups.items():
        ids_sorted = sorted(ids)
        ac_id = "ac_" + sha256_bytes("\n".join(ids_sorted).encode("utf-8"))[:12]
        for cid in ids_sorted:
            clips_by_id[cid].audio_component_id = ac_id

    # Components.
    groups: Dict[str, List[str]] = defaultdict(list)
    for cid in sorted_ids:
        groups[dsu.find(cid)].append(cid)
    components: List[Component] = []
    seen_ids: Set[str] = set()
    for _root, ids in groups.items():
        ids_sorted = sorted(ids)
        comp_id = make_component_id(ids_sorted)
        if comp_id in seen_ids:
            raise ConstraintError(f"component id collision: {comp_id}")
        seen_ids.add(comp_id)
        locked = any(clips_by_id[c].is_fleurs_test for c in ids_sorted)
        comp = Component(id=comp_id, clip_ids=ids_sorted, is_locked_fleurs=locked)
        if locked:
            comp.external_clip_ids = [c for c in ids_sorted if clips_by_id[c].is_fleurs_test]
            comp.quarantined_core_clip_ids = [c for c in ids_sorted if not clips_by_id[c].is_fleurs_test]
        for cid in ids_sorted:
            c = clips_by_id[cid]
            comp.clips += 1
            comp.hours += c.hours
            comp.domain_hours[c.quota_domain] += c.hours
            comp.domain_clips[c.quota_domain] += 1
            comp.sources[c.source_dataset] += 1
            comp.tiers[c.label_tier] += 1
            if c.category:
                comp.category_clips[c.category] += 1
            comp.speaker_ids.add(c.speaker_id)
            comp.speaker_clip_counts[c.speaker_id] = comp.speaker_clip_counts.get(c.speaker_id, 0) + 1
            comp.speaker_hours[c.speaker_id] = comp.speaker_hours.get(c.speaker_id, 0.0) + c.hours
            if _is_azizkhan_val(c):
                comp.has_azizkhan_val = True
        if comp.speaker_clip_counts:
            spk_c, cnt_c = max(comp.speaker_clip_counts.items(), key=lambda kv: (kv[1], kv[0]))
            comp.max_speaker_clips = cnt_c
            comp.max_speaker_clips_speaker = spk_c
        if comp.speaker_hours:
            spk_h, hrs_h = max(comp.speaker_hours.items(), key=lambda kv: (kv[1], kv[0]))
            comp.max_speaker_hours = hrs_h
            comp.max_speaker_hours_speaker = spk_h
        components.append(comp)
    components.sort(key=lambda c: c.id)
    return dsu, components, stats


# ---------------------------------------------------------------------------
# Split selection
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SelComp:
    id: str
    hours: float
    clips: int
    speakers: int
    dh: Tuple[float, float, float]
    dc: Tuple[int, int, int]
    max_speaker_hours: float
    cat_clips: Tuple[Tuple[int, int], ...] = ()


@dataclass
class SelectionParams:
    target_hours: float
    min_hours: float
    max_hours: float
    quotas: Tuple[float, float, float]
    quota_tol: float
    enforce_quotas: bool
    min_speakers: int
    min_clips: int
    max_speaker_share: float
    enforce_speaker_share: bool
    clip_min_per_domain: bool = True
    forced_ids: Tuple[str, ...] = ()
    category_cap: float = 0.0
    n_categories: int = 0


@dataclass
class SelectionResult:
    selected_ids: List[str]
    objective: float
    stats: Dict[str, Any]
    violations: List[str]


def comp_to_sel(comp: Component, cat_index: Optional[Dict[str, int]] = None) -> SelComp:
    cat_clips: List[Tuple[int, int]] = []
    if cat_index:
        for cat in sorted(comp.category_clips):
            if cat in cat_index:
                cat_clips.append((cat_index[cat], int(comp.category_clips[cat])))
    return SelComp(
        id=comp.id,
        hours=comp.hours,
        clips=comp.clips,
        speakers=len(comp.speaker_ids),
        dh=(comp.domain_hours["cs"], comp.domain_hours["pure_urdu"], comp.domain_hours["english_heavy"]),
        dc=(comp.domain_clips["cs"], comp.domain_clips["pure_urdu"], comp.domain_clips["english_heavy"]),
        max_speaker_hours=comp.max_speaker_hours,
        cat_clips=tuple(cat_clips),
    )


def calc_objective(
    H: float,
    C: int,
    S: int,
    dh: Tuple[float, float, float],
    dc: Tuple[int, int, int],
    max_spk: float,
    count: int,
    p: SelectionParams,
    weights: Tuple[float, float, float],
    cat_totals: Sequence[int] = (),
) -> float:
    wh, wd, wc = weights
    T = p.target_hours
    q0, q1, q2 = p.quotas
    hard = 0.0
    if H < p.min_hours:
        hard += (p.min_hours - H) / T
    if H > p.max_hours:
        hard += (H - p.max_hours) / T
    if p.min_speakers > 0 and S < p.min_speakers:
        hard += 4.0 * (p.min_speakers - S) / p.min_speakers
    if p.min_clips > 0 and C < p.min_clips:
        hard += 4.0 * (p.min_clips - C) / p.min_clips
    if H > 0:
        s0, s1, s2 = dh[0] / H, dh[1] / H, dh[2] / H
        if p.enforce_quotas:
            # During construction H << T, so raw domain shares fluctuate wildly and would
            # block adding the first few components. Scale the transient share penalty by
            # (H/T)^2; it reaches full strength near the target size. Final feasibility
            # is checked separately with actual shares.
            prog = H / T if H < T else 1.0
            prog2 = prog * prog
            for sd, q in ((s0, q0), (s1, q1), (s2, q2)):
                over = abs(sd - q) - p.quota_tol
                if over > 0:
                    hard += 4.0 * over * prog2
            if p.min_clips > 0 and p.clip_min_per_domain:
                for d in range(3):
                    need = p.quotas[d] * p.min_clips
                    if dc[d] < need:
                        hard += 4.0 * (need - dc[d]) / p.min_clips
        if p.enforce_speaker_share and p.max_speaker_share > 0 and max_spk > 0:
            # While H is still below the minimum split size, a single component can
            # transiently exceed 5% of the current (tiny) H. Measure the share against
            # max(H, min_hours); the final feasibility check uses actual H (H >= min_hours).
            h_eff = H if H >= p.min_hours else p.min_hours
            over = max_spk / h_eff - p.max_speaker_share
            if over > 0:
                hard += 4.0 * over / p.max_speaker_share
        if p.category_cap > 0 and C > 0 and cat_totals:
            # Category cap applies to final test clips. Scale transient penalty by
            # min(1, C / min_clips) so early tiny selections are not blocked.
            prog_c = (C / p.min_clips) if (p.min_clips > 0 and C < p.min_clips) else 1.0
            for tot in cat_totals:
                over = tot / C - p.category_cap
                if over > 0:
                    hard += 4.0 * over / p.category_cap * prog_c
    else:
        s0 = s1 = s2 = 0.0
        if p.enforce_quotas and p.min_clips > 0 and p.clip_min_per_domain:
            hard += 4.0  # all domain clip minima unmet; share penalty is 0 at H=0 (prog^2)

    soft = wh * ((H - T) / T) ** 2
    if H > 0:
        if p.enforce_quotas:
            soft += wd * ((s0 - q0) ** 2 + (s1 - q1) ** 2 + (s2 - q2) ** 2)
            if C > 0:
                soft += wc * ((dc[0] / C - q0) ** 2 + (dc[1] / C - q1) ** 2 + (dc[2] / C - q2) ** 2)
        if p.enforce_speaker_share and p.max_speaker_share > 0:
            h_eff = H if H >= p.min_hours else p.min_hours
            soft += 0.05 * (max_spk / (h_eff * p.max_speaker_share)) ** 2
    soft += 1e-4 * count
    return 1e7 * hard + soft


def evaluate_selection(
    selected_ids: Sequence[str],
    comps: Dict[str, SelComp],
    p: SelectionParams,
) -> Tuple[Dict[str, Any], List[str]]:
    H = 0.0
    C = 0
    S = 0
    dh = [0.0, 0.0, 0.0]
    dc = [0, 0, 0]
    max_spk = 0.0
    cat_totals = [0] * p.n_categories
    for cid in selected_ids:
        c = comps[cid]
        H += c.hours
        C += c.clips
        S += c.speakers
        for d in range(3):
            dh[d] += c.dh[d]
            dc[d] += c.dc[d]
        for ci, nclips in c.cat_clips:
            if 0 <= ci < len(cat_totals):
                cat_totals[ci] += nclips
        if c.max_speaker_hours > max_spk:
            max_spk = c.max_speaker_hours
    shares = [dh[d] / H if H > 0 else 0.0 for d in range(3)]
    clip_shares = [dc[d] / C if C > 0 else 0.0 for d in range(3)]
    violations: List[str] = []
    eps = 1e-9
    if H <= 0:
        violations.append("zero test/dev hours")
    if H < p.min_hours - eps:
        violations.append(f"hours {H:.6f} < min {p.min_hours:.6f}")
    if H > p.max_hours + eps:
        violations.append(f"hours {H:.6f} > max {p.max_hours:.6f}")
    if p.min_speakers > 0 and S < p.min_speakers:
        violations.append(f"speakers {S} < min {p.min_speakers}")
    if p.min_clips > 0 and C < p.min_clips:
        violations.append(f"clips {C} < min {p.min_clips}")
    if p.enforce_quotas:
        for d, name in enumerate(DOMAINS):
            if abs(shares[d] - p.quotas[d]) > p.quota_tol + eps:
                violations.append(
                    f"domain hours share {name}={shares[d]:.4f} outside {p.quotas[d]:.4f} +/- {p.quota_tol:.4f}"
                )
        if p.min_clips > 0 and p.clip_min_per_domain:
            for d, name in enumerate(DOMAINS):
                need = p.quotas[d] * p.min_clips
                if dc[d] + eps < need:
                    violations.append(f"domain clips {name}={dc[d]} < required {need:.2f}")
    if p.enforce_speaker_share and H > 0 and p.max_speaker_share > 0:
        spk_share = max_spk / H
        if spk_share > p.max_speaker_share + eps:
            violations.append(
                f"max speaker hours share {spk_share:.4f} > {p.max_speaker_share:.4f}"
            )
    max_cat_share = (max(cat_totals) / C) if (C > 0 and cat_totals) else 0.0
    if p.category_cap > 0 and C > 0 and cat_totals and max_cat_share > p.category_cap + eps:
        violations.append(f"max category clip share {max_cat_share:.4f} > {p.category_cap:.4f}")
    stats = {
        "hours": H,
        "clips": C,
        "speakers": S,
        "domain_hours": {DOMAINS[d]: dh[d] for d in range(3)},
        "domain_clips": {DOMAINS[d]: dc[d] for d in range(3)},
        "domain_hour_shares": {DOMAINS[d]: shares[d] for d in range(3)},
        "domain_clip_shares": {DOMAINS[d]: clip_shares[d] for d in range(3)},
        "max_speaker_hours": max_spk,
        "max_speaker_hours_share": (max_spk / H) if H > 0 else 0.0,
        "category_clip_totals": list(cat_totals),
        "max_category_clip_share": max_cat_share,
        "components": len(selected_ids),
    }
    return stats, violations


_SELECTION_PROFILES: List[Tuple[float, float, float]] = [
    (100.0, 200.0, 20.0),
    (60.0, 400.0, 40.0),
    (250.0, 100.0, 10.0),
    (100.0, 200.0, 150.0),
]


def _greedy_select(
    cands: List[SelComp],
    p: SelectionParams,
    weights: Tuple[float, float, float],
) -> Tuple[List[str], float]:
    selected: List[str] = []
    selected_set: Set[str] = set()
    H = 0.0
    C = 0
    S = 0
    dh0 = dh1 = dh2 = 0.0
    dc0 = dc1 = dc2 = 0
    max_spk = 0.0
    cat_totals = [0] * p.n_categories
    forced_set = set(p.forced_ids)
    if forced_set:
        by_id = {c.id: c for c in cands}
        missing = sorted(forced_set - set(by_id))
        if missing:
            raise ConstraintError(f"forced components not in candidate pool: {missing[:5]}")
        for fid in sorted(forced_set):
            fc = by_id[fid]
            selected.append(fid)
            selected_set.add(fid)
            H += fc.hours
            C += fc.clips
            S += fc.speakers
            dh0 += fc.dh[0]
            dh1 += fc.dh[1]
            dh2 += fc.dh[2]
            dc0 += fc.dc[0]
            dc1 += fc.dc[1]
            dc2 += fc.dc[2]
            if fc.max_speaker_hours > max_spk:
                max_spk = fc.max_speaker_hours
            for ci, nclips in fc.cat_clips:
                if 0 <= ci < len(cat_totals):
                    cat_totals[ci] += nclips
    cur = calc_objective(H, C, S, (dh0, dh1, dh2), (dc0, dc1, dc2), max_spk, len(selected), p, weights, tuple(cat_totals))
    max_adds = len(cands)
    for _step in range(max_adds):
        best_comp: Optional[SelComp] = None
        best_val = cur
        best_tuple: Optional[Tuple[float, int, int, float, float, float, int, int, int, float, Tuple[int, ...]]] = None
        for comp in cands:
            if comp.id in selected_set:
                continue
            nH = H + comp.hours
            if nH > p.max_hours * 1.10 + 1e-12:
                continue
            nC = C + comp.clips
            nS = S + comp.speakers
            ndh0 = dh0 + comp.dh[0]
            ndh1 = dh1 + comp.dh[1]
            ndh2 = dh2 + comp.dh[2]
            ndc0 = dc0 + comp.dc[0]
            ndc1 = dc1 + comp.dc[1]
            ndc2 = dc2 + comp.dc[2]
            nmax = comp.max_speaker_hours if comp.max_speaker_hours > max_spk else max_spk
            if comp.cat_clips:
                ncat = list(cat_totals)
                for ci, nclips in comp.cat_clips:
                    if 0 <= ci < len(ncat):
                        ncat[ci] += nclips
                ncat_t = tuple(ncat)
            else:
                ncat_t = tuple(cat_totals)
            val = calc_objective(
                nH, nC, nS, (ndh0, ndh1, ndh2), (ndc0, ndc1, ndc2), nmax, len(selected) + 1, p, weights, ncat_t
            )
            if val < best_val - 1e-12:
                best_val = val
                best_comp = comp
                best_tuple = (nH, nC, nS, ndh0, ndh1, ndh2, ndc0, ndc1, ndc2, nmax, ncat_t)
        if best_comp is None or best_tuple is None:
            break
        selected.append(best_comp.id)
        selected_set.add(best_comp.id)
        H, C, S, dh0, dh1, dh2, dc0, dc1, dc2, max_spk, cat_totals = best_tuple
        cat_totals = list(cat_totals)
        cur = best_val
    return selected, cur


class _MutableState:
    def __init__(self, comps: Dict[str, SelComp], selected_ids: Iterable[str], p: SelectionParams, weights: Tuple[float, float, float]):
        self.comps = comps
        self.p = p
        self.weights = weights
        self.locked: Set[str] = set(p.forced_ids)
        self.selected: List[str] = []
        self.unselected: List[str] = []
        self.sel_pos: Dict[str, int] = {}
        self.unsel_pos: Dict[str, int] = {}
        sel_set = set(selected_ids)
        for cid in sorted(comps):
            if cid in sel_set:
                self.sel_pos[cid] = len(self.selected)
                self.selected.append(cid)
            else:
                self.unsel_pos[cid] = len(self.unselected)
                self.unselected.append(cid)
        self.H = 0.0
        self.C = 0
        self.S = 0
        self.dh = [0.0, 0.0, 0.0]
        self.dc = [0, 0, 0]
        self.cat = [0] * p.n_categories
        self.max_spk = 0.0
        for cid in self.selected:
            c = comps[cid]
            self.H += c.hours
            self.C += c.clips
            self.S += c.speakers
            for d in range(3):
                self.dh[d] += c.dh[d]
                self.dc[d] += c.dc[d]
            for ci, nclips in c.cat_clips:
                if 0 <= ci < len(self.cat):
                    self.cat[ci] += nclips
            if c.max_speaker_hours > self.max_spk:
                self.max_spk = c.max_speaker_hours
        self.cur = self._obj(self.H, self.C, self.S, self.dh, self.dc, self.max_spk, len(self.selected), self.cat)

    def _obj(self, H: float, C: int, S: int, dh: Sequence[float], dc: Sequence[int], max_spk: float, count: int, cat: Sequence[int]) -> float:
        return calc_objective(H, C, S, (dh[0], dh[1], dh[2]), (dc[0], dc[1], dc[2]), max_spk, count, self.p, self.weights, cat)

    def _cat_add(self, comp: SelComp) -> List[int]:
        ncat = list(self.cat)
        for ci, nclips in comp.cat_clips:
            if 0 <= ci < len(ncat):
                ncat[ci] += nclips
        return ncat

    def _cat_remove(self, c: SelComp) -> List[int]:
        ncat = list(self.cat)
        for ci, nclips in c.cat_clips:
            if 0 <= ci < len(ncat):
                ncat[ci] -= nclips
        return ncat

    def _cat_swap(self, out: SelComp, in_comp: SelComp) -> List[int]:
        ncat = list(self.cat)
        for ci, nclips in out.cat_clips:
            if 0 <= ci < len(ncat):
                ncat[ci] -= nclips
        for ci, nclips in in_comp.cat_clips:
            if 0 <= ci < len(ncat):
                ncat[ci] += nclips
        return ncat

    def _max_excluding(self, exclude: Optional[str], include_comp: Optional[SelComp] = None) -> float:
        m = include_comp.max_speaker_hours if include_comp is not None else 0.0
        for cid in self.selected:
            if cid == exclude:
                continue
            v = self.comps[cid].max_speaker_hours
            if v > m:
                m = v
        return m

    def obj_add(self, comp: SelComp) -> float:
        nH = self.H + comp.hours
        ndh = (self.dh[0] + comp.dh[0], self.dh[1] + comp.dh[1], self.dh[2] + comp.dh[2])
        ndc = (self.dc[0] + comp.dc[0], self.dc[1] + comp.dc[1], self.dc[2] + comp.dc[2])
        nmax = comp.max_speaker_hours if comp.max_speaker_hours > self.max_spk else self.max_spk
        return self._obj(nH, self.C + comp.clips, self.S + comp.speakers, ndh, ndc, nmax, len(self.selected) + 1, self._cat_add(comp))

    def obj_remove(self, cid: str) -> float:
        c = self.comps[cid]
        nmax = self._max_excluding(cid)
        return self._obj(
            self.H - c.hours,
            self.C - c.clips,
            self.S - c.speakers,
            (self.dh[0] - c.dh[0], self.dh[1] - c.dh[1], self.dh[2] - c.dh[2]),
            (self.dc[0] - c.dc[0], self.dc[1] - c.dc[1], self.dc[2] - c.dc[2]),
            nmax,
            len(self.selected) - 1,
            self._cat_remove(c),
        )

    def obj_swap(self, out_cid: str, in_comp: SelComp) -> float:
        out = self.comps[out_cid]
        nmax = self._max_excluding(out_cid, in_comp)
        return self._obj(
            self.H - out.hours + in_comp.hours,
            self.C - out.clips + in_comp.clips,
            self.S - out.speakers + in_comp.speakers,
            (
                self.dh[0] - out.dh[0] + in_comp.dh[0],
                self.dh[1] - out.dh[1] + in_comp.dh[1],
                self.dh[2] - out.dh[2] + in_comp.dh[2],
            ),
            (
                self.dc[0] - out.dc[0] + in_comp.dc[0],
                self.dc[1] - out.dc[1] + in_comp.dc[1],
                self.dc[2] - out.dc[2] + in_comp.dc[2],
            ),
            nmax,
            len(self.selected),
            self._cat_swap(out, in_comp),
        )

    def add(self, cid: str) -> None:
        idx = self.unsel_pos.pop(cid)
        last = self.unselected.pop()
        if idx < len(self.unselected):
            self.unselected[idx] = last
            self.unsel_pos[last] = idx
        self.sel_pos[cid] = len(self.selected)
        self.selected.append(cid)
        c = self.comps[cid]
        self.H += c.hours
        self.C += c.clips
        self.S += c.speakers
        for d in range(3):
            self.dh[d] += c.dh[d]
            self.dc[d] += c.dc[d]
        for ci, nclips in c.cat_clips:
            if 0 <= ci < len(self.cat):
                self.cat[ci] += nclips
        if c.max_speaker_hours > self.max_spk:
            self.max_spk = c.max_speaker_hours

    def remove(self, cid: str) -> None:
        idx = self.sel_pos.pop(cid)
        last = self.selected.pop()
        if idx < len(self.selected):
            self.selected[idx] = last
            self.sel_pos[last] = idx
        self.unsel_pos[cid] = len(self.unselected)
        self.unselected.append(cid)
        c = self.comps[cid]
        self.H -= c.hours
        self.C -= c.clips
        self.S -= c.speakers
        for d in range(3):
            self.dh[d] -= c.dh[d]
            self.dc[d] -= c.dc[d]
        for ci, nclips in c.cat_clips:
            if 0 <= ci < len(self.cat):
                self.cat[ci] -= nclips
        self.max_spk = self._max_excluding(None)


def _local_search(
    start_ids: Sequence[str],
    comps: Dict[str, SelComp],
    p: SelectionParams,
    weights: Tuple[float, float, float],
    seed: int,
    max_iters: int = 30000,
) -> Tuple[List[str], float]:
    state = _MutableState(comps, start_ids, p, weights)
    cur = state.cur
    best_sel = sorted(state.selected)
    best_obj = cur
    rng = random.Random(seed)
    for _ in range(max_iters):
        if not state.selected:
            move = 0
        elif not state.unselected:
            move = 1
        else:
            r = rng.random()
            move = 0 if r < 0.17 else (1 if r < 0.34 else 2)
        if move == 0:  # add random unselected
            if not state.unselected:
                continue
            cid = state.unselected[rng.randrange(len(state.unselected))]
            comp = comps[cid]
            if state.H + comp.hours > p.max_hours * 1.10 + 1e-12:
                continue
            val = state.obj_add(comp)
            if val < cur - 1e-12:
                state.add(cid)
                cur = val
        elif move == 1:  # remove random selected (never forced/locked components)
            if not state.selected:
                continue
            cid = state.selected[rng.randrange(len(state.selected))]
            if cid in state.locked:
                continue
            val = state.obj_remove(cid)
            if val < cur - 1e-12:
                state.remove(cid)
                cur = val
        else:  # swap random selected/unselected (never swap out forced/locked)
            if not state.selected or not state.unselected:
                continue
            out_cid = state.selected[rng.randrange(len(state.selected))]
            if out_cid in state.locked:
                continue
            in_cid = state.unselected[rng.randrange(len(state.unselected))]
            in_comp = comps[in_cid]
            val = state.obj_swap(out_cid, in_comp)
            if val < cur - 1e-12:
                state.remove(out_cid)
                state.add(in_cid)
                cur = val
        if cur < best_obj - 1e-12:
            best_obj = cur
            best_sel = sorted(state.selected)

    # Deterministic best-improvement polish (add/remove passes).
    state = _MutableState(comps, best_sel, p, weights)
    cur = state.cur
    for _pass in range(4):
        improved = False
        # best remove
        best_delta = 0.0
        best_move: Optional[Tuple[str, Any]] = None
        for cid in sorted(state.selected):
            if cid in state.locked:
                continue
            val = state.obj_remove(cid)
            if val - cur < best_delta - 1e-12:
                best_delta = val - cur
                best_move = ("remove", cid)
        for cid in sorted(state.unselected):
            comp = comps[cid]
            if state.H + comp.hours > p.max_hours * 1.10 + 1e-12:
                continue
            val = state.obj_add(comp)
            if val - cur < best_delta - 1e-12:
                best_delta = val - cur
                best_move = ("add", cid)
        if best_move is not None:
            kind, cid = best_move
            if kind == "remove":
                cur = state.obj_remove(cid)
                state.remove(cid)
            else:
                cur = state.obj_add(comps[cid])
                state.add(cid)
            improved = True
            if cur < best_obj - 1e-12:
                best_obj = cur
                best_sel = sorted(state.selected)
        if not improved:
            break
    return best_sel, best_obj


def select_components(
    label: str,
    candidates: Sequence[Component],
    p: SelectionParams,
    cfg: Dict[str, Any],
) -> SelectionResult:
    if not candidates:
        raise ConstraintError(f"{label}: no eligible components to select")
    if p.category_cap > 0:
        all_cats = sorted({cat for c in candidates for cat in c.category_clips})
        cat_index = {cat: i for i, cat in enumerate(all_cats)}
        p.n_categories = len(all_cats)
    else:
        cat_index = None
        p.n_categories = 0
    sel_comps = sorted((comp_to_sel(c, cat_index) for c in candidates), key=lambda c: c.id)
    comp_map = {c.id: c for c in sel_comps}
    seed = int(cfg["seed"])

    greedy_results: List[Tuple[float, Tuple[str, ...], Tuple[float, float, float]]] = []
    seen: Set[Tuple[str, ...]] = set()
    for weights in _SELECTION_PROFILES:
        ids, obj = _greedy_select(sel_comps, p, weights)
        key = tuple(sorted(ids))
        if key not in seen:
            seen.add(key)
            greedy_results.append((obj, key, weights))
    greedy_results.sort(key=lambda t: (t[0], t[1]))
    if not greedy_results:
        raise ConstraintError(f"{label}: greedy selection returned no candidate state")

    # Run local search on up to two best distinct greedy states, using the profile that produced each.
    local_results: List[Tuple[float, Tuple[str, ...]]] = []
    for idx, (_obj, ids_key, weights) in enumerate(greedy_results[:2]):
        l_ids, l_obj = _local_search(ids_key, comp_map, p, weights, seed + 1009 * (idx + 1) + 17, max_iters=30000)
        l_key = tuple(sorted(l_ids))
        local_results.append((l_obj, l_key))
    local_results.sort(key=lambda t: (t[0], t[1]))
    best_obj, best_key = local_results[0]
    stats, violations = evaluate_selection(best_key, comp_map, p)
    if violations:
        # Also evaluate all local results in case objective tie ordering picked infeasible (should not happen).
        for obj, key in local_results[1:]:
            st, vio = evaluate_selection(key, comp_map, p)
            if not vio:
                best_obj, best_key, stats, violations = obj, key, st, vio
                break
    if violations:
        cand_stats = evaluate_selection([c.id for c in sel_comps], comp_map, p)[0]
        raise ConstraintError(
            f"{label}: could not satisfy hard constraints after greedy + local search. "
            f"Violations: {'; '.join(violations)}. "
            f"Best state: hours={stats['hours']:.4f}, clips={stats['clips']}, speakers={stats['speakers']}, "
            f"domain_hours={stats['domain_hours']}, domain_clips={stats['domain_clips']}, "
            f"max_speaker_hours_share={stats['max_speaker_hours_share']:.4f}. "
            f"Eligible candidates={len(sel_comps)}, total eligible hours={cand_stats['hours']:.4f}, "
            f"clips={cand_stats['clips']}, speakers={cand_stats['speakers']}."
        )
    return SelectionResult(selected_ids=list(best_key), objective=best_obj, stats=stats, violations=violations)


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
        # Small dataset: absolute 1.5-2.5 h bounds conflict with the 2% share window.
        # Share bounds win so "~2%" remains meaningful.
        test_lo, test_hi = test_share_lo, test_share_hi
    test_target = float(frac["test_pool"]) * H_core
    if test_target < test_lo:
        test_target = test_lo
    if test_target > test_hi:
        test_target = test_hi
    return {
        "dev_target": dev_target,
        "dev_lo": dev_lo,
        "dev_hi": dev_hi,
        "test_target": test_target,
        "test_lo": test_lo,
        "test_hi": test_hi,
        "test_share_lo": test_share_lo,
        "test_share_hi": test_share_hi,
    }


def test_ineligible_reason(comp: Component, cfg: Dict[str, Any], test_max_hours: float) -> Optional[str]:
    max_clips = int(cfg["max_clips_per_speaker_test"])
    max_share = float(cfg["max_speaker_hours_share_test"])
    if comp.tiers.get("G", 0) > 0:
        return "contains_tier_G"
    if comp.has_azizkhan_val:
        return "azizkhan_original_val"
    if comp.max_speaker_clips > max_clips:
        return f"speaker_has>{max_clips}_clips"
    if comp.hours > test_max_hours + 1e-9:
        return "component_hours>test_max_hours"
    if comp.max_speaker_hours > max_share * test_max_hours + 1e-9:
        return "speaker_hours_share_impossible"
    return None


def dev_ineligible_reason(comp: Component, cfg: Dict[str, Any], dev_max_hours: float) -> Optional[str]:
    max_clips = int(cfg["max_clips_per_speaker_dev"])
    max_share = float(cfg["max_speaker_hours_share_dev"])
    if comp.tiers.get("H", 0) > 0:
        return "contains_tier_H_test_only"
    if comp.max_speaker_clips > max_clips:
        return f"speaker_has>{max_clips}_clips"
    if comp.hours > dev_max_hours + 1e-9:
        return "component_hours>dev_max_hours"
    if comp.max_speaker_hours > max_share * dev_max_hours + 1e-9:
        return "speaker_hours_share_impossible"
    return None


# ---------------------------------------------------------------------------
# Stats / output / report / freeze
# ---------------------------------------------------------------------------


def compute_split_stats(
    rows: Sequence[Dict[str, Any]],
    quota_by_clip: Dict[str, str],
    category_by_clip: Optional[Dict[str, Optional[str]]] = None,
) -> Dict[str, Any]:
    hours = 0.0
    domain_hours = {d: 0.0 for d in DOMAINS}
    domain_clips = {d: 0 for d in DOMAINS}
    speaker_hours: Dict[str, float] = defaultdict(float)
    speaker_clips: Dict[str, int] = defaultdict(int)
    tiers: Counter = Counter()
    sources: Counter = Counter()
    category_clips: Counter = Counter()
    for r in rows:
        dur = float(r["duration_sec"])
        h = dur / 3600.0
        hours += h
        d = quota_by_clip[r["clip_id"]]
        domain_hours[d] += h
        domain_clips[d] += 1
        spk = str(r["speaker_id"])
        speaker_hours[spk] += h
        speaker_clips[spk] += 1
        tiers[str(r.get("label_tier", ""))] += 1
        sources[str(r.get("source_dataset", ""))] += 1
        if category_by_clip:
            cat = category_by_clip.get(r["clip_id"])
            if cat:
                category_clips[cat] += 1
    max_spk_hours = max(speaker_hours.values()) if speaker_hours else 0.0
    max_spk_clips = max(speaker_clips.values()) if speaker_clips else 0
    max_spk_hours_speaker = max(sorted(speaker_hours), key=lambda s: speaker_hours[s]) if speaker_hours else ""
    max_spk_clips_speaker = max(sorted(speaker_clips), key=lambda s: speaker_clips[s]) if speaker_clips else ""
    max_cat_clips = max(category_clips.values()) if category_clips else 0
    max_cat_name = max(sorted(category_clips), key=lambda c: category_clips[c]) if category_clips else ""
    return {
        "clips": len(rows),
        "speakers": len(speaker_hours),
        "hours": hours,
        "domain_hours": domain_hours,
        "domain_clips": domain_clips,
        "domain_hour_shares": {d: (domain_hours[d] / hours if hours > 0 else 0.0) for d in DOMAINS},
        "domain_clip_shares": {d: (domain_clips[d] / len(rows) if rows else 0.0) for d in DOMAINS},
        "tiers": dict(sorted(tiers.items())),
        "sources": dict(sorted(sources.items())),
        "category_clips": dict(sorted(category_clips.items())),
        "max_category_clips": max_cat_clips,
        "max_category_clips_name": max_cat_name,
        "max_category_clip_share": (max_cat_clips / len(rows)) if rows else 0.0,
        "max_speaker_hours": max_spk_hours,
        "max_speaker_hours_speaker": max_spk_hours_speaker,
        "max_speaker_hours_share": (max_spk_hours / hours) if hours > 0 else 0.0,
        "max_speaker_clips": max_spk_clips,
        "max_speaker_clips_speaker": max_spk_clips_speaker,
    }


def make_output_row(clip: Clip, internal_split: str, comp_id: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Return a release-schema-compatible row. `split` uses release names train|dev|test|external_test."""
    row = dict(clip.row)
    row["clip_id"] = clip.clip_id
    row["source_dataset"] = clip.source_dataset
    row["source_split"] = clip.source_split
    row["original_speaker_id"] = clip.original_speaker_id
    row["speaker_id"] = clip.speaker_id
    row["speaker_component_id"] = clip.speaker_component_id
    row["normalized_transcript"] = clip.clean_text
    row["duration_sec"] = clip.duration_sec
    row["domain"] = clip.domain
    if clip.english_ratio is not None:
        row["english_ratio"] = clip.english_ratio
    row["label_tier"] = clip.label_tier
    row["content_component_id"] = comp_id
    row["audio_component_id"] = clip.audio_component_id
    row["split"] = RELEASE_SPLIT[internal_split]
    row["split_version"] = str(cfg.get("split_version", "split-v1.0"))
    return row


def _set_intersection_stats(
    split_sets: Dict[str, Set[Any]],
    splits: Sequence[str],
    label: str,
) -> Tuple[Dict[str, int], Dict[str, Any]]:
    out: Dict[str, int] = {}
    samples: Dict[str, Any] = {}
    for i, a in enumerate(splits):
        for b in splits[i + 1 :]:
            inter = split_sets[a] & split_sets[b]
            key = f"{a}__vs__{b}"
            out[key] = len(inter)
            if inter:
                samples[key] = sorted(inter)[:5]
    return out, samples


def compute_cross_checks(
    rows_by_split: Dict[str, List[Dict[str, Any]]],
    clips_by_id: Dict[str, Clip],
    cfg: Dict[str, Any],
) -> Dict[str, Any]:
    splits = list(ALL_SPLITS)
    set_keys = ("speaker", "speaker_comp", "component", "exact", "shingle", "audio_sha", "pcm_sha", "audio_fp")
    sets: Dict[str, Dict[str, Set[Any]]] = {s: {k: set() for k in set_keys} for s in splits}
    for split in splits:
        for r in rows_by_split[split]:
            cid = r["clip_id"]
            c = clips_by_id[cid]
            sets[split]["speaker"].add(r["speaker_id"])
            sets[split]["speaker_comp"].add(r["speaker_component_id"])
            sets[split]["component"].add(r["content_component_id"])
            sets[split]["exact"].add(c.exact_key)
            sets[split]["shingle"].update(c.shingles)
            if r.get("audio_sha256"):
                sets[split]["audio_sha"].add(str(r["audio_sha256"]))
            if r.get("pcm_sha256"):
                sets[split]["pcm_sha"].add(str(r["pcm_sha256"]))
            if r.get("audio_fingerprint"):
                sets[split]["audio_fp"].add(str(r["audio_fingerprint"]))
    result: Dict[str, Any] = {"overlap_counts": {}, "samples": {}}
    for key, label in (
        ("speaker", "speaker"),
        ("speaker_comp", "speaker_component"),
        ("component", "component"),
        ("exact", "exact_text"),
        ("shingle", "content_shingles"),
        ("audio_sha", "audio_sha256"),
        ("pcm_sha", "pcm_sha256"),
        ("audio_fp", "audio_fingerprint"),
    ):
        counts, samples = _set_intersection_stats({s: sets[s][key] for s in splits}, splits, label)
        result["overlap_counts"][label] = counts
        result["samples"][label] = samples

    # MinHash/LSH cross-split near-duplicate check over output rows.
    num_perm = int(cfg["content"]["minhash_num_perm"])
    bands = int(cfg["content"]["minhash_bands"])
    rows_per_band = int(cfg["content"]["minhash_rows_per_band"])
    threshold = float(cfg["content"]["near_dup_jaccard"])
    a_perm, b_perm = make_minhash_permutations(num_perm, int(cfg["seed"]))
    sigs: Dict[str, Tuple[int, ...]] = {}
    split_of: Dict[str, str] = {}
    for split in splits:
        for r in rows_by_split[split]:
            cid = r["clip_id"]
            c = clips_by_id[cid]
            split_of[cid] = split
            if len(c.shingles) >= 2:
                sig = c.signature
                if sig is None:
                    sig = minhash_signature(c.shingles, a_perm, b_perm)
                    c.signature = sig
                sigs[cid] = sig
    buckets: Dict[Tuple[int, Tuple[int, ...]], List[str]] = defaultdict(list)
    for cid in sorted(sigs):
        sig = sigs[cid]
        for b in range(bands):
            buckets[(b, sig[b * rows_per_band : (b + 1) * rows_per_band])].append(cid)
    cross_pairs: Set[Tuple[str, str]] = set()
    for key in sorted(buckets):
        members = buckets[key]
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                x, y = members[i], members[j]
                if split_of[x] != split_of[y]:
                    cross_pairs.add((x, y) if x < y else (y, x))
    verified = []
    for x, y in sorted(cross_pairs):
        if jaccard(clips_by_id[x].shingles, clips_by_id[y].shingles) + 1e-12 >= threshold:
            verified.append((x, y, split_of[x], split_of[y]))
    result["minhash_cross_pairs"] = len(verified)
    result["minhash_cross_samples"] = verified[:5]
    result["minhash_cross_candidates"] = len(cross_pairs)

    # Cross-split short-text edit similarity (8..12 tokens, similarity >= 0.90).
    short_min_tokens = int(cfg["content"]["short_text_min_tokens"])
    short_k = int(cfg["content"]["shingle_words"])
    short_sim = float(cfg["content"]["short_text_edit_similarity"])
    short_tokens: Dict[str, Tuple[str, ...]] = {}
    for cid, c in clips_by_id.items():
        if cid in split_of and short_min_tokens <= len(c.tokens) < short_k:
            short_tokens[cid] = tuple(canonical_tokens(c.tokens))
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
                if split_of[x] != split_of[y]:
                    short_cross.add((x, y) if x < y else (y, x))
    short_verified = []
    for x, y in sorted(short_cross):
        if token_edit_similarity(short_tokens[x], short_tokens[y]) + 1e-12 >= short_sim:
            short_verified.append((x, y, split_of[x], split_of[y]))
    result["short_edit_cross_pairs"] = len(short_verified)
    result["short_edit_cross_samples"] = short_verified[:5]
    return result


def _fmt_hours(h: float) -> str:
    return f"{h:.4f}"


def _pct(x: float) -> str:
    return f"{100.0 * x:.2f}%"


def build_report(
    cfg: Dict[str, Any],
    config_sha: str,
    input_paths: Dict[str, Path],
    input_shas: Dict[str, str],
    manifest_core_count: int,
    manifest_external_count: int,
    core_retained: List[Clip],
    dropped: List[Tuple[Clip, str]],
    clips_by_id: Dict[str, Clip],
    components: List[Component],
    graph_stats: GraphStats,
    audio_stats: AudioPairStats,
    test_ineligible_counts: Counter,
    dev_ineligible_counts: Counter,
    eligible_test_components: List[Component],
    hours_bounds: Dict[str, float],
    test_result: SelectionResult,
    dev_result: SelectionResult,
    rows_by_split: Dict[str, List[Dict[str, Any]]],
    split_stats: Dict[str, Dict[str, Any]],
    cross_checks: Dict[str, Any],
    speaker_map_stats: Dict[str, Any],
    dedup_dropped_hours: float,
    quarantine_clips: List[Clip],
    test_share: float,
    dev_share: float,
    train_share: float,
    H_core: float,
    checks: List[Tuple[str, bool, str]],
    release_freeze_sha: str,
) -> str:
    lines: List[str] = []
    a = lines.append
    a("# WP-SPLIT Leakage & Split Report")
    a("")
    a(f"- report_format: `{REPORT_FORMAT}`")
    a(f"- builder_version: `{BUILDER_VERSION}`")
    a(f"- split_version: `{cfg.get('split_version', 'split-v1.0')}`")
    a(f"- config_sha256: `{config_sha}`")
    a(f"- split_freeze_sha256 (`split_freeze:v1`): `{release_freeze_sha}`")
    a(f"- seed: `{cfg['seed']}`")
    a("- deterministic: yes (no wall-clock timestamps; sorted outputs and components)")
    a("- file/release split names: `train.jsonl` -> `train`, `dev.jsonl` -> `dev`, `test_pool.jsonl` -> `test`, `external_fleurs_test.jsonl` -> `external_test`.")
    a("")
    a("## 1. Inputs and accounting")
    a("")
    a("| Item | Value |")
    a("|---|---:|")
    a(f"| manifest rows | {manifest_core_count + manifest_external_count} |")
    a(f"| manifest core rows | {manifest_core_count} |")
    a(f"| FLEURS official test rows (locked) | {manifest_external_count} |")
    a(f"| exact normalized-text duplicates dropped (core) | {len(dropped)} ({_fmt_hours(dedup_dropped_hours)} h) |")
    a(f"| core rows retained after exact dedup | {len(core_retained)} |")
    a(f"| core clips quarantined (linked to FLEURS official test) | {len(quarantine_clips)} ({_fmt_hours(sum(c.hours for c in quarantine_clips))} h) |")
    a(f"| assignable core hours H_core (train+dev+test_pool) | {_fmt_hours(H_core)} |")
    a("")
    a("Input digests (raw file SHA-256):")
    a("")
    a("| Input | SHA-256 |")
    a("|---|---|")
    for k in ("manifest", "audio_pairs", "speaker_map"):
        a(f"| `{input_paths[k].name}` | `{input_shas[k]}` |")
    a("")
    if dropped:
        by_src = Counter(c.source_dataset for c, _ in dropped)
        by_dom = Counter(c.domain for c, _ in dropped)
        a("Exact-dedup dropped clips by source: " + ", ".join(f"`{k}`={v}" for k, v in sorted(by_src.items())))
        a("")
        a("Exact-dedup dropped clips by domain: " + ", ".join(f"`{k}`={v}" for k, v in sorted(by_dom.items())))
        a("")
        a("Sample dropped duplicates (dropped -> kept canonical):")
        a("")
        for c, canon in dropped[:15]:
            a(f"- `{c.clip_id}` -> `{canon}` ({c.source_dataset}, {c.domain}, {c.duration_sec:.2f}s)")
        a("")
    if quarantine_clips:
        a("Core clips quarantined because their component contains FLEURS official test clips:")
        a("")
        for c in sorted(quarantine_clips, key=lambda x: x.clip_id)[:20]:
            a(f"- `{c.clip_id}` ({c.source_dataset}, speaker `{c.speaker_id}`, {c.duration_sec:.2f}s)")
        a("")
    a("## 2. Normalization and graph construction")
    a("")
    a("- Transcript normalization: prefers manifest `normalized_transcript` (norm-v1.0); Unicode NFKC, Urdu/Arabic digits -> ASCII, curly apostrophes -> ASCII, lowercase, apostrophes joined into tokens (`it's` -> `its`), decimal dots preserved, other punctuation removed, whitespace collapsed; non-Latin labels rejected. Output pattern `[a-z0-9. ]`.")
    a("- Exact text dedup: core clips grouped by exact normalized key; one canonical clip kept by `(label_tier rank, confidence, duration_sec, clip_id)` descending (H>G>S), other exact duplicates dropped and reported. FLEURS official test rows are never dropped.")
    a("- 13-word shingles: token-wise spelling-variant lexicon + digraph/letter phonetic normalization + vowel-sequence collapse + Soundex-like consonant skeleton; contiguous 13-word shingles. Clips shorter than 13 words use one whole-utterance fallback shingle (marked `__short__`) so canonical short variants still link; 8-12 token clips additionally link on normalized token edit similarity >= 0.90.")
    a(f"- MinHash/LSH: num_perm={cfg['content']['minhash_num_perm']}, bands={cfg['content']['minhash_bands']}, rows_per_band={cfg['content']['minhash_rows_per_band']}, verify Jaccard >= {cfg['content']['near_dup_jaccard']}; deterministic SplitMix64 permutations + BLAKE2b shingle hashes. Exact shared-shingle union is a superset of any verified Jaccard>=0.8 edge; LSH is retained as an independent second detector and audit statistic.")
    a(f"- Audio edges: exact `audio_sha256`, `pcm_sha256`, `audio_fingerprint` equality; WP-AUDIO pairs.jsonl schema accepted (`clip_a`/`clip_b`, `score`, `tier`, `role`); duplicate roles merged; `speaker_similarity` and `weak` tier excluded; `strong` tier merged; `review` tier merged={cfg['audio'].get('include_review_tier', True)}; pairs without tier use explicit decision / score >= {cfg['audio']['pair_similarity_threshold']} / undecided included={cfg['audio']['include_undecided_pairs']}.")
    a("- Speaker keys: namespace normalized via source aliases; member uppercased, zero padding stripped (`SPEAKER_0001` -> `SPEAKER_1`), category aliases normalized (`INTERVIEWS` -> `INTERVIEW`), `/` and invalid chars -> `_`, deterministic 64-char truncation. Speaker map merges aliases via union-find; canonical IDs are namespaced (`global:` prefix if map target lacks a namespace).")
    a(f"- Speaker namespace aliases: {len(cfg['source_namespace_aliases'])} entries. Map stats: {speaker_map_stats}.")
    a("- Domain strata: release `domain` is `code_switched|pure_urdu|pakistani_english`; quota stratum `english_heavy` = `pakistani_english` or `code_switched` with `english_ratio >= 0.50`; `cs` = other `code_switched`; `pure_urdu` = `pure_urdu`. Domain inference thresholds: cs_min_ratio={cfg['domain_inference']['cs_min_ratio']}, english_heavy_min_ratio={cfg['domain_inference']['english_heavy_min_ratio']}.")
    a("")
    a("| Graph statistic | Count |")
    a("|---|---:|")
    a(f"| exact-text groups merged | {graph_stats.exact_text_groups} |")
    a(f"| exact-text union operations | {graph_stats.exact_text_unions} |")
    a(f"| speaker groups merged | {graph_stats.speaker_groups} |")
    a(f"| speaker union operations | {graph_stats.speaker_unions} |")
    a(f"| unique normalized shingles indexed | {graph_stats.shingle_index_size} |")
    a(f"| exact-shingle match events | {graph_stats.shingle_match_events} |")
    a(f"| exact-shingle union operations | {graph_stats.shingle_unions} |")
    a(f"| MinHash signature rows (>=2 shingles) | {graph_stats.lsh_signature_rows} |")
    a(f"| LSH buckets | {graph_stats.lsh_buckets} |")
    a(f"| LSH candidate pairs | {graph_stats.lsh_candidate_pairs} |")
    a(f"| LSH verified near-duplicate edges (Jaccard >= threshold) | {graph_stats.lsh_verified_edges} |")
    a(f"| LSH union operations | {graph_stats.lsh_unions} |")
    a(f"| short-text edit candidates (8-12 tokens) | {graph_stats.short_edit_candidates} |")
    a(f"| short-text edit verified edges (cross-component, sim >= threshold) | {graph_stats.short_edit_verified_edges} |")
    a(f"| short-text edit union operations | {graph_stats.short_edit_unions} |")
    a(f"| exact audio_sha256 groups / unions | {graph_stats.exact_audio_sha_groups} / {graph_stats.exact_audio_sha_unions} |")
    a(f"| exact pcm_sha256 groups / unions | {graph_stats.exact_audio_pcm_groups} / {graph_stats.exact_audio_pcm_unions} |")
    a(f"| exact audio_fingerprint groups / unions | {graph_stats.exact_audio_fp_groups} / {graph_stats.exact_audio_fp_unions} |")
    a(f"| audio pairs total | {audio_stats.total} |")
    a(f"| audio pairs included | {audio_stats.included} (strong tier={audio_stats.included_strong}, review tier={audio_stats.included_review}, decision/score/undecided={audio_stats.included_score_or_undecided}) |")
    a(f"| audio pairs excluded: explicit non-duplicate decision | {audio_stats.excluded_decision} |")
    a(f"| audio pairs excluded: non-duplicate role (speaker_similarity) | {audio_stats.excluded_role} |")
    a(f"| audio pairs excluded: weak tier | {audio_stats.excluded_tier_weak} |")
    a(f"| audio pairs excluded: review tier (include_review_tier=false) | {audio_stats.excluded_tier_review} |")
    a(f"| audio pairs excluded below score threshold | {audio_stats.excluded_threshold} |")
    a(f"| audio pairs excluded undecided | {audio_stats.excluded_undecided} |")
    a(f"| audio pairs with unknown clip ids | {audio_stats.unknown_endpoints} |")
    a(f"| audio pairs with inactive (dedup-dropped) endpoint | {audio_stats.inactive_endpoints} |")
    a(f"| audio active edges | {audio_stats.active_edges} |")
    a(f"| audio union operations | {audio_stats.unions} |")
    a("")
    non_locked = [c for c in components if not c.is_locked_fleurs]
    locked = [c for c in components if c.is_locked_fleurs]
    a(f"Components: {len(components)} total, {len(non_locked)} assignable core, {len(locked)} locked-FLEURS. "
      f"Test-eligible components: {len(eligible_test_components)}. Test-ineligible reasons: "
      + ", ".join(f"`{k}`={v}" for k, v in sorted(test_ineligible_counts.items())))
    a(f"Dev-ineligible (remaining components) reasons: "
      + (", ".join(f"`{k}`={v}" for k, v in sorted(dev_ineligible_counts.items())) if dev_ineligible_counts else "none"))
    a("")
    a("Largest assignable components (whole components are never split):")
    a("")
    a("| Component | Clips | Hours | Speakers | Max clips/speaker | Max speaker hours |")
    a("|---|---:|---:|---:|---:|---:|")
    for c in sorted(non_locked, key=lambda x: (-x.hours, x.id))[:10]:
        a(f"| `{c.id}` | {c.clips} | {_fmt_hours(c.hours)} | {len(c.speaker_ids)} | {c.max_speaker_clips} | {_fmt_hours(c.max_speaker_hours)} |")
    a("")
    a("## 3. Split summary")
    a("")
    a("Shares are of assignable core hours `H_core` (train+dev+test_pool); external FLEURS test is not part of H_core. "
      "Domain columns are quota strata (CS / pure Urdu / English-heavy); release `domain` values remain `code_switched|pure_urdu|pakistani_english`.")
    a("")
    a("| Split (release name) | Clips | Speakers | Hours | Share of H_core | CS h | Pure h | Eng-heavy h | CS share | Pure share | Eng share |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    share_map = {"train": train_share, "dev": dev_share, "test_pool": test_share, "external_fleurs_test": None}
    for split in ALL_SPLITS:
        st = split_stats[split]
        sh = "n/a" if share_map[split] is None else _pct(share_map[split])
        a(
            f"| {split} ({RELEASE_SPLIT[split]}) | {st['clips']} | {st['speakers']} | {_fmt_hours(st['hours'])} | {sh} | "
            f"{_fmt_hours(st['domain_hours']['cs'])} | {_fmt_hours(st['domain_hours']['pure_urdu'])} | "
            f"{_fmt_hours(st['domain_hours']['english_heavy'])} | {_pct(st['domain_hour_shares']['cs'])} | "
            f"{_pct(st['domain_hour_shares']['pure_urdu'])} | {_pct(st['domain_hour_shares']['english_heavy'])} |"
        )
    a("")
    a("Domain clip counts / clip shares:")
    a("")
    a("| Split | CS clips (share) | Pure clips (share) | Eng-heavy clips (share) | Label tiers | Sources |")
    a("|---|---:|---:|---:|---|---|")
    for split in ALL_SPLITS:
        st = split_stats[split]
        a(
            f"| {split} | {st['domain_clips']['cs']} ({_pct(st['domain_clip_shares']['cs'])}) | "
            f"{st['domain_clips']['pure_urdu']} ({_pct(st['domain_clip_shares']['pure_urdu'])}) | "
            f"{st['domain_clips']['english_heavy']} ({_pct(st['domain_clip_shares']['english_heavy'])}) | "
            f"{st['tiers']} | {st['sources']} |"
        )
    a("")
    a("## 4. Test-pool / dev constraint checks")
    a("")
    q = cfg["domain_quotas"]
    tol = cfg["domain_quota_tolerance"]
    a(f"- Target hours: dev={_fmt_hours(hours_bounds['dev_target'])} [{_fmt_hours(hours_bounds['dev_lo'])}, {_fmt_hours(hours_bounds['dev_hi'])}]; "
      f"test_pool={_fmt_hours(hours_bounds['test_target'])} [{_fmt_hours(hours_bounds['test_lo'])}, {_fmt_hours(hours_bounds['test_hi'])}].")
    a(f"- Test hours: {_fmt_hours(split_stats['test_pool']['hours'])}; share={_pct(test_share)}; clips={split_stats['test_pool']['clips']}; speakers={split_stats['test_pool']['speakers']}.")
    a(f"- Test max clips/speaker: {split_stats['test_pool']['max_speaker_clips']} (cap {cfg['max_clips_per_speaker_test']}).")
    a(f"- Test max speaker hours share: {_pct(split_stats['test_pool']['max_speaker_hours_share'])} "
      f"(cap {_pct(cfg['max_speaker_hours_share_test'])}; speaker `{split_stats['test_pool']['max_speaker_hours_speaker']}`).")
    a(f"- Domain quotas (duration share, test_pool): CS {_pct(q['cs'])} +/- {100*tol:.1f}pp, Pure {_pct(q['pure_urdu'])} +/- {100*tol:.1f}pp, Eng-heavy {_pct(q['english_heavy'])} +/- {100*tol:.1f}pp; "
      f"dev tolerance +/- {100*float(cfg['dev_domain_quota_tolerance']):.1f}pp.")
    a(f"- Dev: speakers={split_stats['dev']['speakers']} (min {cfg['min_dev_speakers']}), clips={split_stats['dev']['clips']} (min {cfg['min_dev_clips']}), "
      f"max clips/speaker={split_stats['dev']['max_speaker_clips']} (cap {cfg['max_clips_per_speaker_dev']}), "
      f"max speaker hours share={_pct(split_stats['dev']['max_speaker_hours_share'])} (cap {_pct(cfg['max_speaker_hours_share_dev'])}).")
    _tc = split_stats["test_pool"]["category_clips"]
    a(f"- Test category clip share cap {_pct(cfg['max_test_category_clip_share'])}: "
      + (f"max={_pct(split_stats['test_pool']['max_category_clip_share'])} ({split_stats['test_pool']['max_category_clips_name']}); clips={_tc}"
         if _tc else "not applicable (no speaker category encoded in raw speaker IDs)."))
    # Soft source/speaker dominance flags from WP-SPEC §3.3.
    _dominance_notes: List[str] = []
    for _sp in ("train", "dev", "test_pool"):
        _src_hours: Dict[str, float] = defaultdict(float)
        for _r in rows_by_split[_sp]:
            _src_hours[str(_r.get("source_dataset", ""))] += float(_r["duration_sec"]) / 3600.0
        _sh = split_stats[_sp]["hours"]
        if _sh > 0 and _src_hours:
            _top_src, _top_h = max(sorted(_src_hours), key=lambda s: _src_hours[s]), max(_src_hours.values())
            if _top_h / _sh > 0.60:
                _dominance_notes.append(f"source_dominance: {_sp} `{_top_src}` = {_pct(_top_h/_sh)} (>60%)")
    if split_stats["train"]["hours"] > 0 and split_stats["train"]["max_speaker_hours_share"] > 0.02:
        _dominance_notes.append(
            f"speaker_dominance: train speaker `{split_stats['train']['max_speaker_hours_speaker']}` = "
            f"{_pct(split_stats['train']['max_speaker_hours_share'])} (>2% soft cap)"
        )
    a("- Soft dominance flags: " + ("; ".join(_dominance_notes) if _dominance_notes else "none"))
    a("")
    a("| Check | Result | Detail |")
    a("|---|---|---|")
    for name, ok, detail in checks:
        a(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    a("")
    a("## 5. Leakage checks across splits")
    a("")
    a("Pairwise overlap counts include train/dev/test_pool and external_fleurs_test. All must be zero.")
    a("")
    pairs = [f"{x}__vs__{y}" for i, x in enumerate(ALL_SPLITS) for y in ALL_SPLITS[i + 1 :]]
    a("| Leakage type | " + " | ".join(f"`{p}`" for p in pairs) + " |")
    a("|---|" + "---:|" * len(pairs))
    for label in ("speaker", "speaker_component", "component", "exact_text", "content_shingles", "audio_sha256", "pcm_sha256", "audio_fingerprint"):
        counts = cross_checks["overlap_counts"][label]
        a(f"| {label} | " + " | ".join(str(counts.get(p, 0)) for p in pairs) + " |")
    a("")
    a(f"- Short-text edit near-duplicates across splits (8-12 tokens, similarity >= {cfg['content']['short_text_edit_similarity']}): {cross_checks['short_edit_cross_pairs']}.")
    a(f"- MinHash/LSH cross-split near-duplicates (Jaccard >= {cfg['content']['near_dup_jaccard']}): {cross_checks['minhash_cross_pairs']} "
      f"(candidate pairs={cross_checks['minhash_cross_candidates']}).")
    a("- Exact normalized-text duplicates inside core (train+dev+test_pool): "
      f"{split_stats.get('_core_exact_dupes', 0)} (must be 0).")
    a("")
    a("## 6. Config used")
    a("")
    a("```json")
    a(json.dumps(cfg, ensure_ascii=False, indent=2, sort_keys=True))
    a("```")
    a("")
    return "\n".join(lines)


def compute_release_freeze_hash(rows_by_split: Dict[str, List[Dict[str, Any]]]) -> str:
    """WP-SPEC split_freeze:v1 over (clip_id, release split, content_component_id), bytewise sorted."""
    assignments: List[Tuple[str, str, str]] = []
    for split in ALL_SPLITS:
        release = RELEASE_SPLIT[split]
        for r in rows_by_split[split]:
            assignments.append((str(r["clip_id"]), release, str(r["content_component_id"])))
    assignments.sort(key=lambda t: t[0].encode("utf-8"))
    canonical = RELEASE_FREEZE_FORMAT + "\n" + "".join(
        f"{cid}\t{rel}\t{comp}\n" for cid, rel, comp in assignments
    )
    return sha256_bytes(canonical.encode("utf-8"))


def make_freeze_text(
    config_sha: str,
    manifest_sha: str,
    audio_sha: str,
    speaker_sha: str,
    config_json: str,
    file_hashes: Dict[str, str],
    release_freeze_sha: str,
    split_version: str,
) -> Tuple[str, str]:
    file_lines = "".join(f"{file_hashes[name]}  {name}\n" for name in sorted(file_hashes))
    root_payload = (
        FREEZE_FORMAT
        + "\n"
        + config_sha
        + "\n"
        + manifest_sha
        + "\n"
        + audio_sha
        + "\n"
        + speaker_sha
        + "\n"
        + file_lines
    )
    freeze_hash = sha256_bytes(root_payload.encode("utf-8"))
    lines = [
        f"# format={FREEZE_FORMAT}",
        f"# freeze_hash={freeze_hash}",
        f"# split_freeze_sha256={release_freeze_sha}",
        f"# split_version={split_version}",
        f"# config_sha256={config_sha}",
        f"# manifest_sha256={manifest_sha}",
        f"# audio_pairs_sha256={audio_sha}",
        f"# speaker_map_sha256={speaker_sha}",
        f"# config_json={config_json}",
    ]
    for name in sorted(file_hashes):
        lines.append(f"{file_hashes[name]}  {name}")
    return "\n".join(lines) + "\n", freeze_hash


# ---------------------------------------------------------------------------
# Main build
# ---------------------------------------------------------------------------


def run_build(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    audio_path = Path(args.audio_pairs)
    speaker_map_path = Path(args.speaker_map)
    out_dir = Path(args.out_dir)
    overrides: Dict[str, Any] = {
        "seed": args.seed,
        "content.near_dup_jaccard": args.near_dup_jaccard,
        "content.minhash_num_perm": args.minhash_num_perm,
        "content.minhash_bands": args.minhash_bands,
        "content.minhash_rows_per_band": args.minhash_rows,
        "audio.pair_similarity_threshold": args.audio_sim_threshold,
        "min_test_speakers": args.min_test_speakers,
        "min_test_clips": args.min_test_clips,
        "min_test_hours": args.min_test_hours,
        "max_test_hours": args.max_test_hours,
        "max_clips_per_speaker_test": args.max_clips_per_speaker_test,
        "max_speaker_hours_share_test": args.max_speaker_hours_share,
        "min_dev_speakers": args.min_dev_speakers,
        "min_dev_clips": args.min_dev_clips,
        "max_clips_per_speaker_dev": args.max_clips_per_speaker_dev,
        "max_speaker_hours_share_dev": args.max_speaker_hours_share_dev,
        "max_test_category_clip_share": args.max_test_category_share,
        "domain_quota_tolerance": args.domain_quota_tolerance,
        "dev_domain_quota_tolerance": args.dev_domain_quota_tolerance,
        "fraction_tolerance_abs": args.fraction_tolerance,
    }
    if args.no_dev_domain_quotas:
        overrides["enforce_dev_domain_quotas"] = False
    cfg = load_config(Path(args.config) if args.config else None, overrides)
    config_json = canonical_json(cfg)
    config_sha = sha256_bytes(config_json.encode("utf-8"))

    # Refuse to silently overwrite a frozen output directory.
    if out_dir.exists() and not args.force:
        existing = [n for n in (*SPLIT_FILES, "freeze.sha256") if (out_dir / n).exists()]
        if existing:
            raise ValidationError(
                f"output directory already contains {existing}; pass --force to overwrite a frozen split"
            )
    if not out_dir.exists():
        out_dir.mkdir(parents=True, exist_ok=True)
    if not out_dir.is_dir():
        raise ValidationError(f"out-dir is not a directory: {out_dir}")

    alias_map = build_ns_alias_map(cfg["source_namespace_aliases"])
    resolver = load_speaker_map(speaker_map_path, alias_map)
    manifest_core, manifest_external = load_manifest(manifest_path, cfg, alias_map, resolver)
    manifest_clip_ids = {c.clip_id for c in manifest_core} | {c.clip_id for c in manifest_external}
    all_manifest_namespaced = {c.namespaced_speaker for c in manifest_core + manifest_external}
    mapped_aliases_used = len(resolver.aliases & all_manifest_namespaced)
    mapped_aliases_unused = len(resolver.aliases - all_manifest_namespaced)
    speaker_map_stats = {
        "mappings_loaded": resolver.mapping_count,
        "aliases_matching_manifest": mapped_aliases_used,
        "aliases_not_in_manifest": mapped_aliases_unused,
        "canonical_groups": len(set(resolver.label_by_root.values())),
    }

    # Exact normalized-text dedup among core clips only.
    core_retained, dropped = dedup_exact_text(manifest_core, cfg)
    dedup_dropped_hours = sum(c.hours for c, _ in dropped)

    audio_pairs, audio_stats = load_audio_pairs(audio_path, manifest_clip_ids, cfg)

    all_clips: List[Clip] = core_retained + manifest_external
    clips_by_id: Dict[str, Clip] = {c.clip_id: c for c in all_clips}
    # All clip ids including dropped rows are needed for inactive audio pair accounting.
    manifest_ids_sorted = sorted(manifest_clip_ids)
    core_retained_ids = [c.clip_id for c in core_retained]
    external_ids = [c.clip_id for c in manifest_external]
    active_ids = sorted(clips_by_id)

    dsu, components, graph_stats = build_graph(
        clips_by_id, active_ids, core_retained_ids, audio_pairs, cfg, audio_stats
    )

    locked_components = [c for c in components if c.is_locked_fleurs]
    core_components = [c for c in components if not c.is_locked_fleurs]
    quarantine_clips: List[Clip] = []
    for comp in locked_components:
        for cid in comp.quarantined_core_clip_ids:
            quarantine_clips.append(clips_by_id[cid])
    quarantine_clips.sort(key=lambda c: c.clip_id)
    if cfg["fleurs"]["lock_official_test"] and not locked_components and manifest_external:
        raise ConstraintError("internal error: FLEURS official test rows exist but no locked component found")

    H_core = sum(c.hours for c in core_retained) - sum(c.hours for c in quarantine_clips)
    if H_core <= 0:
        raise ConstraintError("assignable core hours after dedup/quarantine is zero")
    bounds = compute_hours_bounds(H_core, cfg)
    quotas = tuple(float(cfg["domain_quotas"][d]) for d in DOMAINS)

    # Test eligibility and ineligible reasons. Tier H components are test-only and forced.
    test_max_hours = bounds["test_hi"]
    eligible_test_components: List[Component] = []
    ineligible_counts: Counter = Counter()
    forced_h_ids: List[str] = []
    for comp in core_components:
        reason = test_ineligible_reason(comp, cfg, test_max_hours)
        if reason is None:
            eligible_test_components.append(comp)
            if comp.tiers.get("H", 0) > 0:
                forced_h_ids.append(comp.id)
        else:
            ineligible_counts[reason] += 1
            if comp.tiers.get("H", 0) > 0:
                raise ConstraintError(
                    f"H-tier (test-only) component {comp.id} is not test-eligible: {reason}. "
                    "H clips cannot be placed in train/dev; fix speaker caps or component."
                )

    test_params = SelectionParams(
        target_hours=bounds["test_target"],
        min_hours=bounds["test_lo"],
        max_hours=bounds["test_hi"],
        quotas=quotas,
        quota_tol=float(cfg["domain_quota_tolerance"]),
        enforce_quotas=True,
        min_speakers=int(cfg["min_test_speakers"]),
        min_clips=int(cfg["min_test_clips"]),
        max_speaker_share=float(cfg["max_speaker_hours_share_test"]),
        enforce_speaker_share=True,
        clip_min_per_domain=True,
        forced_ids=tuple(sorted(forced_h_ids)),
        category_cap=float(cfg["max_test_category_clip_share"]),
    )
    test_result = select_components("test_pool", eligible_test_components, test_params, cfg)
    test_ids = set(test_result.selected_ids)

    remaining_for_dev = [c for c in core_components if c.id not in test_ids]
    dev_max_hours = bounds["dev_hi"]
    dev_candidates: List[Component] = []
    dev_ineligible_counts: Counter = Counter()
    for comp in remaining_for_dev:
        reason = dev_ineligible_reason(comp, cfg, dev_max_hours)
        if reason is None:
            dev_candidates.append(comp)
        else:
            dev_ineligible_counts[reason] += 1
    dev_params = SelectionParams(
        target_hours=bounds["dev_target"],
        min_hours=bounds["dev_lo"],
        max_hours=bounds["dev_hi"],
        quotas=quotas,
        quota_tol=float(cfg["dev_domain_quota_tolerance"]),
        enforce_quotas=bool(cfg["enforce_dev_domain_quotas"]),
        min_speakers=int(cfg["min_dev_speakers"]),
        min_clips=int(cfg["min_dev_clips"]),
        max_speaker_share=float(cfg["max_speaker_hours_share_dev"]),
        enforce_speaker_share=True,
        clip_min_per_domain=False,
    )
    dev_result = select_components("dev", dev_candidates, dev_params, cfg)
    dev_ids = set(dev_result.selected_ids)

    train_components = [c for c in remaining_for_dev if c.id not in dev_ids]
    train_ids = {c.id for c in train_components}
    if test_ids & dev_ids or test_ids & train_ids or dev_ids & train_ids:
        raise ConstraintError("internal error: component assigned to multiple splits")

    comp_by_id = {c.id: c for c in components}
    rows_by_split: Dict[str, List[Dict[str, Any]]] = {s: [] for s in ALL_SPLITS}
    for comp in core_components:
        if comp.id in test_ids:
            split = "test_pool"
        elif comp.id in dev_ids:
            split = "dev"
        else:
            split = "train"
        for cid in comp.clip_ids:
            rows_by_split[split].append(make_output_row(clips_by_id[cid], split, comp.id, cfg))
    for comp in locked_components:
        for cid in comp.external_clip_ids:
            rows_by_split["external_fleurs_test"].append(
                make_output_row(clips_by_id[cid], "external_fleurs_test", comp.id, cfg)
            )
    for split in ALL_SPLITS:
        rows_by_split[split].sort(key=lambda r: r["clip_id"])

    # Cross checks and summary stats.
    quota_by_clip = {cid: c.quota_domain for cid, c in clips_by_id.items()}
    category_by_clip = {cid: c.category for cid, c in clips_by_id.items()}
    split_stats = {s: compute_split_stats(rows_by_split[s], quota_by_clip, category_by_clip) for s in ALL_SPLITS}
    H_check = sum(split_stats[s]["hours"] for s in CORE_SPLITS)
    if abs(H_check - H_core) > 1e-6 * max(1.0, H_core):
        raise ConstraintError(f"internal accounting mismatch: split hours {H_check} vs H_core {H_core}")
    test_share = split_stats["test_pool"]["hours"] / H_core
    dev_share = split_stats["dev"]["hours"] / H_core
    train_share = split_stats["train"]["hours"] / H_core

    cross_checks = compute_cross_checks(rows_by_split, clips_by_id, cfg)

    # Core exact duplicate check (should be zero after dedup).
    core_exact = Counter()
    for s in CORE_SPLITS:
        for r in rows_by_split[s]:
            core_exact[clips_by_id[r["clip_id"]].exact_key] += 1
    core_exact_dupes = sum(v - 1 for v in core_exact.values() if v > 1)
    split_stats["_core_exact_dupes"] = core_exact_dupes

    # Build checks list.
    checks: List[Tuple[str, bool, str]] = []
    eps = 1e-9

    def add_check(name: str, ok: bool, detail: str) -> None:
        checks.append((name, bool(ok), detail))

    add_check(
        "test speakers >= min",
        split_stats["test_pool"]["speakers"] >= int(cfg["min_test_speakers"]),
        f"{split_stats['test_pool']['speakers']} >= {cfg['min_test_speakers']}",
    )
    add_check(
        "test clips >= min",
        split_stats["test_pool"]["clips"] >= int(cfg["min_test_clips"]),
        f"{split_stats['test_pool']['clips']} >= {cfg['min_test_clips']}",
    )
    add_check(
        "test clips per speaker <= cap",
        split_stats["test_pool"]["max_speaker_clips"] <= int(cfg["max_clips_per_speaker_test"]),
        f"max={split_stats['test_pool']['max_speaker_clips']} <= {cfg['max_clips_per_speaker_test']}",
    )
    add_check(
        "test max speaker hours share <= cap",
        split_stats["test_pool"]["max_speaker_hours_share"] <= float(cfg["max_speaker_hours_share_test"]) + eps,
        f"{_pct(split_stats['test_pool']['max_speaker_hours_share'])} <= {_pct(cfg['max_speaker_hours_share_test'])}",
    )
    add_check(
        "test hours within bounds",
        bounds["test_lo"] - eps <= split_stats["test_pool"]["hours"] <= bounds["test_hi"] + eps,
        f"{_fmt_hours(split_stats['test_pool']['hours'])} in [{_fmt_hours(bounds['test_lo'])}, {_fmt_hours(bounds['test_hi'])}]",
    )
    add_check(
        "test hours share ~2%",
        float(cfg["target_fractions"]["test_pool"]) - float(cfg["fraction_tolerance_abs"]) - eps
        <= test_share
        <= float(cfg["target_fractions"]["test_pool"]) + float(cfg["fraction_tolerance_abs"]) + eps,
        _pct(test_share),
    )
    add_check(
        "dev hours share ~2%",
        float(cfg["target_fractions"]["dev"]) - float(cfg["fraction_tolerance_abs"]) - eps
        <= dev_share
        <= float(cfg["target_fractions"]["dev"]) + float(cfg["fraction_tolerance_abs"]) + eps,
        _pct(dev_share),
    )
    add_check(
        "train hours share in [floor, ceiling]",
        float(cfg["train_share_floor"]) - eps <= train_share <= float(cfg["train_share_ceiling"]) + eps,
        f"{_pct(train_share)} in [{_pct(cfg['train_share_floor'])}, {_pct(cfg['train_share_ceiling'])}]",
    )
    for d in DOMAINS:
        sh = split_stats["test_pool"]["domain_hour_shares"][d]
        qd = float(cfg["domain_quotas"][d])
        add_check(
            f"test domain hours quota {d}",
            abs(sh - qd) <= float(cfg["domain_quota_tolerance"]) + eps,
            f"{_pct(sh)} vs {_pct(qd)} +/- {100*float(cfg['domain_quota_tolerance']):.1f}pp",
        )
        need = qd * int(cfg["min_test_clips"])
        add_check(
            f"test domain clips minimum {d}",
            split_stats["test_pool"]["domain_clips"][d] + eps >= need,
            f"{split_stats['test_pool']['domain_clips'][d]} >= {need:.2f}",
        )
    add_check(
        "dev speakers >= min",
        split_stats["dev"]["speakers"] >= int(cfg["min_dev_speakers"]),
        f"{split_stats['dev']['speakers']} >= {cfg['min_dev_speakers']}",
    )
    add_check(
        "dev clips >= min",
        split_stats["dev"]["clips"] >= int(cfg["min_dev_clips"]),
        f"{split_stats['dev']['clips']} >= {cfg['min_dev_clips']}",
    )
    add_check(
        "dev clips per speaker <= cap",
        split_stats["dev"]["max_speaker_clips"] <= int(cfg["max_clips_per_speaker_dev"]),
        f"max={split_stats['dev']['max_speaker_clips']} <= {cfg['max_clips_per_speaker_dev']}",
    )
    add_check(
        "dev max speaker hours share <= cap",
        split_stats["dev"]["max_speaker_hours_share"] <= float(cfg["max_speaker_hours_share_dev"]) + eps,
        f"{_pct(split_stats['dev']['max_speaker_hours_share'])} <= {_pct(cfg['max_speaker_hours_share_dev'])}",
    )
    if cfg["enforce_dev_domain_quotas"]:
        for d in DOMAINS:
            sh = split_stats["dev"]["domain_hour_shares"][d]
            qd = float(cfg["domain_quotas"][d])
            add_check(
                f"dev domain hours quota {d}",
                abs(sh - qd) <= float(cfg["dev_domain_quota_tolerance"]) + eps,
                f"{_pct(sh)} vs {_pct(qd)} +/- {100*float(cfg['dev_domain_quota_tolerance']):.1f}pp",
            )
    add_check(
        "tier rule: no G in test_pool",
        split_stats["test_pool"]["tiers"].get("G", 0) == 0,
        f"G clips in test_pool={split_stats['test_pool']['tiers'].get('G', 0)}",
    )
    add_check(
        "tier rule: no H in train/dev",
        split_stats["train"]["tiers"].get("H", 0) == 0 and split_stats["dev"]["tiers"].get("H", 0) == 0,
        f"H clips train={split_stats['train']['tiers'].get('H', 0)}, dev={split_stats['dev']['tiers'].get('H', 0)}",
    )
    add_check(
        "tier rule: external_test is tier S only",
        all(r.get("label_tier") == "S" for r in rows_by_split["external_fleurs_test"]),
        f"external tiers={split_stats['external_fleurs_test']['tiers']}",
    )
    _test_cat_clips = split_stats["test_pool"]["category_clips"]
    add_check(
        "test category clip share <= cap",
        (not _test_cat_clips) or split_stats["test_pool"]["max_category_clip_share"] <= float(cfg["max_test_category_clip_share"]) + eps,
        (
            f"max={_pct(split_stats['test_pool']['max_category_clip_share'])} ({split_stats['test_pool']['max_category_clips_name']}) <= {_pct(cfg['max_test_category_clip_share'])}"
            if _test_cat_clips
            else "not applicable: no speaker category encoded in raw speaker IDs"
        ),
    )
    add_check("core exact normalized-text duplicates", core_exact_dupes == 0, f"{core_exact_dupes} duplicates")
    for label in ("speaker", "speaker_component", "component", "exact_text", "content_shingles", "audio_sha256", "pcm_sha256", "audio_fingerprint"):
        total = sum(cross_checks["overlap_counts"][label].values())
        add_check(f"cross-split overlap {label}", total == 0, f"{total} overlap(s)")
    add_check(
        "cross-split short-text edit near-duplicates",
        cross_checks["short_edit_cross_pairs"] == 0,
        f"{cross_checks['short_edit_cross_pairs']} verified cross pair(s)",
    )
    add_check(
        "cross-split MinHash/LSH near-duplicates",
        cross_checks["minhash_cross_pairs"] == 0,
        f"{cross_checks['minhash_cross_pairs']} verified cross pair(s)",
    )
    add_check(
        "FLEURS official test locked separately",
        all(r.get("split") == "external_test" for r in rows_by_split["external_fleurs_test"])
        and not any(
            clips_by_id[r["clip_id"]].is_fleurs_test
            for s in CORE_SPLITS
            for r in rows_by_split[s]
        )
        and (not cfg["fleurs"]["require_test_rows"] or len(rows_by_split["external_fleurs_test"]) > 0),
        f"{len(rows_by_split['external_fleurs_test'])} external FLEURS test row(s); core rows with FLEURS test=0",
    )
    add_check(
        "whole-component integrity",
        len(components) == len(core_components) + len(locked_components),
        "every output row carries content_component_id; components assigned atomically",
    )
    release_freeze_sha = compute_release_freeze_hash(rows_by_split)
    failed = [name for name, ok, _ in checks if not ok]
    if failed:
        raise ConstraintError("post-selection verification failed: " + "; ".join(failed))

    # Write report then files then freeze.
    report = build_report(
        cfg=cfg,
        config_sha=config_sha,
        input_paths={"manifest": manifest_path, "audio_pairs": audio_path, "speaker_map": speaker_map_path},
        input_shas={
            "manifest": sha256_file(manifest_path),
            "audio_pairs": sha256_file(audio_path),
            "speaker_map": sha256_file(speaker_map_path),
        },
        manifest_core_count=len(manifest_core),
        manifest_external_count=len(manifest_external),
        core_retained=core_retained,
        dropped=dropped,
        clips_by_id=clips_by_id,
        components=components,
        graph_stats=graph_stats,
        audio_stats=audio_stats,
        test_ineligible_counts=ineligible_counts,
        dev_ineligible_counts=dev_ineligible_counts,
        eligible_test_components=eligible_test_components,
        hours_bounds=bounds,
        test_result=test_result,
        dev_result=dev_result,
        rows_by_split=rows_by_split,
        split_stats=split_stats,
        cross_checks=cross_checks,
        speaker_map_stats=speaker_map_stats,
        dedup_dropped_hours=dedup_dropped_hours,
        quarantine_clips=quarantine_clips,
        test_share=test_share,
        dev_share=dev_share,
        train_share=train_share,
        H_core=H_core,
        checks=checks,
        release_freeze_sha=release_freeze_sha,
    )

    for split, filename in (
        ("train", "train.jsonl"),
        ("dev", "dev.jsonl"),
        ("test_pool", "test_pool.jsonl"),
        ("external_fleurs_test", "external_fleurs_test.jsonl"),
    ):
        write_jsonl_atomic(out_dir / filename, rows_by_split[split])
    write_text_atomic(out_dir / "leakage_report.md", report)

    file_hashes = {name: sha256_file(out_dir / name) for name in FROZEN_FILES}
    manifest_sha = sha256_file(manifest_path)
    audio_sha = sha256_file(audio_path)
    speaker_sha = sha256_file(speaker_map_path)
    freeze_text, freeze_hash = make_freeze_text(
        config_sha, manifest_sha, audio_sha, speaker_sha, config_json, file_hashes,
        release_freeze_sha, str(cfg.get("split_version", "split-v1.0")),
    )
    write_text_atomic(out_dir / "freeze.sha256", freeze_text)

    print(
        json.dumps(
            {
                "status": "ok",
                "out_dir": str(out_dir),
                "freeze_hash": freeze_hash,
                "split_freeze_sha256": release_freeze_sha,
                "train": {"clips": split_stats["train"]["clips"], "hours": round(split_stats["train"]["hours"], 4), "share": round(train_share, 6)},
                "dev": {"clips": split_stats["dev"]["clips"], "hours": round(split_stats["dev"]["hours"], 4), "share": round(dev_share, 6)},
                "test_pool": {
                    "clips": split_stats["test_pool"]["clips"],
                    "speakers": split_stats["test_pool"]["speakers"],
                    "hours": round(split_stats["test_pool"]["hours"], 4),
                    "share": round(test_share, 6),
                },
                "external_fleurs_test": {"clips": split_stats["external_fleurs_test"]["clips"], "hours": round(split_stats["external_fleurs_test"]["hours"], 4)},
                "dropped_exact_duplicates": len(dropped),
                "quarantined_core_clips": len(quarantine_clips),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="WP-SPLIT leakage-proof split builder (stdlib only, deterministic).")
    p.add_argument("--manifest", required=True, help="verified manifest JSONL")
    p.add_argument("--audio-pairs", required=True, help="WP-AUDIO near-duplicate pairs JSONL")
    p.add_argument("--speaker-map", required=True, help="speaker alias/canonical map (JSON/JSONL/CSV)")
    p.add_argument("--out-dir", required=True, help="output directory for split artifacts")
    p.add_argument("--config", default=None, help="optional split config JSON overriding defaults")
    p.add_argument("--force", action="store_true", help="overwrite existing frozen outputs in out-dir")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--near-dup-jaccard", type=float, default=None)
    p.add_argument("--minhash-num-perm", type=int, default=None)
    p.add_argument("--minhash-bands", type=int, default=None)
    p.add_argument("--minhash-rows", type=int, default=None, help="rows per MinHash LSH band")
    p.add_argument("--audio-sim-threshold", type=float, default=None)
    p.add_argument("--min-test-speakers", type=int, default=None)
    p.add_argument("--min-test-clips", type=int, default=None)
    p.add_argument("--min-test-hours", type=float, default=None)
    p.add_argument("--max-test-hours", type=float, default=None)
    p.add_argument("--max-clips-per-speaker-test", type=int, default=None)
    p.add_argument("--max-speaker-hours-share", type=float, default=None)
    p.add_argument("--min-dev-speakers", type=int, default=None)
    p.add_argument("--min-dev-clips", type=int, default=None)
    p.add_argument("--max-clips-per-speaker-dev", type=int, default=None)
    p.add_argument("--max-speaker-hours-share-dev", type=float, default=None)
    p.add_argument("--max-test-category-share", type=float, default=None)
    p.add_argument("--domain-quota-tolerance", type=float, default=None)
    p.add_argument("--dev-domain-quota-tolerance", type=float, default=None)
    p.add_argument("--fraction-tolerance", type=float, default=None)
    p.add_argument("--no-dev-domain-quotas", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        return run_build(args)
    except SplitError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
