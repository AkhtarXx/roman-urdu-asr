"""Official clean-benchmark scorer: norm-v1.0, 10k speaker-cluster bootstrap, degeneration rate,
per-category/domain/duration/source breakdowns, raw vs reference-free repaired hypotheses.

Usage:
  python final_metrics.py --pred preds.jsonl --out summary.json --model NAME --test NAME
"""
import argparse
import json
import math
import os
import random
import re
from collections import defaultdict

import jiwer

from benchmark_utils import (
    ARABIC,
    DEVANAGARI,
    NORMALIZER_VERSION,
    is_other_alpha,
    normalize,
    normalize_eval,
    script_metrics,
    timing_stats,
)

SEED = 42
N_BOOT = 10000
N_BOOT_BREAKDOWN = 1000


def is_degenerate_output(hyp):
    """Reference-free degeneration detector (no reference length or batch dependence)."""
    words = (hyp or "").split()
    if not words:
        return False
    # identical-token run >= 8
    run = 1
    for i in range(1, len(words)):
        if words[i] == words[i - 1]:
            run += 1
            if run >= 8:
                return True
        else:
            run = 1
    # consecutive repetition of n-grams: 2/3-gram >= 5 times, 4-gram >= 4 times
    for n, min_rep in ((2, 5), (3, 5), (4, 4)):
        i = 0
        while i + n <= len(words):
            phrase = words[i : i + n]
            cnt = 1
            j = i + n
            while j + n <= len(words) and words[j : j + n] == phrase:
                cnt += 1
                j += n
            if cnt >= min_rep:
                return True
            i += 1 if cnt == 1 else n * cnt
    # numeric loop: >= 8 consecutive increasing integer tokens
    nums = [int(w) for w in words if w.isdigit()]
    consec = 1
    for i in range(1, len(nums)):
        if nums[i] == nums[i - 1] + 1:
            consec += 1
            if consec >= 8:
                return True
        else:
            consec = 1
    return False


def source_english_ratio(text):
    ar = len(ARABIC.findall(text or ""))
    la = len(re.findall(r"[A-Za-z]", text or ""))
    return la / max(1, ar + la)


SOURCE_TEXT_BY_AUDIO = {}


def domain_of(row):
    src = str(row.get("source", "")).lower()
    if "engpk" in src or "eng" in src and "pk" in src:
        return "pakistani_english"
    text = row.get("source_text") or SOURCE_TEXT_BY_AUDIO.get(row.get("audio"), "") or ""
    ratio = source_english_ratio(text)
    if ratio >= 0.50:
        return "english_heavy_cs"
    if ratio >= 0.05:
        return "code_switched"
    return "pure_urdu"


def speaker_errors(refs, hyps, speakers):
    """Per-speaker word error counts, ref words, char error counts, ref chars."""
    by = defaultdict(list)
    for r, h, s in zip(refs, hyps, speakers):
        by[s].append((r, h))
    out = {}
    for spk, items in by.items():
        rr = [r for r, _ in items]
        hh = [h for _, h in items]
        try:
            w = jiwer.process_words(rr, hh)
            werr = int(w.substitutions + w.deletions + w.insertions)
            rwords = int(w.substitutions + w.deletions + w.hits)
        except Exception:
            werr, rwords = 0, 0
        try:
            c = jiwer.process_characters(rr, hh)
            cerr = int(c.substitutions + c.deletions + c.insertions)
            rchars = int(c.substitutions + c.deletions + c.hits)
        except Exception:
            cerr, rchars = 0, 0
        out[spk] = {
            "werr": werr, "rwords": rwords, "cerr": cerr, "rchars": rchars,
            "n_clips": len(items),
            "wer": (werr / rwords) if rwords else None,
            "cer": (cerr / rchars) if rchars else None,
        }
    return out


def bootstrap_ci_from_speakers(stats, key_err, key_tot, n_boot=N_BOOT, seed=SEED):
    keys = sorted(stats)
    if len(keys) < 2:
        return [None, None]
    rng = random.Random(seed)
    vals = []
    klen = len(keys)
    errs = [stats[k][key_err] for k in keys]
    tots = [stats[k][key_tot] for k in keys]
    for _ in range(n_boot):
        se = st = 0
        for _ in range(klen):
            idx = rng.randrange(klen)
            se += errs[idx]
            st += tots[idx]
        if st > 0:
            vals.append(se / st)
    if not vals:
        return [None, None]
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals))], 4)]


