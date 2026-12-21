# WP-QA — Audit Scripts and Metrics Outline

Companion to [`plan.md`](plan.md) and [`qa_checklist.json`](qa_checklist.json). This document specifies **what to run, on what inputs, with which metrics and thresholds**, for every QA verifier named in the checklist. It is an implementation outline, not yet code; scripts run on Colab `/content` against the frozen release-candidate snapshot (never downloading data to the local PC).

---

## 0. Common contract for every script

| Item | Rule |
|---|---|
| Location | Planned under `dataset_build/qa/scripts/` (text only); executed from Colab against `/content/work/release_repo` or `/content/qa_staging`. |
| Interpreter | Python 3.10+; dependencies listed in `plan.md` §8; versions recorded in every report. |
| CLI shape | `python <script>.py --snapshot <dir> --out <report_dir> [--seed 20261220] [--workers N] [--verify-upstream]`. Read-only on the snapshot; outputs only to `--out` or Colab scratch. |
| Determinism | Fixed `--seed`; canonical JSON (`sort_keys=True`, UTF-8, fixed float rounding); inputs identified by SHA-256; no wall-clock values inside hashed bodies. |
| Report envelope | `{schema_version, script, script_version, script_sha256, generated_at_utc, run_id, inputs:[{path,sha256}], params:{...}, summary:{...}, findings:[...], exit_code}`. |
| Findings | One object per violation/candidate: `{check_id, clip_id(s), metric, observed, threshold, detail, evidence_ref}`; large lists go to CSV next to the JSON. |
| Exit codes | `0` all checks pass; `1` at least one hard check fails; `2` warnings/conditional only; `3` script/input error (treated as `blocked` by `run_all.py`). |
| Secret hygiene | Never print HF tokens or matched secret values. Secret findings contain only `{file, line, pattern_id, line_sha256}`. Token read only from `~/.cache/huggingface/token` or env. |
| Missing data | Never skip silently: a missing input or unhashable artifact produces `status=blocked` for the dependent checks. |
| Output location | Aggregate JSON/CSV/MD to `dataset_build/qa/reports/<run_id>/`; raw audit exports and per-clip tables stay on Colab/Drive. |

**Shared library `qa_common.py`:**
- Streaming manifest loader (JSONL → typed rows; validates 39 schema fields; rejects duplicate `clip_id`).
- `canon_json()`, `sha256_bytes/file`, `hash_sample(df, n, seed)`.
- `load_normalizer(path, expected_sha256)` → callable; refuses mismatch (LABEL-03/EVAL-08).
- WER/CER: token-level Levenshtein with S/D/I backtrace, directional and symmetric WER, CER, exact match; optional weighted variants.
- `cluster_bootstrap(metric_fn, clusters, B=2000, seed, strata=None)` → point estimate + percentile 95% CI + `n_clusters`, `n_clips`, `n_resamples`, `resample_unit`.
- `write_report()`, `redact()`, `add_finding()`, `jsonschema` helpers.
- `join_key` helper: release `clip_id` (`prefix + pcm_sha256[:16]`) vs WP-TEST manifest IDs joined on `pcm_sha256`/`audio_sha256`.

---

## 1. `license_check.py`

**Checks:** LIC-01, LIC-02, LIC-03, LIC-04, LIC-05, LIC-06, LIC-07, LIC-08, LIC-09, LIC-10, LIC-11, LIC-13, LABEL-14, LABEL-15, LABEL-16, LABEL-17.

**Inputs:** release manifests (`clips.*.jsonl`), `licensing/source_registry.json`, `licensing/licenses/*`, `licensing/snapshots/*`, release `LICENSE`, `NOTICE.md`, `ATTRIBUTION.md`, `licenses/*`, `README.md`, `DATASHEET.md` (if present), `CHANGELOG.md`, `croissant.json`, `stats/dataset_stats.json`, `splits/split_manifest.json`, `release_record_v*.json`, upstream file ledgers (US-CS resume ledger, WP-AZ resplit ledger), text artifacts under `dataset_build/` and release staging for secret scan.

**Run on:** Colab (CPU). Upstream re-verification (`--verify-upstream`) needs network + token from file/env; downloads go only to Colab temp and are deleted.

