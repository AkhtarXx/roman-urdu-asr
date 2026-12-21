# Model Card — Roman Urdu ASR (cleaned-data models, v0.2.0)

This card covers the two cleaned-data models released under `akhtargharsheen` on Hugging Face.
Full benchmark tables, breakdowns, and significance tests: [`CLEAN_BENCHMARK.md`](CLEAN_BENCHMARK.md).

> **Status: research preview (gated).** Test references are silver (single-romanizer output), not
> human-verified; there is no human-verified test set or inter-annotator agreement. Models carry a
> non-commercial research-only condition on our fine-tuned delta due to an unresolved UrduSpeech
> license conflict (see Licensing).

## 1. Whisper large-v3-turbo — cleaned-data all-linear LoRA

| Field | Value |
|---|---|
| HF repo | `akhtargharsheen/roman-urdu-asr-whisper-turbo` (gated manual) |
| Base model | `openai/whisper-large-v3-turbo` (MIT), revision `41f01f3f` |
| Adapter | All-linear LoRA r=32, alpha=64, dropout=0.1 (27.85M trainable, 3.33%) |
| Selected checkpoint | Step 1200 (by dev WER under the deployment protocol) |
| Training | 1 epoch, 1,327 steps (batch 8 × grad-accum 2 = effective 16), lr 5e-4, warmup 50, label smoothing 0.1, weight decay 0.01, bf16, max 28 s clips |
| Training data | 21,226 rows / 56.84 h (Azizkhan 2× 9,074 + cleaned US-CS 12,152) |
| Artifacts | Merged HF weights (1.6 GB), `lora-adapter/` (107 MB), GGUFs F16/Q8_0/Q6_K/Q5_K_M/Q4_K_M (transcribe.cpp/Hex), CTranslate2 fp16/int8 |

### Evaluation (silver-reference test: 587 clips / 269 speakers / 1.41 h; norm-v1.0; 10k speaker-cluster CI)

| Decoding | Test WER | 95% CI | CER | Pure Latin | Degenerate clips | Dev WER (124 clips, 5 speakers) |
|---|---:|---|---:|---:|---:|---:|
| Unguarded greedy (primary) | 32.13% | [23.97%, 43.39%] | 22.70% | 100% | 14 / 587 | 13.24% [7.71%, 20.38%] |
| Reference-free two-pass repair (secondary) | **20.12%** | [17.92%, 23.23%] | 10.26% | 100% | 14 repaired | **9.25%** [7.71%, 20.38%] |
| Full guard `no_repeat_ngram_size=4` (reference) | 20.91% | — | — | 99.83% | loops fixed | 9.72% |

- The **repair** re-decodes only outputs flagged as degenerate by an output-only detector
  (`no_repeat_ngram_size=4`); all other hypotheses are unchanged. The full guard changes 140/587
  hypotheses: it fixes the 14 degenerate loops but also changes 126 non-degenerate clips, whose
  WER worsens from 20.05% to 22.09% (+0.81 pp across all 573 non-degenerate clips: 18.90% → 19.71%).
- **Full fine-tune comparison** (same data, effective batch 32, lr 1e-5): best checkpoint step 664
  dev 11.55% repaired, test 25.41% repaired — LoRA is better on dev and test (recipe comparison).
- **vs Qwen clean:** unguarded Qwen is better (26.46% vs 32.13%); repaired Whisper is better
  (20.12% vs 26.46%, Δ −6.35 pp, 95% CI [−8.35, −4.28], permutation p < 0.001).
- **Test caveats:** 83.7% DRAMA/FILM/NEWS, no podcast/YouTube; references are single-romanizer
  silver, not human gold. Dev is 80.6% one speaker and used only for checkpoint selection.
- Macro WER: primary 130.97% (dominated by 14 degenerate clips; median 20.51%), repaired 31.16%.

## 2. Qwen3-ASR-1.7B — cleaned-data full fine-tune

| Field | Value |
|---|---|
| HF repo | `akhtargharsheen/roman-urdu-asr-qwen3-1.7b` (gated manual) |
| Base model | `Qwen/Qwen3-ASR-1.7B` (Apache-2.0), revision `7278e1e70fe206f11671096ffdd38061171dd6e5` |
| Fine-tuning | Full FT, 1 epoch, 332 steps (effective batch 64), lr 2e-5 linear, warmup 2%, bf16, gradient checkpointing, max 28 s |
| Selected checkpoint | Step 200 (best dev WER legacy 12.65% / norm-v1.0 12.45%; also best on 121 overlap-clean, 12.17%) |
| Training data | 21,226 rows / 56.84 h (same as Whisper) |
| Artifacts | HF weights (3.8 GB), llama.cpp GGUFs F16 (3.3 GB) / Q8_0 (1.8 GB) / Q4_K_M (1.1 GB) + `mmproj-qwen-clean-f16.gguf` (613 MB) |

