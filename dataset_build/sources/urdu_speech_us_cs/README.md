# WP-CS — UrduSpeech US-CS (`sources/urdu_speech_us_cs/`)

Package for `data_backup/urduSpeech_roman.jsonl` (16,021 rows / 67.529 h, CC-BY-4.0). Read-only on `data_backup/`.
CPU only, stdlib only, no network, no HF token access.

| file | what it is |
|---|---|
| `report.md` / `report.json` | Full analysis: inventory, duration, mixed script, degeneration, duplicates, apostrophes, numbers, speakers, benchmark overlap, cleaning simulation |
| `analyze_us_cs.py` | Regenerates `report.json` + `report.md` (imports rule functions from `clean_us_cs.py`) |
| `clean_us_cs.py` | CPU cleaner: ≤28 s, non-ASCII script, short/long, repetition loop, numeric loop, length-ratio outlier, contraction normalization, exact dedup, optional 13-gram dedup helper |
| `clean_summary.json` | Summary + input/output SHA-256 for the default cleaning run |
| `cleaned_train.jsonl` | 11,493 rows / 35.405 h (default run) |
| `cleaned_test.jsonl` | 781 rows / 2.045 h (default run; derived from the 1,000-row official test split) |
| `cleaned_dropped.jsonl` | 3,308 rows dropped by hard filters with reasons |
| `shard_plan.md` | Deterministic 16-shard (or 8-shard) QA plan, boundaries, input/output schemas, sampling protocol |
| `make_qa_shards.py` | Materializes the QA shards + index (`qa_shard_index.json` is committed; shard JSONLs are generated on demand) |
| `qa_shard_index.json` | Per-shard boundaries, counts, category mix, clip SHA-256, canonical-order hash |

## Key numbers (default cleaning)

- Input: 16,021 rows / 67.529 h — train 15,021 / 63.653 h, test 1,000 / 3.876 h; 2,118 speakers (1,754 / 364, 0 overlap).
- Hard filters drop 3,308 rows / 29.060 h (2,999 rows / 28.000 h are >28.0 s), leaving 12,713 rows / 38.468 h.
- Exact dedup removes 235 train + 16 test rows within splits and 71 train rows leaking test text; 13-gram cross-split dedup removes 117 train rows / 0.470 h.
- Final: **11,493 train rows / 35.405 h + 781 test rows / 2.045 h = 12,274 rows / 37.450 h**, 0 speaker overlap, 0 exact/13-gram train↔test overlap.
- `benchmark_urduSpeech_test.jsonl` is exactly the manifest test split (1,000/1,000 audio, `text == text_roman`); it is not content-disjoint from train (237 test rows share a 13-gram with train).

## Use the right text field

In `cleaned_*.jsonl`, **`text`** is the cleaned label: lowercase, ASCII apostrophes kept/restored (`it's`, `i'm`, `don't`, `ma'am`),
other punctuation removed. `text_eval` is the WER-style form (apostrophes deleted: `its`, `im`, `dont`, `maam`).
`roman_raw`, `text_roman`, `source_text` are kept verbatim for provenance only — `text_roman` is the original lossy fold
(`it's` → `it s`, non-ASCII deleted) and must not be used as the training label.

## Reproduce

```bash
# local (repo root)
python dataset_build/sources/urdu_speech_us_cs/clean_us_cs.py
python dataset_build/sources/urdu_speech_us_cs/analyze_us_cs.py
python dataset_build/sources/urdu_speech_us_cs/make_qa_shards.py --out-dir dataset_build/sources/urdu_speech_us_cs/qa_shards

# Colab (audio stays on /content)
python clean_us_cs.py --input /content/urduSpeech_roman.jsonl --out-dir /content/clean_us_cs
python make_qa_shards.py --input /content/urduSpeech_roman.jsonl --out-dir /content/qa_shards/us_cs
```

`clean_us_cs.py --help` lists options: `--max-duration 28.0 --min-words 2 --max-words 200 --min-ratio 0.5 --max-ratio 2.0`,
`--exact-dedup on|off`, `--ngram-dedup off|cross|within|all` (default `cross`), `--ngram 13`.
