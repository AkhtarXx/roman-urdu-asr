---
license: cc-by-4.0
language:
- ur
- en
pretty_name: Pakistani Roman-Urdu ASR Dataset
task_categories:
- automatic-speech-recognition
tags:
- roman-urdu
- urdu
- code-switching
- low-resource-speech
configs:
- config_name: default
  data_files:
  - split: train
    path: data/parquet/train-*.parquet
  - split: dev
    path: data/parquet/dev-*.parquet
  - split: test
    path: data/parquet/test-*.parquet
  - split: external_test
    path: data/parquet/external_test-*.parquet
---

# Pakistani Roman-Urdu ASR Dataset v1.0 (Draft)

> **DRAFT — NOT RELEASED, NOT QA-SIGNED-OFF, AND NOT CITABLE AS FINAL.**
> **PUBLIC RELEASE OF THE v1.0 CORE IS ON HOLD.** WP-LIC blocker **B-01 (CRITICAL)**:
> the ASLP-lab UrduSpeech Hugging Face README says CC-BY-4.0, but the same authors' newer
> Mozilla Data Collective listing for the same 156 h corpus is **CC-BY-NC-4.0** with a
> **no-redistribution** clause and a non-commercial fair-dealing rationale for third-party
> YouTube/PTV broadcast audio. Azizkhan22 is 100% UrduSpeech audio and inherits the hold
> (**B-03**). Common Voice audio cannot be re-hosted/re-shared under Mozilla Data Collective
> terms (**B-02**). **Only `google/fleurs_ur_pk` is currently cleared for a public CC-BY-4.0
> release.** Do not publish or redistribute UrduSpeech/Azizkhan-derived audio under CC-BY-4.0
> until written clarification from the ASLP authors is filed in `dataset_build/licensing/snapshots/`.
>
> Prepared 2026-12-20. Every double-brace placeholder token below is unresolved until the
> frozen release manifest is generated. Design targets from `dataset_build/BLUEPRINT.md` are not
> achieved results. This card makes no human-verification, benchmark, or state-of-the-art
> (SOTA) claim. Internal work-package codes (WP-*) refer to build roles in
> `dataset_build/BLUEPRINT.md`. Authoritative frozen artifacts: `dataset_build/spec/schema.json`
> (`1.0.0`, `spec-v1.0`), `dataset_build/spec/normalization_spec.md` (`norm-v1.0`),
> `dataset_build/licensing/blockers.md` / `ATTRIBUTION.md` / `source_registry.json`, and
> `dataset_build/release/manifest_schema.json` / `plan.md`.

## At a glance

| Item | Value |
|---|---|
| Dataset name | Pakistani Roman-Urdu ASR Dataset |
| Version | `1.0-draft` (planned final release version `1.0.0`, tag `v1.0.0`) |
| Status | Draft; **public release ON HOLD (WP-LIC B-01/B-02/B-03)**; build, QA, and test human verification pending |
| Content | Curated derivative collection of Pakistani Urdu and Urdu-English code-switched speech with Roman-Urdu transcripts (Latin script): **new consensus-verified S-tier annotations** plus upstream human-origin G-tier labels; English words kept in standard English spelling. No new audio was collected by this project. |
| Audio format | 16 kHz mono 16-bit FLAC; **hard cap 28.0 s** per accepted clip (test clips 2.0–25.0 s) |
| Languages | Pakistani Urdu (Roman Urdu, Latin script), English code-switching; source audio also includes Urdu-script and Pakistani-accented English material |
| Label tiers | **G** (human-origin, upstream), **S** (consensus-verified silver, not human-verified), **H** (human-verified test, pending), **P** (pseudo-labels, excluded) |
| Curation / new annotations license | **CC-BY-4.0** (https://creativecommons.org/licenses/by/4.0/), to the extent permitted by upstream licenses and subject to the release hold above |
| Source material licenses | `google/fleurs_ur_pk`: CC-BY-4.0 (**cleared**). `UrduSpeech/US-CS`, `US-Std`, `US-EngPk`: **conflict** — HF README CC-BY-4.0 vs MDC CC-BY-NC-4.0/no-redistribution (**blocked, B-01**). `Azizkhan22/roman-urdu-cs-asr`: own annotations CC-BY-4.0; audio inherits UrduSpeech hold (**B-03**). `mozilla/common_voice_ur`: CC0-1.0 + MDC terms forbidding re-hosting/re-sharing (not in v1.0, **B-02**). |
| Target size | 135–150 accepted hours (target 140 h); **final core:** `{{TOTAL_HOURS}}` h, `{{TOTAL_CLIPS}}` clips, `{{TOTAL_SPEAKERS}}` speakers. A cleared-only FLEURS release (~2.8 h) does **not** meet this target. |
| Test set human-verification status | **PENDING / PLACEHOLDER** — `{{TEST_HUMAN_VERIFICATION_STATUS}}`; `{{TEST_HUMAN_VERIFIED_CLIPS}}` of `{{TEST_CLIPS}}` test clips human-verified as of `{{TEST_HUMAN_VERIFICATION_DATE}}`; release status `{{TEST_RELEASE_STATUS}}` |
| Croissant metadata | `croissant.json` (template; unresolved placeholders) |
| Citation | `{{CITATION}}` |
| Contact | `{{CONTACT_EMAIL}}` |

**Read this first:** Silver labels in this dataset are **consensus-verified, not human-verified**.
The test set is not yet human-verified. Do not describe this release as human-annotated,
human-verified, gold-standard, or state-of-the-art unless the relevant placeholders and
verification gates have been completed and signed off.

---

## 1. Release status and honesty statement

- As of this draft (2026-12-20), the dataset is **not released** and has **not passed QA**.
- **Public release hold (WP-LIC, verified 2026-12-20):**
  - **B-01 (CRITICAL, OPEN):** UrduSpeech license conflict and third-party broadcast audio.
    The HF README (`16dd380c…`) states CC-BY-4.0 in prose only (no YAML license, no LICENSE
    file); the same authors' newer MDC listing (`cmvl58msc01v807o52scz27un`, released
    2026-10-23) is CC-BY-NC-4.0, prohibits re-hosting/secondary distribution, and relies on a
    non-commercial fair-dealing exception for YouTube/PTV broadcasts. Public redistribution of
    US-CS, US-Std, US-EngPk, or Azizkhan22 audio is blocked until written clarification is
    filed.
  - **B-02 (HIGH, OPEN):** Common Voice Urdu v28 is CC0-1.0 for computational use, but MDC
    terms/datasheet forbid re-hosting, mirroring, or re-sharing the dataset and speaker
    identification; derived-dataset redistribution is unresolved/not allowed. **Not in v1.0.**
  - **B-03 (HIGH, OPEN):** Azizkhan22's own Roman-Urdu annotations/corrections/selection are
    CC-BY-4.0, but its audio and original Urdu-script transcripts come from UrduSpeech and
    inherit B-01. In addition, 1,158 train + 130 validation clips come from
    `benchmark/US-benchmark-CS`, so **US-benchmark must not be used as an external test** while
    Azizkhan/US-benchmark-CS clips are included.
  - **Only `google/fleurs_ur_pk` (CC-BY-4.0) is currently cleared for public release.** Its
    official test split stays locked as `external_test`. A FLEURS-only release is ~2.8 h and
    does not satisfy the 135–150 h target. WP-LIC fallback options (cleared-only, research-only
    with written permission, annotations-only, or new licensed audio) require a project-lead
    decision; this card takes no decision.
- Source ingestion is incomplete: UrduSpeech US-CS ingest must be resumed (local manifest is
  partial), US-Std ingest is pending, US-EngPk English audit must pass before inclusion, and
  FLEURS `ur_pk` must be processed. Common Voice is **not** in v1.0.
