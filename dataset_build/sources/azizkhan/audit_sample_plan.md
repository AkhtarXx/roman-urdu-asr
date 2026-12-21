# WP-AZ — Stratified human-audit sample plan for Azizkhan tier-G labels

Owner: WP-AZ (sample design + `audit_sample.jsonl`); reviewer execution: WP-TEST / WP-QA
Input: `resplit_azizkhan.py` output (`/content/azizkhan_resplit/audit_sample.jsonl`, `audit_design.json`)
Companion: `report.md` (§3, §4, §6)

---

## 1. Purpose

Measure the label error rate of accepted Azizkhan tier-G transcripts on a stratified random sample
of **400 clips** (BLUEPRINT range 300–500) so that we can:

1. decide whether tier G meets the release gates (normalized WER ≤ 5% target, hard gate > 8%;
   semantic error ≤ 2–3%);
2. estimate error rates separately for `G-corr`, `G-flag-kept` and the large `G-base` group
   (human-origin labels nobody individually listened to);
3. localise systematic problems by content category, English ratio and duration (spelling convention,
   English orthography, numbers, truncation);
4. produce corrected transcripts for repaired clips and a drop list for bad clips;
5. calibrate confidence features for the release (BLUEPRINT stage 5: "calibrate confidence on held-out
   Azizkhan + 200–300 human-audited clips").

The audit is a **verification** audit of existing human-origin labels, not a second independent
transcription of the whole dataset. Only a 25% blind subset gives an unanchored WER estimate. No LLM
is used as the reviewer; LLM–human agreement is not IAA.

---

## 2. Frame, size and precision

- **Frame:** all accepted Azizkhan release clips (train + dev + test components), expected ≈ 4,537 clips
  / ≈ 10.2 h / ≈ 130,500 words after cleaning. `diagnostic_val` (original validation split) is **out of
  scope** — it is diagnostic-only and already has its own author flags.
- **Sample size:** 400 clips (`--audit-size 400`), ≈ 8.8% of clips, expected ≈ 11,000–12,000 words.
- **Precision (word-level WER):** at 5% WER, binomial SE on 11,500 words is ≈ 0.2 pp ignoring
  clustering; words cluster within clips (≈ 28 words/clip, ICC ≈ 0.1–0.3), so design-effect-adjusted
  SE ≈ 0.4–0.6 pp and a 95% CI half-width ≈ 0.8–1.2 pp. That separates the 5% target from the 8% hard
  gate (3 pp apart) with good margin.
- **Per stratum:** 30–60 clips ≈ 800–1,700 words → SE ≈ 0.6–1.5 pp (clustered); enough for a gate at
  8% with a ±2–3 pp band, not enough for fine ranking of small strata (news, poetry/prose) — those are
  reported descriptively only.
- **Split coverage:** the sample is drawn from train + dev + test proportionally, so ≈ 2% (≈ 8–15 clips)
  come from Azizkhan test components. If Azizkhan test components are to be used in the core
  human-verified test, audit **all** Azizkhan test clips separately (≈ 100 clips; see §6, option B).

---

## 3. Strata and allocation

Implemented in `resplit_azizkhan.py::draw_audit`; the realised design (populations, allocations,
inclusion probabilities) is written to `audit_design.json`.

### 3.1 Dimensions

| Dimension | Levels | Source field |
|---|---|---|
| Category group | `comedy`, `interview`, `roadside_interview`, `podcast`, `drama`, `film`, `vlogs`, `youtube_review`, `food`, `news`, `poetry_prose` (11) | `category_group` (from HF `category`, canonicalised) |
| English ratio | `0` (pure Urdu), `low` (0 < r ≤ 0.15), `mid` (0.15 < r ≤ 0.40), `high` (> 0.40) | `english_ratio` = bracketed English words / total words in HF `text_tagged` |
| Duration | `<8s`, `8-16s`, `16-28s` | `duration_sec` |
| Risk flags | `flagged=True`; `human_corrected=True`; never-corrected + (`english_bin` ∈ {`0`, `high`}) | `author_flagged`, `author_human_corrected` |

`english_ratio` comes from the authors' own `text_tagged` annotation (English words in `[brackets]`),
so it is a human-origin feature, not a model guess. `domain` (`code_switched` / `pure_urdu` /
`pakistani_english`) is derived from the UrduSpeech subset in `clip_id` (`US-CS` / `US-Std` /
`US-EngPk` / `US-benchmark-CS`).

### 3.2 Allocation (400 clips)

| Frame | Clips | Rule |
|---|---:|---|
| **A — base stratified sample** | 334 | Cells = `category_group × english_bin` (≤ 44 cells). Allocation proportional to cell clip counts, **min 2 per non-empty cell**, **cap 20%** of the base sample per cell (largest-remainder rounding). Inside each cell, clips are selected **balanced across the three duration bins** (proportional, min 1 per non-empty bin), then sampled with a seeded RNG (`--audit-seed`, default 20261221). |
| **B — `risk_flagged`** | ≤ 22 | Up to 1/3 of the ≈66-clip risk budget: all `flagged=True` clips if fewer, otherwise round-robin across category groups from seeded-shuffled lists. |
| **C — `risk_corrected`** | ≤ 20 | `human_corrected=True` clips not already picked (all if ≤ 20). |
| **D — `risk_uncorrected`** | remainder (≈24+) | Never-corrected clips in `english_bin` ∈ {`0`, `high`} (pure Urdu and English-heavy) not already picked, round-robin across category groups. |
| Top-up | if needed | Rows left over are added round-robin across category groups so the total is exactly 400. |

Design properties:
- every category group is covered (the 8 large groups get ≥ 20 clips each by proportionality; `news`
  and `poetry_prose` get ≥ 2 each and are reported descriptively);
- pure-Urdu (`0`) and English-heavy (`high`) bins are guaranteed ≥ 25–60 clips because they are both
  base strata and risk-frame targets (they are the two places where Roman-Urdu spelling and English
  orthography fail most);
- `flagged`, `G-corr` and the risky end of `G-base` are oversampled so their WER can be estimated;
- duration distribution is matched inside every cell; overall sample vs population duration mix is
  checked and reported in `audit_design.json`.

### 3.3 Weighting

Each sampled clip carries `audit_frame`, `audit_cell`, `audit_cell_population`, `audit_cell_sampled`,
`inclusion_probability` and `design_weight = 1 / p`. Report **both** unweighted and Horvitz–Thompson
weighted estimates:

- unweighted WER = Σ errors / Σ reference words over the 400 clips (answers "how good are the clips a
  reviewer saw");
- weighted WER = Σ wᵢ·errorsᵢ / Σ wᵢ·ref_wordsᵢ (estimates the release-wide WER; weights are
  approximate for risk frames B–D because those frames are defined on the complement of frame A —
  state this caveat in the report).

### 3.4 Audit modes

- **Verification (75%, 300 clips):** reviewer sees the label, listens, edits the text to what is
  actually said. Captures spelling/convention errors efficiently.
- **Blind from-scratch (25%, 100 clips, `audit_id` every 4th clip):** label hidden until submit;
  reviewer types what they hear. Gives an anchoring-free WER and exact-match estimate. Analyse blind
  and verification results separately; if they differ by > 2 pp, investigate anchoring.

---

## 4. What is checked per clip

### 4.1 Automatic checks (script-side, no reviewer time; run on all 400 + optionally all release rows)

- label equals `normalized_transcript` (release manifest integrity);
- Latin script only (`[a-z0-9' ]`), no Arabic/Devanagari, no uppercase, no punctuation other than
  ASCII apostrophes; apostrophes only inside English contractions/possessives;
- 2 ≤ words ≤ 199; no 8× word run, 5× phrase repeat, 8 consecutive ascending digits;
- `duration_sec ≤ 28.0`; no duplicate text within the sample;
- `n_words` and digit-token count recorded (`number_flags`).

Any automatic failure is a `drop` candidate and is flagged for the reviewer without extra work.

### 4.2 Human checks (per clip)

The reviewer listens (headphones, replay allowed, 0.75× allowed) and records:

| Field | Values |
|---|---|
| `verdict` | `pass` / `repair` / `drop` |
| `corrected_transcript` | exact text as heard (required for `repair`; empty for `pass`) |
| `wer_sub`, `wer_ins`, `wer_del`, `ref_words` | computed against the label after the evaluation normalizer |
| `semantic_error` | `true` if the label changes meaning (wrong word that changes sense, wrong language content, fabricated or missing clause), `false` for pure spelling/convention differences |
| `error_tags` | multi-select: `spelling_variant`, `english_orthography`, `number`, `missing_word`, `extra_word`, `wrong_word`, `truncation_label_short`, `truncation_label_long`, `noise_unintelligible`, `wrong_audio_or_speaker`, `other` |
| `notes` | free text (max 200 chars) |
| `seconds_spent` | timer in the review sheet |

**Evaluation normalizer for WER** (same as the release evaluation): NFC; lower-case; ASCII digits;
keep ASCII apostrophes inside tokens; replace every other non-alphanumeric character with a space;
collapse whitespace. `WER = (S + D + I) / N_ref` against the reviewer's corrected text as reference.
Report CER as a secondary metric.

### 4.3 Verdict definitions

| Verdict | Rule |
|---|---|
| `pass` | normalized WER = 0 and `semantic_error = false` |
| `repair` | WER > 0 or convention/spelling fix needed, `semantic_error = false`; reviewer supplies `corrected_transcript`. If WER ≤ 0.10 → normal repair; if WER > 0.10 → `heavy_repair` tag (still accepted only after adjudication) |
| `drop` | `semantic_error = true`, wrong audio/speaker, noise-only/unintelligible, non-Latin/auto-check failure, > 28 s, or truncation that cannot be fixed from the audio |

Reviewers must follow the dataset convention, not personal spelling preference: `main` = I vs
`mein` = in; English islands in standard English spelling with ASCII apostrophes (`it's`, `i'm`,
`don't`, `ma'am`); digits as digits; no sentence punctuation; lower-case. A 50-example worked sheet
from WP-SPEC is the tie-breaker.

---

## 5. Acceptance criteria and gates

All rates are word-weighted unless stated; CIs by **speaker-clustered bootstrap** (resample speakers
with replacement, 2,000 draws) — never clip-level CIs, because Azizkhan speakers are skewed.

### 5.1 Per-clip acceptance

- `pass` → clip accepted as-is; `human_verified=true`, `label_subtier=G-audited`, `verification_source=audit_pass`.
- `repair` → corrected transcript replaces `normalized_transcript`; `label_subtier=G-audited-repaired`,
  `human_verified=true`, `verification_source=audit_repair`; `original_transcript` kept for provenance.
- `drop` → clip removed from the release (all manifests), component stays whole, hours and
  `split_freeze_sha256` recomputed.

### 5.2 Aggregate gates (BLUEPRINT)

| Metric | Target | Hard gate → action |
|---|---:|---|
| Overall normalized WER (weighted and unweighted) | ≤ 5% | > 8% → tighten: exclude failing strata or restrict release to author-listened + audit-passed clips; re-audit |
| Overall semantic error rate (clip share) | ≤ 2% | > 2–3% → drop/repair affected clips; if systematic in a stratum, exclude the stratum |
| Overall drop rate | ≤ 3% | > 5% → source-level escalation before release |
| `G-corr` WER | ≤ 3% | > 5% → investigate (author-corrected clips should be the cleanest) |
| `G-flag-kept` WER | ≤ 8% | > 8% → consider excluding `flagged` clips from test / down-weighting |
| `G-base` WER | ≤ 5% | > 6% → prefer author-listened clips for test; consider excluding high-English `G-base` |
| `english_bin = high` WER | ≤ 7% | > 8% → English-orthography remediation or exclude from release/test |
| `english_bin = 0` (pure Urdu) WER | ≤ 5% | > 6% → spelling-convention remediation |
| `pakistani_english` domain (US-EngPk) WER | ≤ 6% | > 8% → treat US-EngPk as optional / exclude (BLUEPRINT: US-EngPk conditional) |
| `code_switched` domain WER | ≤ 5% | > 6% → tighten |
| Any stratum drop rate | ≤ 10% | > 10% → exclude that stratum from release, log reason |
| Script violations in the sample | 0 | any → fix normalizer/pipeline before release |

Report exact-match rate (clip share with WER = 0), CER, and error-tag counts as diagnostics (no hard
gate). `news` and `poetry_prose` strata (< 10 clips) are reported descriptively and pooled into
"small groups" for gating.

### 5.3 Decision rule

1. If all gates pass → tier G accepted as audited human-origin labels; publish the audit report with
   the release; test components become `G-audited` where sampled, otherwise remain `G-base`
   (still not "human-verified" unless audited).
2. If overall WER is 5–8% → release with recorded caveat, apply repairs, and restrict core test to
   audited/author-listened clips.
3. If overall WER > 8% or semantic errors > 2–3% → block tier-G release; fix the failing stratum,
   re-run the resplit + a fresh 300–500 clip audit, and record the remediation in the decision log.

---

## 6. Reviewer workflow

### 6.1 Reviewer profile and independence

- Bilingual (Urdu L1 or fluent, comfortable reading Roman Urdu and English), not involved in building
  the Azizkhan labels, not the person who wrote the training pipeline.
- Two reviewers for the double-reviewed subset; one primary reviewer for the full sample.
- Reviewer identity is stored only as `reviewer_id = sha256(name + salt)[:12]`; the salt lives with
  WP-QA, not in the release manifests.

### 6.2 Kit and sheet

Built from `audit_sample.jsonl` + audio on Colab/Drive (16 kHz mono; no local download of the corpus):

- one row per clip: `audit_id` (`AZA-0001…AZA-0400`), `clip_id`, `split`, `speaker_id`,
  `category_group`, `english_bin`, `duration_bin`, `audit_mode`, `duration_sec`, audio link,
  `normalized_transcript` (hidden in blind mode), `inclusion_probability`, `design_weight`;
- reviewer columns: `reviewer_id`, `verdict`, `corrected_transcript`, `wer*`, `semantic_error`,
  `error_tags`, `notes`, `seconds_spent`, `started_at`, `finished_at`;
- row order **shuffled** for the reviewer (the sample file is ordered by frame/cell for analysis; the
  review sheet must not expose stratum labels that bias expectations);
- audio player with waveform, replay, 0.75×, keyboard shortcuts (pass = `1`, repair = `2`, drop = `3`),
  autosave; no model output and no other reviewer's verdict is shown.

### 6.3 Steps

1. **Pilot (20 clips, ≈ 30–45 min):** reviewer + adjudicator calibrate on verdict boundaries
   (`spelling_variant` vs `wrong_word`, what counts as `semantic_error`, English orthography,
   numbers). Require ≥ 95% agreement with the adjudicator's verdicts on the pilot before continuing;
   revise the worked examples if not.
2. **Main pass (4 sessions × ~95 clips, ≈ 60–75 min each, breaks every 30 min):**
   - verification mode (300 clips): listen → read label → edit text to what is heard → choose verdict
     → tags → save;
   - blind mode (100 clips): listen → type transcript with label hidden → submit → label revealed →
     confirm verdict/WER.
3. **Double review (40 clips = 10%, blind to the first reviewer, stratified over subtiers):** second
   reviewer re-reviews from scratch. Compute human–human WER and verdict agreement; adjudicate
   disagreements (third bilingual or WP-QA). Report IAA as human–human only.
4. **Adjudication & freeze:** WP-QA reviews all `drop`, all `heavy_repair`, all `semantic_error` clips
   and the double-review disagreements; freezes `audit_results.jsonl`.
5. **Apply results:** update manifests (`human_verified`, `label_subtier`, `verification_source`,
   `reviewer_id`, `normalized_transcript` for repairs), remove drops, recompute `split_freeze_sha256`,
   write `audit_report.json` / `audit_report.md`.

### 6.4 Effort estimate

| Step | Clips | Time/clip | Total |
|---|---:|---:|---:|
| Pilot + calibration | 20 | ~2 min | 0.5 h |
| Verification pass | 300 | 45–60 s | 4–5 h |
| Blind from-scratch | 100 | ~90 s | 2.5 h |
| Double review | 40 | 45–60 s | 0.5–0.7 h |
| Adjudication + reporting | — | — | 1–1.5 h |
| **Total** | 400 | | **≈ 8.5–10 h** |

---

## 7. Outputs and analysis

| Artifact | Content |
|---|---|
| `audit_sample.jsonl` | 400 rows from the script: manifest fields + `audit_id`, `audit_frame`, `audit_cell`, `audit_stratum`, `audit_priority`, `audit_cell_population`, `audit_cell_sampled`, `inclusion_probability`, `design_weight`, `audit_status` (`pending`), `audit_mode`, `reviewer_id`, `verdict` |
| `audit_design.json` | seed, size, base allocation per cell, strata populations, risk-frame populations/sampled, frame/priority/mode/category/english/duration/split counts |
| `audit_results.jsonl` | one row per reviewed clip: `audit_id`, `reviewer_id`, `audit_mode`, `verdict`, `corrected_transcript`, `wer`, `wer_sub`, `wer_ins`, `wer_del`, `ref_words`, `semantic_error`, `error_tags`, `notes`, `seconds_spent`, timestamps |
| `audit_report.json` / `.md` | unweighted + weighted WER (overall, per subtier, domain, category group, english bin, duration bin, split), CER, exact-match rate, semantic-error rate, drop rate, speaker-clustered bootstrap 95% CIs, error-tag counts, blind-vs-verification comparison, human–human agreement on the 40 double-reviewed clips, gate pass/fail table, decision log |

Analysis notes:
- use the **speaker-clustered bootstrap** for every CI;
- report weighted and unweighted numbers side by side; if they diverge > 1 pp, the risk oversampling
  is doing its job — do not report only the unweighted number;
- break out `G-base` vs `G-corr` vs `G-flag-kept`, and `high` English vs pure Urdu, because those are
  the remediation levers;
- feed per-clip WER + features (`english_ratio`, `n_words`, `duration_sec`, `author_flagged`,
  `author_human_corrected`, `domain`, `category_group`) into confidence calibration (BLUEPRINT stage 5).

---

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Anchoring on the shown label (verification mode) | 25% blind from-scratch subset; compare blind vs verification WER |
| Reviewer spelling preference drift | WP-SPEC worked examples + pilot calibration + `spelling_variant` tag instead of silent rewrites; adjudication of `heavy_repair` |
| Fatigue / inconsistent verdicts | 4 short sessions, timer per clip, pilot, double review of 40 clips |
| Small strata (news, poetry/prose) | min 2 per cell, descriptive-only reporting, pooled "small groups" gate |
| Speaker clustering (some speakers have many clips) | speaker-clustered bootstrap; cap per-speaker contribution in the sample by weighting |
| Audit sample includes few test clips (≈ 2%) | if Azizkhan test components are used in the core test, audit all ≈ 100 test clips as a separate batch (or use `--strict-test`) |
| Val split leakage into claims | `diagnostic_val` never enters the audit frame or the release counts; reported only with its speaker skew |
| LLM used as a shortcut reviewer | not allowed; human–human agreement only; LLM–human agreement is not IAA |