### Evaluation (same clean benchmark)

| Test set | Clips | Speakers | WER | 95% CI | CER | Pure Latin | Macro WER | Degenerate clips |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| US-CS clean test (silver references) | 587 | 269 | **26.46%** | [23.88%, 29.63%] | 13.79% | 99.83% | 36.38% | 0 |
| Azizkhan clean dev (dev only) | 124 | 5 | **12.37%** | [8.77%, 32.20%] | 6.80% | 100% | 22.03% | 0 |

- `no_repeat_ngram_size=4` changes 0/587 test and 0/124 dev hypotheses; no repetition guard is
  active for this model. Timing: 10.4× median real-time (A100, batch 8, includes audio loading;
  family-internal only).
- Domain breakdown (test): pure Urdu 30.43% (55 clips), code-switched 25.27% (467), English-heavy
  31.93% (65). Category breakdown in `CLEAN_BENCHMARK.md`.
- Improves over the old Azizkhan-only Qwen (28.04%) by 1.58 pp (95% CI [−2.76, −0.26], permutation
  p = 0.0067, Holm p = 0.0268); beats the strongest independent baseline (Vishal faster-whisper,
  32.80%) by 6.33 pp (Holm p = 0.0005).
- Old Azizkhan-only checkpoint on the clean 124-clip dev under norm-v1.0 scores 12.75%; the earlier
  12.13% figure was on the old 130-clip val with the legacy normalizer and is superseded.

## 3. Intended use and out-of-scope

- **Intended:** transcribing Pakistani Urdu–English code-switched speech into Roman Urdu (Latin
  script), including Hex dictation via GGUF.
- **Not intended:** translation, Urdu-script output, medical/legal/safety-critical decisions,
  surveillance, or commercial use of our fine-tuned delta while the license conflict is unresolved.

## 4. Limitations

- Silver-reference evaluation only; no human-verified test set or IAA; test category skew; no
  podcast/YouTube; dev has 5 speakers.
- Broadcast/YouTube Pakistani speech domain; read speech, noisy telephony, other accents, and long
  (>28 s) audio are not validated (chunk long audio).
- Occasional repetition loops on short noisy clips (Whisper more than Qwen); use the repair/guard.
- Roman Urdu has no standard orthography; WER is sensitive to legitimate spelling variants.
- Residual training-label noise: single-romanizer silver US-CS labels; 236 redundant exact US-CS
  train rows and 753 rows sharing a 13-gram with another train row; contraction normalization
  ambiguity (`its`, `were`, `ill`, `id`); `norm-v1.0` maps verb `do` to `2` (0.0 pp WER delta here).
- 20 test clips in 10 groups share identical reference text; flagged, not dropped in this run.

## 5. Licensing and provenance

- Base licenses preserved: Qwen3-ASR-1.7B Apache-2.0; Whisper large-v3-turbo MIT.
- **Additional condition:** our fine-tuned delta is released for non-commercial research/evaluation
  only (gated repos, `USE_POLICY.md`), because the UrduSpeech HF card says CC-BY-4.0 while the same
  authors' newer Mozilla Data Collective listing says CC-BY-NC-4.0 with no-redistribution
  (unresolved). Not legal advice.
- Data provenance: Azizkhan22/roman-urdu-cs-asr (HF rev `bf56492c...`, CC-BY-4.0 per card; audio
  derived from UrduSpeech); ASLP-lab/UrduSpeech US-CS (downloaded from Hugging Face, rev
  `16dd380c...`, HF card CC-BY-4.0); silver labels from `zaltahir/qwen3.5-0.8b-urdu-romanizer`
  (Apache-2.0) fine-tuned on Azizkhan pairs. No Common Voice data used.
- Attribution and provenance files are included in both HF repos (`NOTICE`, `DATA_PROVENANCE.md`).

## 6. Reproducibility

Manifests and SHA-256 hashes, training hyperparameters, checkpoint-selection protocol, scoring
scripts, bootstrap/permutation seeds, and all baseline settings are documented in
[`CLEAN_BENCHMARK.md`](CLEAN_BENCHMARK.md).
