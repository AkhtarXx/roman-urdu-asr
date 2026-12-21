#!/usr/bin/env python3
"""
make_qa_shards.py - deterministic QA sharding for data_backup/urduSpeech_roman.jsonl.

Canonical order: rows sorted by (category, split, clip) - ASCII lexicographic, clip is the
unique .wav basename. Shard s (0-based) of S gets every S-th row of that order:

    shard_id(row) = canonical_index % S

With S=16 (default) every shard has 1,001-1,002 rows, 4.10-4.33 h, all 12 categories and
61-64 test rows. With S=8: 2,002-2,003 rows, 8.36-8.59 h per shard.

Writes shard_XX.jsonl files (QA input schema, see shard_plan.md) and qa_shard_index.json.
CPU only, stdlib only, no network. Read-only on the input manifest.

Usage:
  python make_qa_shards.py --out-dir qa_shards --index-out qa_shard_index.json
  python make_qa_shards.py --num-shards 8 --out-dir /content/qa_shards/us_cs
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import clean_us_cs as C  # noqa: E402

DEFAULT_INPUT = ROOT / "data_backup" / "urduSpeech_roman.jsonl"
DEFAULT_INDEX = HERE / "qa_shard_index.json"
SHARD_SCHEMA_VERSION = "1.0"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_lines(lines: Sequence[str]) -> str:
    h = hashlib.sha256()
    for ln in lines:
        h.update(ln.encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def build_shards(rows: List[Dict[str, Any]], num_shards: int) -> Dict[str, Any]:
    cfg = C.CleanConfig()
    # hard flags per row
    infos = [C.analyze_row_text(r.get("roman_raw") or "", r.get("text_roman") or "", r.get("source_text") or "", cfg) for r in rows]
    hard = [C.row_hard_flags(r, info, cfg) for r, info in zip(rows, infos)]
    # kept clip ids after the default cleaning pipeline (hard filters + exact dedup + 13-gram cross)
    res = C.clean_rows(rows, cfg, text_infos=infos)
    kept_ids = {r["clip_id"] for r in res["train"]} | {r["clip_id"] for r in res["test"]}

    canonical = sorted(range(len(rows)), key=lambda i: (rows[i]["category"], rows[i]["split"], rows[i]["clip"]))
    shards: Dict[int, List[Dict[str, Any]]] = collections.defaultdict(list)
    for canon_idx, row_idx in enumerate(canonical):
        r = rows[row_idx]
        info = infos[row_idx]
        clip = r["clip"]
        stem = clip[:-4] if clip.lower().endswith(".wav") else clip
        clip_id = f"{C.CLIP_NAMESPACE}:{stem}"
        base = r.get("roman_raw") or ""
        if not base.strip():
            base = r.get("text_roman") or ""
        text, restored = C.normalize_transcript(base)
        if hard[row_idx]:
            status = "dropped_hard"
        elif clip_id in kept_ids:
            status = "kept"
        else:
            status = "dropped_dedup"
        s = canon_idx % num_shards
        rec = {
            "qa_id": f"us_cs_qa_s{s:02d}_{len(shards[s]):04d}",
            "shard_id": f"shard_{s:02d}",
            "canonical_index": canon_idx,
            "clip_id": clip_id,
            "clip": clip,
            "split": r["split"],
            "category": r["category"],
            "speaker_id": f"{C.SPEAKER_NAMESPACE}:{r['speaker']}",
            "original_speaker_id": r["speaker"],
            "duration_s": r["duration_s"],
            "audio": r["audio"],
            "text": text,
            "text_eval": C.eval_normalize(text),
            "roman_raw": r["roman_raw"],
            "text_roman": r["text_roman"],
            "source_text": r["source_text"],
            "clean_status": status,
            "hard_flags": hard[row_idx],
            "qc_flags": list(info["soft"]),
            "qc": {
                "words": info["words"],
                "source_words": info["source_words"],
                "length_ratio": round(info["ratio"], 4) if info["ratio"] is not None else None,
                "apostrophes": text.count("'"),
                "split_pairs_restored": restored,
                "digit_tokens": info["numeric"]["digit_tokens"],
                "max_word_run": info["max_word_run"],
                "max_bigram_run": info["max_bigram_run"],
                "max_trigram_run": info["max_trigram_run"],
            },
        }
        shards[s].append(rec)

    shard_stats = []
    for s in range(num_shards):
        recs = shards[s]
        cats = collections.Counter(r["category"] for r in recs)
        sp = collections.Counter(r["split"] for r in recs)
        st = collections.Counter(r["clean_status"] for r in recs)
        shard_stats.append({
            "shard_id": f"shard_{s:02d}",
            "rows": len(recs),
            "hours": round(sum(float(r["duration_s"]) for r in recs) / 3600.0, 4),
            "train_rows": sp.get("train", 0),
            "test_rows": sp.get("test", 0),
            "categories": dict(sorted(cats.items())),
            "kept_rows": st.get("kept", 0),
            "dropped_hard_rows": st.get("dropped_hard", 0),
            "dropped_dedup_rows": st.get("dropped_dedup", 0),
            "kept_test_rows": sum(1 for r in recs if r["clean_status"] == "kept" and r["split"] == "test"),
            "kept_train_rows": sum(1 for r in recs if r["clean_status"] == "kept" and r["split"] == "train"),
            "canonical_index_first": min(r["canonical_index"] for r in recs),
            "canonical_index_last": max(r["canonical_index"] for r in recs),
            "clip_sha256": sha256_lines([r["clip"] for r in recs]),
        })
    return {"shards": dict(shards), "stats": shard_stats, "canonical_clip_order_sha256": sha256_lines([rows[i]["clip"] for i in canonical])}


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic QA sharding of the US-CS romanized manifest.")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--out-dir", type=Path, default=HERE / "qa_shards")
    ap.add_argument("--index-out", type=Path, default=None, help="index JSON path (default: <out-dir>/qa_shard_index.json)")
    ap.add_argument("--num-shards", type=int, default=16)
    args = ap.parse_args(argv)
    if args.num_shards < 1:
        ap.error("--num-shards must be >= 1")

    rows = C.load_jsonl(args.input)
    built = build_shards(rows, args.num_shards)
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    index_path: Path = args.index_out or (out_dir / "qa_shard_index.json")

    out_shards = []
    for s in range(args.num_shards):
        recs = built["shards"][s]
        p = out_dir / f"shard_{s:02d}.jsonl"
        C.write_jsonl(p, recs)
        out_shards.append({"shard_id": f"shard_{s:02d}", "file": p.name, "sha256": sha256_file(p), "rows": len(recs)})

    index = {
        "schema_version": SHARD_SCHEMA_VERSION,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input": {"path": str(args.input), "sha256": sha256_file(args.input), "rows": len(rows)},
        "rule": {
            "num_shards": args.num_shards,
            "canonical_order": "rows sorted by (category, split, clip) ASCII ascending; clip is the unique .wav basename",
            "assignment": "shard s = canonical indices i with i % num_shards == s",
            "canonical_clip_order_sha256": built["canonical_clip_order_sha256"],
        },
        "clean_reference": {"script": "clean_us_cs.py", "version": C.VERSION, "options": {
            "max_duration": 28.0, "min_words": 2, "max_words": 200, "min_ratio": 0.5, "max_ratio": 2.0,
            "exact_dedup": True, "ngram_dedup": "cross", "ngram": 13}},
        "totals": {
            "rows": len(rows),
            "hours": round(sum(float(r["duration_s"]) for r in rows) / 3600.0, 4),
            "kept_rows": sum(s["kept_rows"] for s in built["stats"]),
            "kept_test_rows": sum(s["kept_test_rows"] for s in built["stats"]),
            "kept_train_rows": sum(s["kept_train_rows"] for s in built["stats"]),
            "dropped_hard_rows": sum(s["dropped_hard_rows"] for s in built["stats"]),
            "dropped_dedup_rows": sum(s["dropped_dedup_rows"] for s in built["stats"]),
        },
        "shards": built["stats"],
        "files": out_shards,
    }
    index_path.parent.mkdir(parents=True, exist_ok=True)
    with open(index_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Wrote {args.num_shards} shards to {out_dir} and index {index_path}")
    for st in built["stats"]:
        print(f"  {st['shard_id']}: rows={st['rows']} hours={st['hours']:.2f} train={st['train_rows']} test={st['test_rows']} "
              f"kept={st['kept_rows']} (test {st['kept_test_rows']}, train {st['kept_train_rows']}) dropped_hard={st['dropped_hard_rows']} dropped_dedup={st['dropped_dedup_rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