**Algorithm / metrics:**
1. **Provenance completeness (LIC-01, LIC-11):** for every row assert non-empty/typed values for `clip_id, source_dataset, source_revision, source_file, source_license, source_split, license_attribution (>=20 chars), original_transcript, original_script, romanized_transcript, normalized_transcript, domain, english_ratio, label_tier, human_verified, romanization_models, confidence, confidence_features, audio_sha256, pcm_sha256, duration_sec, sample_rate, channels, bits_per_sample, audio_format, audio_encoding, speaker_id, content_component_id, split, parquet_shard, wds_shard, wds_key, schema_version, release_version, number_flags, qc_flags`; `original_speaker_id` null only with `speaker_unknown` flag; `audio_fingerprint` null only with `fingerprint_missing` flag.
2. **Revision pinning (LIC-02):** HF sources (`Azizkhan22/...`, `UrduSpeech/...`, `google/fleurs_ur_pk`, `mozilla/common_voice_ur`) require `^[0-9a-f]{40}$`; other sources require registry snapshot hash match. Registry `access_date` ISO-8601; snapshot files exist with matching SHA-256; US-CS ledger reconciles files (no gaps/overlaps).
3. **License allowlist (LIC-03, LIC-04):** per-source mapping from registry; allowed `{CC-BY-4.0, CC0-1.0}` + pre-approved permissive list; reject NC/ND/SA/research-only/unknown; source allowlist = schema enum minus unapproved CV; forbidden-source scan of manifests/docs for `csalt`, `shunyalabs`, `IndicVoices`, `Common Voice` (if registry status != approved), TTS/synthetic markers. Zero rows.
4. **Registry bijection (LIC-05):** manifest sources ↔ registry entries (approved, URL, revision, license id/url, snapshot path+hash, terms, attribution template). Report unregistered sources and approved-but-unused sources.
5. **Attribution & release license (LIC-06):** every source present has a block in `ATTRIBUTION.md` and `NOTICE.md`; per-row `license_attribution` equals registry template; `LICENSE` is CC-BY-4.0; `licenses/` contains verbatim CC-BY-4.0 (+ CC0 if CV); README YAML `license: cc-by-4.0`; `croissant.json` license matches.
6. **Azizkhan integrity (LIC-07):** count rows by upstream `source_file`/hash; duplicates = violations; Azizkhan hours ≤10.5 h; all Azizkhan rows tier G, `human_verified=false`, `romanization_models=[]`, `original_script=roman`; ledger reconciliation with WP-AZ.
7. **Upstream split mapping (LIC-08):** crosstab `source_dataset × source_split × split`; FLEURS `test` only in `external_test`; Azizkhan `val`/`validation` absent from core splits; duplicate `(source_dataset, source_revision, source_file)` with differing transcripts/audio = violation.
8. **Label provenance (LABEL-14/15/16/17):**
   - Tier S: `role=candidate` entries count in [4,5]; distinct `model_family` ≥3; one `consensus_medoid`; `qwen3.5-0.8b`-style family ≤1 voter; `confidence_features.n_candidates>=4`, `n_model_families>=3`; prompt/model/output hashes present; temperature 0.
   - Confidence: `[0,1]`; all 12 `confidence_features` keys present; S rows have `calibration_version`, `calibrated_probability`, `calibration_bucket`; calibration report present and its calibration set disjoint from test (join hashes).
   - Repair: rows with `judge_repair_spans>0` or `source_label_repaired` must have judge model/prompt hash, before/after spans, reverify evidence; no full-transcript regeneration markers; count and rate by source/domain reported.
   - Originals: seeded sample of ≥200 rows + all repaired rows compared to upstream snapshot/ledger; report diffs; zero unexplained changes.
9. **Secret scan (LIC-09):** walk text files (skip binaries >5 MB, skip `.git`), regexes: `hf_[A-Za-z0-9]{20,}`, `HF_TOKEN\s*=`, `Authorization:\s*Bearer`, `-----BEGIN .*PRIVATE KEY-----`, `api[_-]?key\s*=`. Output only file/line/pattern_id/line_sha256; never the value.
10. **Upstream re-verification (LIC-10, optional flag):** sample ≥50 rows (≥10/source) + all repaired; HF API at pinned revision; compare file presence, license metadata, transcript hash, audio hash (documented resample/trim allowed); drift count must be 0.
11. **Metadata PII (LIC-13):** scan `speaker_id`, `original_speaker_id`, `reviewer_id`, `license_attribution`, docs for emails/phones/real-name patterns and placeholder reviewer hashes (`rev_000000000000`, `rev_[0-9a-f]{12}` only); salt-absence check.

**Outputs:** `license_report.json`, `provenance_gaps.csv`, `tier_provenance.csv`, `azizkhan_ledger_check.json`, `upstream_drift.csv`, `token_scan.json`.

**False-positive controls:** quoted license texts and docs contain words like "IndicVoices" in exclusion notes — forbidden-source scan inspects manifests/audio/card claims, not negative disclaimers; reviewer notes are allowed to discuss tokens only in redacted form.

---

## 2. `script_check.py`

**Checks:** LABEL-01, LABEL-02, LABEL-03, LABEL-04, LABEL-05, LABEL-13, LABEL-18, TEST-10.

**Inputs:** release manifests, WP-SPEC normalizer (`normalize_eval`) + expected SHA-256 + version, allowed-char regex + spec hash, review exports merged hash (for TEST-10 join), PII pattern list.

**Algorithm / metrics:**
1. **Character scan (LABEL-01/02):** for `romanized_transcript` and `normalized_transcript`, classify every codepoint: ASCII `a-z`, `0-9`, space, apostrophe U+0027, hyphen (if spec), other printable ASCII punctuation, non-ASCII Latin/diacritics, Arabic/Urdu blocks (0600–06FF, 0750–077F, 08A0–08FF, FB50–FDFF, FE70–FEFF), Indic blocks (0900–0DFF etc.), CJK/Cyrillic/Greek/Hebrew/Thai, fullwidth FF00–FFEF, control (<0x20, 0x7F), zero-width/bidi (200B–200F, 202A–202E, 2060–2069, FEFF), NBSP (00A0), curly quotes (2018/2019/201C/201D). Any count >0 is a violation; aggregate counts by codepoint and list offending clip IDs.
2. **Normalizer equality (LABEL-03):** `normalize_eval(romanized_transcript) == normalized_transcript` for 100% rows; report count and first 50 diffs; verify normalizer file SHA-256.
3. **Format rules (LABEL-04/05):** lowercase only; single internal spaces; no leading/trailing space; no tabs/newlines; no double spaces; ASCII digits only (Urdu digits ۰-۹ U+06F0–06F9 and Arabic-Indic ٠-٩ U+0660–0669 are violations); no sentence punctuation `. , ? ! ; : " ( ) [ ] { } / \ _ @ # $ % ^ & * + = < > | ~ \``; apostrophe only between letters (contractions/possessives); hyphen only per spec regex; non-empty, length ≥2 chars, ≥1 token. Report single-token share by source/domain (visibility, not failure).
4. **Tier consistency (LABEL-13):** apply table: `G` ⇒ source Azizkhan, `human_verified=false`, `romanization_models==[]`, split ∈ {train,dev}; `S` ⇒ `human_verified=false`, `reviewer_id` null or `^rev_[0-9a-f]{12}$` only with `human_audit_sample` flag; `H` ⇒ `human_verified=true`, `reviewer_id` valid, split=test; P count=0; Azizkhan ⇒ G.
5. **H-row spec + archive join (TEST-10):** H rows pass checks 1–3; join `reviewer_id` + `normalized_transcript` + `transcript_sha256` to merged review exports (transcript_sha256 = SHA-256 of normalized transcript or documented final transcript; mismatch count must be 0).
6. **PII scan (LABEL-18):** regexes on `normalized_transcript`: CNIC `[0-9]{5}-[0-9]{7}-[0-9]`, 13-digit CNIC-like, mobile `(+92|0092|0)?[- ]?3[0-9]{2}[- ]?[0-9]{7}`, email, URL, `@handle`; flagged rows → manual review ledger; unresolved count must be 0. Spoken ordinary numbers (prices, years, quantities) are not PII.

