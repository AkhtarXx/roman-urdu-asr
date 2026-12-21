# Label Tiers — Exact Definitions and Allowed Claims (`spec-v1.0`)

Status: **frozen 2026-12-20**. Four tiers: **G, S, H, P**. Only **G, S, H** may appear in a v1.0 release
manifest; **P** exists for v1.1 experiments only. `label_tier` in `schema.json` is the single source of truth;
`human_verified` is `true` **only** for H.

## 1. Definitions

### G — Human-origin Roman gold (Azizkhan22/roman-urdu-cs-asr)

- **Origin:** Roman-Urdu transcripts written by humans (Azizkhan22/roman-urdu-cs-asr, CC-BY-4.0,
  ~10.2 h train + 0.43 h validation; 4,596 train clips in local `qwen_train_combined.jsonl`, plus 130
  validation clips in the Azizkhan parquet on Colab). Audio + source Urdu transcripts are UrduSpeech
  re-transcriptions.
- **Verification status:** **audited sample**, not double-annotated and not clip-by-clip listened to in v1.0.
  `human_verified=false`; `romanization_models=[]`; `romanization_source="human_original"`;
  `confidence_features.n_candidates=0`, `n_model_families=0`; `confidence` = Azizkhan source-audit reliability
  estimate (constant per audit wave), **not** a per-clip accuracy.
- **Processing allowed:** formatting only — `normalize_raw` (lowercase, punctuation removal, apostrophe and
  split-contraction handling, non-speech markers, number/symbol rules), audio transcode/trim/chunk, QC gates.
  No stylistic or semantic rewriting. G rows may differ from S rows in number style (`2 3 baje`, `30 rupaye`,
  `derh sau`, `ek lakh sixty eight thousand five hundred` are valid human style); N2 makes scoring invariant.
- **Source dataset:** only `Azizkhan22/roman-urdu-cs-asr`; every Azizkhan clip is G (schema rule R6).
- **Release rules:** stored **once** (no 2× copies; oversampling at training time only); split `train` or `dev`
  only — **never `test`**; original Azizkhan `validation` (130 clips, 5 speakers) is a **diagnostic slice only**
  (`qc_flags` includes `azizkhan_original_val`), never the primary test set.
- **Known quality issues (must be flagged, not hidden):** human transcripts can still contain errors (the
  dataset card acknowledges unflagged clips may contain errors; its round-2 check used its own models).
  Local scan finds a degenerate repetition clip (`…SPEAKER_0126_VLOGS_002543`: `nahi × 8`) and a counting loop
  (`…FILM_SPEAKER_025_FILM_0233`: `2 3 … 12`, same audio/transcript as US-CS `SPEAKER_0219_FILM_002802.wav`
  under a different ID), which are dropped by QC even though G. The Azizkhan card states clips are "< 30 s";
  the v1.0 **28.0 s hard cap still applies**, so 28–30 s Azizkhan clips are chunked or dropped on Colab.
- **Allowed claims:** "human-origin Roman-Urdu transcript labels (Azizkhan22/roman-urdu-cs-asr), audited on a
  stratified sample of N clips (audit error rate X%)"; "G-tier training/dev labels".
- **Forbidden claims:** "human-verified", "gold-standard test", "double-annotated", "clip-level human-checked",
  "ground truth with per-clip accuracy".

### S — Consensus-verified silver

- **Origin:** new Roman-Urdu annotations derived from Urdu-script source transcripts (US-CS, US-Std, US-EngPk,
  FLEURS ur_pk; Common Voice only in Phase 2) by **K = 4–5 romanization candidates from ≥ 3 distinct model
  families** (the existing 0.8B romanizer is one weak voter, never authority), plus:
  1. strict transliterate-not-translate prompts, temperature 0, recorded model/prompt/params;
  2. candidate comparison by normalized alignment and medoid/attested tokens;
  3. back-transliteration of the consensus to Urdu compared with the source transcript;
  4. ASR cross-check with 2 systems as a feature;
  5. targeted LLM-judge repair on flagged spans only (recorded in `confidence_features.judge_repair_spans`);
  6. calibrated confidence (calibrated on held-out Azizkhan + 200–300 human-audited clips) and frozen
     accept/repair/drop thresholds.
