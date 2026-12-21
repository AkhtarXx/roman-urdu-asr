"""Run the full clean benchmark for our clean models and all baselines, then rescore with norm-v1.0.

Resumable: skips any job whose prediction files (both tests) and norm-v1.0 summaries already exist.
"""
import json
import os
import subprocess

OUT = "/content/benchmark_clean"
PY = "/usr/bin/python3"
QWEN = "/content/qwen_env/bin/python"
ROMAN = "/content/roman_env/bin/python"
os.makedirs(OUT, exist_ok=True)
env = os.environ.copy()
env["HF_HUB_DISABLE_XET"] = "1"
TESTS = ("azizkhan", "urduSpeech")

Q = "/content/qwen3-asr-1.7b-roman-clean/checkpoint-200"
OLD_Q = "/content/qwen3-asr-1.7b-azizkhan/checkpoint-288"


def preds_done(tag):
    return all(os.path.exists(os.path.join(OUT, f"{tag}_{t}.jsonl")) for t in TESTS)


def summaries_done(tag):
    return all(os.path.exists(os.path.join(OUT, f"{tag}_{t}_summary_official.json")) for t in TESTS)


def run(cmd, log_name):
    print("=== RUN", " ".join(cmd), flush=True)
    log_path = os.path.join(OUT, log_name)
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, text=True)
    print("rc", proc.returncode, flush=True)
    try:
        tail = open(log_path, encoding="utf-8", errors="replace").read()[-600:]
        print(tail, flush=True)
    except OSError:
        pass


def score(tag, model_name=None):
    for t in TESTS:
        pred = os.path.join(OUT, f"{tag}_{t}.jsonl")
        out = os.path.join(OUT, f"{tag}_{t}_summary_official.json")
        if os.path.exists(pred) and not os.path.exists(out):
            run([PY, "/content/final_metrics.py", "--pred", pred, "--out", out,
                 "--model", model_name or tag, "--test", t], f"score_{tag}_{t}.log")


def qwen_job(tag, extra):
    if summaries_done(tag):
        print("SKIP qwen", tag, flush=True)
        return
    if not preds_done(tag):
        run([QWEN, "-u", "/content/benchmark_qwen.py", "--test", "both", "--batch-size", "8",
             "--tag", tag, "--output-dir", OUT] + extra, f"bench_{tag}.log")
    score(tag)


def whisper_job(tag, model, extra=None):
    if summaries_done(tag):
        print("SKIP whisper", tag, flush=True)
        return
    if not preds_done(tag):
        run([PY, "-u", "/content/benchmark_whisper.py", "--model", model, "--test", "both",
             "--tag", tag, "--output-dir", OUT] + (extra or []), f"bench_{tag}.log")
    score(tag)


def main():
    # --- Qwen family
    if os.path.isdir(Q):
        qwen_job("ours_qwen_clean", ["--model", "ours_qwen", "--checkpoint", Q])
    if os.path.isdir(OLD_Q):
        qwen_job("old_qwen_azizkhan", ["--model", "ours_qwen", "--checkpoint", OLD_Q])
    for model in ("zaltahir_06b", "ahsan_17b", "qwen_base_06b", "qwen_base_17b"):
        qwen_job(model, ["--model", model])

    # --- Whisper family
    if os.path.isdir("/content/whisper-turbo-lora-clean"):
        whisper_job("ours_whisper_clean", "ours_whisper")
    if os.path.isdir("/content/whisper-turbo-full-clean"):
        whisper_job("ours_whisper_full_clean", "ours_whisper_full")
    for model in ("base_turbo_prompt", "whisper_large_v3", "cheetos_small", "farhan_turbo", "oriserve_hinglish", "vishal_hinglish"):
        whisper_job(model, model)

    # --- Vishal faster-whisper CT2 (author-recommended settings)
    if not summaries_done("vishal_faster_whisper"):
        if not preds_done("vishal_faster_whisper"):
            run([PY, "-u", "/content/benchmark_faster_whisper.py", "--test", "both", "--output-dir", OUT],
                "bench_vishal_faster_whisper.log")
        score("vishal_faster_whisper")

    # --- Two-stage umairmukati/urdu-whisper-turbo + romanizer
    if not all(os.path.exists(os.path.join(OUT, f"two_stage_umair_{m}_{t}_summary.json"))
               for m in ("tuned", "zaltahir") for t in TESTS):
        run([PY, "-u", "/content/run_two_stage_baseline.py"], "bench_two_stage.log")

    print("ALL_CLEAN_BENCHMARK_DONE", flush=True)


if __name__ == "__main__":
    main()