**Outputs:** `script_report.json`, `offenders_nonlatin.csv`, `offenders_format.csv`, `tier_consistency.csv`, `pii_candidates.csv`.

**Edge cases:** `original_transcript` (may be Urdu) is never scanned by LABEL-01/02; only label fields. A curly apostrophe U+2019 is non-ASCII → violation (must normalize to `'` or drop). Zero-width characters inside labels are always violations even if visually Latin.

---

## 3. `degeneration_check.py`

**Checks:** LABEL-06, LABEL-07, LABEL-08, LABEL-09, LABEL-10, LABEL-11, LABEL-12.

**Inputs:** release manifests, G-tier calibration statistics (length/word ratios, back-transliteration similarity percentiles), refusal/meta regex list (versioned + hash), WP-VER judge flags + resolution ledger, ASR cross-check outputs (model IDs, transcripts, token coverage), WP-SPEC English lexicon/tagging + phonetic key, optional audio alignment for chunked clips.

**Algorithm / metrics (per clip, streaming; all thresholds versioned):**
1. **Repetition loops (LABEL-06):** token list T (normalized). Compute: longest run of identical consecutive tokens; count of repeated 3-grams for clips with |T|≥12 (flag if any 3-gram count ≥3); unique-token ratio (flag <0.35 if |T|≥12); `len(zlib.compress(text.encode()))/len(text.encode())` (flag <0.25 if |T|≥20); longest identical character run (flag ≥6); 2-token alternating cycle count (flag ≥4). Any unresolved flag = violation.
2. **Numeric loops (LABEL-07):** consecutive digit-token run ≥6; single digit run length ≥12; repeated digit block (`(digits){3,}`) ≥3 repeats; digit-token share >0.40. Unless explicitly matched to source numbers and human-reviewed → unresolved violation.
3. **Refusal/meta/markdown (LABEL-08):** case-folded regex list: `i am sorry`, `i'm sorry`, `i cannot`, `i can't`, `as an ai`, `here is`, `here's the`, `sure,`, `certainly`, `translation:`, `romanized:`, `roman urdu:`, `note:`, `assistant`, `prompt`, ```` ``` ````, leading `#`/`- `/`* `, JSON braces/brackets around text, `http://`, `https://`, `www.`, emoji ranges. Matches → flag; resolution required (repair/drop or documented false-positive with reviewer hash).
4. **Truncation (LABEL-09):**
   - `char_ratio = len(romanized) / len(original_transcript)` (Urdu chars; for G-tier roman source use calibration-specific ratio), `word_ratio = |T| / |source_words|`.
   - Thresholds from G-tier calibration: outside `[p0.5, p99.5]` of G, or hard bounds `[0.55, 1.80]` char / `[0.70, 1.40]` word → flag.
   - Back-transliteration: use WP-VER's pinned back-transliteration (or deterministic Urdu-Roman mapping); similarity = normalized character edit similarity / chrF; flag below `G_p1 − margin` or absolute floor (documented in calibration file).
   - ASR cross-check: token coverage `= 1 - WER(asr, label)` and tail coverage (fraction of reference tokens in the last 20% of the label present in either ASR output); flag tail coverage <0.70 or coverage <0.70.
   - Judge "truncated" flags: all must be resolved.
   - Heuristic end-fragment list (e.g. label ending in dangling postposition/conjunction `aur, ke, ko, se, mein, par, ka, ki, hai, tha, ne, ko` without following content) → advisory flag for human review, not automatic fail.
5. **Numeric fidelity (LABEL-10):** extract digit sequences from label (`[0-9]+`); extract numeric values from source: ASCII digits, Urdu digits ۰-۹ / ٠-٩ (map), and a number-word lexicon (Urdu/Roman/English) where applicable; compare multisets. Label number absent from source, or source numeric token missing in label (unless spec spells it out and ledger documents) → flag. Resolution ledger required; zero unresolved.
6. **English-island preservation (LABEL-11):** tag English tokens via WP-SPEC lexicon/tagger. Candidate flags: (a) ASR cross-check disagrees on an English-tagged token (ASR gives standard English spelling, label gives transliteration or vice versa); (b) judge flag; (c) label token is English-like but OOV/misspelled relative to lexicon and appears inside an English island; (d) source has Latin-script English token that label transliterated. All candidates need resolution; zero unresolved.
7. **Copied/duplicate text (LABEL-12):** group by `normalized_transcript`; any group with |T|≥4 tokens → violation; any group spanning >1 split → violation; groups with |T|≤3 tokens allowed only within one split and with distinct `pcm_sha256` (listed in appendix); transcript equal to `clip_id`, `source_file`, prompt template text, or equal to another row's `original_transcript` where label should differ → violation.
8. **Resolution ledger check:** a flagged row is resolved only if (a) absent from release manifest (dropped), or (b) present with a new label and re-verification evidence (back-transliteration + multi-model agreement + judge spans), or (c) present with a documented false-positive pass signed by 2 reviewers (hashed IDs). Unresolved = flagged and present without evidence.

