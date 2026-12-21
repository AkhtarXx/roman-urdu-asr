# Clean-evaluation scripts (v0.2.0)

These are the exact scripts used for the cleaned-data v0.2.0 training data build, benchmark,
reference-free repair, scoring, significance testing, and aggregation on the Colab A100 runtime.
They use absolute `/content/...` paths from that runtime; adapt paths if running elsewhere.

## Data build
- `build_clean_dataset.py` — builds the 21,226-row / 56.84 h training manifest, 124-clip dev
  manifest, and 587-clip clean test manifest (`/content/clean/whisper_{train,val,test}.jsonl`).
- `build_combined_manifest.py`, `build_fleurs_manifest.py`, `prep_splits_inputs.py` — dataset v1.0
  manifest assembly for US-CS / US-Std / US-EngPk / Azizkhan / FLEURS and WP-SPLIT inputs.

## Benchmark harness
- `benchmark_qwen.py` — Qwen3-ASR / qwen-asr batched inference (language tag or `auto`).
- `benchmark_whisper.py` — Whisper-family inference (adapters, base models, `--max-new-tokens`,
  optional `--no-repeat-ngram-size` guard).
- `benchmark_faster_whisper.py` — Vishal CT2 baseline via faster-whisper (numpy audio input).
- `two_stage_umair.py` + `romanize_two_stage.py` — two-stage baseline (Urdu-script ASR with
  `umairmukati/urdu-whisper-turbo`, then Qwen3.5 romanizer).
- `run_clean_benchmark_all.py`, `run_bench_part.py`, `eval_whisper_ckpts.py` — resumable
  orchestration and dev checkpoint evaluation.
- `urdu_script_score.py` — supplementary Urdu-script WER/CER against `source_text`.

## Scoring and statistics
- `norm_v1_0.py` — canonical WP-SPEC `norm-v1.0` normalizer (stdlib only).
- `benchmark_utils.py` — legacy normalizer, script metrics, timing.
- `final_metrics.py` — **official scorer**: norm-v1.0 WER/CER, 10,000-resample speaker-cluster
  bootstrap CI (seed 42), output-only degeneration detector, macro WER + median/IQR, per-category/
  domain/duration/source breakdowns, raw vs repaired summaries.
- `paired_significance.py` — paired speaker-cluster bootstrap CI + paired sign-swap permutation
  test (10,000 resamples, seed 42), strict clip-set matching.
- `repair_predictions.py` — uniform reference-free two-pass repair (re-decodes only outputs flagged
  as degenerate with `no_repeat_ngram_size=4`).
- `aggregate_official.py` — builds `AGGREGATE_OFFICIAL.md` / `aggregate_official.json`, including
  Holm-corrected significance tables.

## Notes
- Raw prediction JSONL files and the frozen manifests remain on the Colab runtime
  (`/content/clean/`, `/content/benchmark_clean/`); manifest SHA-256 hashes are recorded in
  `docs/CLEAN_BENCHMARK.md`. They are not committed here to respect the user's no-local-download
  instruction and the unresolved UrduSpeech license.
- Random seeds: bootstrap/permutation 42; split seed 20261220.
