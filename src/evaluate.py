"""Evaluate a fine-tuned Roman Urdu Whisper adapter on a held-out split.

Example:
    python src/evaluate.py \
        --adapter runs/whisper-turbo-roman-urdu \
        --split validation \
        --output runs/eval_results.json
"""

import argparse
import json
import re

import jiwer
import torch
from datasets import Audio, load_dataset
from peft import PeftModel
from transformers import WhisperForConditionalGeneration, WhisperProcessor

MODEL_ID = "openai/whisper-large-v3-turbo"
DATASET_ID = "Azizkhan22/roman-urdu-cs-asr"


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL_ID)
    parser.add_argument("--dataset", default=DATASET_ID)
    parser.add_argument("--adapter", required=True)
    parser.add_argument("--split", default="validation")
    parser.add_argument("--language", default="ur")
    parser.add_argument("--task", default="transcribe")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output", default="runs/eval_results.json")
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    bf16 = device == "cuda" and torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if bf16 else (torch.float16 if device == "cuda" else torch.float32)

    processor = WhisperProcessor.from_pretrained(
        args.model, language=args.language, task=args.task
    )
    processor.tokenizer.set_prefix_tokens(language=args.language, task=args.task)

    model = WhisperForConditionalGeneration.from_pretrained(
        args.model, torch_dtype=dtype
    ).to(device)
    model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    ds = load_dataset(args.dataset, split=args.split)
    ds = ds.cast_column("audio", Audio(sampling_rate=16000))
    if args.limit:
        ds = ds.select(range(min(args.limit, len(ds))))

    results = []
    for index, item in enumerate(ds):
        audio = item["audio"]
        features = processor.feature_extractor(
            audio["array"], sampling_rate=audio["sampling_rate"], return_tensors="pt"
        ).input_features.to(device, dtype=dtype)
        with torch.no_grad():
            ids = model.generate(
                features,
                language=args.language,
                task=args.task,
                max_new_tokens=225,
            )
        hypothesis = processor.tokenizer.batch_decode(ids, skip_special_tokens=True)[0]
        results.append(
            {
                "file": item.get("clip_id", index),
                "reference": item["text"],
                "hypothesis": hypothesis,
            }
        )
        if index % 10 == 0:
            print(index, hypothesis[:120], flush=True)

    refs = [normalize(item["reference"]) for item in results]
    hyps = [normalize(item["hypothesis"]) for item in results]
    latin = sum(
        sum(c.isascii() and c.isalpha() for c in item["hypothesis"]) for item in results
    )
    total = sum(sum(c.isalnum() for c in item["hypothesis"]) for item in results)
    summary = {
        "samples": len(results),
        "wer": round(jiwer.wer(refs, hyps), 4),
        "cer": round(jiwer.cer(refs, hyps), 4),
        "latin_ratio": round(latin / max(1, total), 4),
    }
    print(json.dumps(summary, indent=2))
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump({"summary": summary, "results": results}, handle, ensure_ascii=False, indent=2)
    print("saved", args.output)


if __name__ == "__main__":
    main()
