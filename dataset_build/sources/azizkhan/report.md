# WP-AZ — Azizkhan22/roman-urdu-cs-asr audit, resplit and release report

Owner: WP-AZ (`dataset_build/sources/azizkhan/`)
Status: plan + runnable script; Colab A100 run pending (this folder holds text artifacts only)
Date: 2026-12-20

Deliverables in this folder:

| File | Purpose |
|---|---|
| `report.md` | This report: known issues, audit plan, resplit plan, label-tier G, release handling |
| `resplit_azizkhan.py` | Colab script: load HF → clean → normalize speakers → components → train/dev/test + diagnostic val → audit sample → manifests (+ `--dry-run` summary) |
| `audit_sample_plan.md` | Strata, allocation, acceptance criteria, reviewer workflow |

Related inputs consulted (read-only): `dataset_build/README.md`, `dataset_build/BLUEPRINT.md`,
`clean_stats.json`, `data_backup/whisper_train_combined.jsonl`, `data_backup/urduSpeech_roman.jsonl`,
`data_backup/benchmark_urduSpeech_test.jsonl`, `benchmark/*.json`, `colab/build_clean_dataset.py`,
`aziz_results.json`, `docs/MODEL_CARD.md`.

---

## 1. Source facts and provenance

Resolved from the public HF API and dataset card on 2026-12-20 (no data downloaded to the local PC):

| Item | Value |
|---|---|
| Dataset | `Azizkhan22/roman-urdu-cs-asr` (public, not gated) |
| HF revision (commit sha) | `bf56492c325c716a5d0adf4aedc7def1433a3c3a` |
| Last modified / created | 2026-12-13T05:34:59Z / 2026-12-13T05:34:43Z |
| License | **CC-BY-4.0** (audio + Urdu-script transcripts from UrduSpeech, same license) |
| Storage / files | 726,693,605 bytes; `data/train-00000-of-00002.parquet`, `data/train-00001-of-00002.parquet`, `data/validation-00000-of-00001.parquet` |
| Size | train 4,596 clips / 10.21 h / 1,649 speakers; validation 130 clips / 0.43 h / 5 speakers |
| Audio | 16 kHz, mono, FLAC on HF; clips < 30 s (mean ~8 s) |
| Features | `audio`, `clip_id`, `text`, `text_tagged`, `source_text`, `speaker`, `category`, `duration_s` (float32), `source`, `human_corrected` (bool), `flagged` (bool) |
| Upstream source | `ASLP-lab/UrduSpeech` (156 h, CC-BY-4.0) — cite Haq, Zhu, Hu, He, Xie, *UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations*, arXiv:2605.17846 |
| Validation design | "the same 5 English-heavy speakers in every training run, and none of them appear in train" (card) |

Subset composition (card; clip_id prefixes in the local backup agree):

| UrduSpeech subset | Clips | Hours | Content | `source_subset` in manifests | `domain` |
|---|---:|---:|---|---|---|
| `benchmark/US-benchmark-CS` | 1,158 + 130 val | 2.89 + 0.43 | code-switched benchmark | `US-benchmark-CS` | `code_switched` |
| `corpus` US-CS | 2,454 | 5.92 | code-switched | `US-CS` | `code_switched` |
| `corpus` US-Std | 492 | 0.85 | pure Urdu | `US-Std` | `pure_urdu` |
| `corpus` US-EngPk | 492 | 0.56 | Pakistani English | `US-EngPk` | `pakistani_english` |

Annotation provenance (card): (1) hand-curated Roman spelling lexicon (3,816 Urdu-script word types in
round 1, LLM-proposed and hand-accepted/corrected); (2) deterministic lexicon conversion + LLM context
resolution + validator; (3) automatic check against Whisper large-v3-turbo (round 1) and the authors'
own round-1 fine-tuned models (round 2), high-CER clips flagged; (4) listening review of flagged clips
(420 clips round 1, 1,030 round 2; 683 clips dropped overall because audio did not match or was mostly
Hindi/noise); (5) spot check of 100 random unflagged clips: 9% needed a fix (0.35% of words).
Authors' reported results: Whisper large-v3-turbo zero-shot 0.358 test WER; LoRA fine-tuned 0.149 test /
0.120 validation (427-clip, 6-speaker held-out test not in this dataset).