**Outputs:** `degeneration_report.json`, `flags_repetition.csv`, `flags_numeric.csv`, `flags_refusal.csv`, `flags_truncation.csv`, `flags_english_islands.csv`, `duplicate_text_groups.csv`, `flag_resolution_check.json`.

**Edge cases / false-positive controls:** legitimate emphatic repeats ("bohot bohot shukriya", "haan haan haan") sit below run-4 and 3-gram-3 thresholds; short clips (<12 tokens) skip n-gram loop detectors; clips <6 tokens skip ratio detectors; chunked clips are evaluated with parent alignment context and flagged for audit oversampling; thresholds are frozen and hashed before scoring.

---

## 4. `leakage_check.py`

**Checks:** SPLIT-01, SPLIT-02, SPLIT-03, SPLIT-04, SPLIT-05, SPLIT-06, SPLIT-07, SPLIT-08, SPLIT-22.

**Inputs:** release manifests, accepted FLAC store (or Parquet/WDS shards on Colab), WP-AUDIO near-dup pair report + fingerprints + embeddings + extractor versions, WP-SPLIT components/speaker-component map, frozen WP-SPEC phonetic key, calibration pair set.

**Algorithm / metrics:**
1. **Speaker overlap (SPLIT-01, SPLIT-22):**
   - Validate `speaker_id` regex `^[a-z][a-z0-9_]*:[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$`, prefix == source/clip_id prefix; each `speaker_id` ↔ exactly one `original_speaker_id` within one source; `speaker_unknown` rows listed (cap ≤1%, never in test).
   - Pairwise split intersections on `speaker_id`, on `(source_dataset, original_speaker_id)`, and on `speaker_component_id` (from WP-SPLIT map). Any shared value = violation.
   - Speaker graph: verify every speaker-component cluster lies in one split; check cross-source embedding clusters ≥ threshold are merged or adjudicated.
2. **Exact text overlap (SPLIT-02):** inverted index `normalized_transcript → set(split)` over all released rows incl. external_test; any text with >1 split = violation; separately report short (≤3 tokens) overlaps and counts.
3. **13-gram overlap (SPLIT-03):** tokens = `normalized_transcript.split()`; shingles = all contiguous 13-token windows; index `shingle → set(split)`; count shingles with >1 split; also count clip pairs sharing ≥1 shingle and max containment/Jaccard; report share of clips with ≥13 tokens (if <30%, flag the gate as weak evidence and lean on SPLIT-05).
4. **Phonetic 13-gram overlap (SPLIT-04):** map each token through frozen phonetic key (e.g., collapse spelling variants kya/kia, hai/hay, mein/main, nahi/nai — exact rule set from WP-SPEC, hash recorded), recompute 13-grams and overlap count. Zero.
5. **MinHash/LSH near-duplicate content (SPLIT-05):** 5-word shingles; MinHash `num_perm=128`, 32 bands × 4 rows (`datasketch`); candidate pairs verified by exact Jaccard; violations = cross-split pairs with Jaccard ≥0.80; report cross-split pairs ≥0.60 for review; within-split pairs ≥0.80 reported for dedup hygiene. Parameters hashed.
6. **Exact audio duplicates (SPLIT-06):** `pcm_sha256` and `audio_sha256` uniqueness across all manifests; duplicate within or across splits = violation; sample recomputation of both hashes on ≥200 clips via `audio_qc_check`.
7. **Audio near-duplicate overlap (SPLIT-07):**
   - Fingerprints: decode stored `audio_fingerprint` (`chromaprint:v1:<base64url>`) or recompute via `fpcalc -raw`; similarity between fingerprints: normalized cross-correlation / minimum bit-error rate over offset search ±2 s (handles trimming), threshold calibrated (initial ≥0.80 similarity ≈ ≤20% BER); clips <2.0 s without fingerprint handled by embeddings.
   - Embeddings: pinned SSL content embeddings and speaker embeddings; cosine similarity; initial thresholds 0.95 (near-dup content) and 0.95 (same-speaker identity candidate). Thresholds must be calibrated (below).
   - Any cross-split candidate pair above threshold = violation unless 2-reviewer adjudication log marks false positive with scores/notes; unresolved count must be 0.
   - **Calibration:** on Colab, build seeded positives from 50 random clips (FLAC re-encode, ±1–2 s trim, 1–3% speed, light noise, re-chunk at pause) and seeded negatives (different speakers/sentences); sweep thresholds; report TPR/FPR and chosen operating points in `calibration.json`. Re-run 200-clip extractor spot-check against stored fingerprints/embeddings (tolerance documented).
8. **Component integrity (SPLIT-08):** `content_component_id → set(split)` size must be 1; for every edge type (exact text, 13-gram, phonetic 13-gram, MinHash ≥0.80, audio near-dup, speaker) verify endpoints lie in the same split and same content component; report component/clip counts per split.

**Outputs:** `leakage_report.json`, `cross_split_violations.csv`, `near_dup_candidates.csv`, `audio_pairs.csv`, `speaker_intersections.csv`, `component_integrity.json`, `calibration.json`, `short_text_appendix.csv`.

**Edge cases:** external_test (FLEURS) participates in overlap checks (it must not leak into train/dev/test); FLEURS clips are expected to be distinct speakers/content; clips with `speaker_unknown` flagged; audio near-dup false positives (same speaker saying same short phrase) are adjudicated, not auto-waived; short-text exact duplicates are violations for any length per blueprint (SPLIT-02).

---

## 5. `split_check.py`