def macro_stats(stats):
    wers = sorted(v["wer"] for v in stats.values() if v["wer"] is not None and v["rwords"] > 0)
    if not wers:
        return {"macro_wer": None, "macro_wer_median": None, "macro_wer_q25": None,
                "macro_wer_q75": None, "macro_wer_ge5words": None, "n_speakers": 0}
    n = len(wers)
    ge5 = [v["wer"] for v in stats.values() if v["wer"] is not None and v["rwords"] >= 5]

    def quantile(arr, q):
        if not arr:
            return None
        pos = (len(arr) - 1) * q
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        if lo == hi:
            return arr[lo]
        return arr[lo] + (arr[hi] - arr[lo]) * (pos - lo)

    return {
        "macro_wer": round(sum(wers) / n, 4),
        "macro_wer_median": round(quantile(wers, 0.5), 4),
        "macro_wer_q25": round(quantile(wers, 0.25), 4),
        "macro_wer_q75": round(quantile(wers, 0.75), 4),
        "macro_wer_ge5words": round(sum(ge5) / len(ge5), 4) if ge5 else None,
        "n_speakers": n,
    }


def score_group(refs, hyps, speakers, rows, raw_hyps=None, n_boot=N_BOOT):
    refs = [r or "empty" for r in refs]
    refs_legacy = [normalize(x["reference"]) or "empty" for x in rows]
    hyps_legacy = [normalize(x["hypothesis"]) for x in rows]
    out = jiwer.process_words(refs, hyps)
    stats = speaker_errors(refs, hyps, speakers)
    summary = {
        "samples": len(rows),
        "audio_hours": round(sum(float(r.get("duration_s", 0) or 0) for r in rows) / 3600, 3),
        "ref_words": int(out.substitutions + out.deletions + out.hits),
        "wer": round(float(jiwer.wer(refs, hyps)), 4),
        "cer": round(float(jiwer.cer(refs, hyps)), 4),
        "wer_legacy": round(float(jiwer.wer(refs_legacy, hyps_legacy)), 4),
        "cer_legacy": round(float(jiwer.cer(refs_legacy, hyps_legacy)), 4),
        "wer_breakdown": {
            "substitutions": int(out.substitutions),
            "deletions": int(out.deletions),
            "insertions": int(out.insertions),
            "hits": int(out.hits),
        },
        "wer_ci95_speaker_cluster": bootstrap_ci_from_speakers(stats, "werr", "rwords", n_boot=n_boot),
        "cer_ci95_speaker_cluster": bootstrap_ci_from_speakers(stats, "cerr", "rchars", n_boot=n_boot),
        **macro_stats(stats),
        "bootstrap_resamples": n_boot,
        "bootstrap_seed": SEED,
        **script_metrics(raw_hyps if raw_hyps is not None else [x["hypothesis"] for x in rows]),
    }
    return summary


def breakdown(rows, refs, hyps, speakers, key_fn, n_boot=N_BOOT_BREAKDOWN):
    groups = defaultdict(list)
    for idx, row in enumerate(rows):
        groups[str(key_fn(row))].append(idx)
    result = {}
    for g, idxs in sorted(groups.items()):
        rr = [refs[i] for i in idxs]
        hh = [hyps[i] for i in idxs]
        ss = [speakers[i] for i in idxs]
        st = speaker_errors([r or "empty" for r in rr], hh, ss)
        wer = float(jiwer.wer([r or "empty" for r in rr], hh)) if rr else None
        result[g] = {
            "clips": len(idxs),
            "speakers": len(st),
            "ref_words": sum(v["rwords"] for v in st.values()),
            "wer": round(wer, 4) if wer is not None else None,
            "wer_ci95_speaker_cluster": bootstrap_ci_from_speakers(st, "werr", "rwords", n_boot=n_boot),
            "cer": round(float(jiwer.cer([r or "empty" for r in rr], hh)), 4) if rr else None,
            "degenerate_rate": round(sum(1 for h in hh if is_degenerate_output(h)) / max(1, len(hh)), 4),
        }
    return result


