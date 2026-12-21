"""Uniform reference-free two-pass repair: re-decode only outputs flagged as degenerate
(repetition/numeric loops) by is_degenerate_output(), using no_repeat_ngram_size=4, single clip.

Works for Whisper-family and Qwen-family prediction files. Non-flagged rows are untouched.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, "/content")
from final_metrics import is_degenerate_output  # noqa: E402


def repair_whisper(args, rows):
    import librosa
    import torch
    from benchmark_whisper import MODELS, ROMAN_PROMPT, load_model

    model, processor, gen_kwargs, device, dtype = load_model(args.model, args.model_dir)
    out = []
    n = 0
    for row in rows:
        hyp = row.get("hypothesis", "")
        if is_degenerate_output(hyp):
            audio, sr = librosa.load(row["audio"], sr=16000, mono=True)
            features = processor.feature_extractor(audio, sampling_rate=sr, return_tensors="pt").input_features.to(device, dtype=dtype)
            extra = {"no_repeat_ngram_size": 4}
            max_new = args.max_new_tokens
            if args.model == "base_turbo_prompt":
                extra["prompt_ids"] = processor.get_prompt_ids(ROMAN_PROMPT, return_tensors="pt").to(device)
                max_new = 400
            with torch.no_grad():
                ids = model.generate(features, max_new_tokens=max_new, **gen_kwargs, **extra)
            repaired = processor.tokenizer.batch_decode(ids, skip_special_tokens=True)[0]
            row = dict(row)
            row["hypothesis_repaired"] = repaired
            row["repaired"] = True
            n += 1
            print("repaired", n, row["audio"], "|", repaired[:100], flush=True)
        out.append(row)
    print("whisper repaired", n, "/", len(rows), flush=True)
    return out


def repair_qwen(args, rows):
    import torch
    from qwen_asr import Qwen3ASRModel
    from qwen_asr.inference import utils

    if "Urdu" not in utils.SUPPORTED_LANGUAGES:
        utils.SUPPORTED_LANGUAGES += ["Urdu", "Roman urdu"]
    model = Qwen3ASRModel.from_pretrained(args.checkpoint, dtype=torch.bfloat16, device_map="cuda:0")
    try:
        model.max_new_tokens = args.max_new_tokens
    except Exception:
        pass
    gen_cfg = getattr(model.model, "generation_config", None)
    if gen_cfg is not None:
        gen_cfg.no_repeat_ngram_size = 4
    language = None if args.language.lower() in ("auto", "none", "") else args.language
    out = []
    n = 0
    for row in rows:
        hyp = row.get("hypothesis", "")
        if is_degenerate_output(hyp):
            result = model.transcribe(audio=[row["audio"]], language=language)[0]
            row = dict(row)
            row["hypothesis_repaired"] = result.text
            row["repaired"] = True
            n += 1
            print("repaired", n, row["audio"], "|", result.text[:100], flush=True)
        out.append(row)
    print("qwen repaired", n, "/", len(rows), flush=True)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", required=True, choices=["whisper", "qwen"])
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default="")
    parser.add_argument("--model-dir", default="")
    parser.add_argument("--checkpoint", default="")
    parser.add_argument("--language", default="Roman urdu")
    parser.add_argument("--max-new-tokens", type=int, default=440)
    args = parser.parse_args()
    rows = []
    with open(args.input, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    started = time.time()
    if args.family == "whisper":
        out = repair_whisper(args, rows)
    else:
        out = repair_qwen(args, rows)
    with open(args.output, "w", encoding="utf-8") as handle:
        for row in out:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("wrote", args.output, "in", round(time.time() - started, 1), "s", flush=True)


if __name__ == "__main__":
    main()