**Checks:** SCALE-01, SCALE-02, SCALE-03, SCALE-04, SCALE-05, SCALE-06, SCALE-07, SCALE-09, SPLIT-09, SPLIT-10, SPLIT-11, SPLIT-12, SPLIT-13, SPLIT-14, SPLIT-15, SPLIT-17, SPLIT-18, SPLIT-19, SPLIT-20, SPLIT-21, SPLIT-23.

**Inputs:** release manifests, `splits/split_manifest.json`, `splits/split_assignments.parquet`, `splits/components.parquet`, `splits/split_freeze.sha256`, WP-SPLIT `freeze.sha256` + split files, WP-TEST `test_freeze.json` + `test_manifest.jsonl` + `freeze_report.json`, WP-INT `release_record_v*.json`, FLEURS lock manifest, WP-AZ resplit ledger, WP-ENG audit decision, frozen WP-SPEC domain classifier + loanword whitelist, decoded-duration table from `audio_qc_check.py`, stats JSON, card/CHANGELOG for freeze hash quoting.

**Algorithm / metrics:**
1. **Hours & accounting (SCALE-01..07, SCALE-09):**
   - Core = rows `split ∈ {train,dev,test}`; unique `clip_id`; decoded duration sum by domain/tier/source/split; check floors (130 total, 45 pure, 70 CS), targets/bands, tier bands, EngPk conditional (hours ≤6 + WP-ENG pass + WP-LIC cleared).
   - Duplicate `pcm_sha256`/`audio_sha256`/`clip_id`; Azizkhan upstream-ID duplicates; Azizkhan hours ≤10.5; zero synthetic rows.
2. **Test composition (SPLIT-09..15):**
   - Clip count ≥300 (target 360); release status must be `human_verified_360` if 360, `human_verified_300_floor` only if 300–359 with floor quotas + sign-off (else fail).
   - Hours from decoded durations ∈ [1.50, 2.25]; every test clip ∈ [2.0, 25.0] s.
   - Speakers: distinct `speaker_component_id` (from WP-SPLIT map; fallback `speaker_id`, flagged) ≥120; per-stratum minima 72/40/28; max clips/speaker ≤5; max speaker hours share ≤0.05; report distribution.
   - Strata: recompute `english_ratio` and stratum from `normalized_transcript` with frozen classifier (pure <0.05; CS 0.05–<0.50; English-heavy/PE ≥0.50); counts must equal 180/108/72 (360) or 150/90/60 (300 floor); source shares: no source >50%, every available source ≥10% (≥36 at 360, ≥30 at 300).
   - Report hour shares per stratum (soft 45–55/25–35/15–25) and duration-band shares (short ≤15%, long ≥55% per WP-TEST).
3. **Domain classifier consistency (SPLIT-23):** for every row recompute `english_ratio` and `domain`; compare to manifest; zero mismatches; classifier code + whitelist + tagging version hashes recorded.
4. **FLEURS lock (SPLIT-18):** rows with source FLEURS and `source_split=test` must be `split=external_test`, tier S, `human_verified=false`, `qc_flags` includes `fleurs_locked_test`; external_test rows must all be FLEURS official test; zero overlap of FLEURS test clip IDs/PCM hashes/normalized text with train/dev/test; lock manifest hash recomputed and matched; tuning attestation + eval logs check (no model selection on FLEURS test).
5. **Azizkhan val exclusion (SPLIT-19):** rows with `source_split ∈ {val, validation, dev}` for Azizkhan or `qc_flags` contains `azizkhan_original_val` must be absent from train/dev/test/external_test; if a diagnostic slice exists, verify it is separate, labeled, excluded from core totals, zero speaker/content/audio overlap with core splits.
6. **Freeze verification (SPLIT-20):**
   - WP-INT `split_freeze:v1`: rows = all released clips incl. external_test sorted bytewise by `clip_id`; canonical `"split_freeze:v1\n" + join(f"{clip_id}\t{split}\t{content_component_id}\n")`; SHA-256 must equal `splits/split_freeze.sha256`, `split_manifest.json.split_freeze_sha256`, CHANGELOG, release record.
   - WP-SPLIT freeze: verify `freeze.sha256` over its frozen files (format `romanurdu-split-freeze-v1`).
   - WP-TEST `test_freeze_hash`: recompute from `freeze_body` (schema_version, created_at, release_status, blocker_ids, clip_count, total_duration_sec, stratum_counts, source_counts, speaker_component_count, test_manifest_sha256, audio_checksums_sha256, review_export_merged_sha256, iaa_report_sha256, silver_audit_report_sha256, split_freeze_sha256, source_registry_sha256, schema_sha256, kit_version); compare to `test_freeze.json`; verify referenced report hashes exist.
   - Join WP-TEST `test_manifest.jsonl` to release `clips.test.jsonl` 1:1 on `pcm_sha256`/`audio_sha256`; compare `normalized_transcript`, `label_tier`, `reviewer_id` hash mapping, `speaker_id`/component, `domain`; zero mismatches; release test clip count equals frozen accepted count.
7. **Determinism (SPLIT-21):** run `splits/build_splits.py` with recorded config/seed/inputs into a temp dir; compare assignment hash for all components; validate override ledger (every override has reason/owner/date and no speaker/component constraint breach).
8. **Shares & holdout (SPLIT-17):** hours/clip shares train/dev/test vs soft bands; report holdout `test_pool` hours vs released test hours and confirm unreviewed test_pool rows are not in train/dev (join on IDs if provided).

**Outputs:** `split_report.json`, `test_composition.json`, `hours_breakdown.json`, `freeze_verification.json`, `domain_classifier_check.json`.

**Edge cases:** release `clip_id` differs from WP-TEST manifest IDs → always join on `pcm_sha256` then `audio_sha256`; `external_test` excluded from core shares and hours; durations rounded to 3 decimals before comparing to freeze.

---

## 6. `audit_sample.py`

