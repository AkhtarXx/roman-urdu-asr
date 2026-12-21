# Dataset Build — A100 Execution Runbook

All heavy work runs on the Colab A100 (`/content`), never on the user's PC.
HF token is at `/root/.cache/huggingface/token`; never print it. Use `HF_HUB_DISABLE_XET=1`
for large downloads if Xet rate-limits.

## Current Colab state

| Path | Contents |
|---|---|
| `/content/UrduSpeech/corpus/US-CS` | ~16,021 usable clips / 67.5h, WAV + transcripts |
| `/content/UrduSpeech/corpus/US-Std`, `US-EngPk` | download in progress (retry loop) |
| `/content/urduSpeech_roman.jsonl` | 16,021 romanized US-CS rows (uncleaned) |
| `/content/azizkhan_wavs`, `/content/azizkhan_*.jsonl` | Azizkhan audio + manifests |
| `/content/clean/` | first cleaned pass (56.84h train, 124 val, 587 clean test) |
| `/content/qwen3-asr-1.7b-roman-clean` | cleaned Qwen3-ASR-1.7B training (running) |
| `/content/qwen-azizkhan-q8_0.gguf`, `q4_k_m.gguf`, `mmproj-...` | fallback GGUF |
| `/content/llama.cpp/build/bin/` | llama-cli, llama-server, llama-quantize |
| `/content/romanizer-lora-merged` | Azizkhan-style Qwen3.5-0.8B romanizer |
| `/content/qwen_env` | qwen-asr + transformers 4.57.6 |
| `/content/roman_env` | transformers 5.24.1 for romanizer/LLM voters |

## Execution order (once agents deliver scripts)

1. **Freeze spec + licensing** (`dataset_build/spec/`, `dataset_build/licensing/`).
2. **Ingest sources**
   - US-CS: `clean_us_cs.py` on `/content/urduSpeech_roman.jsonl` (≤28s, degeneration/script filters, apostrophe/contraction unify, 13-gram dedup helper).
   - US-Std: `parse_us_std.py` on `/content/UrduSpeech/corpus/US-Std` after download.
   - US-EngPk: `audit_us_engpk.py`; include only if English orthography passes; else quarantine.
   - FLEURS ur_pk: download, keep official test locked.
3. **Audio normalization** (if not already): 16 kHz mono 16-bit FLAC, ≤28s; hash + fingerprint.
4. **Consensus romanization** (GPU queue, shard/resume):
   - K=4–5 diverse voters (Qwen3.5-0.8B tuned + base, larger Qwen/Llama) on Urdu-script transcripts.
   - Prompts from `dataset_build/romanization/candidates/prompts.md`; store every candidate.
5. **Verification** (`dataset_build/romanization/verified/scoring.py`):
   - Filters + medoid consensus + back-transliteration + ASR cross-check (Whisper turbo + Qwen3-ASR) + targeted judge.
   - Confidence calibration on Azizkhan held-out + human-audited silver subset.
6. **Dedup + splits** (`dataset_build/splits/build_splits.py`, `verify_splits.py`):
   - Union-find over speaker/content/audio edges; 95–96/2/2 split; test ≥120 speakers, quotas; freeze hash.
7. **Test set** (`dataset_build/testset/`): build 360-clip test pool; human review pending (label consensus-only until a bilingual human reviews).
8. **Release** (`dataset_build/release/`, `card/`): sharded Parquet/WebDataset + JSONL manifests, checksums, dataset card, Croissant, attribution.
9. **QA** (`dataset_build/qa/`): run all gates; no-go on red flags.

## GPU policy

- One A100 = one GPU queue. Agents prepare shards/CPU QC; GPU jobs run as batched, checkpointed,
  resumable processes (logs under `/content/dataset_build_logs/`).
- Never run 15–20 model copies concurrently. Wait for Qwen/Whisper training to free VRAM, or use
  spare VRAM (~20 GB free while Qwen trains) only for small 0.8B inference if needed.

## Human-review blocker

A 360-clip human-verified test set and a 300–500 clip silver audit need a bilingual human.
Until then, the test set is **consensus-verified only** and must be labeled as such in the dataset
card; do not claim human verification or IAA.
