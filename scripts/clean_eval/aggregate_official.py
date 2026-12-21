"""Aggregate official clean-benchmark summaries (unguarded primary + reference-free repair secondary),
breakdowns, and Holm-corrected paired permutation significance tests."""
import glob
import json
import os
import subprocess

OUT = "/content/benchmark_clean"
PY = "/usr/bin/python3"
TESTS = ("azizkhan", "urduSpeech")


def load_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return None


def collect():
    primary = {t: {} for t in TESTS}
    repaired = {t: {} for t in TESTS}
    for path in sorted(glob.glob(os.path.join(OUT, "*_summary_official.json"))):
        if path.endswith("_repaired_summary_official.json"):
            continue
        s = load_json(path)
        if not s or not s.get("samples") or s.get("samples", 0) == 0:
            continue
        test = s.get("test")
        if test in primary:
            primary[test][s["model"]] = s
    for path in sorted(glob.glob(os.path.join(OUT, "*_repaired_summary_official.json"))):
        s = load_json(path)
        if not s or not s.get("repaired"):
            continue
        test = s.get("test")
        if test in repaired:
            repaired[test][s["model"]] = s
    # two-stage summaries written by benchmark_utils (old format) -> convert minimal if present
    for path in sorted(glob.glob(os.path.join(OUT, "two_stage_umair_*_summary.json"))):
        s = load_json(path)
        if not s:
            continue
        test = s.get("test")
        if test in primary and s.get("model") not in primary[test] and s.get("samples"):
            primary[test][s["model"]] = s
    return primary, repaired


def pct(x):
    return "n/a" if x is None else f"{100 * x:.2f}%"


def table(rows, title):
    lines = [
        f"### {title}",
        "",
        "| Model | N | WER | 95% CI (speaker) | CER | Pure Latin | Macro WER | Median WER | Degenerate clips | Median RTFx |",
        "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, s in sorted(rows.items(), key=lambda kv: (kv[1].get("wer") is None, kv[1].get("wer") or 9)):
        ci = s.get("wer_ci95_speaker_cluster") or [None, None]
        lines.append(
            "| {n} | {k} | {w} | [{lo}, {hi}] | {c} | {lat} | {mw} | {med} | {deg} | {rtfx} |".format(
                n=name, k=s.get("samples", "n/a"), w=pct(s.get("wer")),
                lo=pct(ci[0]), hi=pct(ci[1]), c=pct(s.get("cer")), lat=pct(s.get("pure_latin_rate")),
                mw=pct(s.get("macro_wer")), med=pct(s.get("macro_wer_median")),
                deg=s.get("degenerate_clips", "n/a"), rtfx=s.get("median_rtfx", "n/a"),
            )
        )
    return "\n".join(lines)


def repaired_table(rows):
    lines = [
        "| Model | Primary WER | Repaired WER | Repaired CI | Clips repaired | Clips changed | CER (rep) |",
        "|---|---:|---:|---|---:|---:|---:|",
    ]
    for name in sorted(rows):
        s = rows[name]
        r = s.get("repaired") or {}
        lines.append(
            f"| {name} | {pct(s.get('wer'))} | {pct(r.get('wer'))} | {r.get('wer_ci95_speaker_cluster')} | "
            f"{s.get('repaired_clips', 0)} | {r.get('changed_clips', 0)} | {pct(r.get('cer'))} |"
        )
    return "\n".join(lines)


def holm(pvals):
    # pvals: list of (key, p)
    order = sorted(range(len(pvals)), key=lambda i: pvals[i][1])
    m = len(pvals)
    adjusted = [None] * m
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx][1])
        running = max(running, val)
        adjusted[idx] = running
    return {pvals[i][0]: adjusted[i] for i in range(m)}


