# Pakistani Roman-Urdu ASR Dataset v1.0 — Expert Blueprint (condensed)

Source: dataset engineering expert review, 2026-12-20. Full text was returned by the expert
subagent; this file is the working summary for all dataset-build agents.

## Target

- **Core v1.0: 135–150 h accepted (target 140 h)** — curated derivative dataset with NEW Roman-Urdu
  annotations, confidence metadata, splits, and test set. Not newly collected audio.
- Label tiers:
  - **G**: human-origin Roman labels (Azizkhan, ~10 h; audited, not double-annotated).
  - **S**: consensus-verified silver labels (~125–140 h).
  - **H**: human-verified test labels (target 360 clips / ~1.5–2.5 h; requires a bilingual human).
  - **P**: pseudo-labels (not in v1.0).
- Domain mix: code-switched ~80–88 h, pure Urdu ~45–56 h, Pakistani English 0–6 h (conditional).
- **Do not include** no-license corpora (`csalt-voice`, `shunyalabs`), IndicVoices core (mostly Indian
  Urdu), or model outputs as data. Do not duplicate Azizkhan 2× in the release (oversample at
  training time only).

## Source decisions

| Source | License | v1 decision | Expected hours | Tier |
|---|---|---|---:|---|
| Azizkhan22/roman-urdu-cs-asr | CC-BY-4.0 | Use all; resplit by speaker/content; audit sample | 9.8–10.4 | G |
| UrduSpeech US-CS | CC-BY-4.0 | Resume remaining; chunk >28 s at pauses or drop | 75–82 | S |
| UrduSpeech US-Std | CC-BY-4.0 | Download + use (pure Urdu) | 46–53 | S |
| UrduSpeech US-EngPk | CC-BY-4.0 | Audit first; include only if English orthography recovered | 0–5.5 | S |
| google/fleurs ur_pk | CC-BY-4.0 | Use; keep official test as external benchmark | ~2.8 | S |
| Mozilla Common Voice Urdu | CC0 | Phase 2; verify Data Collective redistribution terms | +40–60 | S |
| IndicVoices Urdu | CC-BY-4.0 gated | Skip core; optional OOD eval only | 0 | n/a |
| csalt-voice, shunyalabs | none | Skip | 0 | n/a |

## Pipeline (stages 0–8)

0. **Freeze conventions** (spec + 50 worked examples): lowercase; no sentence punctuation; ASCII
   apostrophes in English contractions; ASCII digits; English islands in standard English spelling;
   label tiers; evaluation normalizer.
1. **License gate + ingest**: record source URL, HF revision, license snapshot, access date; reject
   no-license; resume US-CS with a file ledger; download US-Std/US-EngPk/FLEURS; inspect US-EngPk
   transcripts immediately (English orthography vs Urdu-script transliteration).
2. **Audio QC**: 16 kHz mono 16-bit FLAC; **hard cap 28.0 s**; trim silence; reject corrupt/clipped/
   noise-only; chunk >28 s at pauses with aligned transcript or drop; audio hashes/Chromaprint/
   embeddings; namespace speaker IDs per source (`us_cs:SPEAKER_005`).
3. **Transcript prep**: Urdu NFC + digit normalization; preserve English islands in English spelling;
   US-EngPk separate English path; keep original Urdu transcript for provenance.
4. **Multi-model romanization candidates**: K=4–5 candidates from ≥3 distinct model families
   (existing 0.8B romanizer is one weak voter, not authority); strict transliterate-not-translate
   prompt; temperature 0; record model/prompt/params; GPU queue is central on the A100, agents do
   CPU shard prep/QC.
5. **Verification**: reject non-Latin script, bad length ratio, repetition/numeric loops, truncation,
   refusal/explanations, mangled English/numbers; compare candidates via normalized alignment and
   medoid/attested tokens; back-transliterate consensus to Urdu and compare with source; ASR
   cross-check (2 systems) as a feature; targeted LLM-judge repair on flagged spans only; calibrate
   confidence on held-out Azizkhan + 200–300 human-audited clips; accept/repair/drop thresholds.
6. **Dedup + splits**: exact text, 13-word shingles/phonetic normalization, MinHash/LSH, Chromaprint/
   audio embeddings, speaker graph; union-find components; split whole components ~95–96% train /
   ~2% dev / ~2% test; zero speaker/content/audio overlap; test ≥120 speakers, ≤5 clips/speaker,
   no speaker >5% of test hours; keep FLEURS official test locked; original Azizkhan val only a
   diagnostic slice.
