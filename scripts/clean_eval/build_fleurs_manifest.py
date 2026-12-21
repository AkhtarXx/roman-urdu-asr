"""Build a manifest JSONL for FLEURS ur_pk from the downloaded TSVs and extracted WAVs."""
import argparse
import csv
import json
import os
import wave

REVISION = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="/content/FLEURS/data/ur_pk")
    parser.add_argument("--audio-root", default="/content/FLEURS/data/ur_pk/audio_extracted")
    parser.add_argument("--out", default="/content/work/fleurs/fleurs_manifest.jsonl")
    args = parser.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    rows = []
    missing = 0
    by_split = {}
    for split in ("train", "dev", "test"):
        tsv = os.path.join(args.root, f"{split}.tsv")
        count = 0
        with open(tsv, encoding="utf-8") as handle:
            for rec in csv.reader(handle, delimiter="\t"):
                if len(rec) < 6:
                    continue
                spk, fn, transcription, raw_transcription, _phonemes, _num_samples = rec[:6]
                gender = rec[6] if len(rec) > 6 else ""
                audio = os.path.join(args.audio_root, split, fn)
                if not os.path.exists(audio):
                    missing += 1
                    continue
                try:
                    import soundfile as sf

                    info = sf.info(audio)
                    sr = int(info.samplerate)
                    ch = int(info.channels)
                    bits = 32 if "FLOAT" in info.subtype.upper() else 16
                    dur = info.frames / float(sr)
                except Exception:
                    try:
                        with wave.open(audio) as w:
                            sr = w.getframerate()
                            ch = w.getnchannels()
                            bits = w.getsampwidth() * 8
                            dur = w.getnframes() / float(sr)
                    except Exception:
                        missing += 1
                        continue
                stem = fn.rsplit(".", 1)[0]
                rows.append(
                    {
                        "clip_id": f"fleurs:{split}:{stem}",
                        "source_dataset": "google/fleurs_ur_pk",
                        "source_revision": REVISION,
                        "source_file": f"data/ur_pk/{split}.tsv",
                        "source_split": split,
                        "fleurs_split": split,
                        "source_license": "CC-BY-4.0",
                        "license_attribution": "FLEURS (Conneau et al., 2022), google/fleurs ur_pk, CC-BY-4.0; resampled/relabeled for Roman-Urdu ASR.",
                        "speaker_id": f"fleurs:{spk}",
                        "original_speaker_id": spk,
                        "gender": gender,
                        "audio": audio,
                        "audio_relpath": f"data/ur_pk/audio/{split}/{fn}",
                        "duration_s": round(dur, 3),
                        "sample_rate": sr,
                        "channels": ch,
                        "bits": bits,
                        "source_text": transcription,
                        "original_transcript": transcription,
                        "original_script": "arabic",
                        "category": "read_speech",
                        "domain": "pure_urdu",
                        "label_tier": "S_candidate",
                        "qc_flags": [],
                        "source_url": "https://huggingface.co/datasets/google/fleurs",
                    }
                )
                count += 1
        by_split[split] = count

    with open(args.out, "w", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    hours = sum(r["duration_s"] for r in rows) / 3600
    print(
        json.dumps(
            {
                "out": args.out,
                "rows": len(rows),
                "hours": round(hours, 3),
                "by_split": by_split,
                "missing_or_bad_audio": missing,
                "speakers": len({r["speaker_id"] for r in rows}),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
