# Datasheet — Pakistani Roman-Urdu ASR Dataset v1.0 (Draft)

> **DRAFT — NOT RELEASED AND NOT QA-SIGNED-OFF. PUBLIC RELEASE OF THE v1.0 CORE IS ON HOLD.**
> WP-LIC blocker **B-01 (CRITICAL)**: the ASLP-lab UrduSpeech HF README says CC-BY-4.0, but the
> same authors' newer Mozilla Data Collective listing is **CC-BY-NC-4.0** with a
> **no-redistribution** clause and a non-commercial fair-dealing rationale for third-party
> YouTube/PTV broadcast audio. Azizkhan22 is 100% UrduSpeech audio and inherits the hold
> (**B-03**). Common Voice audio cannot be re-hosted/re-shared under MDC terms (**B-02**).
> **Only `google/fleurs_ur_pk` is currently cleared for a public CC-BY-4.0 release** (~2.8 h,
> far below the 135–150 h target).
>
> Prepared 2026-12-20 using the Gebru et al. "Datasheets for Datasets" structure. Every
> double-brace placeholder token is unresolved until the frozen release manifest is generated.
> Design targets from `dataset_build/BLUEPRINT.md` are not achieved results. This datasheet does
> not claim human verification, gold-standard labels, benchmark results, or state-of-the-art
> performance. Frozen authorities: `dataset_build/spec/schema.json` (`1.0.0`, `spec-v1.0`),
> `dataset_build/spec/normalization_spec.md` (`norm-v1.0`),
> `dataset_build/licensing/blockers.md` / `ATTRIBUTION.md` / `source_registry.json`, and
> `dataset_build/release/manifest_schema.json` / `plan.md`.

**Related documents:** `README.md` (dataset card), `attribution.md` (credit/licensing),
`croissant.json` (machine-readable metadata template).

---

## 1. Motivation

### 1.1 For what purpose was the dataset created?

The dataset was created to provide a large, clean, permissively licensed (core licensing not yet
cleared; see the banner) **Pakistani Roman-Urdu ASR** resource for fine-tuning and evaluating speech
recognition models such as Whisper and Qwen3-ASR, and for research on Roman-Urdu romanization
and Urdu-English code-switching. It is a **curated derivative dataset with new consensus-verified
Roman-Urdu annotations for S-tier material, upstream human-origin G-tier labels, confidence
metadata, splits, and a test set**, not newly collected audio. Most existing Urdu ASR resources
ship Perso-Arabic (Urdu-script) transcripts; this release targets Latin-script Roman Urdu with
English words kept in standard English spelling.

### 1.2 Who created the dataset and who funded it?

- Creator/maintainer: `{{CREATOR_ORGANIZATION}}`
- Contact: `{{CONTACT_EMAIL}}`
- Funding/support: `{{FUNDING_STATEMENT}}`
- Upstream datasets were created by Azizkhan22, the ASLP-lab UrduSpeech authors (Attia Nafees
  ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie), Google FLEURS authors (Conneau et al.),
  and Mozilla Common Voice contributors (v28 is excluded from v1.0). See `attribution.md`.
  Upstream authors are not affiliated with this release and do not endorse it.

### 1.3 Intended uses and out-of-scope uses (summary)

- **Intended:** ASR research/training/evaluation for Pakistani Roman-Urdu and Urdu-English
  code-switched speech (subject to upstream license terms and the B-01 hold); romanization,
  code-switching, confidence-estimation, and deduplication/split methodology research;
  reproducible baselines with explicit tier and normalizer reporting.
- **Out of scope:** high-stakes decisions; speaker identification/verification/profiling;
  demographic or emotion inference; surveillance; voice cloning/impersonation; safety-critical
  transcription; English-only or Pakistani-English WER benchmarking; Arabic-script Urdu ASR
  claims; treating S-tier labels or a consensus-only test set as human-verified gold; SOTA
  claims; training on test or locked FLEURS `external_test`; commercial use or public
  redistribution of blocked sources while B-01 is open. Full lists are in `README.md` §7.

---

## 2. Composition

### 2.1 What do the instances represent?

Each core instance is one accepted speech clip (at most 28.0 s; test clips 2.0–25.0 s) paired
with its released N1 Roman-Urdu label (`romanized_transcript`), N2 evaluation normal form
(`normalized_transcript`), provenance (`original_transcript`, `original_script`,
source/revision/license), quality metadata (`label_tier`, `confidence`, `confidence_features`,
`qc_flags`, `number_flags`), speaker/component identifiers, and split assignment. Audio is
16 kHz mono 16-bit FLAC. Final core totals: `{{TOTAL_CLIPS}}` clips, `{{TOTAL_HOURS}}` h,
`{{TOTAL_SPEAKERS}}` speakers. The locked FLEURS `external_test` split is tracked separately
(`{{EXTERNAL_TEST_CLIPS}}` clips, `{{EXTERNAL_TEST_HOURS}}` h) and excluded from core totals.

### 2.2 Label tiers and human-verification status