def load_source_texts(test_name):
    manifest = {
        "urduSpeech": "/content/clean/whisper_test.jsonl",
        "azizkhan": "/content/clean/whisper_val.jsonl",
    }.get(test_name)
    if not manifest or not os.path.exists(manifest):
        return {}
    mapping = {}
    with open(manifest, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                r = json.loads(line)
                mapping[r["audio"]] = r.get("source_text", "")
    return mapping


def score_predictions(rows, model_name="", test_name=""):
    global SOURCE_TEXT_BY_AUDIO
    SOURCE_TEXT_BY_AUDIO = load_source_texts(test_name)
    refs = [normalize_eval(r["reference"]) for r in rows]
    raw_hyps = [r.get("hypothesis", "") for r in rows]
    repaired_present = any("hypothesis_repaired" in r for r in rows)
    final_raw_text = [r.get("hypothesis_repaired", r.get("hypothesis", "")) if repaired_present else r.get("hypothesis", "") for r in rows]
    speakers = [str(r.get("speaker", "")) for r in rows]
    durations = [float(r.get("duration_s", 0) or 0) for r in rows]
    seconds = [r.get("seconds") for r in rows]

    summary = {
        "schema_version": "official-v1.1",
        "model": model_name,
        "test": test_name,
        "normalizer": NORMALIZER_VERSION,
        "n_speakers": len({s for s in speakers if s}),
        # Top-level metrics are ALWAYS the unguarded primary hypotheses, even when repaired
        # hypotheses are present under summary["repaired"].
        "decoding": "unguarded_greedy_primary",
        "degenerate_rate": round(sum(1 for h in raw_hyps if is_degenerate_output(h)) / max(1, len(raw_hyps)), 4),
        "degenerate_clips": sum(1 for h in raw_hyps if is_degenerate_output(h)),
        "repaired_clips": sum(1 for r in rows if r.get("repaired")),
        "timing_scope": "includes_audio_load_batch_amortized" if any("batch_size" in r for r in rows) else "generate_only_batch1",
        **timing_stats(durations, seconds),
    }
    raw_norm = [normalize_eval(h) for h in raw_hyps]
    summary.update(score_group(refs, raw_norm, speakers, rows, raw_hyps=raw_hyps))
    # breakdowns on raw primary hypotheses
    summary["breakdowns"] = {
        "category": breakdown(rows, refs, raw_norm, speakers, lambda r: r.get("category") or "unknown"),
        "domain": breakdown(rows, refs, raw_norm, speakers, domain_of),
        "duration": breakdown(rows, refs, raw_norm, speakers,
                              lambda r: "<=10s" if float(r.get("duration_s", 0) or 0) <= 10 else ("10-20s" if float(r.get("duration_s", 0) or 0) <= 20 else ">20s")),
        "source": breakdown(rows, refs, raw_norm, speakers, lambda r: r.get("source") or "unknown"),
    }
    if repaired_present:
        rep_norm = [normalize_eval(h) for h in final_raw_text]
        rep_rows = [dict(r, hypothesis=r.get("hypothesis_repaired", r.get("hypothesis", ""))) for r in rows]
        rep = score_group(refs, rep_norm, speakers, rep_rows, raw_hyps=final_raw_text)
        rep["schema_version"] = "official-v1.1"
        rep["decoding"] = "reference_free_repair_secondary"
        rep["repaired_clips"] = summary["repaired_clips"]
        rep["changed_clips"] = sum(1 for r in rows if r.get("hypothesis_repaired") is not None and r.get("hypothesis_repaired") != r.get("hypothesis"))
        summary["repaired"] = rep
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pred", required=True)
    parser.add_argument("--out", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--test", default="")
    args = parser.parse_args()
    rows = []
    with open(args.pred, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    summary = score_predictions(rows, args.model, args.test)
    text = json.dumps(summary, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print("saved", args.out)


if __name__ == "__main__":
    main()
