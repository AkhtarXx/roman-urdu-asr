"""Benchmark Qwen3-ASR Roman-Urdu models on clean, speaker/content-disjoint test sets."""
import argparse
import json
import os
import random
import re
import time
from collections import defaultdict

os.environ["HF_HUB_DISABLE_XET"] = "1"

import jiwer
import torch
from qwen_asr import Qwen3ASRModel
from qwen_asr.inference import utils

utils.SUPPORTED_LANGUAGES += ["Urdu", "Roman urdu"]

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")

MODELS = {
    "ours_qwen": None,
    "zaltahir_06b": "zaltahir/qwen3-asr-0.6b-urdu",
    "ahsan_17b": "ahsanSiddiqui/qwen3-asr-1.7b-roman-urdu-lhw",
    "qwen_base_06b": "Qwen/Qwen3-ASR-0.6B",
    "qwen_base_17b": "Qwen/Qwen3-ASR-1.7B",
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


def is_degenerate(hyp, ref=""):
    """Detect repetition loops / runaway insertions in a hypothesis."""
    words = hyp.split()
    if not words:
        return False
    run = 1
    for i in range(1, len(words)):
        if words[i] == words[i - 1]:
            run += 1
            if run >= 8:
                return True
        else:
            run = 1
    for n in (2, 3):
        for i in range(max(0, len(words) - n * 5 + 1)):
            phrase = words[i : i + n]
            cnt = 1
            j = i + n
            while j + n <= len(words) and words[j : j + n] == phrase:
                cnt += 1
                j += n
            if cnt >= 5:
                return True
    if ref:
        rw = len(ref.split())
        if rw > 0 and len(words) > max(3 * rw, rw + 30):
            return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=sorted(MODELS))
    parser.add_argument("--checkpoint", default="")
    parser.add_argument("--language", default="Roman urdu")
    parser.add_argument("--max-new-tokens", type=int, default=512)
    parser.add_argument("--repetition-penalty", type=float, default=1.0)
    parser.add_argument("--no-repeat-ngram-size", type=int, default=0)
    parser.add_argument("--test", default="both", choices=["azizkhan", "urduSpeech", "both"])
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--tag", default="", help="output name prefix (default: --model)")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output-dir", default="/content/benchmark_clean")
    args = parser.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    tag = args.tag or args.model
    lang = None if args.language.lower() in ("auto", "none", "") else args.language

    model_path = args.checkpoint if args.model == "ours_qwen" else MODELS[args.model]
    if not model_path:
        raise SystemExit("--checkpoint is required for ours_qwen")
    print("loading", model_path, flush=True)
    model = Qwen3ASRModel.from_pretrained(
        model_path, dtype=torch.bfloat16, device_map="cuda:0"
    )
    # qwen-asr 0.0.6 transcribe() does not accept max_new_tokens; it reads the attribute.
    try:
        model.max_new_tokens = args.max_new_tokens
    except Exception as exc:
        print("max_new_tokens attribute warning:", exc, flush=True)
    gen_cfg = getattr(model.model, "generation_config", None)
    if gen_cfg is not None:
        if args.repetition_penalty and args.repetition_penalty != 1.0:
            gen_cfg.repetition_penalty = args.repetition_penalty
            print("repetition_penalty", args.repetition_penalty, flush=True)
        if args.no_repeat_ngram_size:
            gen_cfg.no_repeat_ngram_size = args.no_repeat_ngram_size
            print("no_repeat_ngram_size", args.no_repeat_ngram_size, flush=True)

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
        redecode_count = 0
        batch_size = max(1, args.batch_size)
        with open(pred_path, "w", encoding="utf-8") as out:
            for start in range(0, len(rows), batch_size):
                batch = rows[start : start + batch_size]
                started = time.time()
                try:
                    results = model.transcribe(
                        audio=[r["audio"] for r in batch],
                        language=lang,
                    )
                except Exception as exc:
                    print(
                        "batch failed, falling back to single clips:",
                        type(exc).__name__,
                        str(exc)[:200],
                        flush=True,
                    )
                    results = []
                    for r in batch:
                        try:
                            results.append(
                                model.transcribe(audio=[r["audio"]], language=lang)[0]
                            )
                        except Exception as exc2:
                            print("clip failed:", r["audio"], type(exc2).__name__, flush=True)
                            results.append(type("EmptyResult", (), {"text": ""})())
                elapsed = time.time() - started
                per_clip = elapsed / max(1, len(batch))
                for row, result in zip(batch, results):
                    duration = float(row.get("duration_s", 0) or 0)
                    hyp = result.text
                    rec = {
                        "audio": row["audio"],
                        "reference": row["text"],
                        "hypothesis": hyp,
                        "duration_s": duration,
                        "seconds": round(per_clip, 3),
                        "batch_size": len(batch),
                        "source": row.get("source", test_name),
                        "speaker": row.get("speaker", ""),
                        "category": row.get("category", ""),
                    }
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    hyps.append(hyp)
                    refs.append(normalize(row["text"]))
                    speakers.append(str(row.get("speaker", "")))
                    total_audio += duration
                    total_time += per_clip
                out.flush()
                if (start // batch_size) % 10 == 0:
                    print(test_name, start, "/", len(rows), flush=True)

        preds = [normalize(h) for h in hyps]
        summary = {
            "model": args.model,
            "tag": tag,
            "model_path": model_path,
            "language": args.language,
            "batch_size": batch_size,
            "redecode_single_count": redecode_count,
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
