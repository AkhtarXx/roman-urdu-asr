"""Evaluate Whisper checkpoints on dev with the official protocol (unguarded + reference-free repair)."""
import argparse
import glob
import json
import os
import subprocess

PY = "/usr/bin/python3"


def run(cmd, log_path):
    with open(log_path, "w", encoding="utf-8") as log:
        rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, text=True).returncode
    return rc


def read_summary(path):
    try:
        s = json.load(open(path, encoding="utf-8"))
        return s
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", required=True, choices=["lora", "full"])
    ap.add_argument("--ckpt-root", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--out-dir", default="/content/benchmark_ckpt")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    model_arg = "ours_whisper" if args.kind == "lora" else "ours_whisper_full"
    ckpts = sorted(glob.glob(os.path.join(args.ckpt_root, "checkpoint-*")))
    if os.path.exists(os.path.join(args.ckpt_root, "adapter_model.safetensors")) or os.path.exists(
        os.path.join(args.ckpt_root, "model.safetensors")
    ):
        ckpts.append(args.ckpt_root)
    results = {}
    for ck in ckpts:
        name = os.path.basename(ck)
        tag = f"{args.prefix}_{name}"
        pred = os.path.join(args.out_dir, f"{tag}_azizkhan.jsonl")
        summ = os.path.join(args.out_dir, f"{tag}_azizkhan_summary_official.json")
        rep = os.path.join(args.out_dir, f"{tag}_azizkhan_repaired.jsonl")
        rsumm = os.path.join(args.out_dir, f"{tag}_azizkhan_repaired_summary_official.json")
        if not os.path.exists(pred):
            run([PY, "-u", "/content/benchmark_whisper.py", "--model", model_arg, "--model-dir", ck,
                 "--test", "azizkhan", "--tag", tag, "--output-dir", args.out_dir],
                os.path.join(args.out_dir, f"{tag}_bench.log"))
        if os.path.exists(pred) and not os.path.exists(summ):
            run([PY, "/content/final_metrics.py", "--pred", pred, "--out", summ, "--model", tag, "--test", "azizkhan"],
                os.path.join(args.out_dir, f"{tag}_score.log"))
        if os.path.exists(pred) and not os.path.exists(rep):
            run([PY, "-u", "/content/repair_predictions.py", "--family", "whisper", "--model", model_arg,
                 "--model-dir", ck, "--input", pred, "--output", rep],
                os.path.join(args.out_dir, f"{tag}_repair.log"))
        if os.path.exists(rep) and not os.path.exists(rsumm):
            run([PY, "/content/final_metrics.py", "--pred", rep, "--out", rsumm, "--model", tag, "--test", "azizkhan"],
                os.path.join(args.out_dir, f"{tag}_repair_score.log"))
        s = read_summary(summ) or {}
        r = read_summary(rsumm) or {}
        repaired = r.get("repaired", {}) if isinstance(r, dict) else {}
        results[name] = {
            "checkpoint": ck,
            "dev_wer_unguarded": s.get("wer"),
            "dev_wer_repaired": repaired.get("wer"),
            "dev_cer_unguarded": s.get("cer"),
            "degenerate_clips": s.get("degenerate_clips"),
            "repaired_clips": r.get("repaired_clips"),
            "dev_wer_legacy": s.get("wer_legacy"),
        }
        print(name, json.dumps(results[name]), flush=True)
    with open(os.path.join(args.out_dir, f"{args.prefix}_checkpoint_dev_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("CHECKPOINT_EVAL_DONE", flush=True)


if __name__ == "__main__":
    main()
