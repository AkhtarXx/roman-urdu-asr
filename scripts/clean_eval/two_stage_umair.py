"""Two-stage baseline stage 1: Urdu-script ASR with umairmukati/urdu-whisper-turbo.

Run under the system python3 (transformers + torch). Writes Urdu hypotheses to
/content/benchmark_clean/two_stage_umair_urdu_{test}.jsonl for stage 2 romanization.
"""
import argparse
import json
import os
import time

os.environ["HF_HUB_DISABLE_XET"] = "1"

import librosa
import torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor

TESTS = {
    "azizkhan": "/content/clean/whisper_val.jsonl",
    "urduSpeech": "/content/clean/whisper_test.jsonl",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="umairmukati/urdu-whisper-turbo")
    parser.add_argument("--test", default="both", choices=["azizkhan", "urduSpeech", "both"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-new-tokens", type=int, default=440)
    parser.add_argument("--output-dir", default="/content/benchmark_clean")
    args = parser.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else torch.float16
    # Use the base Whisper processor: umairmukati's tokenizer_config has a list-valued
    # extra_special_tokens field that transformers 4.57 rejects; the tokenizer is standard Whisper.
    processor = WhisperProcessor.from_pretrained(
        "openai/whisper-large-v3-turbo", language="ur", task="transcribe"
    )
    processor.tokenizer.set_prefix_tokens(language="ur", task="transcribe")
    model = WhisperForConditionalGeneration.from_pretrained(args.model, torch_dtype=dtype).to(device)
    model.eval()
    print("loaded", args.model, flush=True)

    test_names = ["azizkhan", "urduSpeech"] if args.test == "both" else [args.test]
    for test_name in test_names:
        rows = []
        with open(TESTS[test_name], encoding="utf-8") as handle:
            for line in handle:
                rows.append(json.loads(line))
        if args.limit:
            rows = rows[: args.limit]
        out_path = os.path.join(args.output_dir, f"two_stage_umair_urdu_{test_name}.jsonl")
        with open(out_path, "w", encoding="utf-8") as out:
            for i, row in enumerate(rows):
                audio, sr = librosa.load(row["audio"], sr=16000, mono=True)
                duration = len(audio) / sr
                features = processor.feature_extractor(
                    audio, sampling_rate=sr, return_tensors="pt"
                ).input_features.to(device, dtype=dtype)
                started = time.time()
                with torch.no_grad():
                    ids = model.generate(
                        features,
                        language="ur",
                        task="transcribe",
                        max_new_tokens=args.max_new_tokens,
                        no_repeat_ngram_size=4,
                    )
                elapsed = time.time() - started
                urdu = processor.tokenizer.batch_decode(ids, skip_special_tokens=True)[0]
                rec = {
                    "audio": row["audio"],
                    "reference": row["text"],
                    "urdu_hypothesis": urdu,
                    "duration_s": duration,
                    "seconds": round(elapsed, 3),
                    "source": row.get("source", test_name),
                    "speaker": row.get("speaker", ""),
                    "category": row.get("category", ""),
                }
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                if i % 50 == 0:
                    print(test_name, i, "/", len(rows), flush=True)
        print("wrote", out_path, flush=True)


if __name__ == "__main__":
    main()