- **Required metadata:** `human_verified=false`; `romanization_models` has ≥ 3 `role="candidate"` entries from
  ≥ 3 `model_family` values plus `consensus_medoid` and optional `llm_judge_repair` /
  `backtransliteration` / `asr_crosscheck` entries; `confidence_features.calibration_version` non-null;
  `confidence` = calibrated probability; `reviewer_id=null` (or `rev_<12hex>` when the clip was in the human
  audit sample, with `qc_flags` `human_audit_sample`).
- **Hard rejects (any one → drop/repair, never accept):** non-Latin or mixed script, degenerate repetition,
  numeric loop, truncation/length-ratio outlier, refusal/explanation text, non-speech markers transcribed as
  words, mangled English islands or numbers, copied text (exact/13-gram duplicate across splits).
- **Quality target:** stratified human audit of 300–500 accepted silver clips (train, S only): aim
  ≤ 5% normalized WER vs human; hard gate > 8% WER or > 2–3% semantic error → tighten thresholds/repair/drop
  source. Consensus cannot fix errors already in the Urdu source transcript; audit source-label quality
  separately and flag `source_label_quality_flag`.
- **Allowed claims:** "consensus-verified silver labels (K=4–5 candidates, ≥3 model families, automated
  consensus + calibration; sampled human audit n=300–500, normalized WER X%)".
- **Forbidden claims:** "human-labeled", "human-verified", "gold", "ground truth"; calling a single
  0.8B-romanizer output silver or gold; presenting S test results as human-verified.

### H — Human-verified test

- **Origin:** test clips where a qualified bilingual human **listened to the audio** and explicitly
  accepted/corrected the Roman-Urdu transcript clip-by-clip. Target **360 clips** (floor **300**; 1.50–2.25 h,
  target 1.70–2.10 h), strata 50% code-switched / 30% pure Urdu / 20% English-heavy (target counts 180/108/72;
  floors 150/90/60). Review performed in the WP-TEST review kit; `normalized_transcript` computed with the
  pinned `norm-v1.0` normalizer.
- **Required metadata:** `label_tier="H"`, `human_verified=true`, `reviewer_id` non-null (`rev_<12hex>`),
  `split="test"`; review record (`verification.method` = `clip_review` or `double_review`, date, round,
  edits, adjudication; `confidence=1.0` by convention; `confidence_features` retains pipeline features).
  Double review + adjudication for the pre-registered IAA subset (60 clips) when ≥ 2 reviewers exist.
- **Allowed claims:**
  - `review_status=single_human_verified`: "human-verified test transcript (single bilingual reviewer;
    X% double-reviewed with adjudication; human IAA reported on the double-reviewed subset)".
  - `review_status=double_human_adjudicated`: "double-reviewed, adjudicated human-verified test transcript".
- **Forbidden claims:** calling H clips "gold" without stating single-reviewer status when no double review
  exists; reporting LLM–human agreement as inter-annotator agreement (IAA is human–human only).
- **No-human fallback (blocker):** if no bilingual human is available, the test set stays tier **S**,
  `human_verified=false`, `split="test"` only with `qc_flags` containing `consensus_only_test_blocker_open`,
  `review_status=consensus_only_blocked`, and the release is explicitly labeled **"consensus-verified test"**
  with the blocker open. It is never called H or human-verified.
- **H only in `split="test"`** (schema rule R1); test contains no G and no P.

### P — Pseudo-labels (not in v1.0)

