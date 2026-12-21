"""Benchmark Whisper-family Roman/Latin ASR models on clean, speaker/content-disjoint test sets."""
import argparse
import json
import os
import random
import re
import time
from collections import defaultdict

os.environ["HF_HUB_DISABLE_XET"] = "1"

import jiwer
import librosa
import torch
from peft import PeftModel
from transformers import WhisperForConditionalGeneration, WhisperProcessor

BASE = "openai/whisper-large-v3-turbo"
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
ROMAN_PROMPT = "yeh roman urdu mein likha hua text hai jaise main theek hoon aur aap kaise hain"

MODELS = {
    "ours_whisper": {
        "kind": "adapter",
        "base": BASE,
        "adapter": "/content/whisper-turbo-lora-clean",
        "processor": BASE,
        "gen": {"language": "ur", "task": "transcribe"},
    },
    "ours_whisper_full": {
        "kind": "base",
        "model": "/content/whisper-turbo-full-clean",
        "processor": "/content/whisper-turbo-full-clean",
        "gen": {"language": "ur", "task": "transcribe"},
    },
    "base_turbo_prompt": {
        "kind": "base",
        "model": BASE,
        "processor": BASE,
        "gen": {"language": "ur", "task": "transcribe"},
    },
    "whisper_large_v3": {
        "kind": "base",
        "model": "openai/whisper-large-v3",
        "processor": "openai/whisper-large-v3",
        "gen": {"language": "ur", "task": "transcribe"},
    },
    "cheetos_small": {
        "kind": "base",
        "model": "cheetos18/whisper-small-roman-urdu",
        "processor": "cheetos18/whisper-small-roman-urdu",
        "gen": {},
    },
    "farhan_turbo": {
        "kind": "adapter",
        "base": BASE,
        "adapter": "Farhan-SE/whisper-large-v3-turbo-roman-urdu",
        "processor": BASE,
        "gen": {"language": "ur", "task": "transcribe"},
    },
    "vishal_hinglish": {
        "kind": "base",
        "model": "VishalG4u/hinglish-whisper-roman",
        "processor": "VishalG4u/hinglish-whisper-roman",
        "gen": {"language": "en", "task": "transcribe", "return_timestamps": False, "num_beams": 5},
    },
    "oriserve_hinglish": {
        "kind": "base",
        "model": "Oriserve/Whisper-Hindi2Hinglish-Apex",
        "processor": "Oriserve/Whisper-Hindi2Hinglish-Apex",
        "gen": {"language": "en", "task": "transcribe", "return_timestamps": False},
    },
}

TESTS = {
    "azizkhan": "/content/clean/whisper_val.jsonl",
    "urduSpeech": "/content/clean/whisper_test.jsonl",
}


def normalize(text):
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def is_other_alpha(c):
    return c.isalpha() and not c.isascii() and not ARABIC.match(c) and not DEVANAGARI.match(c)


def script_metrics(texts):
    latin = arabic = dev = other = 0
    for text in texts:
        for c in text:
            if not c.isalpha():
                continue
            if c.isascii():
                latin += 1
            elif ARABIC.match(c):
                arabic += 1
            elif DEVANAGARI.match(c):
                dev += 1
            else:
                other += 1
    total = max(1, latin + arabic + dev + other)
    n = max(1, len(texts))
    return {
        "latin_ratio": round(latin / total, 4),
        "pure_latin_rate": round(
            sum(
                1
                for t in texts
                if not ARABIC.search(t) and not DEVANAGARI.search(t) and not any(is_other_alpha(c) for c in t)
            )
            / n,
            4,
        ),
        "any_arabic_rate": round(sum(1 for t in texts if ARABIC.search(t)) / n, 4),
        "any_devanagari_rate": round(sum(1 for t in texts if DEVANAGARI.search(t)) / n, 4),
        "any_other_script_rate": round(sum(1 for t in texts if any(is_other_alpha(c) for c in t)) / n, 4),
        "empty_rate": round(sum(1 for t in texts if not any(c.isalnum() for c in t)) / n, 4),
    }


def bootstrap_ci(refs, hyps, n=1000, seed=42):
    rng = random.Random(seed)
    idx = list(range(len(refs)))
    vals = []
    for _ in range(n):
        sample = [rng.choice(idx) for _ in idx]
        vals.append(jiwer.wer([refs[i] for i in sample], [hyps[i] for i in sample]))
    vals.sort()
    return [round(vals[int(0.025 * n)], 4), round(vals[int(0.975 * n)], 4)]


def speaker_cluster_ci(refs, hyps, speakers, n=1000, seed=42):
    by = defaultdict(list)
    for ref, hyp, spk in zip(refs, hyps, speakers):
        by[spk].append((ref, hyp))
    keys = sorted(by)
    if len(keys) < 2:
        return [None, None]
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        sample = [rng.choice(keys) for _ in keys]
        rr, hh = [], []
        for k in sample:
            for r, h in by[k]:
                rr.append(r)
                hh.append(h)
        vals.append(jiwer.wer(rr, hh))
    vals.sort()
    return [round(vals[int(0.025 * n)], 4), round(vals[int(0.975 * n)], 4)]


