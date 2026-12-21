"""Assemble unified pre-romanization manifests from the cleaned per-source outputs on Colab."""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, "/content")
from norm_v1_0 import normalize_eval, normalize_raw  # noqa: E402

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
LATIN = re.compile(r"[A-Za-z]")


def source_english_ratio(text):
    ar = len(ARABIC.findall(text or ""))
    la = len(LATIN.findall(text or ""))
    return round(la / max(1, ar + la), 4)


def domain_for(source_ns, ratio):
    if source_ns == "us_engpk":
        return "pakistani_english"
    if ratio >= 0.50:
        return "code_switched"  # English-heavy code-switched; WP-SPLIT maps to english_heavy stratum
    if ratio >= 0.05:
        return "code_switched"
    return "pure_urdu"


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="/content/work/combined")
    args = parser.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    rows = []
    stats = {}

    # ---- US-CS (already romanized by WP-CS cleaning, single-romanizer silver candidate)
    us_cs = []
    for split_file in ("cleaned_train.jsonl", "cleaned_test.jsonl"):
        path = os.path.join("/content/work/us_cs", split_file)
        if not os.path.exists(path):
            continue
        for r in read_jsonl(path):
            text_n1 = normalize_raw(r.get("text") or "")
            ratio = source_english_ratio(r.get("source_text", ""))
            us_cs.append(
                {
                    "clip_id": r.get("clip_id") or f"us_cs:{str(r.get('clip', '')).replace('.wav', '')}",
                    "source_dataset": "UrduSpeech/US-CS",
                    "source_ns": "us_cs",
                    "source_split": r.get("split", "train"),
                    "source_revision": "16dd380cfd9049a3db7f06a98e878086916bf833",
                    "source_license": "CC-BY-4.0",
                    "license_attribution": "ASLP-lab UrduSpeech US-CS (CC-BY-4.0 per HF README); audio from broadcast/YouTube; relabeled Roman-Urdu silver candidate.",
                    "speaker_id": r.get("speaker_id") or f"us_cs:{r.get('speaker', '')}",
                    "original_speaker_id": r.get("speaker", ""),
                    "audio": r["audio"],
                    "duration_sec": float(r["duration_s"]),
                    "category": r.get("category", ""),
                    "romanized_transcript": text_n1,
                    "normalized_transcript": normalize_eval(text_n1),
                    "source_text": r.get("source_text", ""),
                    "original_transcript": r.get("source_text", ""),
                    "original_script": "mixed",
                    "english_ratio": ratio,
                    "domain": domain_for("us_cs", ratio),
                    "label_tier": "S_candidate",
                    "verification": "single_romanizer_unverified",
                    "qc_flags": r.get("qc_flags", []),
                }
            )
    stats["us_cs"] = {"rows": len(us_cs), "hours": round(sum(x["duration_sec"] for x in us_cs) / 3600, 2)}
    rows.extend(us_cs)

    # ---- Azizkhan (resplit manifests; tier G human-origin)
    az = []
    for name in ("manifest_train.jsonl", "manifest_dev.jsonl", "manifest_test.jsonl", "manifest_diagnostic_val.jsonl"):
        path = os.path.join("/content/work/azizkhan_resplit", name)
        if not os.path.exists(path):
            continue
        for r in read_jsonl(path):
            audio = r.get("colab_audio_path") or r.get("audio")
            tier = r.get("label_tier", "G")
            if tier not in ("G", "S", "H"):
                tier = "G"
            az.append(
                {
                    "clip_id": r["clip_id"],
                    "source_dataset": "Azizkhan22/roman-urdu-cs-asr",
                    "source_ns": "azizkhan",
                    "source_split": "validation" if r.get("diagnostic_only") else "train",
                    "source_revision": r.get("source_revision", "bf56492c325c716a5d0adf4aedc7def1433a3c3a"),
                    "source_license": r.get("source_license", "CC-BY-4.0"),
                    "license_attribution": r.get("license_attribution", "Azizkhan22/roman-urdu-cs-asr (CC-BY-4.0); audio from UrduSpeech."),
                    "speaker_id": r.get("speaker_id") or f"azizkhan:{r.get('original_speaker_id', '')}",
                    "original_speaker_id": r.get("original_speaker_id", ""),
                    "urdu_speech_speaker_key": r.get("urdu_speech_speaker_key"),
                    "audio": audio,
                    "duration_sec": float(r.get("duration_sec") or r.get("duration_s") or 0.0),
                    "category": r.get("category", ""),
                    "romanized_transcript": r.get("romanized_transcript") or normalize_raw(r.get("original_transcript", "")),
                    "normalized_transcript": r.get("normalized_transcript") or normalize_eval(r.get("original_transcript", "")),
                    "source_text": r.get("source_text_urdu") or r.get("source_text", ""),
                    "original_transcript": r.get("original_transcript", ""),
                    "original_script": r.get("original_script", "roman"),
                    "english_ratio": r.get("english_ratio"),
                    "domain": r.get("domain", "code_switched"),
                    "label_tier": tier,
                    "label_subtier": r.get("label_subtier"),
                    "human_verified": bool(r.get("human_verified", False)),
                    "verification": r.get("verification_source", "azizkhan_human_origin"),
                    "audio_sha256": r.get("audio_sha256"),
                    "qc_flags": r.get("qc_flags", []),
                    "az_diagnostic_only": bool(r.get("diagnostic_only", False)),
                    "az_split": r.get("split"),
                }
            )
    stats["azizkhan"] = {
        "rows": len(az),
        "hours": round(sum(x["duration_sec"] for x in az) / 3600, 2),
        "by_tier": {t: sum(1 for x in az if x["label_tier"] == t) for t in ("G", "S", "H")},
    }
    rows.extend(az)

    # ---- US-Std (pure Urdu, needs romanization)
    us_std = []
    path = "/content/work/us_std/us_std_manifest.jsonl"
    if os.path.exists(path):
        for r in read_jsonl(path):
            src_text = r.get("source_text", "")
            ratio = source_english_ratio(src_text)
            us_std.append(
                {
                    "clip_id": r["clip_id"],
                    "source_dataset": "UrduSpeech/US-Std",
                    "source_ns": "us_std",
                    "source_split": r.get("source_split", "train"),
                    "source_revision": r.get("source_revision", "16dd380cfd9049a3db7f06a98e878086916bf833"),
                    "source_license": r.get("source_license", "CC-BY-4.0"),
                    "license_attribution": r.get("license_attribution", "ASLP-lab UrduSpeech US-Std (CC-BY-4.0 per HF README); audio from broadcast/YouTube; Roman-Urdu silver candidate pending consensus romanization."),
                    "speaker_id": r.get("speaker_id") or r.get("speaker") or "",
                    "original_speaker_id": r.get("original_speaker_id", ""),
                    "audio": r["audio"],
                    "duration_sec": float(r["duration_s"]),
                    "category": r.get("category", ""),
                    "source_text": src_text,
                    "original_transcript": src_text,
                    "original_script": "arabic",
                    "english_ratio": ratio,
                    "domain": domain_for("us_std", ratio),
                    "label_tier": "S_candidate",
                    "verification": "pending_consensus_romanization",
                    "qc_flags": r.get("qc_flags", []),
                }
            )
    stats["us_std"] = {"rows": len(us_std), "hours": round(sum(x["duration_sec"] for x in us_std) / 3600, 2)}
    rows.extend(us_std)

    # ---- US-EngPk (English orthography, no romanization)
    us_engpk = []
    path = "/content/work/us_engpk_audit/audit_manifest.jsonl"
    if os.path.exists(path):
        for r in read_jsonl(path):
            if r.get("decision") != "include_candidate_english":
                continue
            cid = str(r.get("clip_id", ""))
            stem = cid[:-4] if cid.lower().endswith(".wav") else cid
            text = normalize_raw(r.get("transcript_no_tags") or r.get("transcript") or "")
            ratio = source_english_ratio(text)
            dur = float(r.get("audio_duration_sec") or r.get("duration_sec") or 0.0)
            if dur <= 0.0 or dur > 28.0:
                stats.setdefault("us_engpk_dropped_over_28s", 0)
                stats["us_engpk_dropped_over_28s"] += 1
                continue
            if not re.search(r"[a-z]", normalize_eval(text)):
                stats.setdefault("us_engpk_dropped_no_latin", 0)
                stats["us_engpk_dropped_no_latin"] += 1
                continue
            us_engpk.append(
                {
                    "clip_id": f"us_engpk:{stem}",
                    "source_dataset": "UrduSpeech/US-EngPk",
                    "source_ns": "us_engpk",
                    "source_split": "train",
                    "source_revision": "16dd380cfd9049a3db7f06a98e878086916bf833",
                    "source_license": "CC-BY-4.0",
                    "license_attribution": "ASLP-lab UrduSpeech US-EngPk (CC-BY-4.0 per HF README); English orthography transcript.",
                    "speaker_id": f"us_engpk:{r.get('speaker_id', '')}",
                    "original_speaker_id": r.get("speaker_id", ""),
                    "audio": "/content/UrduSpeech/corpus/US-EngPk/" + r.get("audio_relpath", ""),
                    "duration_sec": dur,
                    "category": r.get("source_category_dir") or r.get("audio_category", ""),
                    "romanized_transcript": text,
                    "normalized_transcript": normalize_eval(text),
                    "source_text": r.get("transcript", ""),
                    "original_transcript": r.get("transcript", ""),
                    "original_script": "roman",
                    "english_ratio": ratio,
                    "domain": "pakistani_english",
                    "label_tier": "S",
                    "verification": "english_orthography_audit_candidate",
                    "qc_flags": r.get("flags", []),
                }
            )
    stats["us_engpk"] = {"rows": len(us_engpk), "hours": round(sum(x["duration_sec"] for x in us_engpk) / 3600, 2)}
    rows.extend(us_engpk)

    # ---- FLEURS (pure Urdu, needs romanization; official test locked)
    fleurs = []
    path = "/content/work/fleurs/fleurs_manifest.jsonl"
    if os.path.exists(path):
        for r in read_jsonl(path):
            src_text = r.get("source_text", "")
            ratio = source_english_ratio(src_text)
            fleurs.append(
                {
                    "clip_id": r["clip_id"],
                    "source_dataset": "google/fleurs_ur_pk",
                    "source_ns": "fleurs",
                    "source_split": r.get("source_split", "train"),
                    "source_revision": r.get("source_revision", "70bb2e84b976b7e960aa89f1c648e09c59f894dd"),
                    "source_license": "CC-BY-4.0",
                    "license_attribution": r.get("license_attribution", "FLEURS (Conneau et al., 2022), google/fleurs ur_pk, CC-BY-4.0."),
                    "speaker_id": r.get("speaker_id", ""),
                    "original_speaker_id": r.get("original_speaker_id", ""),
                    "audio": r["audio"],
                    "duration_sec": float(r["duration_s"]),
                    "category": "read_speech",
                    "source_text": src_text,
                    "original_transcript": src_text,
                    "original_script": "arabic",
                    "english_ratio": ratio,
                    "domain": "pure_urdu",
                    "label_tier": "S_candidate",
                    "verification": "pending_consensus_romanization",
                    "qc_flags": [],
                    "fleurs_split": r.get("source_split"),
                }
            )
    stats["fleurs"] = {"rows": len(fleurs), "hours": round(sum(x["duration_sec"] for x in fleurs) / 3600, 2)}
    rows.extend(fleurs)

    # Defensive hard duration cap across all sources (WP-SPLIT rejects >28.0s).
    over = [r for r in rows if not (0 < float(r.get("duration_sec") or 0) <= 28.0)]
    if over:
        stats["dropped_duration_cap"] = {
            "rows": len(over),
            "by_source": {
                s: sum(1 for r in over if r.get("source_ns") == s)
                for s in sorted({r.get("source_ns") for r in over})
            },
        }
        rows = [r for r in rows if 0 < float(r.get("duration_sec") or 0) <= 28.0]

    def write(path, items):
        with open(path, "w", encoding="utf-8") as out:
            for row in items:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")

    write(os.path.join(args.out_dir, "manifest_pre_romanization.jsonl"), rows)
    romanized = [r for r in rows if r.get("romanized_transcript")]
    to_romanize = [r for r in rows if not r.get("romanized_transcript")]
    write(os.path.join(args.out_dir, "manifest_romanized.jsonl"), romanized)
    write(os.path.join(args.out_dir, "to_romanize.jsonl"), to_romanize)
    summary = {
        "total_rows": len(rows),
        "total_hours": round(sum(r["duration_sec"] for r in rows) / 3600, 2),
        "romanized_rows": len(romanized),
        "romanized_hours": round(sum(r["duration_sec"] for r in romanized) / 3600, 2),
        "to_romanize_rows": len(to_romanize),
        "to_romanize_hours": round(sum(r["duration_sec"] for r in to_romanize) / 3600, 2),
        "by_source": stats,
    }
    with open(os.path.join(args.out_dir, "summary.json"), "w", encoding="utf-8") as out:
        json.dump(summary, out, indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
