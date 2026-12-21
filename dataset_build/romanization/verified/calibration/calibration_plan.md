> **Location note (WP-VER).** This is a copy of the canonical calibration plan at
> `dataset_build/calibration/calibration_plan.md` (WP-VER owns both `romanization/verified/` and
> `calibration/`). Edit the canonical file in `dataset_build/calibration/` and keep this copy in sync.

---
# WP-VER — Confidence Calibration and Threshold Plan

Owner: **WP-VER** (`dataset_build/calibration/`; scorer in `dataset_build/romanization/verified/`)
Status: v1.0 plan, 2026-12-20. Human audit and GPU jobs not yet run (no data leaves Colab; local artifacts are text only).
Companions: `dataset_build/romanization/verified/plan.md` (algorithm/features/thresholds), `scoring.py`
(`compute_ece`, `fit_platt`, `risk_coverage`, `--model-json`), `dataset_build/calibration/model_template.json`,
`dataset_build/qa/plan.md` §4–§6, `dataset_build/qa/qa_checklist.json` (AUDIT-01…14, LABEL-14…16),
`dataset_build/sources/azizkhan/audit_sample_plan.md`.

---

## 1. Purpose and relationship to the release audit

`scoring.py` emits a confidence `p ∈ [0,1]` per clip: the estimated probability that the clip's released
Roman-Urdu label is **acceptable** (§2). Before calibration the scorer uses a hand-set prior
(`cal-prior-v0.1`, `calibrated=false`). This plan describes how to:

1. draw a small, speaker-aware, pre-registered **calibration set** from human-audited clips —
   held-out Azizkhan (tier G) plus **200–300 human-audited silver clips** (BLUEPRINT stage 5);
2. fit the confidence model and a monotone calibrator on out-of-fold predictions;
3. select **per-domain accept/repair/drop thresholds** (code-switched, pure Urdu, Pakistani English) that
   maximise accepted hours subject to the audit gates;
4. verify the gates: **normalized WER ≤ 5% target, > 8% hard fail; semantic error ≤ 2% target,
   2–3% remediation, > 3% hard fail**, per-source/per-domain cells included;
5. hand WP-QA/WP-INT a reproducible calibration report, reliability tables, and `cal-v1.0.json`
   (consumed by `scoring.py --model-json`).

**Two distinct human-audit uses (do not confuse them):**

| Use | Owner | Frame | Purpose | Counts for release gate? |
|---|---|---|---|---|
| **Calibration audit** (this plan) | WP-VER (analysis), WP-TEST/WP-QA (protocol & reviewers) | Accepted tier-S pool from the pre-calibration scorer (`v1`) + risk-enriched + dropped/repair samples | Fit/calibrate `p`, choose thresholds, estimate precision/recall/ECE | No — development data |
| **Release audit** (QA AUDIT-01…06) | WP-QA / WP-TEST | Final post-repair accepted tier-S train manifest | Independent headline WER / semantic / per-cell gate | Yes |

To respect the human-review budget, the recommended integrated design reuses the **WP-QA 400-clip silver
audit (320 main + 80 enriched)** as the audited silver pool and uses **speaker-component-grouped 5-fold
cross-fitting** so every clip gets an out-of-fold calibrated probability; the 320-clip main probability
sample then carries the headline gate estimate. If the QA audit is delayed, run the standalone
260-clip calibration sample described in §3.2 (160 fit / 100 held-out). Either way, **clips used to fit
the model are never used to certify the gate**, and calibration-fit clips are excluded from the QA
headline estimate (or only their out-of-fold probabilities are used, which QA must accept in advance).

LLM–human agreement is **never** IAA and never replaces the human audit; `scoring.py`'s judge and
back-transliteration outputs are features, not labels.

---

## 2. Target label and error taxonomy

### 2.1 Clip-level target

For each audited clip the human reviewer produces (after listening, two-pass audio-first, §4):

- `corrected_transcript` — what was heard, in the frozen convention (lowercase; no sentence punctuation;
  ASCII apostrophes in English contractions/possessives; ASCII digits; English islands in standard
  English spelling);
- `wer_sub`, `wer_ins`, `wer_del`, `ref_words` — against the released `normalized_transcript`;
- `semantic_error ∈ {0,1}` + category (below) + `error_tags`;
- `verdict ∈ {pass, repair, drop}`.