Fields used by this work package: `text` is the training target; `text_tagged` is the same transcript
with English words in `[brackets]` (used **only** to compute `english_ratio`, never as a training
target); `source_text` is the original Urdu-script transcript (provenance / length-ratio guard only).

---

## 2. Known issues (evidence-backed)

### 2.1 Validation split is a diagnostic slice, not a test set

- 130 clips / 0.432 h, **80% of clips from one speaker** (`SPEAKER_005` per the WP brief), 5 speakers total.
- Only **7/130 clips `human_corrected=True`** and **7/130 `flagged=True`** (WP brief; `resplit_azizkhan.py`
  recomputes `author_human_corrected_true`, `author_flagged_true` and `top_speaker_share` for the val
  split from the HF flags on Colab). The other ~116 clips are `G-base` (§4): human-origin labels that
  no one individually listened to after automatic checking.
- Consequences:
  - Any WER on these 130 clips is effectively a **single-speaker** estimate with a 0.43 h sample. The
    clip-level 95% CIs in `benchmark/*.json` (e.g. `ours_qwen` 12.13% [10.45, 14.16]; `vishal_hinglish`
    18.33% [15.65, 22.05]) ignore speaker clustering and are far too narrow. Report speaker-clustered
    bootstrap CIs (resample speakers) or no CI at all.
  - Checkpoint selection on 130 clips is noisy: `docs/MODEL_CARD.md` shows step 200 = 12.2% vs step 288 =
    16.1% validation WER; the difference is within single-speaker noise. Do not treat this split as the
    primary selection or release test set.
  - Because the same 5 speakers are in every run, the val split cannot be used for training or for
    "unseen speaker" claims beyond a diagnostic.
- Benchmark reporting bug to flag (not ours to fix): `benchmark/ahsan_17b_azizkhan_summary.json` has
  `audio_hours: 0.0` and `seconds_per_audio_second: 568111781835.556`; all other summaries report
  `audio_hours: 0.432`.

### 2.2 Apostrophes are part of the convention and must not be stripped

`colab/build_clean_dataset.py` does `text.replace("'", "")`, which turns `it's→its`, `i'm→im`,
`don't→dont`, `ma'am→maam`, `let's→lets`, `can't→cant`. That destroys English orthography and creates
collisions (`it's` vs possessive `its`). BLUEPRINT stage 0 requires **ASCII apostrophes in English
contractions**.

Measured on the 4,596 Azizkhan train rows in `data_backup/whisper_train_combined.jsonl`:

| Metric | Value |
|---|---:|
| Rows containing an apostrophe | **623 / 4,596 (13.6%)** |
| Apostrophe tokens / distinct types | 860 / 74 |
| Non-ASCII characters / uppercase letters / punctuation other than `'` | 0 / 0 / 0 |
| Rows with digits | 436 (e.g. `35 saal`, `30 rupaye`, `2 3 baje`, `145`, `7 april`) |
| Word count min / p10 / median / p90 / max / mean | 2 / 6 / 20 / 64 / 146 / 28.4 |
| Clips with < 3 words / < 2 words | 9 / 0 |
| Total words (train) | 130,533 |

Top apostrophe tokens: `it's` 191, `i'm` 120, `that's` 101, `don't` 93, `let's` 53, `you're` 33,
`what's` 21, `there's` 21, `he's` 21, `they're` 18, `i've` 17, `we're` 15, `can't` 13, `she's` 12,
`i'll` 10, `we've` 9, `we'll` 8, `ma'am` 7, `doesn't` 7, `didn't` 7, `who's` 6, `won't` 5, `god's` 4,
`cane's` 3, `i'd` 3, `they've` 3, `you've` 3, `today's` 2, `pakistan's` 2, `haven't` 2, `isn't` 2,
`everyone's` 2, `everybody's` 2, `wouldn't` 2, `ain't` 2, `wife's` 2, … (possessives such as `god's`,
`cane's`, `pakistan's`, `mcdonald's` also occur and keep their apostrophe).