- **Definition:** any model-produced transcript used as a training target **without** consensus verification
  and **without** human verification (e.g., self-training / teacher-ASR outputs, single-model outputs,
  synthetic labels). `human_verified=false`, `qc_status="experimental"`, `release_eligible=false`.
- **Rules:** never mixed into G/S/H; never counted in accepted hours; never released in v1.0; no "silver" or
  "gold" wording. v1.1 self-training experiments may use P only as a separate, clearly labeled experimental
  slice, and must report it separately.
- **Allowed claim:** "pseudo-labels for v1.1 self-training experiments only (not human- or
  consensus-verified)". **Forbidden:** any claim of silver/gold/human verification; inclusion in v1.0 release.

## 2. Claims matrix

| | G | S | H | P |
|---|---|---|---|---|
| Origin | human-written (Azizkhan) | model consensus + automated verification + calibration | human listened and approved clip | model output only |
| `human_verified` | false | false | **true** | false |
| `reviewer_id` | null (or audit hash) | null (or audit hash) | required `rev_<12hex>` | null |
| `romanization_models` | `[]` | ≥3 candidates, ≥3 families + medoid | pipeline records retained | any / single model |
| `confidence` | audit reliability estimate | calibrated probability | 1.0 by convention | n/a |
| Release v1.0 | yes (train/dev) | yes (train/dev; test only as blocked fallback) | yes (test only) | **no** |
| Human listening per clip | no (sample audit) | no (sample audit 300–500) | **yes** | no |
| Double annotation | no | no | IAA subset only | no |
| Allowed label | "human-origin (audited sample)" | "consensus-verified silver" | "human-verified test" | "pseudo-label (experimental)" |
| Never say | "human-verified", "gold test" | "human-labeled", "gold", "human-verified" | "gold" without review status; "IAA" from LLM agreement | "silver", "gold", "human-verified" |

## 3. Tier transitions and precedence

- **G → H:** only by clip-level human listening in the review kit; the clip becomes H and must satisfy all H
  rules (`split="test"`). G is never placed in test without that review.
- **S → H:** only by clip-level human review; reviewer edits become `romanized_transcript`
  (`romanization_source="human_verified_edit"`), pipeline provenance retained.
- **S → G:** impossible (G is Azizkhan human-origin only).
- **Any → dropped:** audit finds semantic error, script/degeneration issue, license block, or duplicate;
  the clip leaves accepted hours and the split assignment is re-frozen.
- **Any → P:** never demote into release; P is a separate experimental pool.
- **Precedence when a clip has multiple sources of truth:** human-verified H > G human-origin > S consensus.
- **Source-level decisions:** no-license corpora (`csalt-voice`, `shunyalabs`) and IndicVoices core are never
  ingested; US-EngPk is included only after the WP-ENG English-orthography audit passes and WP-LIC clears it
  (otherwise 0 h); FLEURS official test is locked in `external_test` as tier S (never trained on, never counted
  in core hours); Common Voice is Phase 2 only.
- **Licensing gate (WP-LIC):** tier labels describe label provenance only; release eligibility additionally
  requires the WP-LIC redistribution verdict (currently UrduSpeech/Azizkhan are on hold pending upstream
  clarification — see `licensing/source_registry.json`). A G/S/H clip that is not license-cleared stays
  internal and is not published.

## 4. Reporting rules

- Report hours/clips by tier and split separately: G (train/dev), S (train/dev), H (test); `external_test`
  separately; P never in v1.0 statistics.
- Silver-audit results are reported as "audit of accepted S-tier train clips (n=…, stratified, normalized WER
  vs human)" and never as test accuracy or IAA.
- IAA (human–human) is reported only for double-reviewed H clips; LLM–judge agreement with humans is reported
  separately as "LLM–human agreement" and is not IAA.
- Every benchmark table states the reference tier: `H` = human-verified test; `S (blocked)` = consensus-only
  test; `G diagnostic` = Azizkhan original validation (130 clips).
