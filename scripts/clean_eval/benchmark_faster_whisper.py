"""Benchmark VishalG4u/hinglish-whisper-roman with faster-whisper CT2 (author-recommended settings).

README settings: ct2/ fp16, language="en", without_timestamps=True, beam_size=5,
no prompt, default temperature fallback / compression-ratio checks.
"""
import argparse
import json
import os
import time

os.environ["HF_HUB_DISABLE_XET"] = "1"

import librosa
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel

from benchmark_utils import score_rows

TESTS = {
    "azizkhan": "/content/clean/whisper_val.jsonl",
    "urduSpeech": "/content/clean/whisper_test.jsonl",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="VishalG4u/hinglish-whisper-roman")
    parser.add_argument("--variant", default="ct2-int8", choices=["ct2", "ct2-int8"])
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    parser.add_argument("--test", default="both", choices=["azizkhan", "urduSpeech", "both"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output-dir", default="/content/benchmark_clean")
    args = parser.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    local = snapshot_download(args.model, allow_patterns=[f"{args.variant}/*"])
    model_path = os.path.join(local, args.variant)
    if args.device == "cuda":
        compute_type = "float16" if args.variant == "ct2" else "int8_float16"
    else:
        compute_type = "int8" if args.variant == "ct2-int8" else "float32"
    model = WhisperModel(model_path, device=args.device, compute_type=compute_type, cpu_threads=8)
    print("loaded", args.model, args.variant, args.device, compute_type, model_path, flush=True)

    test_names = ["azizkhan", "urduSpeech"] if args.test == "both" else [args.test]
    all_summary = {}
    for test_name in test_names:
        rows = []
        with open(TESTS[test_name], encoding="utf-8") as handle:
            for line in handle:
                rows.append(json.loads(line))
        if args.limit:
            rows = rows[: args.limit]
        pred_path = os.path.join(args.output_dir, f"vishal_faster_whisper_{test_name}.jsonl")
        preds = []
        with open(pred_path, "w", encoding="utf-8") as out:
            for i, row in enumerate(rows):
                audio, sr = librosa.load(row["audio"], sr=16000, mono=True)
                duration = len(audio) / float(sr)
                started = time.time()
                segments, info = model.transcribe(
                    audio,
                    language="en",
                    without_timestamps=True,
                    beam_size=5,
                )
                hyp = " ".join(seg.text.strip() for seg in segments).strip()
                elapsed = time.time() - started
                rec = {
                    "audio": row["audio"],
                    "reference": row["text"],
                    "hypothesis": hyp,
                    "duration_s": duration,
                    "seconds": round(elapsed, 3),
                    "source": row.get("source", test_name),
                    "speaker": row.get("speaker", ""),
                    "category": row.get("category", ""),
                }
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                preds.append(rec)
                if i % 50 == 0:
                    print(test_name, i, "/", len(rows), flush=True)

        summary = score_rows(
            preds,
            "vishal_faster_whisper",
            test_name,
            extra={"variant": args.variant, "device": args.device, "compute_type": compute_type,
                   "language": "en", "beam_size": 5, "without_timestamps": True},
        )
        all_summary[test_name] = summary
        print(json.dumps(summary, indent=2), flush=True)

    summary_path = os.path.join(args.output_dir, f"vishal_faster_whisper_{args.test}_summary.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(all_summary, handle, indent=2, ensure_ascii=False)
    print("saved", summary_path, flush=True)


if __name__ == "__main__":
    main()