`resplit_azizkhan.py::clean_text` therefore: NFC → curly/modifier apostrophes to ASCII `'` → Urdu/Arabic
digits to ASCII → lowercase → drop everything except `[a-z0-9' ]` → strip leading/trailing apostrophes
per token → re-attach apostrophes to space-split contractions (`it s→it's`, `i m→i'm`, `don t→don't`,
`ma am→ma'am`, `can t→can't`, …). Verified on test strings:
`"I’m fine -- don’t worry, ma’am!" → "i'm fine don't worry ma'am"`.

### 2.3 The current clean train duplicates Azizkhan 2×

`clean_stats.json`: `train_rows: 21226`, `train_azizkhan_rows: 9074 = 2 × 4,537`,
`train_us_rows: 12152`; `train_hours: 56.84` counts Azizkhan twice. The clean pipeline kept 4,537 of
4,596 Azizkhan train clips (drops: `drop_long` 53, `drop_ratio` 4, `drop_repeat` 1, `drop_numeric` 1)
and 124 of 130 val clips (`drop_long` 6). `data_backup/whisper_train_combined.jsonl` has 4,596 Azizkhan
rows once, but `clean/train.jsonl` and `qwen_train.jsonl`/`whisper_train.jsonl` have them twice.

**Release rule:** each Azizkhan clip appears **exactly once**. If a training recipe wants 2× weight,
use a sampler weight (`suggested_sampling_weight: 2.0` hint in the manifest), never duplicate rows.
The 4,537 / 124 expected accepted counts are consistent with the script's guards (same thresholds:
28.0 s, 2–199 words, repeat/numeric loops, length ratio 0.4–1.8 vs `source_text`).

### 2.4 Content duplicates inside Azizkhan train

Local backup scan: **11 exact duplicate text groups / 23 rows**, e.g. `arrange arrange arrange`,
`thank you yaar sanam tumhara to mujhe nahi pata`, `loha jo hai wo aisi dhaat hai jo loha is the`,
`bohat hi kind hearted hain nimra ke dost bhi hain shayad nimra ne zikr kiya ho`, plus identical text
under *different* speakers (e.g. the `study study karte ho very good sawaal laaye ho beta ji …` and
`karenge assalam alaikum …` pairs seen in `qwen_train_combined.jsonl`). Some are repeated programme
lines, some are the same source content attributed to a different speaker. Exact text and 13-gram
overlap must therefore be **content edges** in the split graph, not just per-speaker edges.

### 2.5 Speaker IDs need normalization, category aliases and cross-source linkage

- HF `speaker` is an UrduSpeech identifier, expected in the US-CS form `CATEGORY/SPEAKER_<n>`
  (e.g. `COMEDY_SHOW/SPEAKER_0060`; `norm_speaker` in `colab/build_clean_dataset.py` splits on `/`,
  so a bare `SPEAKER_<n>` is possible too — the script handles both and falls back to `category` /
  `clip_id`). Audio filenames use both zero-padded and plain numbers (`SPEAKER_0001` 4,507 rows vs
  `SPEAKER_8` 89 rows) → normalize `SPEAKER_0*(\d+) → SPEAKER_\1`.
- Category spellings vary (`VLOG` / `VLOGS`, `COMEDYSHOW` / `COMEDY_SHOW`, `YOUTUBEREVIEWS` /
  `YOUTUBE_REVIEW`, `ROADSIDE` / `ROADSIDE_INTERVIEW`, `PODCAST` / `Podcast`, `PROSES` / `PROSE`,
  `INTERVIEWS` / `INTERVIEW`). Speaker identity must be built on the **canonical category**, otherwise
  the same speaker splits into two components.