**Checks:** AUDIT-01..14, TEST-01, TEST-02, TEST-04, TEST-05, TEST-06, SPLIT-16 (all human-audit metrics; TEST-08 is manual attestation).

**Inputs:** final release manifests, WP-SPLIT speaker-component map, review-kit exports (`audit_export_v1.jsonl`, `review_export_v1.jsonl`, `adjudication_export_v1.jsonl`, `events.jsonl`), WP-VER judge outputs (for LLM–human agreement), frozen normalizer, frame hash, seed, PII-free reviewer hashes, card/claim text for TEST-03/07 checks.

**Modes:** `--preregister`, `--make-kit`, `--score`, `--power`, `--iaa`, `--source-audit`, `--g-audit`, `--domain-spot`.

### 6.1 Sampling (`--preregister`)
- **Frame:** accepted tier-S `split=train` rows (exclude G, dev, test, test_pool, external_test, diagnostic, any component touching test).
- **Main sample (320; floor 300 / ceiling 500):** strata = `source × domain`; allocate proportional to accepted silver train hours with floor 20 per source (if ≥20 clips) and 20 per domain; within stratum sample speaker components PPS by clip count, then up to 3 clips per speaker, cap 5 per speaker component. Seed `qa-audit-v1-20261220` (recorded).
- **Enriched diagnostic (80):** from remaining eligible clips, union of: lowest-confidence decile, `n_verifier_flags ≥ 2`, low-agreement spans, number flags, English-island flags, US-CS low-confidence, US-EngPk. Reported separately; never pooled into prevalence.
- **Stage 2:** if main weighted WER >5%, any source/domain cell >8%, or semantic >2% → add 100 fresh main clips from remaining frame (420 main + 80 = 500); no reuse.
- **Other samples:** source-label audit (≥150, target 200; stratified by source × domain; ≥40/core source), G-tier audit (≥200, target 300; Azizkhan by duration × domain), test domain spot-audit (30/stratum = 90; ≥50% speakers), double-audit subset (≥10% of silver audit, ≥40 clips, stratified; 100% of semantic-flagged disagreements), IAA list (read pre-registered 60 from WP-TEST; do not re-draw).
- Outputs: `audit_preregistration.json` (frame SHA-256, seed, strata allocation, sample clip IDs, sealed answer-key hash), `audit_sample_main.jsonl`, `audit_sample_enriched.jsonl`, `source_audit_sample.jsonl`, `g_audit_sample.jsonl`, `domain_spot_sample.jsonl`. Kit generator renames IDs/order, strips confidence/models/prior labels (except audit prefill), writes manifest hash.

### 6.2 Metrics (`--score`)
- **Normalization:** `normalize_eval` (pinned hash) applied to silver and human transcripts; raw (unnormalized, whitespace-token) WER also reported.
- **Per clip:** S/D/I, WER = (S+D+I)/N_ref, CER, exact match, semantic_error (bool), semantic categories, number metrics, English-island metrics.
- **Aggregates:** micro (pooled errors / pooled ref tokens), macro (mean clip WER), **IPW-weighted** estimate for main sample (weight = frame clips in stratum / sampled clips in stratum; PPS speaker weights folded in; weights capped and reported); per-source, per-domain, per-source × domain, per-duration-band, per-confidence-decile; enriched sample reported separately (unweighted, labeled diagnostic).
- **Semantic error rate:** clips with ≥1 adjudicated meaning-changing error / audited clips; category counts; examples; inherited-error share = semantic errors with `source_urdu_mismatch=true` or source-audit-confirmed source error.
- **Number accuracy (AUDIT-11):** numeric token exact-match accuracy = correct digit tokens / all digit tokens in clips containing numbers (after number normalization); utterance-level all-numbers-correct rate; n_numbers; per source.
- **English-island accuracy (AUDIT-12):** English-tagged token accuracy = 1 − (S+D+I on English tokens / English tokens); island-span exact-match rate; n_tokens; per source.
- **Uncertainty:** `cluster_bootstrap` resampling `speaker_component_id` within stratum with replacement, B=2,000, seed fixed, 95% percentile CI; replicate estimate recomputed with IPW weights; report `n_clusters`, `n_clips`, `n_resamples`, `resample_unit="speaker_component_id"`. Zero-event metrics report upper bound (e.g., rule of three / Jeffreys) and never "0%".
- **Gate logic:** apply AUDIT-02..12 thresholds; per-cell gates for cells with ≥20 main clips (WER ≤8%, semantic ≤3%); Stage 2 trigger; produce `pass/conditional/fail` per check with observed value, CI, threshold.
- **Source-label audit:** source meaning-changing error rate per source (clips with source error / clips), inherited-error share; threshold ≤3% target, ≤5% hard per source.
- **G-tier audit:** raw and normalized WER, exact match, style-mismatch rate (casing/punctuation/spelling variants), per-duration/domain; n≥200.
- **Domain spot-audit:** confusion matrix adjudicated stratum vs manifest stratum; accuracy = matches / 90; ≥90% hard.

### 6.3 IAA and LLM–human (`--iaa`)
- **Human IAA:** on the 60 pre-registered clips, from R1/R2 pre-adjudication labels only: `iaa_exact_match`, symmetric `iaa_normalized_wer` = mean(WER(R1→R2), WER(R2→R1)), directional WERs, CER, cluster-bootstrap 95% CI (B=2,000, resample `speaker_component_id`), per-stratum descriptive table, `adjudication_change_rate`, Krippendorff α for semantic-error flags and accept/reject decisions.
- **LLM–human agreement (separate section, never IAA):** systems = consensus prefill, judge-repaired candidate, ASR hypotheses; vs adjudicated gold on the 60 clips: normalized WER, exact match, semantic error rate if annotated; paired difference `LLM-human WER − human-human IAA WER` with cluster-bootstrap CI; all-360 single-human diagnostic; silver-audit agreement. Label section `llm_human_agreement`; forbid averaging with `human_iaa`.
- **H-row trace check (TEST-01/02/04/05/06):** count H rows; verify each joins to merged review exports (listened_full, coverage ≥0.95, valid decision, reviewer hash); verify IAA clip count ≥60 and coverage/blinding flags; compute TEST-05/06 metrics.

