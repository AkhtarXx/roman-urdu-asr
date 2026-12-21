# Note: Datasets with no declared license — csalt-voice and shunyalabs/urdu-speech-dataset

Checked live: 2026-12-20 UTC. Snapshots: `snapshots/hf_readme_urdu-asr_csalt-voice.md`, `snapshots/hf_readme_shunyalabs_urdu-speech-dataset.md`, `snapshots/hf_api_metadata.json`.
Verdict: **BLOCKED** (both). Excluded from v1.0 and from any redistribution. See `blockers.md` B-05.

## 1. `urdu-asr/csalt-voice`

- URL: https://huggingface.co/datasets/urdu-asr/csalt-voice
- Revision: `6f0c4fdeea94c77b4b64c4b88d5887e087566a5f` (created 2024-09-01, last modified 2024-09-13), not gated.
- Files: `.gitattributes`, `README.md`, `data/validation-00000-of-00002.parquet`, `data/validation-00001-of-00002.parquet`.
- Size: 471 validation rows; 16 kHz audio; fields `audio`, `raw_transcription`, `transcription`; download 496,952,660 bytes.
- License: **none found**. HF API tags have no `license:`; `cardData` has no license; README is only YAML `dataset_info` (no prose); no LICENSE file.
- Provenance: the `urdu-asr` org (Urdu ASR / CSALT-LUMS). Companion paper "WER We Stand: Benchmarking Urdu ASR Models" (COLING 2025, https://aclanthology.org/2025.coling-main.397/); GitHub `sameearif/WER-We-Stand` README only says "Models and Dataset: http://huggingface.co/urdu-asr" and has no LICENSE file (raw fetch of `LICENSE` → 404).
- Consequence: default copyright applies; no right to use, redistribute, or include in a released benchmark. Even evaluation-only inclusion in a released package is not licensed.

## 2. `shunyalabs/urdu-speech-dataset`

- URL: https://huggingface.co/datasets/shunyalabs/urdu-speech-dataset
- Revision: `2c06031183352b58df03cb2a8249686854e50573` (created 2025-08-25T11:26:07Z, last modified 2025-08-25T11:28:01Z), not gated.
- Files: `.gitattributes`, `README.md`, `data/train-00000..00007-of-00008.parquet` (8 files), `data/validation-00000-of-00001.parquet`, `data/test-00000-of-00001.parquet`.
- Size: 15,101 train + 267 validation + 299 test = **15,667 rows**; 16 kHz audio + `transcript`; ~4.17 GB.
- License: **none found**. HF API tags have no `license:`; `cardData` has no license; README is only YAML `dataset_info`; no LICENSE file; no description/provenance/consent statement.
- Publisher: Shunya Labs, a commercial speech-AI vendor. The dataset is not mentioned in their documented open-model list; no terms were found on the HF page.
- Consequence: default copyright applies; provenance and speaker consent undocumented. Do not use or redistribute.

## If the lead wants either dataset later

Obtain a written license/consent statement from the uploaders, save it verbatim under `licensing/snapshots/`, update `source_registry.json`, and only then reconsider. Until then, both are excluded.