- **Cross-source speaker overlap (important for WP-SPLIT).** Azizkhan audio is drawn from the same
  UrduSpeech speaker pool as US-CS/US-Std/US-EngPk. A filename-derived local check found **1,981 of
  2,454 `corpus_US-CS` Azizkhan train clips (80.7%)** share a `(category, SPEAKER_n)` key with a speaker
  in `data_backup/urduSpeech_roman.jsonl` (16,021 rows, 2,118 speakers) — 1,100 distinct speaker pairs.
  The local check is a lower bound (category parsed from filenames); the script computes the exact
  overlap from the HF `speaker` field and exports `urdu_speech_speaker_key = urdu:<CAT>/SPEAKER_<n>`
  on every row. **WP-SPLIT must union Azizkhan and UrduSpeech components on this key** so a speaker
  cannot be in train in one source and in test in another.
- Clip-key collisions are not audio duplicates: 32 Azizkhan clips share speaker+category+sequence with
  a US-CS clip, but the transcripts differ (mean character similarity 0.11; none > 0.8) — sequence
  numbers are per-subset. Real audio overlap (same UrduSpeech source clips) must still be checked by
  WP-AUDIO with hashes/Chromaprint on the Colab audio.
- Namespacing: release `speaker_id = az:<CATEGORY>/SPEAKER_<n>`; `original_speaker_id` keeps the raw HF
  value; `urdu_speech_speaker_key` is the shared key (BLUEPRINT stage 2: namespace per source).

### 2.6 Residual label risk in tier G

