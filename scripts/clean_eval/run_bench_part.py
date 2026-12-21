"""Run one part of the clean benchmark suite (for parallel workers)."""
import argparse
import os
import sys

sys.path.insert(0, "/content")
import run_clean_benchmark_all as R  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--part", required=True, choices=["qwen1", "qwen2", "whisper1", "whisper2", "extra"])
    args = parser.parse_args()
    part = args.part
    if part == "qwen1":
        if os.path.isdir(R.OLD_Q):
            R.qwen_job("old_qwen_azizkhan", ["--model", "ours_qwen", "--checkpoint", R.OLD_Q])
        R.qwen_job("zaltahir_06b", ["--model", "zaltahir_06b"])
        R.qwen_job("qwen_base_17b_roman", ["--model", "qwen_base_17b", "--language", "Roman urdu"])
        R.qwen_job("qwen_base_17b_urdu", ["--model", "qwen_base_17b", "--language", "Urdu"])
        R.qwen_job("qwen_base_17b_auto", ["--model", "qwen_base_17b", "--language", "auto"])
    elif part == "qwen2":
        R.qwen_job("ahsan_17b", ["--model", "ahsan_17b"])
        R.qwen_job("qwen_base_06b_roman", ["--model", "qwen_base_06b", "--language", "Roman urdu"])
        R.qwen_job("qwen_base_06b_urdu", ["--model", "qwen_base_06b", "--language", "Urdu"])
        R.qwen_job("qwen_base_06b_auto", ["--model", "qwen_base_06b", "--language", "auto"])
    elif part == "whisper1":
        if os.path.isdir("/content/whisper-turbo-full-clean"):
            R.whisper_job("ours_whisper_full_clean", "ours_whisper_full")
        for model in ("whisper_large_v3", "base_turbo_prompt"):
            R.whisper_job(model, model)
    elif part == "whisper2":
        for model in ("cheetos_small", "farhan_turbo", "oriserve_hinglish", "vishal_hinglish"):
            R.whisper_job(model, model)
    elif part == "extra":
        if not R.summaries_done("vishal_faster_whisper"):
            if not R.preds_done("vishal_faster_whisper"):
                R.run([R.PY, "-u", "/content/benchmark_faster_whisper.py", "--test", "both",
                       "--output-dir", R.OUT], "bench_vishal_faster_whisper.log")
            R.score("vishal_faster_whisper")
        if not all(os.path.exists(os.path.join(R.OUT, f"two_stage_umair_{m}_{t}_summary.json"))
                   for m in ("tuned", "zaltahir") for t in R.TESTS):
            R.run([R.PY, "-u", "/content/run_two_stage_baseline.py"], "bench_two_stage.log")
    print(f"PART_{part}_DONE", flush=True)


if __name__ == "__main__":
    main()