**Acceptable clip (calibration label `y = 1`):** `normalized WER ≤ 0.05` **and** `semantic_error = 0`
**and** not dropped. `y = 0` otherwise. The binary label is the primary calibration target; per-clip
normalized WER is kept as a secondary continuous target (confidence should be monotone in WER; report
WER by confidence decile, AUDIT-14).

### 2.2 Normalized WER

- Reference = human `corrected_transcript` (for silver/G clips), hypothesis = released
  `normalized_transcript` (`normalize_eval`: lowercase, apostrophes removed, split contractions joined,
  spelling variants mapped, ASCII digits).
- Per clip: `wer_i = (S_i + D_i + I_i) / N_ref_i` (token-level Levenshtein on normalized tokens).
- Corpus estimates: **micro** `Σ(S+D+I)/ΣN_ref` (word-weighted, primary), **macro** mean of `wer_i`,
  and **design-weighted** Horvitz–Thompson estimate using stratum inclusion probabilities.
- Report both **raw-normalized** (punctuation/case only) and **canonicalized** (spelling-variant map)
  WER side by side; if they diverge by > 1.5 pp, variant normalisation is hiding real spelling errors —
  investigate before release.
- Uncertainty: **speaker-clustered bootstrap** (resample `speaker_component_id`, 2,000 replicates, fixed
  seed, 95% percentile CI). Clip-level CIs are forbidden (QA EVAL-01/02, BLUEPRINT red flag RF-10).
- Also report CER (secondary), exact-match rate (`wer_i = 0`), number exact-match accuracy (AUDIT-11),
  English-island token accuracy (AUDIT-12).

### 2.3 Semantic error taxonomy (adjudicated)

A semantic error is a **meaning-changing** difference between the released label and what was heard
(spelling/style variants that do not change meaning count in WER only). Categories (frozen with WP-QA
AUDIT-10 before auditing):

| Code | Definition | Examples |
|---|---|---|
| `negation` | Negation/affirmation flipped | `nahi` ↔ `hai`, `mat` ↔ `kar` |
| `number_quantity` | Wrong/missing/extra number or quantity | `25` ↔ `26`, `do` ↔ `teen`, digit added |
| `named_entity` | Name/place/entity wrong or missing | person, brand, city, channel |
| `polarity_intent` | Opposite verb/intent or wrong function word changing sense | `karna` ↔ `karna nahi`, `jaunga` ↔ `aaunga` |
| `content_omitted` | Content word/clause missing that changes meaning (not fillers) | dropped English island `strategy`, dropped predicate |
| `content_hallucinated` | Content added that was not spoken (incl. judge over-repair, loops) | duplicated span, invented clause |
| `wrong_language_content` | English island transliterated/mangled into a different word, or translation instead of transliteration | `strategy` → `satraji`, English translation of Urdu |
| `other` | Any other meaning change (free-text note required) | — |

Fillers (`uh, um, hmm, oh, ha`) omitted are **not** semantic errors (`filler_omitted` tag only).
Every semantic-flagged clip is adjudicated by a second qualified reviewer who listens fully; no
adjudication → no gate metric (AUDIT-10).

---

## 3. Frames, sampling and sample size

### 3.1 Frame A — held-out Azizkhan (tier G, human-origin)

| Slice | Size | Speakers | Role | Caveats |
|---|---:|---:|---|---|
| Azizkhan original validation (`manifest_diagnostic_val.jsonl`, cleaned ≤28 s) | 124 clips (130 raw; 6 clips > 28 s) | 5 | Held-out human-origin calibration slice: run the candidate pipeline on `source_text` and compare consensus with the human Roman label (`consensus_vs_human_wer` in `scoring.py` tier-G probe) | 80% of clips from one speaker; 0.43 h; only 7/130 author-corrected → **diagnostic only**, speaker-clustered CIs or no CI; never a primary test set (QA R-04/R-13) |
| Azizkhan audit sample (WP-AZ 400-clip stratified audit, or the QA independent G audit ≥200 clips) | 200–400 | many | Human-origin slice with speaker diversity; labels `G-audited` / `G-audited-repaired` | Audited, not double-annotated; `human_verified` only after audit; do not pool into silver headline estimates |