- `human_corrected=True` is rare; `flagged=True` means the clip was auto-flagged and then listened to
  and kept. Everything else (`G-base`) passed the lexicon + LLM + validator + automatic CER check, and
  only a random 100-clip spot check (9% needed a fix, 0.35% of words) sampled it. Unflagged ≠ error-free
  (card's own "Known limits").
- Round-2 auto-check used the authors' own round-1 models, so it is not an independent check.
- Look-alike words (`is/us`, `in/un`) were decided by Whisper agreement — a model-in-the-loop choice
  inside a tier-G label.
- `text` has no punctuation and lower-case only; `text_tagged` has `[brackets]` — do not train on
  `text_tagged`.
- Digits are written as digits in the label (`35`, `2 3`, `145`); the evaluation normalizer must keep
  digits as tokens and reviewers must not expand or re-spell numbers unless the audio says otherwise.
- Consequence: tier G is **human-origin, audited**, not "gold" / double-annotated. `human_verified`
  is true only for clips a person actually listened to (author-listened or our audit pass).

### 2.7 Audio handling

- The Colab working copy is `/content/azizkhan_wavs/{train|validation}/{clip_id with /→_}.wav`
  (the local pipeline path ends in `.wav.wav` because `clip_id` already carries `.wav`). These WAVs
  are intermediates: the release must ship 16 kHz mono FLAC (WP-AUDIO/WP-INT), with `audio_sha256`
  (PCM SHA-256 computed by the script when audio hashing is on) and Chromaprint from WP-AUDIO.
- 28.0 s hard cap: clips longer than 28 s are dropped (53 train + 6 val in the earlier clean run).
  Azizkhan is short-clip data; do not chunk.

---

## 3. Audit plan (summary; full detail in `audit_sample_plan.md`)

- **Sample:** 400 clips (BLUEPRINT range 300–500) from accepted release clips (train + dev + test
  components; never from diagnostic val), drawn by `resplit_azizkhan.py --audit-size 400`.
- **Base frame (≈334 clips):** stratified by `category_group` (11 groups) × `english_bin`
  (`0`, `low` ≤0.15, `mid` ≤0.40, `high` >0.40, from `text_tagged` brackets), proportional with
  ≥2 per cell and a 20% cap; inside each cell, selection is balanced across duration bins
  (`<8 s`, `8–16 s`, `16–28 s`).
- **Risk frames (≈66 clips):** oversample `flagged=True` (up to 1/3 of the risk budget, ≤22),
  `author_human_corrected=True` (≤20) and never-corrected pure-Urdu/English-heavy clips (the
  remainder, ≤24+) so error rates for `G-flag-kept`, `G-corr` and the risky end of `G-base` are
  measurable.
- **Modes:** 75% verification (label shown, reviewer edits to what is heard), 25% blind from-scratch
  (label hidden until submit) to avoid anchoring bias.
- **Acceptance criteria:** normalized WER ≤ 5% target (word-weighted, unweighted and
  design-weighted), hard gate > 8%; semantic error rate ≤ 2–3%; per-subtier targets `G-corr` ≤ 3%,
  `G-flag-kept` ≤ 8%, `G-base` ≤ 5%; `high` English bin ≤ 7%; drop rate per stratum ≤ 10%.
  CIs by speaker-clustered bootstrap.
- **Outputs:** `audit_sample.jsonl` (script) → `audit_results.jsonl`, `audit_report.json`,
  `audit_report.md` (reviewer + WP-QA); repaired transcripts become `G-audited-repaired`; dropped
  clips leave the release and are removed from their component (component stays whole).

---

## 4. Label tier G — definition and fields

**G = human-origin Roman-Urdu labels.** The transcript was written/corrected by the Azizkhan22
authors (hand-curated lexicon + LLM context resolution + validator + listening review), not produced
by a romanization model at annotation time. Tier G is audited on a stratified sample, not
double-annotated (BLUEPRINT). Every accepted Azizkhan clip is `label_tier = "G"`.

| `label_subtier` | Condition (author flags) | `human_verified` | `verification_source` | Meaning |
|---|---|---|---|---|
| `G-corr` | `human_corrected=True` | `true` | `author_corrected` | Author listened and fixed the transcript after listening |
| `G-flag-kept` | `flagged=True`, `human_corrected=False` | `true` | `author_flagged_kept` | Auto-flagged, then listened to and kept by the author |
| `G-base` | neither | `false` | `none` | Lexicon + LLM + validator + auto-check only; not individually listened |
| `G-audited` | audit verdict `pass` (any subtier) | `true` | `audit_pass` | WP-AZ reviewer listened and accepted the text as-is |
| `G-audited-repaired` | audit verdict `repair` | `true` | `audit_repair` | WP-AZ reviewer supplied the corrected transcript; it replaces `normalized_transcript` |

Notes:
- `author_listened = human_corrected or flagged` is inferred from the two HF booleans; it means a
  person listened to the clip, not that every word was re-transcribed from scratch.
- `human_verified` is **never** set from `label_tier` alone. `reviewer_id` is `null` until a WP-AZ
  audit is done, then `sha256(reviewer_name + salt)[:12]`.
- `romanization_models: []`, `confidence: null`, `confidence_features: {}` for tier G (no model
  produced the label; confidence calibration uses the audit results).
- `original_transcript` (raw HF `text`), `romanized_transcript` (= `original_transcript`, human-origin),
  `normalized_transcript` (BLUEPRINT convention) are all kept; `text_tagged` and `source_text_urdu`
  are kept for provenance/features only.
- Do not call tier G "gold" or "human-verified test": the card itself says unflagged clips can still
  contain errors, and only 7/130 val clips were human-corrected.

---

## 5. Speaker + content resplit plan

Implemented in `resplit_azizkhan.py`. Steps:

1. **Load** `Azizkhan22/roman-urdu-cs-asr` at revision `bf56492c…a3c3a` (train + validation). Optional
   PCM `audio_sha256` per clip (default on; `--skip-audio-hash` to disable).
2. **Clean + QC** per clip: NFC, digits to ASCII, curly → ASCII apostrophes, lowercase, keep ASCII
   apostrophes in English contractions, drop other punctuation. Drops (same keys as `clean_stats.json`):
   `drop_long` (> 28.0 s), `drop_bad_duration`, `drop_mixed_script` (Arabic/Devanagari in raw text),
   `drop_empty`, `drop_short` (< 2 words), `drop_long_200` (≥ 200 words), `drop_repeat`
   (8× same word or 5× same 2/3-gram), `drop_numeric` (8 consecutive ascending digits),
   `drop_ratio` (word ratio vs `source_text` outside 0.4–1.8). Drops are written to `dropped.jsonl`
   with reason and raw text snippet.
3. **Normalize**: `speaker_id = az:<CANONICAL_CATEGORY>/SPEAKER_<n>`, `original_speaker_id`,
   `urdu_speech_speaker_key`, `category`, `category_group`, `source_subset`, `domain`,
   `english_ratio` (+ `english_bin`), `number_flags`, `qc_flags`, `colab_audio_path`.
4. **Components (union-find, whole-component splits):**
   - speaker edges: same `speaker_id` (canonical category aliases applied);
   - exact normalized-text duplicates;
   - 13-word shingle overlap (BLUEPRINT leakage definition; inverted index);
   - near-duplicate text: MinHash-LSH (48 permutations, 24 bands × 2 rows, pure stdlib) on 5-word
     shingles, candidates verified with exact Jaccard ≥ 0.80 (`--near-dup-threshold`, `--no-near-dup`);
   - identical audio bytes: same `audio_sha256` (when audio hashing is on).
   Component ID `azc_<sha1(seed | sorted clip_ids)[:12]>`; deterministic for a given seed.
   *Note:* the `urdu_speech_speaker_key` is exported for WP-SPLIT to union Azizkhan with US-CS /
   US-Std / US-EngPk components across sources (§2.5); within Azizkhan it adds no edges beyond the
   speaker edges.
5. **Split assignment (default 96% / 2% / 2% of hours):**
   - `test` and `dev` components are drawn first (test before dev) by
     `select_components_for_split`: candidates must have `max_speaker_clips ≤ 5` (test),
     `max_speaker_hours ≤ 5%` of the test target (test), and `hours ≤ 15%` of the split target
     (`--max-component-share`); remaining candidates are grouped by size class (single / small
     2–5 / medium 6–15 / large 16+ clips) with class quotas proportional to eligible hours, then
     interleaved round-robin across category groups in seeded-shuffle order until each quota is met;
   - every other component goes to `train`; no component is ever split across splits;
   - `--no-test` builds train/dev only; `--strict-test` restricts test to components where every clip
     is author-listened (`G-corr`/`G-flag-kept`); `--dev-frac`, `--test-frac` are configurable.
   - Achieved targets/assigned hours and under-fill notes are written to `split_assignment`.
6. **Diagnostic val (original validation split):** cleaned and written only to
   `manifest_diagnostic_val.jsonl` with `split = "diagnostic_val"`, `counts_toward_core = false`,
   `diagnostic_only = true`. It never enters components, train, dev or test. Each val clip is checked
   for exact-text, 13-gram, audio-hash and speaker overlap with the release rows
   (`diagnostic_overlap`, `diagnostic_clean`); the summary reports val speaker skew
   (`top_speaker_share`), `author_human_corrected_true`, `author_flagged_true`, `human_verified_true`.
   If a val speaker ever appears in the release, the summary shows it (`overlap_speaker_id`) — the
   script does not silently drop anything.
7. **Audit sample** (see §3 and `audit_sample_plan.md`): 400 clips, base + risk frames, duration
   balance inside cells, inclusion probability and design weight per clip.
8. **Outputs** (`--out-dir`, default `/content/azizkhan_resplit`):
   `manifest_train.jsonl`, `manifest_dev.jsonl`, `manifest_test.jsonl`,
   `manifest_diagnostic_val.jsonl`, `audit_sample.jsonl`, `audit_design.json`, `components.jsonl`,
   `dropped.jsonl`, `split_summary.json`, `split_freeze.sha256` (per-file sha256 + combined freeze
   hash). Every manifest row carries the BLUEPRINT provenance fields: `clip_id`, `source_dataset`,
   `source_revision`, `source_file`, `source_split`, `source_clip_id`, `source_subset`,
   `source_license`, `license_attribution`, `original_transcript`, `original_script`,
   `romanized_transcript`, `normalized_transcript`, `text_tagged`, `source_text_urdu`, `category`,
   `category_group`, `speaker_id`, `original_speaker_id`, `urdu_speech_speaker_key`, `duration_sec`,
   `sample_rate`, `audio_sha256`, `audio_fingerprint` (null; WP-AUDIO fills), `n_words`,
   `english_ratio`, `english_bin`, `duration_bin`, `domain`, `number_flags`, `qc_flags`, `label_tier`,
   `label_subtier`, `human_verified`, `verification_source`, `reviewer_id`, `author_human_corrected`,
   `author_flagged`, `author_listened`, `author_flags_known`, `romanization_models`, `confidence`,
   `confidence_features`, `content_component_id`, `split`, `counts_toward_core`, `diagnostic_only`.
9. **Summary/leakage checks** in `split_summary.json`: per-split clips/hours/speakers/components,
   category/domain/english/duration/subtier distributions, max clips per speaker, max speaker share of
   hours, zero-overlap checks (speaker, component, exact text, audio sha256 across train/dev/test),
   `test_readiness` (how many test clips are human-verified vs audit-pending), audit design, and
   `split_freeze_sha256`.

### Colab run commands

```bash
# full run (writes manifests + audit sample to Colab disk)
python dataset_build/sources/azizkhan/resplit_azizkhan.py --out-dir /content/azizkhan_resplit

# summary only, nothing written, no audio decode (fast first look)
python dataset_build/sources/azizkhan/resplit_azizkhan.py --dry-run --skip-audio-hash

# train/dev only, strict test (author-listened components only), 500-clip audit
python dataset_build/sources/azizkhan/resplit_azizkhan.py --no-test --audit-size 500
python dataset_build/sources/azizkhan/resplit_azizkhan.py --strict-test --test-frac 0.02
```

`--dry-run` runs the whole pipeline, prints a digest plus the full summary JSON, and writes no files.
`--input-jsonl` loads a local JSONL instead of HF (offline smoke tests; no audio hashing).

### Local smoke test (what was verified here, not dataset facts)

`resplit_azizkhan.py` was compiled and run offline on a temp JSONL built from the 4,596 Azizkhan
rows in `data_backup/whisper_train_combined.jsonl` with reconstructed speaker/category and **synthetic**
durations and author flags (the local backup has neither), plus 130 rows marked validation. Results
of that smoke run (artifacts only, do not cite as dataset numbers): pipeline completes, `--dry-run`,
`--no-test`, `--strict-test`, `--limit`, and `--help` work; two runs produce the identical
`split_freeze_sha256` (deterministic); apostrophes survive cleaning (`it's`, `i've`, `ma'am`, `i'm`);
no disallowed characters in `normalized_transcript`; zero speaker/component/exact-text/13-gram
overlap across train/dev/test; audit sample = 400 unique release clips (334 base + 20 corrected +
22 flagged + 24 uncorrected risk; 300 verification / 100 blind) spanning all 11 category groups and
4 English bins; test split respected ≤5 clips/speaker and ≤5% hours per speaker; `diagnostic_val`
overlap flags fired correctly. Real counts (expected 4,537 train + 124 val accepted; actual component
merges, speaker overlap with US-CS, real audit strata) are produced by the Colab run.

---

## 6. Recommended release handling

1. **No 2× duplication.** Release each accepted Azizkhan clip exactly once (`duplicated_rows = 0` in
   the summary). Put `suggested_sampling_weight: 2.0` (or a sampler hint) in the training recipe if the
   earlier 2× recipe is to be reproduced; never duplicate rows or count Azizkhan hours twice.
2. **Splits:** use the script's `train` / `dev` / `test` components for Azizkhan rows; WP-SPLIT unions
   them with other sources on `urdu_speech_speaker_key` (and content/audio edges) before freezing the
   final release split. Keep `manifest_diagnostic_val.jsonl` as the `diagnostic_val` slice only:
   `counts_toward_core = false`, never in train, never the primary test, always reported with
   speaker-clustered uncertainty (or no CI) and with its speaker skew disclosed.
3. **Tier G in the release card:** "human-origin Roman-Urdu labels (tier G), audited on 400 clips;
   `human_verified` is true only for author-listened or audit-passed clips". Do not describe G-base
   clips as human-verified.
4. **Test readiness:** default test components are mostly `G-base` (`test_readiness.status =
   "G-unaudited: …"`). Either (a) audit all Azizkhan test clips (~100 clips; the 400-clip audit
   already includes ~10–20 test clips), (b) run `--strict-test` so only author-listened components
   go to test (test will be under target: expect ~0.15 h instead of ~0.2 h), or (c) keep Azizkhan test
   components out of the core human-verified test and let US-CS/FLEURS/test-kit clips carry the
   360-clip human-verified test. Do not present unaudited G-base test clips as human-verified.
5. **Audit-driven cleanup:** apply audit verdicts to the manifests: `pass` → `human_verified=true`,
   `verification_source=audit_pass`, `label_subtier=G-audited`; `repair` → replace
   `normalized_transcript` with the reviewer's corrected text, `label_subtier=G-audited-repaired`,
   `human_verified=true`; `drop` → remove clip from the release, keep its component whole, recompute
   hours and `split_freeze_sha256`. If the audit fails a gate (§3), tighten by excluding the failing
   stratum (e.g. never-corrected `high`-English clips) and re-audit, or restrict the release to
   author-listened + audit-passed clips.
6. **Audio packaging (with WP-AUDIO/WP-INT):** 16 kHz mono FLAC, ≤ 28.0 s, `audio_sha256` from this
   script, Chromaprint/embeddings from WP-AUDIO, cross-source audio duplicate check against US-CS
   before freezing splits.
7. **Licensing / attribution:** every row carries `source_license: "CC-BY-4.0"` and
   `license_attribution` (UrduSpeech arXiv:2605.17846 + Azizkhan22/roman-urdu-cs-asr). Include the
   CC-BY-4.0 text and citation in the release NOTICE (WP-LIC/WP-CARD).
8. **Provenance fields:** keep `original_transcript`, `original_speaker_id`, `source_clip_id`,
   `source_revision`, `source_subset`, `text_tagged`, `source_text_urdu`, `human_corrected`,
   `flagged` so any downstream disagreement can be traced back to the HF row.
9. **Do not** use `text_tagged` as a target, do not use `source_text_urdu` as a Roman target, do not
   strip apostrophes, do not treat `diagnostic_val` as a test set, and do not count Azizkhan hours
   twice.

---

## 7. Open items / hand-offs

| Item | Owner | Note |
|---|---|---|
| Run `resplit_azizkhan.py` on Colab, archive `/content/azizkhan_resplit/*` to Drive/HF | WP-AZ / WP-INT | real counts, real `urdu_speech_speaker_key` overlap with US-CS |
| Union Azizkhan + UrduSpeech components on `urdu_speech_speaker_key` | WP-SPLIT | §2.5; ~80% of US-CS Azizkhan clips share a speaker key with US-CS |
| Cross-source audio duplicate check (hash/Chromaprint) | WP-AUDIO | same UrduSpeech source pool; clip-key collisions were not duplicates |
| Human audit of the 400-clip sample (bilingual reviewer) | WP-TEST / WP-QA | `audit_sample_plan.md` |
| Adopt/deny apostrophe convention in the spec + evaluation normalizer | WP-SPEC | §2.2; `it's`, `i'm`, `don't`, `ma'am` kept |
| Fix or annotate `ahsan_17b` benchmark summary (`audio_hours: 0.0`) | WP-QA (not WP-AZ) | §2.1 |
| Replace clip-level CIs on Azizkhan val with speaker-clustered CIs or none | WP-QA / WP-CARD | §2.1 |
| Attribution + license text in NOTICE / dataset card | WP-LIC / WP-CARD | CC-BY-4.0, arXiv:2605.17846 |