| Tier | Definition | Human-verified by this project? | v1.0 status |
|---|---|---|---|
| **G** | Human-origin Roman labels from `Azizkhan22/roman-urdu-cs-asr`: upstream humans built the lexicon, listened to and corrected flagged clips, and spot-checked a sample. Not independently double-annotated here. | No. Human-origin, not project-human-verified. `human_verified=false`. | Azizkhan train split only; sample audit pending. Azizkhan test candidates come only from original `train` and become H after human review, not G. Original Azizkhan `validation` is diagnostic only and excluded from train/dev/test. |
| **S** | Consensus-verified silver labels from K = 4–5 candidates from at least 3 distinct model families, with filtering, alignment/medoid consensus, back-transliteration, ASR cross-check, targeted repair, and calibrated confidence. No per-clip human listening. US-EngPk, if included, is S via a separate English-orthography audit path (no romanization). | **No.** | Train/dev; test only as an explicit `consensus_only_blocked` S snapshot if H is unavailable. |
| **H** | Human-verified test labels: every test clip listened to and approved by a qualified bilingual human reviewer under the WP-TEST protocol; reviewer IDs salted-hashed. | **Yes, only after sign-off.** | **Pending / placeholder.** `{{TEST_HUMAN_VERIFIED_CLIPS}}` of `{{TEST_CLIPS}}` clips verified as of `{{TEST_HUMAN_VERIFICATION_DATE}}`; status `{{TEST_HUMAN_VERIFICATION_STATUS}}`; release status `{{TEST_RELEASE_STATUS}}`. |
| **P** | Pseudo-labels: ASR outputs, teacher-model predictions, self-training outputs, or other unverified machine labels. | No. | **Excluded from v1.0 release manifests**; reserved for v1.1 experiments. |

**Explicit statement:** **Silver (S) labels are consensus-verified, not human-verified.**
Consensus cannot repair errors already present in the source Urdu-script transcript and can
agree on an incorrect romanization. **The test set's human-verification status is PENDING.**
If human review is not completed before release, the test split must be released only as a
consensus-only S snapshot (`label_tier=S`, `human_verified=false`,
`release_status=consensus_only_blocked`, blocker `BLOCK-TEST-NO-HUMAN`), explicitly named
"consensus-verified test", with the blocker kept open. It must not be described as
human-verified, gold, or ground truth. P-tier labels are never mixed into G, S, or H and are not
valid in v1.0 release manifests.

### 2.3 Source composition