def per_speaker_stats(refs, hyps, speakers):
    by = defaultdict(list)
    for ref, hyp, spk in zip(refs, hyps, speakers):
        by[spk].append((ref, hyp))
    wers = []
    for spk, items in by.items():
        rr = [r for r, _ in items]
        hh = [h for _, h in items]
        wers.append(jiwer.wer(rr, hh))
    n = max(1, len(wers))
    return {
        "macro_wer": round(sum(wers) / n, 4),
        "min_speaker_wer": round(min(wers), 4),
        "max_speaker_wer": round(max(wers), 4),
        "n_speakers": len(wers),
    }


def load_model(slug, model_dir=""):
    cfg = dict(MODELS[slug])
    if model_dir:
        if cfg["kind"] == "adapter":
            cfg["adapter"] = model_dir
        else:
            cfg["model"] = model_dir
            cfg["processor"] = model_dir
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else torch.float16
    if cfg["kind"] == "adapter":
        processor = WhisperProcessor.from_pretrained(
            cfg["processor"], language="ur", task="transcribe"
        )
        processor.tokenizer.set_prefix_tokens(language="ur", task="transcribe")
        base = WhisperForConditionalGeneration.from_pretrained(cfg["base"], torch_dtype=dtype)
        model = PeftModel.from_pretrained(base, cfg["adapter"]).to(device)
    else:
        processor = WhisperProcessor.from_pretrained(cfg["processor"])
        model = WhisperForConditionalGeneration.from_pretrained(cfg["model"], torch_dtype=dtype).to(device)
    model.eval()
    return model, processor, cfg["gen"], device, dtype


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=sorted(MODELS))
    parser.add_argument("--test", default="both", choices=["azizkhan", "urduSpeech", "both"])
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-new-tokens", type=int, default=440)
    parser.add_argument("--tag", default="", help="output name prefix (default: --model)")
    parser.add_argument("--model-dir", default="", help="override adapter/model directory")
    parser.add_argument("--no-repeat-ngram-size", type=int, default=0, help="loop guard passed to generate (0=off)")
    parser.add_argument("--repetition-penalty", type=float, default=1.0)
    parser.add_argument("--output-dir", default="/content/benchmark_clean")
    args = parser.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    tag = args.tag or args.model

    model, processor, gen_kwargs, device, dtype = load_model(args.model, args.model_dir)
    print("loaded", args.model, flush=True)

    test_names = ["azizkhan", "urduSpeech"] if args.test == "both" else [args.test]
    all_summary = {}
    for test_name in test_names:
        rows = []
        with open(TESTS[test_name], encoding="utf-8") as handle:
            for line in handle:
                rows.append(json.loads(line))
        if args.limit:
            rows = rows[: args.limit]
        pred_path = os.path.join(args.output_dir, f"{tag}_{test_name}.jsonl")
        hyps, refs, speakers = [], [], []
        total_audio = 0.0
        total_time = 0.0
        with open(pred_path, "w", encoding="utf-8") as out:
            for i, row in enumerate(rows):
                audio, sr = librosa.load(row["audio"], sr=16000, mono=True)
                duration = len(audio) / sr
                features = processor.feature_extractor(
                    audio, sampling_rate=sr, return_tensors="pt"
                ).input_features.to(device, dtype=dtype)
                extra = {}
                if args.model == "base_turbo_prompt":
                    extra["prompt_ids"] = processor.get_prompt_ids(
                        ROMAN_PROMPT, return_tensors="pt"
                    ).to(device)
                if args.no_repeat_ngram_size > 0:
                    extra["no_repeat_ngram_size"] = args.no_repeat_ngram_size
                if args.repetition_penalty and args.repetition_penalty != 1.0:
                    extra["repetition_penalty"] = args.repetition_penalty
                started = time.time()
                with torch.no_grad():
                    ids = model.generate(
                        features, max_new_tokens=args.max_new_tokens, **gen_kwargs, **extra
                    )
                elapsed = time.time() - started
                hyp = processor.tokenizer.batch_decode(ids, skip_special_tokens=True)[0]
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
                hyps.append(hyp)
                refs.append(normalize(row["text"]))
                speakers.append(str(row.get("speaker", "")))
                total_audio += duration
                total_time += elapsed
                if i % 50 == 0:
                    print(test_name, i, "/", len(rows), flush=True)

        preds = [normalize(h) for h in hyps]
        summary = {
            "model": args.model,
            "tag": tag,
            "model_dir": args.model_dir or MODELS[args.model].get("adapter") or MODELS[args.model].get("model"),
            "no_repeat_ngram_size": args.no_repeat_ngram_size,
            "repetition_penalty": args.repetition_penalty,
            "timing_scope": "model.generate only (excludes audio decode and feature extraction)",
            "test": test_name,
            "samples": len(rows),
            "audio_hours": round(total_audio / 3600, 3),
            "wer": round(jiwer.wer(refs, preds), 4),
            "wer_ci95_clip": bootstrap_ci(refs, preds),
            "wer_ci95_speaker_cluster": speaker_cluster_ci(refs, preds, speakers),
            "cer": round(jiwer.cer(refs, preds), 4),
            **per_speaker_stats(refs, preds, speakers),
            **script_metrics(hyps),
            "seconds_per_audio_second": round(total_time / max(1e-9, total_audio), 4),
            "total_inference_seconds": round(total_time, 1),
        }
        all_summary[test_name] = summary
        print(json.dumps(summary, indent=2), flush=True)

    summary_path = os.path.join(args.output_dir, f"{tag}_{args.test}_summary.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(all_summary, handle, indent=2, ensure_ascii=False)
    print("saved", summary_path, flush=True)


if __name__ == "__main__":
    main()