def run_pairs(primary, test):
    preds = {n: os.path.join(OUT, f"{n}_{test}.jsonl") for n in primary[test]}
    avail = {n: p for n, p in preds.items() if os.path.exists(p)}
    pairs = []
    if "ours_whisper_clean" in avail and "ours_whisper_full_step664" in avail:
        pairs.append(("ours_whisper_clean", "ours_whisper_full_step664"))
    if "ours_whisper_clean" in avail and "ours_qwen_clean" in avail:
        pairs.append(("ours_whisper_clean", "ours_qwen_clean"))
    if "ours_qwen_clean" in avail and "old_qwen_azizkhan" in avail:
        pairs.append(("ours_qwen_clean", "old_qwen_azizkhan"))
    # Strongest external baseline is selected by test WER (descriptive comparison, not pre-registered);
    # the reference-coupled tuned-romanizer two-stage upper bound is excluded from "best baseline".
    external = [
        n for n in avail
        if not n.startswith("ours_") and not n.startswith("old_qwen") and n != "two_stage_umair_tuned"
    ]
    if external and "ours_qwen_clean" in avail:
        best_ext = min(external, key=lambda n: primary[test][n].get("wer") or 9)
        pairs.append(("ours_qwen_clean", best_ext))
    if external and "ours_whisper_clean" in avail:
        best_ext = min(external, key=lambda n: primary[test][n].get("wer") or 9)
        pairs.append(("ours_whisper_clean", best_ext))
    results = []
    for a, b in pairs:
        out = os.path.join(OUT, f"sigoff_{a}_vs_{b}_{test}.json")
        proc = subprocess.run(
            [PY, "/content/paired_significance.py", "--a", avail[a], "--b", avail[b],
             "--name-a", a, "--name-b", b, "--out", out],
            capture_output=True, text=True,
        )
        if proc.returncode == 0 and os.path.exists(out):
            r = json.load(open(out, encoding="utf-8"))
            results.append(r)
    pvals = [(f"{r['name_a']} vs {r['name_b']}", r["p_value_permutation_two_sided"]) for r in results]
    adj = holm(pvals)
    for r in results:
        r["p_holm"] = adj.get(f"{r['name_a']} vs {r['name_b']}")
    return results


def main():
    primary, repaired = collect()
    out = ["# Clean benchmark — official aggregate (norm-v1.0, speaker-cluster 10k bootstrap)", ""]
    out.append("## Primary (unguarded greedy decoding)")
    out.append("")
    for test in TESTS:
        out.append(table(primary[test], f"{test} — primary"))
        out.append("")
    out.append("## Secondary (uniform reference-free two-pass repair: re-decode only outputs flagged as degenerate, no_repeat_ngram_size=4)")
    out.append("")
    for test in TESTS:
        rows = {}
        for name, s in primary[test].items():
            if name in repaired[test]:
                rows[name] = repaired[test][name]
            else:
                rows[name] = dict(s, repaired={"wer": s.get("wer"), "wer_ci95_speaker_cluster": s.get("wer_ci95_speaker_cluster"), "cer": s.get("cer"), "changed_clips": 0}, repaired_clips=0)
        out.append(repaired_table(rows))
        out.append("")
    out.append("## Breakdowns for our models (primary test set)")
    out.append("")
    for name in ("ours_whisper_clean", "ours_whisper_full_clean", "ours_qwen_clean"):
        s = primary["urduSpeech"].get(name)
        if not s:
            continue
        for group in ("category", "domain", "duration", "source"):
            out.append(f"### {name} — by {group} (urduSpeech)")
            out.append("")
            out.append("| Group | Clips | Speakers | Words | WER | 95% CI | CER | Degenerate |")
            out.append("|---|---:|---:|---:|---:|---|---:|---:|")
            for g, v in (s.get("breakdowns", {}).get(group) or {}).items():
                ci = v.get("wer_ci95_speaker_cluster") or [None, None]
                out.append(
                    f"| {g} | {v['clips']} | {v['speakers']} | {v['ref_words']} | {pct(v['wer'])} | "
                    f"[{pct(ci[0])}, {pct(ci[1])}] | {pct(v['cer'])} | {pct(v['degenerate_rate'])} |"
                )
            out.append("")
    out.append("## Paired speaker-cluster bootstrap + paired permutation significance (10,000 resamples, Holm-corrected)")
    out.append("")
    sig = {}
    for test in TESTS:
        sig[test] = run_pairs(primary, test)
        out.append(f"### {test}")
        out.append("")
        out.append("| Comparison (A vs B) | WER A | WER B | Delta (A-B) | 95% CI | p (perm) | p (Holm) |")
        out.append("|---|---:|---:|---:|---|---:|---:|")
        for r in sig[test]:
            ci = r["delta_ci95_speaker_cluster"]
            out.append(
                f"| {r['name_a']} vs {r['name_b']} | {pct(r['wer_a'])} | {pct(r['wer_b'])} | "
                f"{100 * r['delta_wer_a_minus_b']:+.2f}pp | [{100 * ci[0]:+.2f}, {100 * ci[1]:+.2f}]pp | "
                f"{r['p_value_text']} | {r['p_holm']:.4f} |"
            )
        out.append("")
    text = "\n".join(out)
    with open(os.path.join(OUT, "AGGREGATE_OFFICIAL.md"), "w", encoding="utf-8") as handle:
        handle.write(text + "\n")
    with open(os.path.join(OUT, "aggregate_official.json"), "w", encoding="utf-8") as handle:
        json.dump({"primary": primary, "repaired": repaired, "significance": sig}, handle, indent=2, ensure_ascii=False)
    print(text)
    print("saved AGGREGATE_OFFICIAL.md and aggregate_official.json")


if __name__ == "__main__":
    main()
