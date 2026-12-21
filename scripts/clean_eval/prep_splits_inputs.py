"""Prepare WP-SPLIT inputs (dry-run manifest + cross-source speaker map) from combined manifests."""
import argparse
import json
import os
from collections import defaultdict


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--combined", default="/content/work/combined/manifest_romanized.jsonl")
    parser.add_argument("--az-dir", default="/content/work/azizkhan_resplit")
    parser.add_argument("--out-dir", default="/content/work/splits_dryrun")
    parser.add_argument("--all-manifest", default="/content/work/combined/manifest_pre_romanization.jsonl")
    parser.add_argument("--include-unromanized", action="store_true")
    args = parser.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    # 1) split-ready manifest: label_tier S_candidate -> S (dry-run only; verification flag kept)
    src = args.all_manifest if args.include_unromanized else args.combined
    rows = []
    for r in read_jsonl(src):
        r = dict(r)
        if r.get("label_tier") == "S_candidate":
            r["label_tier"] = "S"
        r["speaker"] = r.get("speaker_id") or r.get("original_speaker_id") or ""
        r["transcript"] = r.get("normalized_transcript") or r.get("romanized_transcript") or ""
        rows.append(r)
    manifest_path = os.path.join(args.out_dir, "manifest.jsonl")
    with open(manifest_path, "w", encoding="utf-8") as out:
        for r in rows:
            out.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 2) speaker map: merge Azizkhan speakers with US-CS speakers sharing urdu_speech_speaker_key
    groups = defaultdict(lambda: {"az": set(), "key": None})
    for name in ("manifest_train.jsonl", "manifest_dev.jsonl", "manifest_test.jsonl", "manifest_diagnostic_val.jsonl"):
        path = os.path.join(args.az_dir, name)
        if not os.path.exists(path):
            continue
        for r in read_jsonl(path):
            key = r.get("urdu_speech_speaker_key")
            spk = r.get("speaker_id")
            if key and spk:
                groups[key]["az"].add(spk)
                groups[key]["key"] = key
    map_path = os.path.join(args.out_dir, "speaker_map.jsonl")
    n_clusters = 0
    with open(map_path, "w", encoding="utf-8") as out:
        for key, g in sorted(groups.items()):
            cat_speaker = key.split(":", 1)[1] if ":" in key else key
            canon = "global:urdu_" + cat_speaker.replace("/", "_").replace(" ", "_")
            members = []
            for spk in sorted(g["az"]):
                members.append({"speaker_id": spk})
            # Azizkhan speaker ids are already namespaced with 'az:'; US-CS uses 'us_cs:'
            members.append({"speaker_id": f"us_cs:{cat_speaker}"})
            out.write(json.dumps({"canonical_speaker_id": canon, "members": members}, ensure_ascii=False) + "\n")
            n_clusters += 1
    print(json.dumps({"manifest": manifest_path, "rows": len(rows), "speaker_map": map_path, "speaker_clusters": n_clusters}, indent=2))


if __name__ == "__main__":
    main()