7. **Human verification**: test 360 clips (min 300), 50% code-switched / 30% pure Urdu / 20%
   English-heavy; every test clip human-reviewed; audit 300–500 accepted silver clips; if no human,
   label "consensus-verified test" and keep blocker open. LLM–human agreement is not IAA.
8. **Packaging/release**: 16 kHz FLAC in sharded Parquet/WebDataset + JSONL manifests; per-clip
   provenance/confidence/speaker/content-component/split/SHA-256; attribution, license texts,
   dataset card, Croissant, checksums, split freeze hash.

## Label-quality target

- 300–500 clip stratified human audit of accepted silver: aim ≤5% normalized WER vs human; hard gate
  >8% WER or >2–3% semantic error → tighten thresholds/repair/drop source.
- Consensus cannot fix errors already in the Urdu-script source transcript; audit source-label
  quality separately.

## Licensing / provenance

- Release curation/annotations/splits under CC-BY-4.0 with NOTICE/attribution + source license copies.
- Required per-clip fields: `clip_id`, `source_dataset`, `source_revision`, `source_file`,
  `source_license`, `source_split`, `original_transcript`, `original_script`,
  `romanized_transcript`, `normalized_transcript`, `label_tier`, `human_verified`, `reviewer_id`
  (hashed), `romanization_models`, `confidence`, `confidence_features`, `audio_sha256`,
  `audio_fingerprint`, `duration_sec`, `sample_rate`, `speaker_id`, `original_speaker_id`,
  `content_component_id`, `split`, `domain`, `english_ratio`, `number_flags`, `qc_flags`,
  `license_attribution`.

## Work packages (file ownership: one folder each)

| WP | Owns under `dataset_build/` | Deliverables |
|---|---|---|
| WP-LIC | `licensing/` | source_registry.json, licenses/, ATTRIBUTION.md, blockers.md |
| WP-SPEC | `spec/` | schema.json, romanization_spec.md, normalization_spec.md, label_tiers.md, split_rules.md, 50 worked examples |
| WP-AZ | `sources/azizkhan/` | resplit/audit script, report |
| WP-CS | `sources/urdu_speech_us_cs/` | manifest reconciliation, QC/chunk report |
| WP-STD | `sources/urdu_speech_us_std/` | ingest plan + parser script |
| WP-ENG | `sources/urdu_speech_us_engpk/` | english_audit_plan.md |
| WP-CV | `sources/common_voice_ur/` | access_status.md |
| WP-AUDIO | `dedup/audio/` | plan + audio_dedup.py |
| WP-ROM | `romanization/candidates/` | plan, model_manifest.json, prompts.md |
| WP-VER | `romanization/verified/`, `calibration/` | plan + scoring.py |
| WP-SPLIT | `splits/` | plan + build_splits.py |
| WP-TEST | `testset/` | plan + review_kit_spec.md |
| WP-ST | `self_training/` | optional v1.1 experiment plan (not v1.0) |
| WP-CARD | `card/` | README.md, datasheet.md, croissant.json |
| WP-QA | `qa/` | audit/red-team checklist + gate report |
| WP-INT | `release/` | packaging plan, manifests/checksums spec |

## Acceptance gates / red flags

- ≥130 h accepted core (target 140 h); ≥45 h pure Urdu, ≥70 h code-switched; 100% ≤28 s, 16 kHz mono.
- Zero accepted non-Latin script/degeneration/truncation/copied text.
- Audit 300–500 silver clips: ≤5% normalized WER target; >8% or >2–3% semantic error → fix/drop.
- Zero speaker, exact/13-gram, and audio-near-duplicate overlap across splits; test ≥120 speakers.
- 360-clip human-verified test (min 300) or explicitly labeled consensus-only with blocker open.
- Only CC-BY-4.0/CC0/permissive sources; every row has source/license/revision/attribution.
- **Red flags:** any >30 s clip; single 0.8B romanizer called silver/gold; Azizkhan 2× counted as
  hours; Azizkhan val used as primary test; 13-gram leakage; "human-verified" without human
  listening; no-license data; IndicVoices labeled Pakistani; pseudo-labels mixed into silver/gold;
  clip-level CIs on speaker-skewed sets.

## Hard rules for workers

- No downloads to the user's local PC. Large files stay on Colab (`/content`) or Drive/HF.
- Never print/commit/paste the HF token. It is at `~/.cache/huggingface/token` (local) and
  `/root/.cache/huggingface/token` (Colab).
- Write only inside your assigned folder. No edits to other WPs, `release/`, or root README.
- Cite sources/licenses; be concrete, no hype. Local `dataset_build/` holds only small text artifacts.
