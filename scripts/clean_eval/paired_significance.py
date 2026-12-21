"""Paired speaker-cluster bootstrap CI and paired permutation test for two prediction files.

Fast implementation: per-speaker word error counts are computed once, then 10,000 bootstrap
resamples and 10,000 sign-swap permutations operate on speaker-level counts.

Usage:
  python paired_significance.py --a preds_a.jsonl --b preds_b.jsonl --out result.json
"""
import argparse
import json
import random
from collections import defaultdict

import jiwer

from benchmark_utils import normalize_eval

SEED = 42


def load(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def speaker_counts(rows, hyp_key="hypothesis"):
    by = defaultdict(list)
    for r in rows:
        ref = normalize_eval(r["reference"]) or "empty"
        hyp = normalize_eval(r.get(hyp_key, ""))
        by[str(r.get("speaker", ""))].append((ref, hyp))
    out = {}
    for spk, items in by.items():
        rr = [a for a, _ in items]
        hh = [b for _, b in items]
        w = jiwer.process_words(rr, hh)
        err = int(w.substitutions + w.deletions + w.insertions)
        refw = int(w.substitutions + w.deletions + w.hits)
        out[spk] = (err, refw)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--name-a", default="A")
    parser.add_argument("--name-b", default="B")
    parser.add_argument("--n-boot", type=int, default=10000)
    parser.add_argument("--n-perm", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    a_rows = load(args.a)
    b_rows = load(args.b)
    a_audio = {r["audio"] for r in a_rows if "audio" in r}
    b_audio = {r["audio"] for r in b_rows if "audio" in r}
    if a_audio and b_audio:
        if a_audio != b_audio:
            only_a = len(a_audio - b_audio)
            only_b = len(b_audio - a_audio)
            raise SystemExit(f"prediction files have mismatched clip sets: only_a={only_a} only_b={only_b}")
    elif len(a_rows) != len(b_rows):
        raise SystemExit(f"prediction files have different lengths: {len(a_rows)} vs {len(b_rows)}")

    ca = speaker_counts(a_rows)
    cb = speaker_counts(b_rows)
    keys = sorted(set(ca) & set(cb))
    if set(ca) != set(cb):
        raise SystemExit("speaker sets differ between prediction files")
    ref_total = sum(ca[k][1] for k in keys)
    err_a = sum(ca[k][0] for k in keys)
    err_b = sum(cb[k][0] for k in keys)
    wer_a = err_a / ref_total
    wer_b = err_b / ref_total
    delta = wer_a - wer_b

    diffs = [ca[k][0] - cb[k][0] for k in keys]
    refs = [ca[k][1] for k in keys]
    klen = len(keys)
    rng = random.Random(args.seed)

    # Paired speaker-cluster bootstrap CI for delta WER
    boot = []
    for _ in range(args.n_boot):
        da = db = rt = 0
        for _ in range(klen):
            idx = rng.randrange(klen)
            da += ca[keys[idx]][0]
            db += cb[keys[idx]][0]
            rt += refs[idx]
        if rt > 0:
            boot.append((da - db) / rt)
    boot.sort()
    lo = boot[int(0.025 * len(boot))]
    hi = boot[int(0.975 * len(boot))]

    # Paired permutation test: random sign swap per speaker (H0: exchangeable systems)
    obs_abs = abs(delta)
    exceed = 0
    for _ in range(args.n_perm):
        num = 0
        for i in range(klen):
            if rng.getrandbits(1):
                num += diffs[i]
            else:
                num -= diffs[i]
        if abs(num / ref_total) >= obs_abs - 1e-12:
            exceed += 1
    p_value = (1 + exceed) / (args.n_perm + 1)

    result = {
        "name_a": args.name_a,
        "name_b": args.name_b,
        "n_clips": len(a_rows),
        "n_speakers": klen,
        "normalizer": "norm-v1.0",
        "wer_a": round(wer_a, 4),
        "wer_b": round(wer_b, 4),
        "delta_wer_a_minus_b": round(delta, 4),
        "delta_ci95_speaker_cluster": [round(lo, 4), round(hi, 4)],
        "p_value_permutation_two_sided": round(p_value, 6),
        "p_value_text": "<0.001" if p_value < 0.001 else f"{p_value:.4f}",
        "bootstrap_resamples": len(boot),
        "permutation_resamples": args.n_perm,
        "seed": args.seed,
        "ci_excludes_zero": bool(lo > 0 or hi < 0),
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print("saved", args.out)


if __name__ == "__main__":
    main()