| `source_dataset` | Upstream source and pinned revision | License / WP-LIC verdict | v1.0 role | Tier | Final hours |
|---|---|---|---|---|---:|
| `Azizkhan22/roman-urdu-cs-asr` | [Azizkhan22/roman-urdu-cs-asr](https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr), rev `bf56492c325c716a5d0adf4aedc7def1433a3c3a` | Own annotations CC-BY-4.0; audio + original transcripts inherit UrduSpeech hold (**ON HOLD — B-01/B-03**) | Core planned; resplit by speaker/content; sample audit; original val diagnostic only. Upstream: 4,596 train + 130 val clips (10.21 + 0.43 h), derived from UrduSpeech. | G | `{{AZIZKHAN_HOURS}}` (design ~9.8–10.4) |
| `UrduSpeech/US-CS` | [ASLP-lab/UrduSpeech](https://huggingface.co/datasets/ASLP-lab/UrduSpeech), US-CS, HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED (B-01):** HF README prose CC-BY-4.0 (no YAML/LICENSE) vs newer MDC CC-BY-NC-4.0 + no-redistribution; third-party YouTube/PTV broadcasts under non-commercial fair dealing | Core planned; resume ingest; chunk/drop >28 s; romanize. Local pre-final manifest: 16,021 rows / 67.529 h; 2,999 rows / 28.000 h >28 s; default clean simulation (≤28 s, script/degeneration, exact + cross-split 13-gram dedup): 12,274 rows / 37.450 h. | S | `{{US_CS_HOURS}}` (design 75–82) |
| `UrduSpeech/US-Std` | ASLP-lab/UrduSpeech, US-Std, HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED (B-01)** | Core planned; pure Urdu; ingest pending. Metadata-only snapshot: 57.115 h audio; ~40.41 h expected after hard gates (pre-final). | S | `{{US_STD_HOURS}}` (design 46–53) |
| `UrduSpeech/US-EngPk` | ASLP-lab/UrduSpeech, US-EngPk, HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED (B-01)** | Conditional; include only if license clears and English audit passes; **transcripts are English orthography (Latin script), not Urdu-script; do not romanize**. Candidate pool 3,393 clips / 4.657 h / 425 speakers; expected ~4.3–4.7 h if gates pass, else 0 h. | S if included | `{{US_ENGPK_HOURS}}` (design 0–6) |
| `google/fleurs_ur_pk` | [google/fleurs](https://huggingface.co/datasets/google/fleurs), `ur_pk` config, rev `70bb2e84b976b7e960aa89f1c648e09c59f894dd` | **CC-BY-4.0 — ALLOWED** (YAML/API `cc-by-4.0` governs) | **Only source currently cleared for public CC-BY-4.0 release.** `train` + `validation` eligible; official `test` locked as `external_test` (eval-only, excluded from core totals). | S | `{{FLEURS_HOURS}}` (design ~2.8) |
| `mozilla/common_voice_ur` | Common Voice Scripted Speech 28.0 – Urdu (`cv-corpus-28.0-2026-12-04`), MDC `cmxnw61t500ct07o06hxm91cr`, released 2026-12-14; via [MDC](https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr) | **CC0-1.0 + MDC terms — NOT PERMITTED for public audio re-hosting (B-02)**; MDC terms/datasheet forbid re-hosting, mirroring, re-sharing, speaker identification, and voice cloning; derived-dataset redistribution unresolved | **Excluded from v1.0 public release; Phase 2 only.** v28: 74.68 h validated / 63,530 validated clips / 509 speakers (candidate; no audio in v1.0). | S if ever cleared | **0** in v1.0 (Phase 2 candidate: 74.68 h validated) |

**Overlap warning:** Azizkhan22 is a derivative of UrduSpeech (including US-benchmark-CS 1,158
train + 130 val, US-CS 2,454, US-Std 492, US-EngPk 492 clips). Source hours are not additive;
each accepted audio/content component is counted once after cross-source deduplication. No 2x
Azizkhan duplicate rows are included in the release. Because Azizkhan includes 1,158
US-benchmark-CS train clips, **US-benchmark must not be used as an external test** while
Azizkhan is included (B-03).

**Excluded by design:** Common Voice (0 h in v1.0, B-02); IndicVoices Urdu core (CC-BY-4.0
gated, mostly Indian Urdu; optional OOD evaluation only; 0 h); `urdu-asr/csalt-voice` and
`shunyalabs/urdu-speech-dataset` (no license); model outputs/pseudo-labels (tier P); duplicated
Azizkhan 2x rows; FLEURS official test (external_test only); US-benchmark as external test;
no-license corpora. **UrduSpeech US-CS/US-Std/US-EngPk and Azizkhan22 audio are on hold for
public release under B-01/B-03.**

### 2.4 Domain mix and splits

| Domain | Design target (h) | Final hours | Final clips |
|---|---:|---:|---:|
| Code-switched Urdu-English (`0.05 ≤ english_ratio < 0.50` Urdu-matrix; plus ≥0.50 English-heavy CS from non-US-EngPk) | 80–88 | `{{CODE_SWITCHED_HOURS}}` | `{{CODE_SWITCHED_CLIPS}}` |
| Pure Urdu (`english_ratio < 0.05` after loanword whitelist) | 45–56 | `{{PURE_URDU_HOURS}}` | `{{PURE_URDU_CLIPS}}` |
| Pakistani English (English-matrix, `english_ratio ≥ 0.50`, audited US-EngPk only; conditional) | 0–6 | `{{PAKISTANI_ENGLISH_HOURS}}` | `{{PAKISTANI_ENGLISH_CLIPS}}` |
| **Total (core)** | **135–150 (target 140)** | **`{{TOTAL_HOURS}}`** | **`{{TOTAL_CLIPS}}`** |

| Split | Final clips | Final hours | Final speakers | Label tiers | Human-verified by this project? |
|---|---:|---:|---:|---|---|
| `train` | `{{TRAIN_CLIPS}}` | `{{TRAIN_HOURS}}` | `{{TRAIN_SPEAKERS}}` | G + S | No (G human-origin; S consensus-verified) |
| `dev` | `{{DEV_CLIPS}}` | `{{DEV_HOURS}}` | `{{DEV_SPEAKERS}}` | G + S | No (G human-origin; S consensus-verified) |
| `test` | `{{TEST_CLIPS}}` | `{{TEST_HOURS}}` | `{{TEST_SPEAKERS}}` | `{{TEST_LABEL_TIER}}` | `{{TEST_HUMAN_VERIFICATION_STATUS}}` |
| **Core total (train + dev + test)** | **`{{TOTAL_CLIPS}}`** | **`{{TOTAL_HOURS}}`** | **`{{TOTAL_SPEAKERS}}`** | G / S / H (P excluded) | Pending |
| `external_test` (locked FLEURS official test) | `{{EXTERNAL_TEST_CLIPS}}` | `{{EXTERNAL_TEST_HOURS}}` | not reported | upstream FLEURS labels | Not verified by this project; excluded from core totals |

Design targets: whole components split approximately 95–96% train / ~2% dev / ~2% test by core
hours. Test target 360 clips (floor 300), per-clip 2.0–25.0 s, 1.70–2.10 h target (1.50–2.25 h
acceptance envelope), at least 120 unique speaker components (target 150–160), at most 5 clips
per speaker, and no speaker above 5% of test hours (typical ≤2.5%). Test sampling strata: 50%
code-switched (`{{TEST_CS_CLIPS}}`), 30% pure Urdu (`{{TEST_PURE_URDU_CLIPS}}`), 20%
English-heavy/Pakistani English (`{{TEST_ENGLISH_HEAVY_CLIPS}}`). These are targets, not final
counts. `external_test` is excluded from core hours and never used for training/tuning.

### 2.5 Fields

The canonical spec schema (`dataset_build/spec/schema.json`, 63 properties, schema `1.0.0`,
`spec-v1.0`) and release manifest schema (`release/manifest_schema.json`, 39 required fields,
schema `1.0.0`) are authoritative. Core fields include: `clip_id`, `source_dataset`,
`source_revision`, `source_file`, `source_license`, `source_split`, `license_attribution`,
`original_transcript`, `original_script`, `romanized_transcript`, `normalized_transcript`,
`normalizer_version`, `label_tier`, `human_verified`, `reviewer_id`, `romanization_models`,
`confidence`, `confidence_features`, `audio_sha256`, `pcm_sha256`, `audio_fingerprint`,
`duration_sec`, `sample_rate`, `channels`, `bits_per_sample`, `audio_format`, `audio_encoding`,
`speaker_id`, `original_speaker_id`, `content_component_id`, `split`, `domain`,
`english_ratio`, `number_flags`, `qc_flags`, `parquet_shard`, `wds_shard`, `wds_key`; optional
spec fields include `romanization_source`, `speaker_component_id`, `audio_component_id`,
`split_version`, `split_freeze_sha256`, `script_check`, `qc_status`, `release_eligible`, and
`verification`. Full definitions are in `README.md` §10.1, `spec/schema.json`,
`release/manifest_schema.json`, and `croissant.json`.

Key semantics: `romanized_transcript` is the final N1 released label; `normalized_transcript`
is `normalize_eval(romanized_transcript)` for WER/CER/dedup/domain, not a second training
target. `human_verified=true` only for tier H (a bilingual human listened and approved the
released label); `false` for G and S, including audited S clips (audit recorded via
`reviewer_id` + flags). `reviewer_id` is a salted-hash pseudonym; raw reviewer IDs are never
published.

### 2.6 Does the dataset contain sensitive or personal data?

**Yes, potentially.** It contains human speech and matching transcripts derived from public
media/archival content, crowd-contributed recordings, and read-speech corpora. Audio/text may
contain names, phone numbers, addresses, workplaces, schools, account handles, brands,
third-party voices, background conversations, and other identifying details. Transcripts are
not redacted for PII because they must match spoken content. Speakers may include minors; no
age verification is performed. Source-provided "no personal identifiers" statements are
upstream claims, not our guarantee. See §7.2 for the full PII warning.

---

## 3. Collection process

### 3.1 How was the data acquired?

No new audio was collected by this project. The dataset is assembled from existing public
datasets under their declared licenses, subject to WP-LIC clearance:

- **`Azizkhan22/roman-urdu-cs-asr`** (own annotations CC-BY-4.0; audio from UrduSpeech):
  human-origin Roman-Urdu transcripts over UrduSpeech audio, including US-CS, US-Std, US-EngPk,
  and US-benchmark-CS clips. 4,596 train + 130 validation clips, 10.21 + 0.43 h. **On hold
  (B-01/B-03).**
- **ASLP-lab/UrduSpeech** (HF README CC-BY-4.0; MDC CC-BY-NC-4.0 + no-redistribution; **on
  hold, B-01**): US-CS, US-Std, and conditional US-EngPk. Upstream card describes YouTube and
  Pakistan Television (PTV) archival audio across 12 categories, 156 h, 71,792 utterances,
  1,000+ estimated speakers, and a separate manually corrected 9 h US-benchmark. US-benchmark
  is not a separate v1.0 source; clips inside Azizkhan are handled under the Azizkhan row.
  - **US-EngPk fact correction (WP-ENG):** live transcript census (4,372 rows, 7.348 h) found
    English orthography in Latin script (0 Arabic-script rows), not Urdu-script transliteration.
    It is not romanized; it is a separate `pakistani_english` domain with English-orthography
    normalization and audit. Candidate pool 3,393 clips / 4.657 h / 425 speakers; include only
    if license and audit gates pass, otherwise 0 h.
- **`google/fleurs_ur_pk`** (CC-BY-4.0, **cleared**): read speech of translated FLoRes
  sentences; `train` + `validation` eligible; official `test` locked as `external_test`.
- **`mozilla/common_voice_ur`** (CC0-1.0 + MDC terms; **not in v1.0, B-02**): v28.0 Urdu
  (`cv-corpus-28.0-2026-12-04`, MDC `cmxnw61t500ct07o06hxm91cr`, released 2026-12-14) has
  74.68 h validated / 63,530 validated clips / 509 speakers. MDC terms forbid re-hosting,
  mirroring, and re-sharing audio; derived-dataset redistribution is unresolved. Phase 2 only.

Every row carries `source_dataset`, `source_revision`, `source_file`, `source_license`,
`source_split`, and `license_attribution`; pinned revisions and license snapshots live in
`dataset_build/licensing/source_registry.json` and `dataset_build/licensing/snapshots/`.
`release_eligible=true` requires WP-LIC clearance in addition to QC/split gates.

### 3.2 Who collected the data and how were they compensated?

Upstream audio/transcripts were collected by the upstream dataset creators under their own
consent, license, and compensation arrangements, which this project did not audit. This
project's human reviewers (if H is completed) and audit annotators: `{{TEST_REVIEWERS}}` test
reviewers, `{{REVIEWER_COMPENSATION}}`, demographics `{{ANNOTATOR_DEMOGRAPHICS}}`. Upstream
annotator demographics and compensation are not documented here.

### 3.3 What ethical review or consent process was followed?

- This project performs secondary analysis of existing public datasets and collects no new
  audio from human subjects. Its ethics/IRB status is `{{ETHICS_REVIEW_STATUS}}`.
- We rely on upstream licensors' representations that their data collection and release comply
  with applicable consent, license, and platform terms. We have not independently re-contacted
  speakers or cleared underlying YouTube/PTV broadcast rights. WP-LIC's B-01 note records that
  the UrduSpeech MDC listing itself says the authors claim no copyright in the broadcasts and
  rely on a non-commercial fair-dealing exception.
- **Verified licensing blockers (WP-LIC, 2026-12-20; not legal advice):** B-01 (UrduSpeech
  license conflict/third-party audio), B-02 (Common Voice no re-hosting), B-03 (Azizkhan
  derivative chain + US-benchmark contamination). See `dataset_build/licensing/blockers.md`.
  Public release of blocked sources requires written clarification filed under
  `dataset_build/licensing/snapshots/`.

### 3.4 Timeframe

Draft documentation prepared 2026-12-20. Upstream revisions pinned by WP-LIC on 2026-12-20
(Azizkhan `bf56492c…`, UrduSpeech HF `16dd380c…`, FLEURS `70bb2e84…`; CV v28 released
2026-12-14, not included). Release dates: `{{DATE_CREATED}}`, `{{RELEASE_DATE}}`,
`{{DATE_MODIFIED}}`.

---

## 4. Preprocessing, cleaning, and labeling

### 4.1 Audio QC

- Convert/resample accepted audio to **16 kHz mono 16-bit FLAC**; trim silence.
- **Hard cap 28.0 s:** clips over 28.0 s are chunked at pauses with aligned transcripts or
  dropped. Final counts: `{{CHUNKED_CLIPS}}` chunked, `{{DROPPED_GT_28S}}` dropped. Test clips
  are further restricted to **2.0–25.0 s** (WP-TEST).
- Reject corrupt, clipped, or noise-only audio; record QC outcomes in `qc_flags`/`qc_status`.
- Audio duplicates detected with `audio_sha256`, `pcm_sha256`, Chromaprint-style fingerprints
  (`chromaprint:v1:`), and audio embeddings; `{{AUDIO_NEAR_DUP_REMOVED}}` audio near-duplicates
  removed (final count pending).

### 4.2 Romanization candidates and consensus verification (tier S)

- Generate K = 4–5 candidates from at least 3 distinct model families
  (`{{ROMANIZATION_MODEL_COUNT}}`, `{{ROMANIZATION_MODEL_FAMILIES}}`; manifest
  `{{MODEL_MANIFEST_URL}}`) with a strict transliterate-not-translate prompt, temperature 0,
  and recorded model/prompt/parameters. The 0.8B Azizkhan-style romanizer is one weak voter,
  never the authority. Qwen2.5-3B-Instruct is excluded (non-commercial, B-06); gated models
  (Llama, Gemma) are optional only if WP-LIC conditions are met (B-07).
- Reject non-ASCII/non-Latin target, bad length ratios, repetition/numeric loops, truncation,
  refusals/explanations, and mangled English/numbers.
- Compare candidates via normalized alignment and medoid/attested tokens; back-transliterate
  consensus text to Urdu and compare with source; use two ASR systems as cross-check features;
  apply targeted judge repair only to flagged spans.
- Calibrate confidence on held-out Azizkhan clips plus 200–300 human-audited clips
  (`{{CALIBRATION_CLIPS}}` planned). For S, `confidence` is a calibrated probability the label
  is correct; for G, an Azizkhan source-audit reliability estimate (never clip-level gold); for
  H, 1.0 by convention. Confidence is not human verification.
- Audit 300–500 stratified accepted silver clips against human references: target at most 5%
  normalized WER; above 8% WER or above 2–3% semantic error triggers tightening thresholds,
  repair, or dropping the affected source/stratum. Final audit: `{{SILVER_AUDIT_CLIPS}}` clips,
  `{{SILVER_AUDIT_WER}}` WER, `{{SILVER_AUDIT_SEMANTIC_ERROR}}` semantic error. **Pending.**
- Audit a sample of G labels (`{{G_AUDIT_CLIPS}}` clips, `{{G_AUDIT_WER}}` WER). **Pending.**
- **US-EngPk (if included):** skip Roman-Urdu romanization entirely; English-orthography audit
  (script rules + LLM screen + 2-system ASR/LID + human English/orthography sample review;
  gates in `sources/urdu_speech_us_engpk/english_audit_plan.md`); tier S; separate
  `pakistani_english` domain metric.

### 4.3 Normalization conventions (frozen `norm-v1.0`, `spec-v1.0`)

Authority: `dataset_build/spec/normalization_spec.md`. Three stages, never mixed:

- **N0 raw:** `original_transcript` verbatim in original script (Urdu NFC for Arabic-script
  sources); provenance only.
- **N1 release canonical:** `romanized_transcript = normalize_raw(raw) + verifier repair/human
  edit`; this is the **final released training/eval label**. Lowercase, printable ASCII only
  (`[a-z0-9' whitespace]`), no sentence punctuation, non-speech markers deleted, curly
  apostrophes → ASCII `'` (kept only in allowlisted English contractions/forms; others removed;
  split contractions restored), decimal dot → ` point `, symbols `% & + $ ₹ ₨ @` expanded to
  words, all other punctuation/symbols → space (hyphens split), English islands in standard
  English spelling. N1 does **not** convert number words to digits, remove fillers, or map
  spelling variants.
- **N2 evaluation normal form:** `normalized_transcript = normalize_eval(romanized_transcript)`;
  used for WER/CER, dedup, `english_ratio`/`domain`, **not** as a second training label.
  Removes apostrophes, canonicalizes number words/digits to decimal strings (documented limits),
  applies a 1:1 80-entry spelling-variant map (e.g. `yeh→ye`, `bohot→bohat`) that never merges
  meaning-changing pairs (`main`/`mein`, `hai`/`hain`, etc.); output `[a-z0-9. ]`.
- **Script checks:** after apostrophe/symbol normalization, N1 hard-rejects any remaining
  non-ASCII/Arabic/Devanagari/Cyrillic/CJK/mixed-script token (`non_ascii_script`); source
  transcripts checked separately (`source_script_defect`).
- **Text QC:** short `<2` words, long `≥200` words, repetition/numeric loops, length-ratio
  outlier `<0.5` or `>2.0`, refusal/explanations, URL/handle, source-label repairs; recorded in
  `qc_flags`/`qc_status`.
- **`number_flags` enum:** `ascii_digits`, `spelled_number`, `year_like`, `currency_like`,
  `percent_like`, `phone_like`, `decimal_like`, `time_like`, `ordinal_like`.
- **`english_ratio` / `domain`:** `english_ratio` = English-tagged tokens / all word tokens on
  `normalized_transcript`; loanwords on the WP-SPEC whitelist are not English. `pure_urdu`
  `<0.05`; `code_switched` `0.05–<0.50` Urdu-matrix (plus `≥0.50` English-heavy CS from
  non-US-EngPk); `pakistani_english` `≥0.50` English-matrix audited US-EngPk only.
- **Evaluation:** report WER/CER with `norm-v1.0`; scores are not comparable across normalizers
  or Romanization conventions.

### 4.4 Deduplication and splitting (planned; pending QA)

- Exact text duplicates removed: `{{DEDUP_EXACT_REMOVED}}`; near-text duplicates (13-word
  shingles, phonetic normalization, MinHash/LSH) removed: `{{DEDUP_NEAR_REMOVED}}`.
- Speaker, audio, and text edges are merged with union-find into `speaker_component_id`,
  `audio_component_id`, and `content_component_id` components. Speaker IDs are namespaced per
  source; `original_speaker_id` is retained.
- Whole components are split ~95–96% train / ~2% dev / ~2% test by core hours, with zero
  speaker-component, exact-text, 13-gram, and audio-near-duplicate overlap. Frozen split hash:
  `{{SPLIT_FREEZE_SHA256}}`; report: `{{SPLIT_REPORT_PATH}}`.
- Azizkhan original `validation` is diagnostic only and excluded from train/dev/test; Azizkhan
  test candidates come only from original `train` and become H after review. FLEURS official
  test is `external_test` (locked, eval-only, excluded from core totals). US-CS 1,000-clip test
  and existing `clean/` test splits are not automatically the v1.0 test set. No 2x Azizkhan
  duplicate rows. US-benchmark is not an external test while Azizkhan/US-benchmark-CS clips are
  included.

### 4.5 Test set and human-verification status

- Target: 360 clips (floor 300), per-clip 2.0–25.0 s, target 1.70–2.10 h (acceptance envelope
  1.50–2.25 h), at least 120 unique speaker components (target 150–160), at most 5 clips per
  speaker, no speaker above 5% of test hours (typical ≤2.5%); strata 50% code-switched, 30% pure
  Urdu, 20% English-heavy/Pakistani English; source quotas per `testset/plan.md` (no source
  >50%).
- **Current status: PENDING.** As of 2026-12-20, no human verification of the test set has been
  recorded. `{{TEST_HUMAN_VERIFIED_CLIPS}}` of `{{TEST_CLIPS}}` clips verified; status
  `{{TEST_HUMAN_VERIFICATION_STATUS}}`; release status `{{TEST_RELEASE_STATUS}}`; tier
  `{{TEST_LABEL_TIER}}`; reviewers `{{TEST_REVIEWERS}}`; protocol
  `{{HUMAN_REVIEW_PROTOCOL_REF}}`; platform `{{HUMAN_REVIEW_PLATFORM}}`; last update
  `{{TEST_HUMAN_VERIFICATION_DATE}}`.
- **Human review design (WP-TEST):** primary review (R1) of every accepted test clip; a
  pre-registered 60-clip blinded second review (R2) + adjudication for human IAA when ≥2
  qualified bilingual reviewers are available. LLM–human agreement is reported separately and
  never called IAA. One reviewer → single-human H possible, no human IAA; zero reviewers → no H.
- **Release statuses:** `human_verified_360` (all gates at 360), `human_verified_300_floor`
  (300–359 accepted, hard gates met, lead sign-off), or `consensus_only_blocked` (no H;
  `label_tier=S`, `human_verified=false`, blocker `BLOCK-TEST-NO-HUMAN`). A consensus-only
  snapshot is never human-verified gold.
- FLEURS official test is `external_test` (not part of core test; not human-verified by this
  project; upstream labels; locked).

### 4.6 Tools, code, and reproducibility

- Processing code/model manifest/prompts are to be released at `{{CODE_REPOSITORY_URL}}` (if
  released) and `{{MODEL_MANIFEST_URL}}`. Frozen spec/schema versions: `spec-v1.0`, schema
  `1.0.0`, normalizer `norm-v1.0`. Final package checksums: `{{MANIFEST_SHA256}}`,
  `{{CHECKSUM_MANIFEST_SHA256}}`. QA/audit report: `{{QA_REPORT_PATH}}`. Split report:
  `{{SPLIT_REPORT_PATH}}`. Final release plan: `dataset_build/release/plan.md`.

---

## 5. Uses

### 5.1 Intended uses

- Fine-tuning and evaluating ASR models for Pakistani Roman-Urdu and Urdu-English code-switched
  speech (subject to upstream licenses and B-01 clearance), including reproducible baselines
  with exact split freeze and normalizer versions.
- Research on romanization, code-switching, low-resource speech, confidence calibration, and
  leakage-free deduplication/splitting.
- Error analysis explicitly stratified by source, domain, speaker, and label tier, with
  speaker-aware uncertainty estimates.

### 5.2 Out-of-scope uses

- High-stakes decisions (medical, legal, immigration, hiring, education, credit, housing, law
  enforcement, benefits).
- Speaker identification, verification, profiling, demographic/emotion/personality inference,
  surveillance, doxxing, voice cloning, impersonation, synthetic media, fraud, or harassment.
- Safety-critical transcription without human review.
- English-only ASR or Pakistani English WER claims (US-EngPk is conditional, separate, and may
  be excluded), Arabic-script Urdu ASR claims (released target is Roman Urdu), or claims about
  unrepresented languages/dialects.
- Reporting S-tier or consensus-only test metrics as human-verified gold or SOTA; training on
  test; tuning on locked FLEURS `external_test`; redistributing upstream material beyond its
  license; commercial use or public redistribution of blocked sources while B-01 is open.

### 5.3 Risks and harms

- ASR errors can misrepresent speakers, especially for regional accents, women, older/younger
  speakers, and English-heavy or noisy speech; biased error rates can cause downstream harm if
  deployed without human oversight.
- Speech data enables impersonation and surveillance if misused; PII in audio/text creates
  privacy and safety risks.
- Over-reliance on one Romanization convention or normalizer can unfairly penalize other valid
  spellings or inflate/deflate WER.
- A consensus-only test set can create false confidence; model errors can be correlated with
  consensus errors. Always disclose test tier and verification status.
- Releasing UrduSpeech/Azizkhan-derived material under CC-BY-4.0 while B-01 is open would be a
  false license grant and a major legal/compliance risk.

---

## 6. Distribution

### 6.1 How will it be distributed?

- Planned per `release/plan.md`: Hugging Face dataset repo layout with sharded Parquet
  (`data/parquet/{train,dev,test,external_test}-*.parquet`), WebDataset tar shards
  (`data/wds/...`), JSONL manifests (`manifests/clips.{train,dev,test,external_test}.jsonl`),
  split freeze artifacts (`splits/`), checksums (`checksums/SHA256SUMS`,
  `checksums/file_sizes.json`), stats (`stats/`), and docs/licenses. Final packaging is pending
  WP-INT and **public release is blocked by B-01** for the core.
- **Current release branch options (WP-LIC, not decided here):** cleared-only public release
  (FLEURS `ur_pk` only, ~2.8 h, does not meet the 135–150 h target); research-only release only
  if ASLP authors confirm non-commercial research redistribution (CC-BY-NC-4.0, not CC-BY-4.0);
  annotations/manifests only with user-side audio acquisition; internal-only; or new licensed
  audio. Do not publish the core under CC-BY-4.0 while B-01 is open.
- Common Voice is excluded from v1.0; if ever cleared for Phase 2, MDC terms may require access
  via Mozilla Data Collective rather than re-hosting.

### 6.2 License and attribution

- **Curation, new Roman-Urdu annotations, confidence metadata, splits, and documentation:**
  CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/), to the extent permitted by upstream
  licenses and subject to the B-01 hold.
- **Source audio and original transcripts:** retain upstream licenses/terms. FLEURS `ur_pk` is
  CC-BY-4.0 and cleared. UrduSpeech is conflicted (HF README CC-BY-4.0 vs MDC CC-BY-NC-4.0 +
  no-redistribution) and blocked. Azizkhan22's own annotations are CC-BY-4.0; audio inherits
  the UrduSpeech hold. Common Voice is CC0-1.0 + MDC terms and excluded from v1.0. Per-clip
  `source_license` and `license_attribution` control; nothing in this release overrides upstream
  terms.
- Required attribution, modification statement, upstream citations, and blocker details are in
  `attribution.md`, `dataset_build/licensing/ATTRIBUTION.md`, and
  `dataset_build/licensing/blockers.md`. License snapshots:
  `dataset_build/licensing/licenses/`; source registry:
  `dataset_build/licensing/source_registry.json`. Release LICENSE file hash:
  `{{LICENSE_FILE_SHA256}}`.

### 6.3 Maintenance, corrections, and takedown

- Maintainer: `{{CREATOR_ORGANIZATION}}`; contact: `{{CONTACT_EMAIL}}`.
- Versioning (WP-INT plan): planned final release `1.0.0` (tag `v1.0.0`); published tags are
  immutable; corrections/PII removals ship as a new version with changelog and new checksums;
  frozen splits are not silently edited. Draft is `1.0-draft`.
- Takedown/PII reports will be reviewed and coordinated with upstream maintainers where
  applicable; removal from this release does not remove third-party copies.
- FLEURS official test is not redistributed in core splits; it is `external_test` only.

---

## 7. Known biases, limitations, and PII warning

### 7.1 Known biases and limitations

- **Azizkhan domain/style skew:** ~10 h target, built for a voice-controlled desktop-agent
  project, fixed spelling convention, English-heavy validation speakers (5 speakers, ~80% of
  val clips from one speaker); human-origin labels with residual errors and not independently
  double-annotated; small share of total hours; original val diagnostic only.
- **US-CS speaker/topic skew:** largest planned source; YouTube/PTV media content across 12
  categories; media-trained speakers, specific topics, and overseas Pakistanis over-represented
  relative to everyday conversation and regional/rural speech; upstream speaker counts are
  estimates; local test split overlaps train texts/13-grams and is not independent.
- **FLEURS read speech:** small (~2.8 h target) read translations of FLoRes sentences, speaker-
  disjoint splits, not spontaneous or conversational; official test locked as `external_test`;
  currently the only cleared source.
- **Common Voice (not in v1.0; Phase 2 if cleared):** multi-accent, crowd-contributed read
  speech, not necessarily Pakistani; self-reported/incomplete metadata; domain mismatch; MDC
  terms prohibit re-hosting/re-sharing (B-02).
- **Limited Pakistani English:** US-EngPk is conditional/on hold; transcripts are English
  orthography (Latin script), candidate pool ~4.657 h / 425 speakers, expected ~4.3–4.7 h if
  license + audit pass, else 0 h; Azizkhan's US-Std/US-EngPk subsets are small; the 20%
  English-heavy test stratum is a stress test, not broad monolingual English coverage.
- **Source-label ceiling and residual errors:** S-tier consensus cannot fix source Urdu-script
  errors; named entities, numbers, English spelling, disfluencies, overlapping/noisy speech are
  likely error sources; silver audit and calibration pending; US-EngPk upstream labels are
  LLM-generated with manual validation, not human-verified gold.
- **Demographic/regional imbalance:** limited speaker metadata; regional accents, gender, age,
  education, urban/rural representation are not balanced; some upstream demographic labels may
  be estimated/model-generated; no fairness claim.
- **Text-convention bias:** WER is sensitive to Romanization and the `norm-v1.0` normalizer
  (spelling-variant map + number canonicalization); report both and do not compare across
  normalizers.
- **Tier/source imbalance:** G, S, H, and sources are unevenly distributed; overall scores do
  not establish per-domain or per-accent performance; do not use naive clip-level CIs on
  speaker-skewed sets.
- **Licensing/provenance (critical):** B-01 blocks public release of the core; B-02 excludes
  Common Voice; B-03 flags US-benchmark contamination; a FLEURS-only cleared release (~2.8 h)
  does not meet the 135–150 h target. Upstream YouTube/PTV rights are not independently cleared.
- **No benchmark/SOTA claim:** this draft reports no results and no human-verified test scores.

### 7.2 PII and safety warning

Audio and transcripts may contain names, phone numbers, addresses, workplaces, schools, account
handles, brands, third-party voices, background conversations, or other identifying details;
speakers may include minors. Transcripts are not PII-redacted. Do not attempt to identify,
contact, locate, dox, or profile speakers; do not use for surveillance, biometric
identification, voice cloning, impersonation, or high-stakes decisions. Report suspected PII or
takedown issues to `{{CONTACT_EMAIL}}`. Upstream "no personal identifiers" statements are not
guarantees for this derivative release.

---

## 8. Release status and pending work

- [x] Draft datasheet, dataset card, Croissant template, and attribution notice created
  (2026-12-20; documentation only).
- [x] WP-LIC verification and blocker report (`licensing/blockers.md` B-01…B-10, pinned
  revisions, license snapshots).
- [x] WP-SPEC freeze (`spec-v1.0`, schema `1.0.0`, normalizer `norm-v1.0`).
- [ ] **B-01 (CRITICAL):** written ASLP clarification on license, redistribution, commercial use,
  broadcast rights, benchmark terms; project-lead release-branch decision. **Public release
  blocked.**
- [ ] **B-02/B-03:** keep Common Voice out of v1.0; enforce US-benchmark contamination rule;
  verify final model/tool licenses.
- [ ] All source ingests completed (US-CS resumed, US-Std, US-EngPk English audit, FLEURS
  train/validation); FLEURS official test kept locked.
- [ ] Audio QC, multi-model consensus, calibration, silver audit, G sample audit completed.
- [ ] Cross-source dedup and split freeze completed; zero-overlap checks passed.
- [ ] Test human verification completed (`{{TEST_HUMAN_VERIFIED_CLIPS}}` / `{{TEST_CLIPS}}`,
  status `{{TEST_HUMAN_VERIFICATION_STATUS}}`, release status `{{TEST_RELEASE_STATUS}}`, 60-clip
  blinded IAA if ≥2 reviewers), or explicit `consensus_only_blocked` S snapshot approved with
  blocker open.
- [ ] Parquet/WDS/JSONL/checksums built; all placeholders in all four card files resolved and
  validated; QA report approved.

---

## 9. Placeholder note

Every double-brace placeholder token used in this datasheet is defined in the placeholder
register in `README.md` §13 and is unresolved until release freeze. Datasheet-specific entries
in that register include `{{FUNDING_STATEMENT}}`, `{{ETHICS_REVIEW_STATUS}}`,
`{{CODE_REPOSITORY_URL}}`, `{{REVIEWER_COMPENSATION}}`, `{{ANNOTATOR_DEMOGRAPHICS}}`, and
`{{HUMAN_REVIEW_PLATFORM}}`. All placeholders must be filled from frozen artifacts (manifest,
QA report, split report, license registry, human-review records) before publication.