**Contamination guard.** The project's local `romanizer-lora-merged` was fine-tuned on Azizkhan-style
pairs (`colab/train_romanizer.py`); WP-ROM's voter v1 is the public
`zaltahir/qwen3.5-0.8b-urdu-romanizer` (trained on `zaltahir/roman-urdu-parl-clean`, Apache-2.0). Never
fit or evaluate calibration on Azizkhan-train clips with a romanizer trained on those same clips; hold
out by speaker; report Azizkhan slice metrics separately from silver.

### 3.2 Frame B — human-audited silver clips (200–300)

**Standalone design (default if QA audit is not yet available): n = 260 clips** (inside the 200–300
blueprint range), drawn from the **pre-calibration accepted tier-S pool** (the `verified.jsonl` produced
by `scoring.py` with `cal-prior-v0.1`; post-consensus, pre-threshold-tuning), using a seeded
pre-registered frame hash:

| Stratum (source × domain × confidence band) | Definition | Allocation (n=260) |
|---|---|---:|
| High confidence | `p ≥ τ_accept + 0.08` | 40% (104) |
| Standard | `τ_accept ≤ p < τ_accept + 0.08` | 30% (78) |
| Borderline | `τ_accept − audit_margin ≤ p < τ_accept` | 20% (52) |
| Flagged / repaired | accepted with `repair_applied` or soft flags ≥ 2 | 10% (26) |

Within each stratum: proportional to accepted silver **hours** by `source × domain` (US-CS CS, US-Std
pure Urdu, FLEURS pure Urdu, US-EngPk English if enabled), floor 15 clips per source × domain cell where
available, speaker-component PPS with ≤ 3 clips per speaker and ≤ 5 per speaker component, seeded
shuffle (seed `20261221`), frame + sample SHA-256 frozen **before** listening. Split by
`speaker_component_id` (never by clip) into **fit (160 clips, 62%)** and **held-out eval (100 clips,
38%)**, stratified the same way.

