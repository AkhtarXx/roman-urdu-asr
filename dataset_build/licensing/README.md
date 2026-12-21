# WP-LIC — Licensing, revisions, and attribution package

Scope: live verification of licenses, Hugging Face revisions, and access/redistribution terms for every planned source and candidate model of the Pakistani Roman-Urdu ASR dataset (v1.0).
Verified: **2026-12-20 UTC** via Hugging Face API/raw files, Mozilla Data Collective pages/terms/FAQ, and arXiv.
No HF token was used, read, or stored; no data or model files were downloaded to the local PC (only small text snapshots).

## Headline results

| Asset | Declared license (live) | Verdict | v1.0 action |
|---|---|---|---|
| **ASLP-lab/UrduSpeech** (US-CS, US-Std, US-EngPk, US-benchmark) | **CONFLICT:** CC-BY-4.0 in HF README (no YAML/license file) vs **CC-BY-NC-4.0 + no-redistribution** on the authors' newer MDC listing; audio = third-party YouTube/PTV broadcasts under non-commercial fair dealing | **blocked** | Do not redistribute or use commercially; obtain written clarification from ASLP authors (B-01) |
| **Azizkhan22/roman-urdu-cs-asr** | CC-BY-4.0 (own card) but 100% UrduSpeech audio/source_text | **conditional** | Own annotations are fine; audio inherits UrduSpeech hold (B-01, B-03) |
| **google/fleurs** (`ur_pk`) | CC-BY-4.0 | **allowed** | Include with attribution; keep official test locked |
| **Mozilla Common Voice Urdu** (v28 via MDC) | CC0-1.0 + MDC terms/datasheet (no re-host/re-share, no mirroring, no speaker ID, no voice cloning) | **conditional** | Phase 2 only; internal computational use OK; redistribution of audio/derived dataset unresolved (B-02) |
| **ai4bharat/IndicVoices** | CC-BY-4.0, gated auto | **conditional** | Skip core (Indian Urdu); optional OOD eval only after gate (B-04) |
| **urdu-asr/csalt-voice** | none | **blocked** | Exclude (B-05) |
| **shunyalabs/urdu-speech-dataset** | none | **blocked** | Exclude (B-05) |
| **zaltahir/qwen3.5-0.8b-urdu-romanizer** | Apache-2.0 (README YAML; no LICENSE file) | **allowed** | Use as one romanization candidate/tool; not training data |
| Qwen3.5 family (0.8B, 0.8B-Base, 2B, 4B, 9B, 27B, 35B-A3B, 122B-A10B, 397B-A17B) | Apache-2.0 | **allowed** | Use |
| Qwen3-1.7B, Qwen3-4B | Apache-2.0 | **allowed** | Use |
| Qwen2.5-1.5B-Instruct, Qwen2.5-7B-Instruct | Apache-2.0 | **allowed** | Use |
| **Qwen2.5-3B-Instruct** | **Qwen Research License — non-commercial only** | **conditional** | Do not use in a permissive/commercial pipeline (B-06) |
| Qwen3-ASR-1.7B, Qwen3-ASR-0.6B, Qwen3-ForcedAligner-0.6B | Apache-2.0 (README YAML) | **allowed** | Use |
| Llama 3.2 1B/3B Instruct, Llama 3.1 8B Instruct | Llama Community License, gated manual | **conditional** | Optional only; gate + attribution/naming conditions (B-07) |
| Whisper large-v3 (Apache-2.0), large-v3-turbo (MIT), medium/small (Apache-2.0) per HF cards | permissive | **allowed** | Use; record per-checkpoint license |

**Bottom line:** the v1.0 core (UrduSpeech + Azizkhan) is **not releasable as CC-BY-4.0** until the UrduSpeech conflict is resolved in writing. FLEURS `ur_pk` is the only source currently clean for a public CC-BY-4.0 release. Common Voice is the best large CC0 fallback but needs written Mozilla clearance for a derived public release.

## File map

| Path | Contents |
|---|---|
| `source_registry.json` | Machine-readable registry: 7 datasets + 7 model families (25 checkpoints), URLs, HF revision SHAs, license, gating, terms, verdict, attribution text, evidence URLs, snapshot paths |
| `ATTRIBUTION.md` | Copy-paste NOTICE block, per-source attribution lines, BibTeX, model attribution, license-text summary, CC-BY-4.0 checklist, what we can/cannot license |
| `blockers.md` | B-01…B-10: unresolved terms, exact quotes, questions to send, fallback options, release-level decision |
| `RELEASE_STRATEGY.md` | Follow-up: model-release license/claims (A), dataset release options + primary/fallback with card templates (B), clarification email drafts to ASLP-lab and Mozilla (C) |
| `notes/urdu_speech_license_conflict.md` | HF vs MDC conflict, third-party broadcast audio, impact, unblock conditions |
| `notes/common_voice_mdc_terms.md` | MDC-only access, v28 Urdu stats, controlling terms, derived-dataset analysis, questions for Mozilla |
| `notes/azizkhan_derivative_chain.md` | Composition table, license chain, benchmark-contamination caution |
| `notes/indicvoices.md` | Gate status, Urdu config stats, domain mismatch |
| `notes/no_license_sources.md` | csalt-voice and shunyalabs evidence |
| `notes/zaltahir_romanizer.md` | Model/data chain, Apache-2.0 compliance, quality caveats |
| `notes/model_licenses.md` | Full model table, Qwen Research License, Llama conditions, Whisper labels, family-diversity issue |
| `licenses/` | 10 canonical license texts + `manifest.json` (URL, bytes, SHA-256) |
| `snapshots/` | 18 raw READMEs / page texts / HF API metadata / CC AI-training guidance excerpt + `manifest.json` (URL, bytes, SHA-256) |

## Method and evidence rules

- **HF revisions:** every HF dataset/model entry records the live `sha` (commit) and `lastModified` from `https://huggingface.co/api/{datasets|models}/<id>`; raw README/LICENSE fetches were pinned to that SHA.
- **License = what the live page says.** No license was inferred from reputation or from a paper. Where no license is declared, the registry says `null` and the verdict is `blocked`.
- **Quotes** in `blockers.md` and `notes/` are copied from the fetched pages (snapshots in `snapshots/`).
- **Unverified items are marked:**
  - IndicVoices gate text after login (no token used).
  - Original Roman-Urdu-Parl license at the original authors' distribution (only the third-party `Mavkif` re-split's Apache-2.0 declaration was verified).
  - Whether ASLP authors obtained any permission from YouTube/PTV rights holders (their MDC datasheet says they claim no copyright and rely on fair dealing).
  - Common Voice text-prompt sentence sources (the v28 datasheet lists sentence-collector, a GitHub repo, news, and a Mendeley dataset as sentence sources; the dataset itself is released CC0).

## Updating this package

When a written reply or new revision arrives:
1. Save the reply/page verbatim under `snapshots/` and add its SHA-256 to `snapshots/manifest.json`.
2. Update the affected entry in `source_registry.json` (`hf_revision`, `license`, `terms_summary`, `verdict`, `verdict_reason`).
3. Update `blockers.md` status and `ATTRIBUTION.md` if the source becomes includable.