### 6.4 Power (`--power`)
- Simulate cluster bootstrap CI half-widths for n=320/400/500, cluster sizes 1–3, ICC 0.05–0.3, WER 2%/5%/8%, semantic 1%/2%/3%; report minimum detectable differences and per-cell (n=20–100) CI widths. Used to justify Stage 2 and to warn when cells are underpowered (e.g., number/English-island counts <30/<50 tokens).

**Outputs:** `audit_preregistration.json`, `audit_report.json`, `agreement_report.json`, `audit_cells.csv`, `audit_errors.csv` (clip IDs, diffs, categories; Colab-only if large), `g_audit_report.json`, `source_label_audit.json`, `domain_spot_audit.json`, `power_report.json`.

---

## 7. `audio_qc_check.py` (supporting verifier)

**Checks:** AUDIO-01..12.

**Inputs:** release Parquet/WDS shards or Colab accepted FLAC store + manifests; pinned VAD model; chunk ledger; sample seed.

**Algorithm:** parallel full decode with `soundfile` (workers = CPU count): per clip record container format/subtype, declared vs decoded sample rate/channels/bits, total_samples, duration, STREAMINFO MD5 vs PCM MD5, RMS/peak dBFS, clipped-sample fraction (|x|≥0.999), longest/overall flat-line fraction, DC offset, leading/trailing silence, VAD speech ratio, chunk metadata; recompute `audio_sha256` (FLAC bytes) and `pcm_sha256` (decoded s16le) for all clips if feasible else seeded ≥200 + all flagged; compare manifest values. Emit per-check offender counts and tables. Flag borderline clips for manual review; accepted set must have zero unresolved.

**Outputs:** `audio_qc_report.json`, `audio_durations.csv`, `audio_levels.csv`, `audio_offenders.csv`, `hash_recompute.csv`.

---

## 8. `eval_report_check.py` (supporting verifier)

**Checks:** EVAL-01..11, TEST-03, TEST-07, TEST-09, LIC-12.

**Inputs:** all eval report JSONs, predictions (optional, for recomputation), release docs (`README.md`, `DATASHEET.md`, `croissant.json`, `CHANGELOG.md`, release record), `stats/dataset_stats.json`, manifests, normalizer hash, freeze files, blockers.

**Algorithm:**
1. Validate eval JSON against required schema: `release_status`, `test_freeze_hash`, `split_freeze_sha256`, `eval_date`, `n_clips`, `n_speakers`/`n_components`, `normalizer_version`, `model` (id, checkpoint sha256, revision), `decoding`, `seeds`, `env`, and `metrics[]` where each metric has `name, stratum, value, ci_low, ci_high, ci_level=0.95, ci_method='speaker_cluster_bootstrap', resample_unit ∈ {speaker_component_id, speaker_id}, n_resamples ≥1000, seed, n_clips, n_clusters`.
2. Required metric coverage: overall + each stratum (code_switched, pure_urdu, english_heavy_or_pakistani_english) + each source + duration bands + tier; WER, CER, exact match, semantic error (if human labels), English-island (token accuracy/error + span P/R/F1), number accuracy (token + utterance). Missing cells fail.
3. Recompute one WER and its cluster bootstrap CI from predictions + speaker map (if predictions supplied) and compare; verify resample unit is speaker component.
4. Forbidden-pattern scan of docs/reports: `CI`/`confidence interval`/`±` in test tables without cluster wording; `binomial`, `Wald`, `over clips`, `n=clips`; `IAA` adjacent to `LLM`/`consensus`/`ASR`; `human-verified` in consensus-only/single-human mode without negation; `gold test`; FLEURS mixed into in-domain table.
5. FLEURS separation: external benchmark table uses lock hash, separate section, not summed into core; tuning attestation present; eval timestamps after test freeze; zero test-based model-selection statements.
6. Claims traceability: parse numbers in card/README/datasheet/CHANGELOG; match hours/clips/speakers/tiers/domains to `stats/dataset_stats.json` (hours ≤0.01 h, counts exact); match WER/CI/IAA/audit numbers to eval/audit JSON; list unmatched or stale claims.
7. Normalizer version equality across manifest, audit, IAA, eval; paired comparisons use paired cluster bootstrap with delta CI; significance claims only when CI excludes 0.

**Outputs:** `eval_report_check.json`, `claims_diff.csv`, `ci_violations.csv`, `forbidden_claims.csv`.

---

## 9. `release_verify.py` (supporting verifier)

**Checks:** PKG-01..05, SCALE-08.

**Inputs:** entire release repo tree + `release/manifest_schema.json` + `splits/split_assignments.parquet`.

**Algorithm:** JSON Schema (draft 2020-12) validation of every manifest row against 39-field schema incl. `allOf` R1–R15; manifest-level INV-01..INV-17 (uniqueness, clip_id derivation, sorting, shard naming, byte-identical Parquet/WDS metadata, WDS tar headers/members, STREAMINFO vs duration, checksum file coverage); cross-format reconciliation (manifests ↔ Parquet ↔ WDS counts/IDs/transcripts/audio bytes); split partition disjoint/exhaustive; checksums (`SHA256SUMS` + `file_sizes.json` vs actual files); segregation of external_test/diagnostic; stats reconciliation (rows exact, hours ≤0.01 h). Streaming/chunked reads to bound memory.