- Deduplication, split freeze, consensus calibration, the silver audit, and human test
  verification are pending. See [§11 Open blockers and release checklist](#11-open-blockers-and-release-checklist).
- All counts, hours, speaker totals, hashes, and dates shown as `{{...}}` are placeholders to be
  filled from the frozen manifest, stats, and QA report (`{{QA_REPORT_PATH}}`,
  `{{SPLIT_REPORT_PATH}}`).
- Design targets quoted in this card are not results. Do not cite target ranges as achieved
  dataset statistics.

### 1.1 Test set human-verification status: PENDING

- **Current status:** `{{TEST_HUMAN_VERIFICATION_STATUS}}` — as of this draft, **no human
  verification of the v1.0 test set has been recorded**. Tier H is reserved and not populated.
- **Target (WP-TEST):** 360 test clips (floor 300), per-clip duration **2.0–25.0 s**, target
  1.70–2.10 h (acceptance envelope 1.50–2.25 h), at least 120 unique speaker components
  (target 150–160), at most 5 clips per speaker, no speaker above 5% of test hours (typical
  ≤2.5%). Every clip must be listened to and approved by a qualified bilingual human reviewer
  (`{{TEST_REVIEWERS}}` reviewers; protocol `{{HUMAN_REVIEW_PROTOCOL_REF}}`, platform
  `{{HUMAN_REVIEW_PLATFORM}}`).
- **Human review design:** primary review (R1) of every accepted test clip; a pre-registered
  60-clip blinded second review (R2) plus adjudication for human IAA when at least two qualified
  reviewers are available. Human–human IAA and LLM–human agreement are different metrics and
  are reported separately; LLM agreement is never called IAA. With one reviewer, single-human H
  is possible but human IAA is unavailable; with zero qualified reviewers, no H labels exist.
- **If human review is completed before release:** accepted test clips become tier **H**, with
  `human_verified=true` and a salted-hash `reviewer_id`; release status is
  `{{TEST_RELEASE_STATUS}}` (`human_verified_360` or `human_verified_300_floor`), label tier
  `{{TEST_LABEL_TIER}}`, verified count `{{TEST_HUMAN_VERIFIED_CLIPS}}`.
- **If human review is not completed before release:** the test split may be released only as a
  **consensus-only S snapshot** (`label_tier=S`, `human_verified=false`,
  `release_status=consensus_only_blocked`, blocker `BLOCK-TEST-NO-HUMAN`), explicitly named
  "consensus-verified test", with the blocker kept open. It must not be called human-verified,
  gold, or ground truth. Any metrics must state "consensus-verified silver reference, not
  human-verified".
- **G-tier rule for test:** G is the Azizkhan train tier. Azizkhan test candidates come only
  from original `train` and become H after human verification, not G. Original Azizkhan
  `validation` (130 clips, 5 English-heavy speakers, ~80% from one speaker) is a diagnostic
  slice only and is excluded from train, dev, and test.
- **FLEURS official test:** locked as `external_test` (eval-only, excluded from core totals and
  never used for training/tuning). Its labels are upstream FLEURS labels; this project does not
  claim to have human-verified them.

---

## 2. What is in v1.0

### 2.1 Target composition (design targets, not final counts)

| Domain | Description | Design target (hours) | Final hours | Final clips |
|---|---|---:|---:|---:|
| Code-switched Urdu-English | Urdu-matrix speech with English islands (`0.05 ≤ english_ratio < 0.50`, plus English-heavy CS from non-US-EngPk sources at `≥ 0.50`) | 80–88 | `{{CODE_SWITCHED_HOURS}}` | `{{CODE_SWITCHED_CLIPS}}` |
| Pure Urdu | `english_ratio < 0.05` after WP-SPEC loanword whitelist | 45–56 | `{{PURE_URDU_HOURS}}` | `{{PURE_URDU_CLIPS}}` |
| Pakistani English | English-matrix, `english_ratio ≥ 0.50`, audited US-EngPk only (English orthography; no romanization) | 0–6 | `{{PAKISTANI_ENGLISH_HOURS}}` | `{{PAKISTANI_ENGLISH_CLIPS}}` |
| **Total (core)** | | **135–150 (target 140)** | **`{{TOTAL_HOURS}}`** | **`{{TOTAL_CLIPS}}`** |

Hours are counted **once per accepted clip after cross-source deduplication**. Source hours are
not additive: `Azizkhan22/roman-urdu-cs-asr` is a derivative of UrduSpeech, and some of its
audio overlaps UrduSpeech US-CS, US-Std, and US-EngPk. Naively adding source hours double-counts
audio. No duplicated 2x Azizkhan rows are included; any 2x oversampling is a training-time
sampler option only.

### 2.2 Splits (final counts are placeholders)

| Split | Final clips | Final hours | Final speakers | Label tiers | Human-verified by this project? |
|---|---:|---:|---:|---|---|
| `train` | `{{TRAIN_CLIPS}}` | `{{TRAIN_HOURS}}` | `{{TRAIN_SPEAKERS}}` | G + S | No — G is human-origin; S is consensus-verified |
| `dev` | `{{DEV_CLIPS}}` | `{{DEV_HOURS}}` | `{{DEV_SPEAKERS}}` | G + S | No — G is human-origin; S is consensus-verified |
| `test` | `{{TEST_CLIPS}}` | `{{TEST_HOURS}}` | `{{TEST_SPEAKERS}}` | `{{TEST_LABEL_TIER}}` | `{{TEST_HUMAN_VERIFICATION_STATUS}}` |
| **Core total (train + dev + test)** | **`{{TOTAL_CLIPS}}`** | **`{{TOTAL_HOURS}}`** | **`{{TOTAL_SPEAKERS}}`** | G / S / H (P excluded) | Pending |
| `external_test` (locked FLEURS official test) | `{{EXTERNAL_TEST_CLIPS}}` | `{{EXTERNAL_TEST_HOURS}}` | not reported | upstream FLEURS labels | Not verified by this project; excluded from core totals |

Design targets: whole content/speaker/audio components split approximately 95–96% train /
~2% dev (validation) / ~2% test by core hours; test target 360 clips (floor 300), per-clip
2.0–25.0 s, 1.70–2.10 h target (1.50–2.25 h acceptance envelope), at least 120 unique speaker
components (target 150–160), at most 5 clips per speaker, and no speaker above 5% of test hours
(typical ≤2.5%). Final realized values and overlap checks are pending
(`{{SPLIT_FREEZE_SHA256}}`).

### 2.3 Label tiers

| Tier | Name | How labels are produced | Human-verified by this project? | `human_verified` | v1.0 use | Final hours |
|---|---|---|---|---|---|---:|
| **G** | Human-origin | Upstream `Azizkhan22/roman-urdu-cs-asr`: humans built the spelling lexicon, listened to and corrected flagged clips, and spot-checked a sample. This project audits a sample and resplits, but does **not** independently double-annotate. | No (upstream human-origin; not project-verified per clip) | `false` | Azizkhan train split only; sample audit pending. Azizkhan test candidates become H after human review; original val is diagnostic only and excluded from train/dev/test. | `{{G_HOURS}}` (design ~9.8–10.4) |
| **S** | Consensus-verified silver | K = 4–5 romanization candidates from at least 3 distinct model families, automatic validation, alignment/medoid consensus, back-transliteration check, ASR cross-check, targeted repair, calibrated confidence. **No per-clip human listening.** | **No** | `false` (audited S clips may carry `reviewer_id` + audit flags, still `false`) | Train/dev; test only as explicit `consensus_only_blocked` S snapshot if H is unavailable. US-EngPk, if included, is S via a separate English-orthography audit path (no romanization). | `{{S_HOURS}}` (design ~125–140) |
| **H** | Human-verified test | Every test clip listened to and approved by a bilingual human reviewer under the WP-TEST protocol; reviewer IDs salted-hashed. | **Yes, after sign-off only** | `true` | Test only; **pending** | `{{H_HOURS}}` (target 1.5–2.5, WP-TEST target 1.70–2.10) |
| **P** | Pseudo-labels | ASR outputs, teacher-model predictions, self-training outputs, or other unverified machine labels. | No | `false` | **Excluded from v1.0 release manifests**; reserved for v1.1 experiments | 0 |

**Explicit statement:** **S-tier labels are consensus-verified silver labels, not
human-verified labels.** Consensus across models cannot fix an error already present in the
Urdu-script source transcript, and it can agree on a wrong romanization. G-tier labels are
human-origin but are not a claim that every clip was listened to or is error-free; the upstream
card itself notes that unflagged, un-spot-checked clips can still contain errors. P-tier
pseudo-labels are never mixed into G, S, or H and are not valid in any v1.0 release manifest.

---

## 3. Sources, licenses, and modifications

### 3.1 Source table

License statuses below reflect **WP-LIC verification on 2026-12-20** (`dataset_build/licensing/blockers.md`,
`source_registry.json`, `ATTRIBUTION.md`); authoritative snapshots are in
`dataset_build/licensing/snapshots/` and license texts in `dataset_build/licensing/licenses/`.
`source_dataset` keys are the canonical IDs from `spec/schema.json` and
`release/manifest_schema.json`.

| `source_dataset` | Source and pinned revision | License / release verdict (WP-LIC) | Upstream attribution (short) | v1.0 role / tier | Modifications (summary) | Final hours |
|---|---|---|---|---|---|---:|
| `Azizkhan22/roman-urdu-cs-asr` | https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr — rev `bf56492c325c716a5d0adf4aedc7def1433a3c3a` | **CC-BY-4.0** for Azizkhan22's own Roman-Urdu annotations/corrections/selection; audio + original transcripts inherit UrduSpeech hold (**ON HOLD — B-01/B-03**). | Azizkhan22 (Roman-Urdu transcripts, corrections, selection); audio and original Urdu-script transcripts from ASLP-lab/UrduSpeech (Haq et al., 2026, arXiv:2605.17846). | Core planned; tier **G**; resplit by speaker/content; sample audit. Upstream: 4,596 train + 130 validation clips (10.21 + 0.43 h). | Resplit by component; sample audit; normalize to N1; chunk/drop >28 s; cross-source dedup with UrduSpeech; no 2x rows; original val diagnostic only; upstream `human_corrected`/`flagged` not mapped to `human_verified=true`. | `{{AZIZKHAN_HOURS}}` (design ~9.8–10.4) |
| `UrduSpeech/US-CS` | https://huggingface.co/datasets/ASLP-lab/UrduSpeech — HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC listing `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED for public redistribution/commercial use (B-01).** HF README prose says CC-BY-4.0 (no YAML/LICENSE file); newer MDC listing by same authors says **CC-BY-NC-4.0 + no-redistribution**; audio = YouTube/PTV broadcasts under non-commercial fair dealing. | Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie (ASLP-lab); Haq et al. (2026), arXiv:2605.17846. | Core planned; tier **S**; **ON HOLD**. | Resume ingest; 16 kHz mono FLAC QC/trim; chunk/drop >28 s; multi-model Roman-Urdu consensus; N1 normalization; dedup; resplit. Local pre-final manifest: 16,021 rows / 67.529 h; 2,999 rows / 28.000 h exceed 28 s; default clean simulation (≤28 s, script/degeneration, exact + cross-split 13-gram dedup): 12,274 rows / 37.450 h (chunking/resume pending). | `{{US_CS_HOURS}}` (design 75–82) |
| `UrduSpeech/US-Std` | https://huggingface.co/datasets/ASLP-lab/UrduSpeech — HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC listing `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED for public redistribution/commercial use (B-01).** Same conflict as US-CS. | Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie (ASLP-lab); Haq et al. (2026), arXiv:2605.17846. | Core planned; pure Urdu; tier **S**; **ON HOLD**. | Ingest; 16 kHz mono FLAC QC/trim; chunk/drop >28 s; multi-model Roman-Urdu consensus; N1 normalization; dedup; resplit. Metadata-only snapshot: 57.115 h audio; ~40.41 h expected after hard gates (pre-final). | `{{US_STD_HOURS}}` (design 46–53) |
| `UrduSpeech/US-EngPk` | https://huggingface.co/datasets/ASLP-lab/UrduSpeech — HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC listing `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED for public redistribution/commercial use (B-01).** Same conflict as US-CS. | Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie (ASLP-lab); Haq et al. (2026), arXiv:2605.17846. | **Conditional:** tier **S**, domain `pakistani_english`; **ON HOLD**; include only if license clears and English audit gates pass. | Transcripts are **English orthography (Latin script), not Urdu-script** (WP-ENG census: 4,372 rows / 7.348 h, 0 Arabic-script rows). **Do not romanize.** Separate English-orthography normalization + audit; candidate pool 3,393 clips / 4.657 h / 425 speakers; drop >28 s and no-word rows. If excluded: 0 h. | `{{US_ENGPK_HOURS}}` (design 0–6; ~4.3–4.7 if gates pass; 0 if excluded) |
| `google/fleurs_ur_pk` | https://huggingface.co/datasets/google/fleurs, `ur_pk` config — rev `70bb2e84b976b7e960aa89f1c648e09c59f894dd` | **CC-BY-4.0 — ALLOWED.** YAML/API `cc-by-4.0` governs (README prose says generic "CC-BY"). | Google / Conneau et al. (2022), "FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech", arXiv:2205.12446. | Core: `train` + `validation` eligible; tier **S**; **only source currently cleared for public CC-BY-4.0 release**. Official `test` locked as `external_test`. | Use train + validation; romanize/normalize/dedup/resplit; exclude and lock official test. | `{{FLEURS_HOURS}}` (design ~2.8) |
| `mozilla/common_voice_ur` | Common Voice Scripted Speech **28.0 – Urdu** (`cv-corpus-28.0-2026-12-04`), MDC dataset `cmxnw61t500ct07o06hxm91cr`, released 2026-12-14; via https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr | **CC0-1.0 + MDC terms — NOT PERMITTED for public audio re-hosting (B-02).** MDC terms/datasheet forbid re-hosting, mirroring, re-sharing, speaker identification, and voice cloning; derived-dataset redistribution unresolved. | Mozilla Foundation and Common Voice contributors; cite Ardila et al., "Common Voice: A Massively-Multilingual Speech Corpus", LREC 2020. | **Excluded from v1.0 public release; Phase 2 only.** Tier S if ever cleared. MDC v28: 74.68 h validated / 63,530 validated clips / 509 speakers (candidate; no audio in v1.0). | None in v1.0 (0 h). Phase 2 would require written clearance; no CV audio or CV-derived rows in v1.0. | **0** in v1.0 (Phase 2 candidate: 74.68 h validated) |

Upstream scale notes (from upstream cards, not our release counts): UrduSpeech reports 156 h
and 71,792 utterances (US-Std 59.2 h, US-CS 89.4 h, US-EngPk 7.3 h); Azizkhan reports 4,596
train clips / 10.21 h / 1,649 speakers plus 130 validation clips / 0.43 h / 5 speakers, all
drawn from UrduSpeech; FLEURS `ur_pk` is read speech (target ~2.8 h). These are upstream
figures and are not additive with our accepted hours. The local US-CS and US-Std figures are
pre-final snapshots; final counts are placeholders.

### 3.2 Modifications and processing

Applied or planned for every included source:

- Subset to clips that pass the license gate, audio QC, transcript QC, and consensus/audit
  acceptance thresholds. `release_eligible=true` requires WP-LIC clearance in addition to QC
  and split gates.
- Audio normalized to 16 kHz mono 16-bit FLAC; silence trimmed; clips longer than **28.0 s**
  chunked at pauses with aligned transcripts or dropped. No accepted clip exceeds 28.0 s.
- Original transcript and script retained for provenance (`original_transcript`,
  `original_script`, `source_file`, `source_revision`).
- New Roman-Urdu labels produced by multi-model consensus for S-tier material; N1 canonical
  normalization (`norm-v1.0`, see §4).
- Cross-source exact/near-text, audio, and speaker/content deduplication; whole components
  resplit into train/dev/test; original upstream splits are not trusted as release splits.
- Per-clip provenance, license/attribution, confidence, QC flags, speaker/component, and split
  metadata added.

Source-specific notes:

- **Azizkhan22 (`Azizkhan22/roman-urdu-cs-asr`):** Audio and original Urdu-script transcripts
  are derived from UrduSpeech (`US-benchmark-CS` 1,158 train + 130 validation; US-CS 2,454;
  US-Std 492; US-EngPk 492), so it inherits B-01. Its own Roman-Urdu transcripts, corrections,
  and selection are CC-BY-4.0. Its `human_corrected` flag means a person corrected the clip
  after listening; it does **not** mean every clip was human-verified and is not mapped to
  `human_verified=true`. Original train/validation splits are discarded for release. Original
  `validation` is diagnostic only and excluded from train/dev/test. Original `train` clips may
  be selected as test candidates, where they become tier H after human verification (not G).
  No 2x duplicate rows are materialized. Because Azizkhan includes 1,158 US-benchmark-CS train
  clips, **US-benchmark is not an external test** while Azizkhan is included (B-03).
- **UrduSpeech US-CS / US-Std:** Source transcripts are Urdu script; Roman-Urdu labels are new
  consensus-verified annotations. US-CS ingest is partial in the build workspace (see table) and
  must be resumed; US-Std ingest is pending. Source `US-benchmark` is not a separate v1.0
  source; clips inside Azizkhan are handled under the Azizkhan row. The upstream US-CS
  1,000-clip test split is not automatically the v1.0 test set: it overlaps train texts/13-grams
  and is provenance only. **Public release is on hold under B-01.**
- **UrduSpeech US-EngPk:** WP-ENG's live transcript census (4,372 rows, 7.348 h) found the
  source transcripts are **English orthography in Latin script**, not Urdu-script
  transliterations: 0 Arabic-script rows/tokens; 549 no-letter rows; 12 Devanagari rows; 4
  other-script rows; 21 Latin-extended rows; 2 Roman-Urdu-suspect rows; 168 rows >28 s; 111
  duplicate clip IDs (87 conflicting). **Do not romanize US-EngPk.** It is a separate
  `pakistani_english` domain with English-orthography normalization only; candidate pool
  3,393 clips / 4.657 h / 425 speakers, expected ~4.3–4.7 h if audit gates pass. Inclusion
  requires both WP-ENG audit pass and WP-LIC license clearance (B-01); otherwise 0 h. Tier S,
  never G or H at source; separate domain metric.
- **FLEURS (`google/fleurs_ur_pk`):** `train` and `validation` are eligible for internal splits
  after romanization, normalization, and deduplication. The official FLEURS `test` split is
  **not** included in the core train/dev/test pool; it is `external_test` (eval-only, locked,
  excluded from core hours, never trained on). It is the only source currently cleared for
  public CC-BY-4.0 release.
- **Common Voice (`mozilla/common_voice_ur`):** **Excluded from v1.0** (0 h). v28.0 Urdu has
  74.68 h validated / 509 speakers / 63,530 validated clips, but MDC terms forbid re-hosting,
  mirroring, or re-sharing audio and derived-dataset redistribution is unresolved. Treat as
  Phase 2 only after written Mozilla clearance; do not include CV audio or CV-derived rows in
  v1.0.

### 3.3 Excluded by design

- **UrduSpeech US-CS/US-Std/US-EngPk and Azizkhan22 audio (public v1.0 release):** on hold
  under B-01/B-03 until written upstream clarification; internal non-commercial research use
  only in the interim. Not released under CC-BY-4.0 while the hold is open.
- **Mozilla Common Voice Urdu:** 0 h in v1.0; Phase 2 only (B-02).
- **IndicVoices Urdu:** skipped for v1.0 core; CC-BY-4.0 gated, mostly Indian Urdu, not
  Pakistani Urdu; optional out-of-distribution evaluation only, 0 h.
- **`urdu-asr/csalt-voice`, `shunyalabs/urdu-speech-dataset`:** no license; excluded.
- **Tier P / model outputs as data:** ASR outputs, teacher-model predictions, and self-training
  pseudo-labels are excluded from v1.0 release manifests.
- **Duplicated Azizkhan 2x rows:** excluded; oversample at training time only.
- **FLEURS official test:** `external_test` only; excluded from core splits/totals.
- **US-benchmark as external test:** excluded while Azizkhan/US-benchmark-CS clips are included
  (contamination, B-03).
- **No-license corpora:** excluded.

### 3.4 Licensing blockers and open checks (not legal advice)

- **B-01 (CRITICAL, OPEN):** UrduSpeech HF README CC-BY-4.0 vs MDC CC-BY-NC-4.0 +
  no-redistribution + third-party broadcast audio. Written clarification from ASLP authors is
  required (which license governs the HF snapshot; whether CC-BY-NC/no-redistribution applies
  to derivatives; permission for derived clips/commercial use; broadcast rights basis;
  benchmark terms). Until a reply is filed under `dataset_build/licensing/snapshots/`, public
  redistribution of UrduSpeech-derived audio is blocked.
- **B-02 (HIGH, OPEN):** Common Voice MDC terms prohibit re-hosting/re-sharing/mirroring and
  speaker identification; derivative audio release is NO-GO for v1.0. Written Mozilla
  clarification is required for any Phase 2 derived release.
- **B-03 (HIGH, OPEN):** Azizkhan22 derivative chain inherits B-01; US-benchmark contamination
  rule applies. Do not ship Azizkhan-derived audio until B-01 is resolved.
- **Model/tool licenses (annotation tools, not training data):** WP-LIC notes Qwen2.5-3B-Instruct
  is non-commercial and must not be used (B-06); Llama is gated/conditional (B-07); the
  ≥3-model-family requirement for S-tier romanization must be satisfied with permissively
  licensed models. Final model list is in `{{MODEL_MANIFEST_URL}}`.
- Full evidence: `dataset_build/licensing/blockers.md`, `notes/`, `snapshots/`,
  `source_registry.json`, `ATTRIBUTION.md`. Upstream attribution and modification notices for
  this card: `attribution.md`.

---

## 4. Romanization and normalization conventions

**Status: frozen by WP-SPEC (`spec-v1.0`, schema `1.0.0`, normalizer `norm-v1.0`, 2026-12-20).**
The authority is `dataset_build/spec/normalization_spec.md` (with companion romanization/label
tier/split rules referenced there) and `dataset_build/spec/schema.json`. If this summary
conflicts with the frozen spec, the spec controls.

### 4.1 Three text stages — never mix them

| Stage | Field | Function | Purpose |
|---|---|---|---|
| N0 raw | `original_transcript` | none (verbatim, original script; Urdu NFC for Arabic-script sources) | provenance / audit |
| N1 release canonical | `romanized_transcript` | `normalize_raw()` + verifier repair or human edit | **final released Roman-Urdu training/eval label** |
| N2 evaluation normal form | `normalized_transcript` | `normalize_eval(romanized_transcript)` | WER/CER, dedup, `english_ratio`/`domain` |

`normalized_transcript == normalize_eval(romanized_transcript)` for every released row
(`normalizer_version=norm-v1.0`). `romanized_transcript` is the label; `normalized_transcript`
is **not** a second training label. Both functions are pure, deterministic, stdlib-only, and
idempotent.

### 4.2 N1 release canonical (`romanized_transcript`)

- **Script/case:** lowercase; printable ASCII only (`[a-z0-9' whitespace]`); no sentence
  punctuation. After the apostrophe/symbol normalization steps below, any remaining non-ASCII
  character, Arabic/Devanagari/Cyrillic/CJK character, or mixed-script token is hard-rejected
  in N1 (`non_ascii_script`).
- **Apostrophes:** curly/backtick apostrophes unified to ASCII `'`. Internal apostrophes are
  kept only in allowlisted English contractions/forms (`n't`, `'s`, `'re`, `'ve`, `'ll`, `'d`,
  `'m`, `ma'am`, `y'all`, `o'clock`); other apostrophes are removed (`ba'as` → `baas`). Legacy
  split contractions are restored (`it s` → `it's`, `i m` → `i'm`, `don t` → `don't`).
- **Non-speech markers:** bracketed tags `[...]` and listed parenthesized markers
  (`(laughter)`, `(music)`, `(inaudible)`, etc.) are deleted, not transcribed; flag
  `non_speech_marker`.
- **Numbers/decimals in N1:** number words are **not** converted to digits in N1. Decimal dots
  become the spoken form ` point ` (`1.5` → `1 point 5`); symbols `% & + $ ₹ ₨ @` expand to
  words (`percent`, `and`, `plus`, `dollar`, `rupaye`, `at`). No other punctuation/symbol
  survives: it becomes a space (hyphens split: `t-shirts` → `t shirts`, `e-mail` → `e mail`).
- **English islands:** kept in standard English spelling (lowercased), not transliterated and
  not translated. Romanization is **transliteration, not translation**.
- **What N1 does not do:** it does not stem, map spelling variants (`bohot`→`bohat` is N2),
  convert number words to digits, remove fillers (`um`, `uh` are verifier decisions flagged
  `filler_omitted`), or alter English islands.
- **Disfluencies, fillers, truncation:** handled per WP-SPEC; clips with unrecoverable
  truncation, degeneration, repetition/numeric loops, refusal/explanatory text, or non-ASCII
  target are dropped rather than guessed.

### 4.3 N2 evaluation normal form (`normalized_transcript`)

- Applies `normalize_raw()` first, then deletes apostrophes inside tokens (`it's` → `its`,
  `don't` → `dont`), canonicalizes number words/digits to decimal strings without separators
  (`pachees hazaar` → `25000`, `30 point 9` → `30.9`; documented limits include `do` → `2`,
  `saath` excluded, approximants stay words, multi-scale sums not summed), and applies a 1:1
  spelling-variant map (80 entries, e.g. `yeh→ye`, `bohot→bohat`, `nhi→nahi`, `thik→theek`).
- The variant map never merges meaning-changing pairs (`main`/`mein`, `hai`/`hain`,
  `ka`/`ke`/`ki`, `do`/`de`, `kaam`/`kam`, `or`/`aur`, `to`/`too`/`two`, `of`/`off`,
  `than`/`then`, `were`/`where`, etc.). Additions require attestation and a version bump.
- Output alphabet: `[a-z0-9. ]`. Report WER/CER with `norm-v1.0` and state that scores are not
  comparable across different normalizers or Romanization conventions.
- **Spelling consistency:** Roman Urdu has no single standard orthography. The release follows
  one fixed lexicon and decision rules; N1 preserves human spelling for G rows and canonical
  spelling for S repairs. N2 is symmetric on reference and hypothesis.

### 4.4 Script checks, QC metrics, `number_flags`, `english_ratio`, and `domain`

- **Script checks:** N1 hard-rejects any non-ASCII character/token; source transcripts are
  checked separately (`source_has_devanagari`, `source_has_latin_islands`; defective source is
  flagged `source_script_defect` but may still yield clean Roman-Urdu). Eval reports
  `latin_ratio`, `pure_latin_rate`, `any_arabic_rate`, `any_devanagari_rate`.
- **Text QC (computed on `normalize_eval(raw)` tokens):** short `<2` words, long `≥200` words,
  repetition loops, numeric loops, length-ratio outlier (`roman_tokens/source_words <0.5` or
  `>2.0`), non-speech markers, refusal/explanations, URL/handle, source-label repairs; recorded
  in `qc_flags` / `qc_status`. Release manifests keep only release-legal flags.
- **`number_flags` enum:** `ascii_digits`, `spelled_number`, `year_like`, `currency_like`,
  `percent_like`, `phone_like`, `decimal_like`, `time_like`, `ordinal_like`.
- **`english_ratio`:** English-tagged word tokens / all word tokens in `normalized_transcript`
  (digits/punctuation excluded). Loanwords on the WP-SPEC whitelist (e.g. `school`, `office`,
  `phone`, `doctor`, `video`) are tagged `loan` and **not** counted as English; English islands
  and English function/verb/adjective syntax are tagged `en`.
- **`domain` (mutually exclusive):**
  - `pure_urdu`: `english_ratio < 0.05` (no English island after loanword whitelist).
  - `code_switched`: `0.05 ≤ english_ratio < 0.50` Urdu-matrix; also `english_ratio ≥ 0.50`
    from non-US-EngPk sources (English-heavy code-switched).
  - `pakistani_english`: English-matrix, `english_ratio ≥ 0.50`, audited US-EngPk only.
- **Test strata:** `pure_urdu` (30%), `code_switched` (`english_ratio < 0.50`, 50%),
  `english_heavy_or_pakistani_english` (`english_ratio ≥ 0.50`, 20%).
- **No single-model authority:** no single romanizer is ground truth. The project's 0.8B
  Azizkhan-style romanizer is one weak voter among multiple candidates and cannot by itself
  produce an S-tier label.

---

## 5. Verification, calibration, and quality gates

### 5.1 Consensus-verified silver pipeline (tier S)

Planned pipeline (WP-ROM, WP-VER; pending execution):

1. Generate K = 4–5 romanization candidates from at least 3 distinct model families
   (`{{ROMANIZATION_MODEL_COUNT}}` candidates; `{{ROMANIZATION_MODEL_FAMILIES}}` families; see
   `{{MODEL_MANIFEST_URL}}`), using a strict transliterate-not-translate prompt, temperature 0,
   and recorded model/prompt/parameters. Qwen2.5-3B-Instruct is excluded (non-commercial);
   gated models (e.g. Llama, Gemma) are optional only if WP-LIC conditions are met.
2. Reject candidates with non-ASCII/non-Latin target, bad length ratios, repetition/numeric
   loops, truncation, refusals/explanations, or mangled English/numbers.
3. Compare candidates using normalized alignment and medoid/attested-token selection;
   back-transliterate consensus text to Urdu and compare with the source; use two ASR systems as
   cross-check features; apply targeted judge repair only to flagged spans.
4. Score confidence and calibrate on held-out Azizkhan clips plus 200–300 human-audited clips
   (planned calibration set: `{{CALIBRATION_CLIPS}}`). For S, `confidence` is a calibrated
   probability that the label is correct; for G, an Azizkhan source-audit reliability estimate
   (never clip-level gold); for H, 1.0 by convention. Confidence is **not** a human-verification
   flag.
5. Accept, repair, or drop according to thresholds frozen before evaluation. Target audit:
   300–500 stratified accepted silver clips, aiming for at most 5% normalized WER versus human
   references; if audit WER exceeds 8% or semantic error exceeds 2–3%, tighten thresholds,
   repair, or drop the affected source/stratum.
6. **US-EngPk path (if included):** no Roman-Urdu romanization. English-orthography audit only
   (script rules + LLM screen + 2-system ASR/LID + human English/orthography sample review;
   gates in `sources/urdu_speech_us_engpk/english_audit_plan.md`); separate `pakistani_english`
   domain and metric. Tier S.

### 5.2 Acceptance gates (all pending QA sign-off)

| Gate | Target | Status / final value |
|---|---|---|
| Public-release license gate | Only cleared sources; WP-LIC blockers B-01/B-02/B-03 resolved in writing | **BLOCKED** for UrduSpeech/Azizkhan; FLEURS cleared; CV excluded |
| Accepted core hours | At least 130 h; target 140 h (design 135–150 h) | Pending; `{{TOTAL_HOURS}}` |
| Pure Urdu hours | At least 45 h | Pending; `{{PURE_URDU_HOURS}}` |
| Code-switched hours | At least 70 h | Pending; `{{CODE_SWITCHED_HOURS}}` |
| Audio format and length | 100% accepted clips 16 kHz mono 16-bit FLAC and at most 28.0 s | Pending; `{{CHUNKED_CLIPS}}` chunked, `{{DROPPED_GT_28S}}` dropped |
| Degenerate / mixed-script labels | Zero accepted non-ASCII/non-Latin target, degeneration, truncation, or copied text | Pending QA |
| Silver audit | 300–500 clips; target ≤5% normalized WER; hard gate >8% WER or >2–3% semantic error triggers fix/drop | Pending; `{{SILVER_AUDIT_CLIPS}}` clips, `{{SILVER_AUDIT_WER}}` WER, `{{SILVER_AUDIT_SEMANTIC_ERROR}}` semantic error |
| G-tier sample audit | Sample audit of Azizkhan G labels; findings reported honestly (not double annotation) | Pending; `{{G_AUDIT_CLIPS}}` clips, `{{G_AUDIT_WER}}` WER |
| Cross-split overlap | Zero speaker-component overlap, zero exact/13-gram text overlap, zero audio-near-duplicate overlap | Pending; split freeze `{{SPLIT_FREEZE_SHA256}}` |
| Test composition | Target 360 clips (floor 300), per-clip 2.0–25.0 s, 1.70–2.10 h target (1.50–2.25 h envelope), ≥120 speaker components (target 150–160), ≤5 clips/speaker, ≤5% of test hours per speaker | Pending; `{{TEST_CLIPS}}` clips, `{{TEST_HOURS}}` h, `{{TEST_SPEAKERS}}` speakers |
| Test human verification | Every test clip human-reviewed (H) with 60-clip blinded IAA when ≥2 reviewers; or explicit `consensus_only_blocked` S snapshot | Pending; `{{TEST_HUMAN_VERIFICATION_STATUS}}`; `{{TEST_HUMAN_VERIFIED_CLIPS}}` verified; `{{TEST_RELEASE_STATUS}}` |
| Provenance completeness | Every row has source, revision, license, original transcript, attribution, and `release_eligible` gate | Pending QA |
| US-benchmark contamination | US-benchmark not used as external test while Azizkhan/US-benchmark-CS clips are included | Rule recorded; enforcement pending QA |

No benchmark result is reported here. Any future baseline must state the split freeze hash,
evaluation normalizer version (`norm-v1.0`), label tier of each evaluated split, and whether
test labels are H or consensus-only S. Do not compute naive clip-level confidence intervals on
speaker-skewed splits; use speaker-clustered bootstrap CIs or report none.

---

## 6. Deduplication and split methodology

Planned methodology (WP-AUDIO, WP-SPLIT; pending execution and QA verification):

1. **Exact text duplicates:** normalized transcript equality.
2. **Near-text duplicates:** 13-word shingles over normalized/phonetic text, MinHash/LSH
   candidate generation, then union-find components. Cross-source overlap is included; this is
   essential because Azizkhan is derived from UrduSpeech.
3. **Audio duplicates:** `audio_sha256`, `pcm_sha256`, Chromaprint-style fingerprints
   (`chromaprint:v1:`), and audio embeddings; near-duplicates are merged into an
   `audio_component_id`.
4. **Speaker and content graph:** speaker IDs are namespaced per source (e.g.
   `us_cs:SPEAKER_005`, `azizkhan:SPEAKER_005`, `fleurs:SPEAKER_0042`), with
   `original_speaker_id` retained. Speaker links form `speaker_component_id`; speaker + audio +
   text edges form `content_component_id` via union-find. Whole components lie in exactly one
   split.
5. **Whole-component splitting:** every `content_component_id` is assigned to one split,
   targeting approximately 95–96% train / ~2% dev / ~2% test by core hours while meeting domain,
   tier, source, and test constraints. No component may span splits.
6. **Leakage checks:** zero speaker-component, exact-text, 13-gram, and audio-near-duplicate
   overlap across train/dev/test, verified against the frozen split (`{{SPLIT_FREEZE_SHA256}}`).
7. **Test constraints (WP-TEST):** target 360 clips (floor 300), per-clip 2.0–25.0 s, target
   1.70–2.10 h (acceptance 1.50–2.25 h), ≥120 unique speaker components (target 150–160), ≤5
   clips/speaker, ≤5% of test hours per speaker (typical ≤2.5%). Sampling strata: 50%
   code-switched (`{{TEST_CS_CLIPS}}`), 30% pure Urdu (`{{TEST_PURE_URDU_CLIPS}}`), 20%
   English-heavy/Pakistani English (`{{TEST_ENGLISH_HEAVY_CLIPS}}`). Source quotas per
   `testset/plan.md`; no source may exceed 50% of accepted test clips.
8. **Upstream split handling:** Azizkhan original `validation` is diagnostic only and excluded
   from train/dev/test; Azizkhan test candidates come only from original `train` and become H
   after review. FLEURS official `test` is `external_test` (locked, eval-only). The US-CS
   1,000-clip test and existing `clean/` test splits are not automatically the v1.0 test set.
   Original upstream splits do not override component-based resplitting.
9. **Deduplication totals:** exact duplicates removed `{{DEDUP_EXACT_REMOVED}}`; near-text
   duplicates removed `{{DEDUP_NEAR_REMOVED}}`; audio near-duplicates removed
   `{{AUDIO_NEAR_DUP_REMOVED}}`. Final numbers come from the dedup/split report
   (`{{SPLIT_REPORT_PATH}}`), not from this template.

---

## 7. Intended use and out-of-scope use

### 7.1 Intended use

- Research and development of automatic speech recognition for Pakistani Roman-Urdu and
  Urdu-English code-switched speech, including fine-tuning and evaluation of models such as
  Whisper and Qwen3-ASR (subject to upstream license terms; see B-01).
- Research on Roman-Urdu romanization, code-switching, low-resource ASR, confidence estimation,
  and reproducible deduplication/splitting methodology.
- Reproducible baselines that report the exact split freeze, evaluation normalizer (`norm-v1.0`),
  and label tier (G/S/H) of each split.

### 7.2 Out of scope

- Any high-stakes or consequential decision-making (medical, legal, immigration, hiring,
  education, credit, housing, law enforcement, or benefits).
- Speaker identification, verification, diarization, profiling, demographic classification, or
  emotion/personality inference. Do not attempt to re-identify speakers.
- Voice cloning, impersonation, synthetic media, fraud, harassment, or surveillance.
- Safety-critical transcription or any use where ASR errors could cause harm without human
  review.
- Treating silver/consensus-verified test results as human-verified gold results, or claiming
  SOTA/benchmark superiority from this draft.
- English-only ASR evaluation or Pakistani English WER benchmarking (Pakistani English is
  limited/conditional; US-EngPk is English-orthography but separate and may be excluded),
  Arabic-script Urdu ASR (labels are Roman Urdu; original scripts are for provenance), or
  languages/dialects not represented.
- Training on the test split, tuning on locked FLEURS `external_test`, or redistributing source
  material under terms broader than its upstream license.
- Commercial use or public redistribution of UrduSpeech/Azizkhan-derived material while B-01 is
  open; commercial use of MDC Common Voice material; any use prohibited by MDC terms.

---

## 8. Known biases and limitations

- **Azizkhan domain/style skew:** G-tier labels come from a ~10 h derivative dataset built for a
  voice-controlled desktop-agent project, with a fixed spelling convention and English-heavy
  validation speakers (5 speakers, ~80% of val clips from one speaker). Its Roman-Urdu style
  and correction choices are not a neutral standard for all Pakistani Roman Urdu, and its share
  of the corpus is small. Original val is diagnostic only.
- **US-CS speaker/topic skew:** The largest planned source is UrduSpeech US-CS, drawn from
  YouTube and PTV media content across 12 categories (comedy, drama, film, food, interviews,
  news, podcasts, poetry, prose, roadside interviews, vlogs, reviews). Media-trained speakers,
  overseas Pakistanis, and specific topics are over-represented relative to everyday
  conversation and regional/rural speech. Source-reported speaker counts are estimates, not
  independent demographic verification. The local manifest's test split overlaps train texts
  and 13-grams, so it is not an independent test.
- **FLEURS is read speech:** FLEURS `ur_pk` is a small (~2.8 h target) read-speech corpus based
  on translated FLoRes sentences, with speakers disjoint from its dev/test. Its style, sentence
  structure, and acoustic conditions differ from spontaneous code-switched media speech; it is
  not representative of conversational Pakistani Urdu. It is the only currently cleared source.
- **Common Voice (if included in a future version):** v28 Urdu is multi-accent,
  crowd-contributed read speech from a global contributor base, not necessarily Pakistani;
  speaker/accent metadata is self-reported or incomplete, and domain/style differs from
  conversational speech. It is excluded from v1.0 and would require written clearance (B-02).
- **Limited Pakistani English:** US-EngPk is conditional and on hold; transcripts are English
  orthography (not Roman Urdu), candidate pool ~4.657 h / 425 speakers, expected ~4.3–4.7 h if
  license + audit gates pass, otherwise 0 h. Azizkhan contributes only small US-Std/US-EngPk
  subsets. The 20% English-heavy test stratum is a stress test, not evidence of broad Pakistani
  English coverage; it must be described as English-heavy/PE, not monolingual English only.
- **Source-label ceiling:** S-tier consensus cannot fix errors already in Urdu-script source
  transcripts. Named entities, numbers, English spelling, disfluencies, and noisy or overlapping
  speech are likely residual error sources. Silver audit results are pending. US-EngPk upstream
  labels are LLM-generated with manual validation, not human-verified gold.
- **Demographic and regional imbalance:** Speaker metadata is limited and not uniformly
  available; regional accents (e.g., Punjabi, Pashto, Sindhi, Balochi, Muhajir-influenced Urdu),
  gender, age, education, and urban/rural representation are not balanced by design. Some
  upstream demographic labels may be estimated or model-generated. No demographic fairness claim
  is made.
- **Text-convention bias:** WER is sensitive to Romanization conventions and the evaluation
  normalizer. `norm-v1.0` includes a spelling-variant map and number canonicalization; scores
  are not comparable across normalizers or other Roman-Urdu spellings. Always report the
  convention and normalizer.
- **Tier and source imbalance:** G (~10 h target), S (majority), and H (pending) are unevenly
  distributed; test composition constraints do not make train representative. Per-domain or
  per-accent conclusions from overall scores are unreliable; use speaker-aware uncertainty.
- **Licensing/provenance limitations (critical):** B-01 blocks public release of the core
  (UrduSpeech + Azizkhan); B-02 excludes Common Voice audio; B-03 flags benchmark contamination.
  A FLEURS-only cleared release is ~2.8 h, far below the 135–150 h target.

---

## 9. PII and safety warning

**This dataset contains human speech and may contain personally identifiable or sensitive
information.** Audio is derived from public media/archival content, crowd-contributed
recordings, and read-speech corpora; transcripts are intended to match spoken content and are
not redacted for PII. Audio or text may include names, phone numbers, addresses, workplaces,
schools, account handles, brands, third-party voices, background conversations, or other
identifying details. Speakers may include minors or vulnerable people; no age verification is
performed.

- Do **not** attempt to identify, contact, locate, dox, or profile any speaker.
- Do **not** use the dataset for surveillance, biometric identification, voice cloning,
  impersonation, or any high-stakes decision-making.
- Treat source-provided "no personal identifiers" statements as upstream claims, not guarantees.
- To report suspected PII, a privacy issue, or a takedown request, contact `{{CONTACT_EMAIL}}`.
  Requests will be reviewed and coordinated with upstream maintainers where applicable; removal
  from this release does not remove copies held by others.

---

## 10. Schema, Croissant metadata, and release files

### 10.1 Per-clip fields (canonical release manifest subset)

The frozen canonical schema is `dataset_build/spec/schema.json` (63 properties, schema
`1.0.0`, `spec-v1.0`); the per-clip release manifest schema is
`dataset_build/release/manifest_schema.json` (39 required fields, schema `1.0.0`). The table
below lists the release-manifest required fields plus key optional spec fields
(`romanization_source`, `speaker_component_id`, `audio_component_id`); other optional spec
fields (e.g. `source_url`, `source_clip_id`, `source_row_index`, `access_date`, `ingest_run_id`,
`license_evidence`, `source_reference_transcript`, `verification`, `split_version`,
`split_freeze_sha256`, `script_check`, `qc_status`, `release_eligible`) are defined in the
schema and release plan.

| Field | Type | Description |
|---|---|---|
| `clip_id` | string | Globally unique immutable clip ID: `<prefix>_` + first 16 hex of `pcm_sha256` (prefixes `azizkhan`, `us_cs`, `us_std`, `us_engpk`, `fleurs`, `cv`); survives FLAC re-encoding. |
| `source_dataset` | string enum | Canonical ID: `Azizkhan22/roman-urdu-cs-asr`, `UrduSpeech/US-CS`, `UrduSpeech/US-Std`, `UrduSpeech/US-EngPk`, `google/fleurs_ur_pk`, `mozilla/common_voice_ur` (last one not in v1.0). |
| `source_revision` | string | Pinned upstream revision (HF commit SHA or upstream release tag). |
| `source_file` | string | POSIX path of the original source audio file relative to the source root. |
| `source_license` | string | SPDX ID declared by upstream (`CC-BY-4.0` for Azizkhan22/UrduSpeech/FLEURS; `CC0-1.0` for Common Voice). Release eligibility is separately gated by WP-LIC blockers B-01/B-02/B-03. |
| `source_split` | string | Original upstream split label, provenance only. |
| `license_attribution` | string | Exact per-clip attribution string from WP-LIC `ATTRIBUTION.md`/`source_registry.json`. |
| `original_transcript` | string | Source transcript verbatim in its original script (Urdu NFC for Arabic-script sources). |
| `original_script` | enum | `arabic` (Urdu script, may include Latin English islands), `roman` (Roman Urdu, e.g. Azizkhan), or `mixed` (substantial Latin content inside Arabic-script transcript). |
| `romanized_transcript` | string | **Final released N1 Roman-Urdu label** (training/eval target): lowercase ASCII letters/digits, single spaces, ASCII apostrophes only in allowlisted English forms, no sentence punctuation. |
| `normalized_transcript` | string | **N2 evaluation normal form** `normalize_eval(romanized_transcript)` (`norm-v1.0`): apostrophes removed, number words/digits canonicalized, 1:1 spelling-variant map applied; used for WER/CER, dedup, `english_ratio`/`domain`. |
| `label_tier` | enum | `G`, `S`, or `H`; `P` is not permitted in v1.0 release manifests. |
| `human_verified` | boolean | `true` iff a bilingual human listened to the clip and approved the released label (tier H only); `false` for G and S, including audited S clips. |
| `reviewer_id` | string or null | Salted-hash reviewer pseudonym; required non-null when `human_verified=true`; may be non-null for audited S clips; no raw reviewer IDs are published. |
| `romanization_source` | enum | `human_original` (G), `model_selected` (S medoid, no repair), `model_repaired` (S with targeted repair), `human_verified_edit` (H). |
| `romanization_models` | array | Models/algorithms that produced or verified the label: empty for G; for S, ≥3 `role=candidate` entries spanning ≥3 distinct model families plus optional consensus/judge/back-transliteration/ASR entries; H keeps pipeline records. |
| `confidence` | float | S: calibrated probability the released label is correct. G: Azizkhan source-audit reliability estimate (constant per audit wave; never clip-level gold). H: 1.0 by convention. Dropped rows: 0.0. |
| `confidence_features` | object / JSON | Fixed-schema features behind confidence (12 keys always present; non-applicable keys null). |
| `audio_sha256` | string | SHA-256 of the exact released FLAC byte stream. |
| `pcm_sha256` | string | SHA-256 of decoded canonical PCM (16 kHz mono signed 16-bit little-endian); encoder-independent identity. |
| `audio_fingerprint` | string or null | `chromaprint:v1:` + base64url of raw fpcalc bytes; null only when clip <2.0 s or fingerprinting failed (`fingerprint_missing`). |
| `duration_sec` | float | Released clip duration; hard cap 28.0 s (test clips 2.0–25.0 s). |
| `sample_rate` | integer | 16000 Hz for all accepted clips. |
| `channels` / `bits_per_sample` / `audio_format` / `audio_encoding` | constants | `1` mono / `16` / `flac` / signed 16-bit little-endian PCM. |
| `speaker_id` | string | Namespaced speaker pseudonym, e.g. `us_cs:SPEAKER_005`; whole component in one split. |
| `original_speaker_id` | string | Upstream speaker identifier (or null + `speaker_unknown` if none). |
| `speaker_component_id` | string | Union-find speaker component linking same-speaker clips across ID variants/sources (voice-embedding verified). |
| `content_component_id` | string | Union-find component over speaker + audio + text edges; split-assignment unit; whole component in one split. |
| `audio_component_id` | string | Union-find audio near-duplicate component (subset of content component). |
| `split` | enum | `train`, `dev`, `test`, or `external_test` (locked FLEURS official test; eval-only, excluded from core totals). |
| `domain` | enum | `code_switched`, `pure_urdu`, or `pakistani_english` per WP-SPEC classifier (`english_ratio` thresholds 0.05/0.50; loanword whitelist not counted as English). |
| `english_ratio` | float | English-tagged word tokens / all word tokens in `normalized_transcript`. |
| `number_flags` | array of enum | `ascii_digits`, `spelled_number`, `year_like`, `currency_like`, `percent_like`, `phone_like`, `decimal_like`, `time_like`, `ordinal_like`. |
| `qc_flags` | array of strings | Controlled QC/processing flags; release manifests keep only release-legal flags (e.g. `chunked_from_long`, `silence_trimmed`, `source_label_repaired`, `human_audit_sample`, `human_audit_passed`, `fleurs_locked_test`, `azizkhan_original_val`). |
| `parquet_shard`, `wds_shard`, `wds_key` | strings | Release-manifest locators for Parquet and WebDataset copies of the clip. |

The release manifest also includes `schema_version` (`1.0.0`) and `release_version`; the spec
schema records `normalizer_version` (`norm-v1.0`). Audio is stored once in Parquet
(`audio.bytes`) and once in WebDataset (`.flac`), plus JSONL manifests. Exact types/constraints
are frozen in `spec/schema.json` and `release/manifest_schema.json`; `croissant.json` is the
machine-readable template.

### 10.2 Expected release artifacts (per `release/plan.md`; final packaging pending WP-INT)

- Root: `README.md` (this card), `DATASHEET.md`/`datasheet.md`, `ATTRIBUTION.md`/`NOTICE.md`,
  `LICENSE`, `CITATION.cff`, `CHANGELOG.md`, `croissant.json`, `licenses/` (CC-BY-4.0 text,
  CC0-1.0 text, source registry snapshot).
- Data: `data/parquet/{train,dev,test,external_test}-*.parquet`,
  `data/wds/{train,dev,test,external_test}-*.tar`,
  `manifests/clips.{train,dev,test,external_test}.jsonl`, `manifests/schema/manifest_schema.json`.
- Freeze/integrity: `splits/split_manifest.json`, `splits/split_freeze.sha256`,
  `splits/split_report.md`, `splits/split_assignments.parquet`, `splits/components.parquet`,
  `checksums/SHA256SUMS`, `checksums/file_sizes.json`, `stats/dataset_stats.json`,
  `stats/build_info.json`.
- Placeholders filled from: `{{QA_REPORT_PATH}}`, `{{SPLIT_REPORT_PATH}}`,
  `{{SPLIT_FREEZE_SHA256}}`, `{{MANIFEST_SHA256}}`, `{{CHECKSUM_MANIFEST_SHA256}}`,
  `{{LICENSE_FILE_SHA256}}`.

---

## 11. Open blockers and release checklist

- [x] Draft dataset card, datasheet, Croissant template, and attribution notice created
  (2026-12-20; documentation only).
- [x] WP-LIC verification: pinned revisions, license snapshots, blockers B-01…B-10
  (`dataset_build/licensing/`).
- [x] WP-SPEC freeze: `spec-v1.0`, schema `1.0.0`, normalizer `norm-v1.0`
  (`dataset_build/spec/`).
- [ ] **WP-LIC / project lead — B-01 (CRITICAL):** obtain written clarification from ASLP
  authors on UrduSpeech license, redistribution, commercial use, broadcast rights, and
  benchmark terms; file reply under `licensing/snapshots/`; decide cleared-only vs research-only
  vs annotations-only vs new data. **Public release blocked until closed.**
- [ ] **WP-LIC — B-02/B-03:** keep Common Voice out of v1.0; confirm no CV audio/rows; enforce
  US-benchmark contamination rule; verify model/tool license compliance for the final
  romanization voter set.
- [ ] **Ingest:** resume UrduSpeech US-CS, ingest US-Std, complete US-EngPk English audit
  (`audit_us_engpk.py`), ingest FLEURS train/validation; keep FLEURS official test locked.
- [ ] **Audio QC:** verify 16 kHz mono 16-bit FLAC, hard cap 28.0 s, trimming, rejection of
  corrupt/clipped/noise-only audio.
- [ ] **Romanization/consensus:** run K candidates from ≥3 model families, verify no
  non-ASCII/degenerate/truncated output, calibrate confidence (`{{CALIBRATION_CLIPS}}`), audit
  `{{SILVER_AUDIT_CLIPS}}` silver clips against `{{SILVER_AUDIT_WER}}` /
  `{{SILVER_AUDIT_SEMANTIC_ERROR}}` gates, and audit a sample of G labels
  (`{{G_AUDIT_CLIPS}}`, `{{G_AUDIT_WER}}`).
- [ ] **Dedup/splits:** resolve Azizkhan-UrduSpeech overlap, run union-find components, verify
  zero speaker-component/13-gram/audio-near-duplicate overlap, freeze split
  (`{{SPLIT_FREEZE_SHA256}}`).
- [ ] **Test set:** meet WP-TEST quotas; complete human review (`{{TEST_HUMAN_VERIFIED_CLIPS}}` /
  `{{TEST_CLIPS}}`, status `{{TEST_HUMAN_VERIFICATION_STATUS}}`, label tier
  `{{TEST_LABEL_TIER}}`, release status `{{TEST_RELEASE_STATUS}}`, 60-clip blinded IAA if ≥2
  reviewers) **or** release explicitly as `consensus_only_blocked` S snapshot with blocker open.
- [ ] **Packaging:** produce Parquet/WDS/JSONL, checksums (`{{CHECKSUM_MANIFEST_SHA256}}`,
  `{{MANIFEST_SHA256}}`), license/NOTICE files, and resolve every placeholder in this card,
  `datasheet.md`, `attribution.md`, and `croissant.json`; replace internal WP-* codes with
  public maintainer wording where appropriate.
- [ ] **QA sign-off:** `{{QA_REPORT_PATH}}` and `{{SPLIT_REPORT_PATH}}` approved; release notes
  state final counts, tiers, license status, and remaining limitations without hype.

---

## 12. Citation and contact

- **Citation (placeholder):** `{{CITATION}}`
- **Dataset URL (placeholder):** `{{DATASET_URL}}`
- **Creator/maintainer (placeholder):** `{{CREATOR_ORGANIZATION}}`
- **Contact (placeholder):** `{{CONTACT_EMAIL}}`
- **Upstream citations:** see `attribution.md` for UrduSpeech (Haq et al., 2026,
  arXiv:2605.17846), FLEURS (Conneau et al., 2022, arXiv:2205.12446), Azizkhan22, and Common
  Voice (Ardila et al., LREC 2020). Cite upstream sources directly as required by their
  licenses.

---

## 13. Placeholder register

All tokens use the form `{{UPPER_SNAKE_CASE}}`. None are real values yet. Before release, each
must be replaced from the frozen manifest, QA report, license registry, or release metadata;
`croissant.json` must also be updated and validated.

| Group | Placeholder | Meaning / source of truth |
|---|---|---|
| Release metadata | `{{RELEASE_DATE}}` | Final release date (ISO 8601). |
| Release metadata | `{{DATE_CREATED}}` | Dataset creation date for Croissant metadata. |
| Release metadata | `{{DATE_MODIFIED}}` | Last modified date for Croissant metadata. |
| Release metadata | `{{DATASET_URL}}` | Public landing page for the release. |
| Release metadata | `{{DATASET_BASE_URL}}` | Base URL for release files. |
| Release metadata | `{{CITATION}}` | Final citation text/BibTeX. |
| Release metadata | `{{CONTACT_EMAIL}}` | Maintainer/privacy/takedown contact. |
| Release metadata | `{{CREATOR_ORGANIZATION}}` | Creator/maintainer name for citation and notices. |
| Counts | `{{TOTAL_HOURS}}` | Final accepted core hours (train+dev+test) after dedup. |
| Counts | `{{TOTAL_CLIPS}}` | Final accepted core clips. |
| Counts | `{{TOTAL_SPEAKERS}}` | Final distinct speaker count in core. |
| Counts | `{{TRAIN_CLIPS}}`, `{{TRAIN_HOURS}}`, `{{TRAIN_SPEAKERS}}` | Final train split counts. |
| Counts | `{{DEV_CLIPS}}`, `{{DEV_HOURS}}`, `{{DEV_SPEAKERS}}` | Final dev split counts. |
| Counts | `{{TEST_CLIPS}}`, `{{TEST_HOURS}}`, `{{TEST_SPEAKERS}}` | Final test split counts. |
| Counts | `{{EXTERNAL_TEST_CLIPS}}`, `{{EXTERNAL_TEST_HOURS}}` | Locked FLEURS `external_test` counts (excluded from core totals). |
| Counts | `{{G_HOURS}}`, `{{S_HOURS}}`, `{{H_HOURS}}` | Final core hours by label tier (P = 0 in v1.0). |
| Counts | `{{CODE_SWITCHED_HOURS}}`, `{{CODE_SWITCHED_CLIPS}}` | Final code-switched totals. |
| Counts | `{{PURE_URDU_HOURS}}`, `{{PURE_URDU_CLIPS}}` | Final pure Urdu totals. |
| Counts | `{{PAKISTANI_ENGLISH_HOURS}}`, `{{PAKISTANI_ENGLISH_CLIPS}}` | Final Pakistani English totals (0 if US-EngPk excluded). |
| Counts | `{{TEST_CS_CLIPS}}`, `{{TEST_PURE_URDU_CLIPS}}`, `{{TEST_ENGLISH_HEAVY_CLIPS}}` | Final test sampling strata counts. |
| Sources | `{{AZIZKHAN_HOURS}}`, `{{US_CS_HOURS}}`, `{{US_STD_HOURS}}`, `{{US_ENGPK_HOURS}}`, `{{FLEURS_HOURS}}` | Final accepted core hours per source after dedup (0 for excluded US-EngPk; CV = 0 in v1.0). |
| Test/human review | `{{TEST_HUMAN_VERIFICATION_STATUS}}` | Final status: pending, partial, completed, or not completed (consensus-only release). |
| Test/human review | `{{TEST_HUMAN_VERIFIED_CLIPS}}` | Number of test clips that completed human review. |
| Test/human review | `{{TEST_HUMAN_VERIFICATION_DATE}}` | Date of last human-verification update/sign-off. |
| Test/human review | `{{TEST_LABEL_TIER}}` | Final test tier: `H` if human-verified (`human_verified_360`/`human_verified_300_floor`), otherwise `S` for `consensus_only_blocked`; G is not a test tier. |
| Test/human review | `{{TEST_RELEASE_STATUS}}` | Final WP-TEST release status: `human_verified_360`, `human_verified_300_floor`, or `consensus_only_blocked`. |
| Test/human review | `{{TEST_REVIEWERS}}` | Number/description of qualified human test reviewers (≥2 for full IAA; 1 = single-human H; 0 = no H). |
| Test/human review | `{{HUMAN_REVIEW_PROTOCOL_REF}}` | Reference to frozen human review protocol / review-kit version. |
| Test/human review | `{{HUMAN_REVIEW_PLATFORM}}` | Tool/platform used for human review. |
| Test/human review | `{{REVIEWER_COMPENSATION}}` | Reviewer compensation statement. |
| Test/human review | `{{ANNOTATOR_DEMOGRAPHICS}}` | Available reviewer demographics (or "not collected"). |
| Audit/calibration | `{{SILVER_AUDIT_CLIPS}}` | Number of silver clips in the stratified human audit. |
| Audit/calibration | `{{SILVER_AUDIT_WER}}` | Audit normalized WER vs human references. |
| Audit/calibration | `{{SILVER_AUDIT_SEMANTIC_ERROR}}` | Audit semantic error rate. |
| Audit/calibration | `{{G_AUDIT_CLIPS}}` | Number of G clips in sample audit. |
| Audit/calibration | `{{G_AUDIT_WER}}` | G sample audit normalized WER. |
| Audit/calibration | `{{CALIBRATION_CLIPS}}` | Number of human-audited calibration clips. |
| Pipeline | `{{ROMANIZATION_MODEL_COUNT}}` | Number of enabled candidate romanization models (K). |
| Pipeline | `{{ROMANIZATION_MODEL_FAMILIES}}` | Number of distinct enabled model families (≥3 required). |
| Pipeline | `{{MODEL_MANIFEST_URL}}` | URL/path to the model/prompt/parameter manifest. |
| Dedup/QC | `{{DEDUP_EXACT_REMOVED}}` | Exact duplicate clips removed. |
| Dedup/QC | `{{DEDUP_NEAR_REMOVED}}` | Near-text duplicate clips removed. |
| Dedup/QC | `{{AUDIO_NEAR_DUP_REMOVED}}` | Audio near-duplicate clips removed. |
| Dedup/QC | `{{CHUNKED_CLIPS}}` | Clips chunked to satisfy the 28.0 s cap. |
| Dedup/QC | `{{DROPPED_GT_28S}}` | Clips dropped because they exceeded 28.0 s and could not be safely chunked. |
| Artifacts | `{{QA_REPORT_PATH}}` | Path/URL of QA/audit report. |
| Artifacts | `{{SPLIT_REPORT_PATH}}` | Path/URL of dedup/split report. |
| Artifacts | `{{SPLIT_FREEZE_SHA256}}` | SHA-256 of frozen split assignment/manifest. |
| Artifacts | `{{MANIFEST_SHA256}}` | SHA-256 of manifest bundle. |
| Artifacts | `{{CHECKSUM_MANIFEST_SHA256}}` | SHA-256 of checksum manifest. |
| Artifacts | `{{LICENSE_FILE_SHA256}}` | SHA-256 of release LICENSE file. |
| Datasheet | `{{FUNDING_STATEMENT}}` | Funding/support statement (or "none"). |
| Datasheet | `{{ETHICS_REVIEW_STATUS}}` | Ethics/IRB review status (secondary-data review). |
| Datasheet | `{{CODE_REPOSITORY_URL}}` | Code/processing repository URL (if released). |

---

*Draft prepared 2026-12-20 for the Pakistani Roman-Urdu ASR dataset build. This document is
honest about what is not yet done: public release of the core is on hold under WP-LIC B-01;
silver labels are consensus-verified, not human-verified; the test set is not human-verified;
no SOTA or gold-standard claim is made.*