**Integrated design (recommended once the QA 400-clip audit is scheduled):** the QA silver audit frame
(320 main probability sample + 80 risk-enriched, AUDIT-01) is the audited pool; calibration uses
5-fold **speaker-component-grouped cross-fitting** (each fold's model fitted on the other 4 folds), which
gives out-of-fold calibrated probabilities for all 400 clips. The 320-clip main sample is the headline
gate; the 80 enriched clips are diagnostic only and never pooled into prevalence. The calibration-fit
scope is then 320 clips (within the spirit of "200–300 audited clips" — each fold's model sees 256 main
+ 64 enriched), and the 160/100 standalone split is unnecessary. QA must pre-agree that gate estimates
use out-of-fold probabilities.

**Why stratify by confidence band:** proportional sampling alone would under-sample the borderline
band where thresholds are decided; the 40/30/20/10 allocation guarantees enough errors to estimate
precision and the accept threshold, while inverse-probability weights restore the population estimate
(report weighted and unweighted side by side; if they diverge > 1 pp, the oversampling is working —
never report only the unweighted number).

### 3.3 Frame C — recall / false-drop diagnostics (not pooled into prevalence)

Precision alone can be gamed by dropping hard clips; recall must be measured on audited non-accepted
clips (reported separately, diagnostic):

| Sub-sample | Size | Purpose |
|---|---:|---|
| Risk-enriched accepted (lowest-confidence decile, high flag count, low-agreement spans, number/English flags, US-EngPk) | 80 (QA) / 60 (standalone) | Error hunting, failure-mode analysis, judge/repair QA |
| Repair-queue (`deferred_repair`) sample, audited blind | 60 | Would the judge-repaired/rejected clip have been acceptable? Measures repair recall and judge precision |
| Dropped sample (`dropped`, stratified by reason) audited blind | 60 | False-drop rate / recall of the verifier (`no_consensus`, `number_*`, `src_*`, `source_conflict`) |
| Azizkhan G slice (Frame A) | 124 + 200 | Human-origin calibration, style-mismatch and G-tier error estimate |

Total human effort: 260 + 120 = 380 clips standalone, or 400 + 120 = 520 with the integrated QA audit
(plus double-audit 10%). With ~45–60 s/clip verification and ~90 s/clip blind from-scratch, budget
**≈ 10–14 h** of qualified bilingual reviewer time (pilot 0.5 h, adjudication 1–1.5 h, reporting 1 h).

### 3.4 Sample-size precision (binomial, design effect 1.3 from speaker clustering)

95% CI half-width = `1.96 · sqrt(p(1−p)/n · 1.3)`; upper bound = observed + half-width.

| Observed rate `p` | n=200 | n=300 | n=400 | n=500 |
|---:|---|---|---|---|
| 2% (semantic target) | ±1.70 pp → upper 3.7% | ±1.40 pp → upper 3.4% | ±1.22 pp → upper 3.2% | ±1.09 pp → upper 3.1% |
| 3% (WER target / semantic hard gate) | ±2.20 pp → upper 5.2% | ±1.81 pp → upper 4.8% | ±1.56 pp → upper 4.6% | ±1.40 pp → upper 4.4% |
| 5% (WER target) | ±3.44 pp → upper 8.4% | ±2.81 pp → upper 7.8% | ±2.44 pp → upper 7.4% | ±2.18 pp → upper 7.2% |
| 8% (WER hard gate) | ±4.24 pp → upper 12.2% | ±3.50 pp → upper 11.5% | ±3.03 pp → upper 11.0% | ±2.71 pp → upper 10.7% |

Reading: n=300–500 separates the ≤5% target from the >8% hard gate when the observed WER is ≤5%
(upper bound 7.2–7.8% < 8%), but **cannot certify ≤5% with 95% confidence** at observed 5% (upper
bound > 5%) — the target is a point-estimate goal with remediation at 5–8%, while 8% is the hard gate
(QA AUDIT-02/03). For semantic errors (hard gate > 3%), observed 1.0–1.5% at n=400–500 is needed before
the upper bound sits below 3%; otherwise report the upper bound and treat 2–3% as remediation, > 3% as
fail. Cells with n < 20 are descriptive only (pooled "small cells" gate).

### 3.5 Pre-registration and blinding

- Freeze: frame manifest SHA-256, seed, stratum allocation, sampled `clip_id` list hash, and the
  scorer version / model JSON hash used to generate confidences → `calibration_preregistration.json`
  **before any listening**.
- Reviewers are blind to confidence, model identities, source hints where feasible, and prior labels
  (blind from-scratch mode on ≥25% of clips; two-pass audio-first on all).
- Replacement only for invalid audio/unintelligible clips, from the same stratum, logged; never replace
  a clip because its label was wrong.
- Reviewer identity stored only as salted hash `rev_<12hex>` (salt private, never shipped).

---

## 4. Human audit protocol (condensed; full protocol in `qa/plan.md` §5)

1. **Reviewer qualification:** native/bilingual Pakistani Urdu–English, comfortable with Roman-Urdu
   orthography and English code-switching, headphones; passes calibration on 12–15 non-audit clips
   (≥90% exact match or normalized WER ≤5% vs reference, correct reject disposition). ≥2 qualified
   reviewers for any IAA claim; reviewer not involved in building the labels.
2. **Two-pass, audio-first:** listen to ≥95% of the clip (250 ms coverage bins, 0.75–1.25×); Pass 1
   transcribe from scratch without seeing the label; Pass 2 reveal the label, diff, correct to what was
   heard, mark semantic error category, number/English-island flags, domain, audio issues.
3. **Verdicts:** `pass` (normalized WER = 0, no semantic error), `repair` (WER > 0 or convention fix, no
   semantic error; corrected transcript required; > 0.10 → `heavy_repair` + adjudication), `drop`
   (semantic error, wrong audio/speaker, noise-only, non-Latin, > 28 s, unfixable truncation).
4. **Double audit & adjudication:** ≥10% of clips (≥40 silver) re-reviewed blind by a second reviewer;
   human–human WER and exact-match are the only IAA numbers; 100% of semantic-flagged clips and
   double-audit disagreements adjudicated by a second qualified reviewer who listens fully.
5. **Anti-rubber-stamp controls:** randomized order, blind to confidence/model, rolling 20-clip
   unchanged-accept rate ≤70%, median time ≥30 s, 10% random re-review of saves, session caps.
6. **Worked convention sheet:** WP-SPEC 50 examples decide spelling disputes (`main` = I vs `mein` = in;
   English islands in standard English spelling with ASCII apostrophes; digits as digits; no sentence
   punctuation; lowercase; number words stay words unless the audio clearly says digits).

---

## 5. Metrics

All metrics are computed by the calibration worker from `audit_results.jsonl` + scorer output, with
speaker-clustered bootstrap CIs (2,000 replicates, seed 20261221), reported per domain and per
source × domain cell (n ≥ 20 for gating).

### 5.1 Label quality (gates)

| Metric | Definition | Target | Remediation | Hard fail |
|---|---|---|---:|---:|
| Normalized WER (micro, weighted) | `Σ(S+D+I)/ΣN_ref` vs human reference, canonicalized normalizer; speaker-cluster bootstrap | **≤ 5%** | 5–8%: Stage-2 +100 fresh main clips, repair, fresh audit | **> 8%** |
| Semantic error rate | share of clips with adjudicated `semantic_error = 1` | **≤ 2%** | 2–3%: repair/drop affected clips, fresh audit | **> 3%** |
| Per-source / per-domain cell | same metrics on each cell with n ≥ 20 | ≤ 5% / ≤ 2% | 5–8% / 2–3% | > 8% WER or > 3% semantic in any cell |
| Number exact-match accuracy | digit tokens exact vs human reference (clips containing numbers) | ≥ 95% | 90–95% | < 90% |
| English-island token accuracy | English content tokens exact vs human reference (clips containing English) | ≥ 95% | 90–95% | < 90% |
| Drop rate | dropped clips / audited frame | ≤ 3% | > 5%: source-level escalation | — |
| Source-label audit (separate) | meaning-changing error rate of the Urdu-script source itself (independent audit, ≥150 clips) | ≤ 3% | 3–5% | > 5% per source |

Stage-2 trigger (aligned with QA AUDIT-01): main weighted WER > 5%, any cell > 8%, or semantic > 2% →
add 100 fresh main clips (never reuse audited clips) and re-estimate before deciding remediation.

### 5.2 Precision, recall, F1, acceptance/coverage

Using the human audit as reference and `y = 1` = acceptable (§2.1), with `p ≥ τ_accept(domain)` as the
scorer's accept decision (on held-out folds / main probability sample, design-weighted):

- `TP = Σ w_i · 1[accept_i ∧ y_i=1]`, `FP = Σ w_i · 1[accept_i ∧ y_i=0]`,
  `FN = Σ w_i · 1[¬accept_i ∧ y_i=1]`, `TN = Σ w_i · 1[¬accept_i ∧ y_i=0]`.
- **Precision** `= TP / (TP + FP)` — of clips the scorer accepts, the share a human finds acceptable
  (directly tied to the WER/semantic gates).
- **Recall** `= TP / (TP + FN)` — of truly acceptable clips in the frame, the share the scorer accepts.
  FN can only be estimated by auditing a random sample of **non-accepted** clips (Frame C: dropped and
  repair-queue samples), weighted back to the full frame; otherwise report recall as **not estimable**
  and report the false-drop rate on the audited reject sample only.
- **F1** `= 2·P·R/(P+R)`; **acceptance rate / coverage** `= (TP+FP)/N` (equivalently accepted hours /
  frame hours); **repair precision** = share of repaired clips that are acceptable after repair;
  **judge precision** = share of judge-accepted repairs that a human accepts unchanged; **false-drop
  rate** = dropped clips that a blind human audit finds acceptable.
- Report per domain and overall; include the design-weighted and unweighted values; bootstrap CIs by
  speaker component. At the chosen thresholds the expected operating point is precision ≈ 0.96–0.98,
  recall ≈ 0.75–0.90 (accepted yield 70–85% of the valid pool) — the exact trade-off is set by the
  threshold selection in §6.

### 5.3 Calibration metrics (confidence quality)

- **ECE** (expected calibration error): with `M = 8` equal-mass (quantile) bins on held-out
  probabilities, `ECE = Σ_b (n_b/N)·|acc_b − conf_b|`, where `acc_b` = share of `y=1` in bin `b`,
  `conf_b` = mean `p` in bin `b`. Report equal-width 10-bin ECE as secondary; **target ECE ≤ 0.05**,
  upper 95% CI ≤ 0.08, and top-bin (highest confidence decile) `|acc − conf| ≤ 0.03` (the release
  threshold sits in the top bins, so their calibration matters most). ECE is noisy at n≈300–500; always
  report the bootstrap CI and the full reliability table (`scoring.compute_ece`), never a bare ECE point.
- **MCE** (maximum calibration error), **Brier score** `= mean((p_i − y_i)^2)`, and **Brier skill**
  relative to the base rate.
- **Reliability table:** bin range, n, mean confidence, empirical accuracy, gap (QA AUDIT-14).
- **WER by confidence decile:** mean normalized WER per decile; **direction check** — the lowest
  confidence decile must have higher WER than the highest (non-inverted; AUDIT-14); report Spearman
  correlation between `p` and per-clip WER (expected negative).
- **Discrimination:** AUROC and AUPRC for `y` (AUPRC is more informative when base rate is ~90%).
- **Risk–coverage curve** (`scoring.risk_coverage`): error rate among clips with `p ≥ τ` as a function
  of coverage; used directly for threshold selection.
- **Per-domain and per-source ECE** (where n ≥ 50), plus a pooled-calibration check.

---

## 6. Model fitting and threshold selection

### 6.1 Features and model

- Feature vector = `confidence_features_full` from `scoring.py` (23 features, §2 Stage G of `plan.md`):
  candidate agreement (`medoid_mean_sim`, `mean_pairwise_sim`, `unanimity`, `contested_frac`,
  `spelling_entropy`, `consensus_shift`, `n_eligible`, `family_diversity`), source alignment
  (`src_aligned_frac`, `src_coverage`, `src_mean_sim`, `src_tail_coverage`, `src_english_match`,
  `src_number_match`), back-transliteration (`bt_cer`, `bt_gain`), ASR (`asr_best_wer`, `asr_disagree`,
  `asr_gain`), `speech_rate_dev`, `soft_flag_count`, `repair_token_frac`, `repair_applied`, plus
  missing-indicator flags (`miss_bt`, `miss_asr`, `miss_duration`) and domain one-hot.
- **Primary model: L2-regularised logistic regression** on standardized features (`C` selected by
  grouped CV; class weight balanced if `y=0` < 10%). Rationale: 300–500 samples, interpretable
  coefficients, stable calibration, no overfitting; GBDT only as a challenger when n ≥ 400 (compare by
  grouped-CV log loss and ECE; keep logistic unless clearly better and still calibratable).
- **Cross-fitting:** 5-fold (or repeated 4×5) split by `speaker_component_id` (never by clip). Each
  fold's model is fitted on the other folds; out-of-fold probabilities `p_oof` are used for all
  reported metrics, the calibrator, and threshold selection. Azizkhan slices are kept separate (own
  fold group, never mixed into silver folds).
- **Calibrator:** Platt scaling (`scoring.fit_platt`, `a·logit(p) + b`) fitted on out-of-fold logits —
  preferred for small n; isotonic regression only if n ≥ 500 and the reliability curve is clearly
  non-sigmoidal (store as `{"type":"isotonic","x":[...],"y":[...]}`).
- **Domain handling:** domain-specific intercepts (offsets) with shared slopes, or separate fits for
  code-switched / pure Urdu if each has ≥ 150 audited clips; `pakistani_english` (US-EngPk) is tiny and
  conditional — pool with domain offset and keep the strictest threshold (0.88) until ≥ 60 audited
  EngPk clips exist.
- **Family weights / feature priors:** optional `family_weights` in the model JSON if calibration shows
  one voter family is systematically noisier; default all families equal (family-balanced).
- **Output `cal-v1.0.json`** (template: `dataset_build/calibration/model_template.json`):
  `version: "cal-v1.0"`, `calibrated: true`, `baselines`, `weights`, `missing_penalties`, `bias`,
  `calibrator`, `thresholds` per domain, `thresholds_version: "thr-v1.0"`, `family_weights`,
  `trained_on` (frame hash), `n_fit`, `n_eval`, `ece`, `brier`, `auroc`, `wer_by_decile`, `seed`.
  `scoring.py --model-json` loads it without code changes and stamps `calibration_version` /
  `calibration_bucket` / `calibrated_probability` in every row.

### 6.2 Threshold selection per domain

For each domain `d ∈ {code_switched, pure_urdu, pakistani_english}` and each candidate accept threshold
`τ` on the risk–coverage curve (evaluated on out-of-fold `p_oof`, weighted to the frame):

1. Among accepted clips (`p ≥ τ`), compute design-weighted normalized WER and semantic error rate with
   speaker-clustered bootstrap; require **upper 95% CI bound** of WER ≤ 8% hard gate and semantic ≤ 3%
   hard gate, and **point estimates** ≤ 5% WER and ≤ 2% semantic (targets). Prefer `τ` where the upper
   bound also clears 5% / 2% when achievable without collapsing coverage.
2. Choose the **lowest** `τ` (maximum accepted hours / coverage) satisfying (1) with a safety margin
   (e.g. add +0.02 to the threshold if the CI bound is within 0.5 pp of a gate).
3. `repair_min`: lowest `p` at which judge/repair+human effort is still worthwhile — set where the
   marginal acceptance value exceeds the repair cost; clips below `repair_min` are dropped
   (`low_confidence`). Prior: `repair_min = min(τ_accept − 0.30, 0.45)` for CS, `0.42` pure Urdu,
   `0.55` English.
4. `audit_margin`: width of the borderline band routed to human audit rather than auto-accept; start
   at 0.07 (CS/pure Urdu) and 0.05 (English); widen if the reliability table shows miscalibration in
   the top bins.
5. Record the operating point: threshold, coverage (clips/hours), precision, recall, WER, semantic
   error, ECE, expected accepted hours after scaling to the full pool. **If the maximum achievable
   accepted hours fall short of the domain hour targets** (CS 80–88 h, pure 45–56 h, EngPk 0–6 h;
   floors 70 / 45 h), report the gap to WP-QA/WP-INT immediately (QA R-01/R-02/R-03) — do not relax
   gates below the hard limits.

### 6.3 Decision rules after the audit

| Observation | Action |
|---|---|
| All gates pass (WER ≤ 5%, semantic ≤ 2%, cells pass, ECE ≤ 0.05) | Freeze `cal-v1.0.json` + thresholds; re-score the full pool with `--model-json`; publish calibration report |
| WER 5–8% or semantic 2–3% (or one cell) | Stage-2 expansion (+100 fresh main clips); repair flagged error patterns (judge spans, number/English rules, thresholds); fresh independent audit of new clips; record remediation; no release with open conditional item |
| WER > 8% or semantic > 3% (overall or any cell ≥ 20 clips) | **Hard fail**: tighten thresholds, expand judge repair or drop the failing source/stratum (US-EngPk → 0 h; US-CS/US-Std cell-level exclusion), refit, fresh pre-registered audit; if still failing, block S-tier release for that scope |
| ECE > 0.08 or inverted deciles | Refit calibrator (more folds / isotonic / domain offsets); if still poor, card must not claim calibrated confidence (AUDIT-14 warning) |
| Repair precision < 0.90 or judge rewrites > 10% of repairs | Restrict judge to selection-only, lower `max_repair_token_frac`, retrain prompt; re-audit repaired clips |
| Drop rate > 5% or recall < 0.70 | Inspect drop reasons and repair-queue samples; loosen only non-gate filters (e.g. alignment tolerance) and re-audit |

Never re-audit the same failed clips for headline numbers (QA R7); calibration-fit clips are excluded
from the headline gate estimate or only their out-of-fold probabilities are used as pre-agreed.

---

## 7. Artifacts and reproducibility

Written to `/content/calibration/` on Colab (small reports copied to `dataset_build/calibration/` only
as text/JSON):

| Artifact | Contents |
|---|---|
| `calibration_preregistration.json` | frame SHA-256, seed, strata allocation, sample hash, scorer/model hashes, pre-agreed analysis plan |
| `calibration_sample.jsonl` | sampled clips with stratum, inclusion probability, design weight, split (fit/held-out or fold id), audit mode |
| `audit_results.jsonl` | reviewer rows (verdict, corrected transcript, WER sub/ins/del/ref_words, semantic flag + category, error tags, timings, hashed reviewer id) |
| `calibration_report.json` / `.md` | frame and sample counts, per-domain/overall metrics with speaker-clustered CIs, precision/recall/coverage, reliability tables, ECE/MCE/Brier/AUROC/AUPRC, WER by decile, risk–coverage curves, chosen thresholds, gate pass/fail table, remediation log |
| `reliability.csv` | bin, n, conf_mean, acc_mean, gap (overall + per domain) |
| `threshold_table.json` | per-domain `{accept, repair_min, audit_margin, coverage, accepted_hours, precision, recall, wer, semantic, ece}` |
| `cal-v1.0.json` | model JSON consumed by `scoring.py --model-json` |
| `calibration_freeze.sha256` | hashes of the above + scorer version + frame hash |

Reproducibility: fixed seeds (`20261221`), pinned normalizer/scorer versions, all metrics recomputable
from `audit_results.jsonl` + scorer output; scripts record input SHA-256s and never log tokens or raw
reviewer identities.

---

## 8. Alignment with WP-QA gates and ownership

| QA ID | Gate | How this plan satisfies it |
|---|---|---|
| AUDIT-01 | Silver audit 300–500 clips (320 main + 80 enriched), pre-registered | §3.2 integrated design (or 260 standalone + QA 400 release audit); pre-registration §3.5 |
| AUDIT-02/03 | Weighted normalized WER ≤ 5% target, ≤ 8% hard | §5.1, §6.2; speaker-clustered bootstrap |
| AUDIT-04/05 | Semantic error ≤ 2% target, ≤ 3% hard | §2.3 taxonomy, §5.1, adjudication |
| AUDIT-06 | Per-source/domain cells pass independently (n ≥ 20) | §5.1 cell gates; §6.3 source kill switch |
| AUDIT-07 | Source-label audit separate (≥150 clips) | §5.1; `source_conflict` queue feeds source audit |
| AUDIT-08 | G-tier audit n ≥ 200 | §3.1 Azizkhan slices |
| AUDIT-10 | Semantic adjudication + taxonomy | §2.3, §4.4 |
| AUDIT-11/12 | Number / English-island accuracy ≥ 95% target, ≥ 90% hard | §5.1; `number_missing/extra`, `english_mismatch` flags |
| AUDIT-14 | ECE + reliability table + WER by decile (non-inverted) | §5.3 |
| LABEL-14/15/16 | Multi-model S provenance, confidence fields, judge provenance | `scoring.py` output contract (`plan.md` §1.5, §3); calibration report exists for LABEL-15 |

Ownership: **WP-VER** — sampling design, scorer, model fitting, report, `cal-v1.0.json`; **WP-TEST /
WP-QA** — reviewer recruitment, kit, protocol integrity, independent release audit; **WP-ROM** — candidate
generation and model manifest; **WP-SPEC** — frozen normalizer/worked examples; **WP-INT** — packaging
of `confidence`/`confidence_features` and calibration evidence hashes.

---

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Small n (200–300) → noisy ECE / thresholds | Cross-fitting, quantile bins, bootstrap CIs, shrinkage/domain offsets, report CIs and risk–coverage curves; never claim ECE tighter than its CI |
| Speaker skew (Azizkhan val 80% one speaker; US-CS speakers uneven) | Speaker-clustered bootstrap; speaker-component PPS with ≤3 clips/speaker; Azizkhan val diagnostic only; per-source cells |
| Selection bias (auditing only accepted clips) | Stratified confidence bands + Frame C dropped/repair samples; enriched samples never pooled into prevalence |
| Anchoring on shown label | 25% blind from-scratch; two-pass audio-first; compare blind vs verification WER (flag if > 2 pp) |
| Circularity (ASR/romanizer trained on silver) | Independent base ASR; no Azizkhan-train calibration with Azizkhan-trained romanizer; provenance recorded |
| Normalizer/spec drift between calibration and release | Freeze `norm-v1.0` + scorer version in the model JSON; QA EVAL-08 re-check; re-fit if normalizer changes |
| Domain shift (US-CS vs US-Std vs FLEURS vs US-EngPk) | Per-domain thresholds/offsets; source × domain strata; US-EngPk conditional and human-audited |
| Calibration-fit clips reused in gate | Pre-agreed out-of-fold use or disjoint QA audit; frame hash pre-registered |
| Human capacity (≈10–14 h bilingual work) | Reuse QA 400-clip audit with cross-fitting; pilot + short sessions; effort estimate in §3.3 |
| Judge/repair changing label distribution after calibration | Re-run scoring with `cal-v1.0` + judge; audit post-repair manifest (QA R2 frame = post-repair final hash) |