**Outputs:** `release_verify.json`, `reconciliation_errors.csv`, `checksum_report.json`.

---

## 10. `run_all.py` (orchestrator)

1. Takes `--snapshot <dir> --run-id <id> --out <report_dir> [--mode auto]`; hashes all inputs into `QA_INPUTS.sha256`; refuses if snapshot hash already processed or if required inputs missing (marks dependent checks `blocked`).
2. Runs in order: `license_check` → `script_check` → `degeneration_check` → `leakage_check` → `split_check` → `audio_qc_check` → `release_verify` → `audit_sample --score` (if audit exports exist) → `eval_report_check`.
3. Aggregates all 115 checklist entries into `gate_report.json` (schema in `plan.md` §11) + `gate_report.md`: observed value, status, threshold, evidence hashes, blockers, conditional items, soft warnings, red flags triggered, release mode, overall verdict (`NO-GO` if any hard fail/blocked; `CONDITIONAL` if conditional items open; `GO` otherwise).
4. Exit code: 0 GO, 1 NO-GO, 2 CONDITIONAL, 3 blocked/error.

---

## 11. Calibration and pre-audit prerequisites (must exist before final run)

| Prerequisite | Owner | Where recorded | Blocking checks |
|---|---|---|---|
| Frozen WP-SPEC normalizer + hash + version | WP-SPEC | `spec/normalization_spec.md`, code hash | LABEL-03, EVAL-08 |
| Frozen domain classifier + English lexicon + loanword whitelist + thresholds (one version across WPs) | WP-SPEC | spec + hash | SPLIT-15, SPLIT-23 |
| Frozen phonetic key for 13-grams | WP-SPEC | spec + hash | SPLIT-04 |
| Length-ratio / back-transliteration thresholds calibrated on G-tier (p0.5/p99.5/p1) | WP-VER + QA | `calibration/` + hash | LABEL-09 |
| Audio near-dup threshold calibration (Chromaprint + embeddings, seeded positives/negatives) | WP-AUDIO | `dedup/audio/` calibration report | SPLIT-07 |
| VAD model/version + silence/clipping thresholds | WP-AUDIO + QA | `audio_qc_report.json` params | AUDIO-07..10 |
| Refusal/meta regex list + PII patterns (versioned) | WP-QA | `qa/scripts/` + hash | LABEL-08, LABEL-18 |
| Audit sample pre-registration (frame hash, seed, allocation) | WP-QA + WP-TEST | `audit_preregistration.json` | AUDIT-01, AUDIT-13 |
| Power analysis (n=320/400/500, ICC) | WP-QA | `power_report.json` | AUDIT-01 notes |
| Human reviewers calibrated + IAA list pre-registered | WP-TEST | review exports + `freeze/` | TEST-04..08 |

---

## 12. Checklist-to-script coverage matrix

Generated from `qa_checklist.json` (`verifier` field); all 115 checks are covered.

| Verifier / script | Checks | Count |
|---|---|---:|
| `license_check.py` | LABEL-14, LABEL-15, LABEL-16, LABEL-17, LIC-01, LIC-02, LIC-03, LIC-04, LIC-05, LIC-06, LIC-07, LIC-08, LIC-09, LIC-10, LIC-11, LIC-13 | 16 |
| `script_check.py` | LABEL-01, LABEL-02, LABEL-03, LABEL-04, LABEL-05, LABEL-13, LABEL-18, TEST-10 | 8 |
| `degeneration_check.py` | LABEL-06, LABEL-07, LABEL-08, LABEL-09, LABEL-10, LABEL-11, LABEL-12 | 7 |
| `leakage_check.py` | SPLIT-01, SPLIT-02, SPLIT-03, SPLIT-04, SPLIT-05, SPLIT-06, SPLIT-07, SPLIT-08, SPLIT-22 | 9 |
| `split_check.py` | SCALE-01, SCALE-02, SCALE-03, SCALE-04, SCALE-05, SCALE-06, SCALE-07, SCALE-09, SPLIT-09, SPLIT-10, SPLIT-11, SPLIT-12, SPLIT-13, SPLIT-14, SPLIT-15, SPLIT-17, SPLIT-18, SPLIT-19, SPLIT-20, SPLIT-21, SPLIT-23 | 21 |
| `audit_sample.py` | AUDIT-01, AUDIT-02, AUDIT-03, AUDIT-04, AUDIT-05, AUDIT-06, AUDIT-07, AUDIT-08, AUDIT-09, AUDIT-10, AUDIT-11, AUDIT-12, AUDIT-13, AUDIT-14, SPLIT-16, TEST-01, TEST-02, TEST-04, TEST-05, TEST-06 | 20 |
| `audio_qc_check.py` | AUDIO-01, AUDIO-02, AUDIO-03, AUDIO-04, AUDIO-05, AUDIO-06, AUDIO-07, AUDIO-08, AUDIO-09, AUDIO-10, AUDIO-11, AUDIO-12 | 12 |
| `eval_report_check.py` | TEST-03, TEST-07, TEST-09, LIC-12, EVAL-01, EVAL-02, EVAL-03, EVAL-04, EVAL-05, EVAL-06, EVAL-07, EVAL-08, EVAL-09, EVAL-10, EVAL-11 | 15 |
| `release_verify.py` | SCALE-08, PKG-01, PKG-02, PKG-03, PKG-04, PKG-05 | 6 |
| `manual_attestation` (QA lead review of signed records, no script) | TEST-08 | 1 |

**Required run order:** `license_check` → `script_check` → `degeneration_check` → `leakage_check` → `split_check` → `audio_qc_check` → `release_verify` → `audit_sample --preregister` (before human work) → `audit_sample --score` / `--iaa` (after exports) → `eval_report_check` → `run_all.py`.
