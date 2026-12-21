# Split Rules — Leakage-Proof Splits, Quotas, Caps, Freeze Hash (`spec-v1.0`)

Status: **frozen 2026-12-20**. Governs assignment of every released clip to `train`, `dev`, `test`, or
`external_test`. Implements BLUEPRINT stages 6–7 and the `content_component_id` / `split` fields of
`schema.json`. WP-SPLIT (`splits/build_splits.py`) builds the assignments; WP-TEST turns `test_pool` into the
human-verified `test`; WP-INT computes the release freeze hash and refuses to package on any violation.

## 1. Unit of splitting: one union-find component

Clips are never split individually. Build an undirected graph over all accepted clips (G + S + H candidates,
all sources) and merge connected components with union-find over three edge families:

**Speaker edges** (`speaker_component_id`, `sp_<24hex>`)
- Same source, same normalized speaker key: uppercase, strip zero padding (`SPEAKER_0001` → `SPEAKER_1`),
  same category (`COMEDY_SHOW/SPEAKER_1`); category aliases (`INTERVIEWS` → `INTERVIEW`) normalized.
- Cross-source: voice-embedding cosine ≥ calibrated same-speaker threshold (calibrate on same-key pairs and
  different-key/same-category negatives) **or** same `(category, speaker_number)` plus voice similarity above a
  lower confirm threshold. Never merge on numeric ID alone without voice confirmation.
- Known example: Azizkhan clip `corpus_US-CS_long_comedy_show_SPEAKER_0043_COMEDY_SHOW_001406` and US-CS clip
  `SPEAKER_0043_COMEDY_SHOW_001363` share a 13-gram; Azizkhan `SPEAKER_0099_COMEDY_SHOW_002529` shares a 13-gram
  with US-CS `SPEAKER_0117_COMEDY_SHOW_002926` (different speaker numbers) — text/audio edges must merge them.

**Audio edges** (`audio_component_id`, `ac_<24hex>`)
- Exact `audio_sha256` or `pcm_sha256` equality.
- Chromaprint near-duplicate: bit-error rate ≤ 10% (≈ ≥ 90% bit match) over ≥ 15 s comparable duration, or the
  WP-AUDIO pair similarity ≥ 0.90 (`splits/build_splits.py` `audio.pair_similarity_threshold`).
- Audio-embedding cosine ≥ calibrated near-duplicate threshold; overlapping chunks of one source recording.

**Content edges**
- Exact `normalized_transcript` equality (after `norm-v1.0`).
- **13-word shingles:** any shared 13-gram (contiguous tokens of `normalized_transcript`) → edge. Zero shared
  13-grams across splits is a hard gate.
- MinHash/LSH near-duplicate: 128 permutations, 32 bands × 4 rows, Jaccard ≥ 0.80 (candidate pairs verified with
  exact Jaccard); short texts (< 13 tokens) use normalized edit similarity ≥ 0.90 with ≥ 8 tokens.
- Phonetic-normalized shingles (optional recall booster; same component if matched).

**Component = connected component of speaker ∪ audio ∪ content edges.** Each component has one
`content_component_id` (`cc_<24hex>`, stable opaque hash of sorted member `clip_id`s) and is assigned to exactly
one split as a whole. `content_component_id` in the release manifest is this full component (aligned with
WP-INT); `speaker_component_id` and `audio_component_id` remain sub-component provenance IDs.

## 2. Why the legacy split cannot be reused (local evidence)

The local `data_backup/urduSpeech_roman.jsonl` `split` column (and the `clean/` test split derived from it) leaks
Azizkhan content and speakers:

- **63** exact normalized-text matches between Azizkhan train rows and US-CS rows; **207** Azizkhan rows share
  ≥ 1 13-gram with US-CS rows; **237** US-CS rows share ≥ 1 13-gram with Azizkhan rows, of which **34** are in
  the legacy US-CS `test` split.
- **540** raw speaker numbers appear in both Azizkhan and US-CS (514 in the same category); **164** Azizkhan
  speaker numbers appear among legacy US-CS `test` speakers (364 test speakers total).
- Clip IDs are re-numbered between sources (e.g. Azizkhan `…SPEAKER_0184_COMEDY_SHOW_005485` vs US-CS
  `SPEAKER_0184_COMEDY_SHOW_005406`), so filename/basename skipping misses the duplicates; the old
  `prepare_urduSpeech.py` skipped only exact basename matches.
- Azizkhan `long_FILM_SPEAKER_025_FILM_0233.WAV.wav` (`2 3 4 5 6 7 8 9 10 11 12 din baad`) is the same counting
  clip as US-CS `SPEAKER_0219_FILM_002802.wav` under a different ID/speaker.

Therefore: **rebuild splits from scratch with union-find over all accepted clips**; treat the legacy `split`
column as provenance only (`source_split`), never as an assignment.

## 3. Targets, quotas and caps

Core = `train + dev + test` (accepted G + S + H; tier P excluded; `external_test` excluded from all core totals).

### 3.1 Hours and shares (core target 140 h; acceptance ≥ 130 h)

| Split | Target share | Target hours | Hard bounds |
|---|---:|---:|---|
| `train` | 96% | ~134.4 h | share 95–97% |
| `dev` | 2% | ~2.8 h | 2.0–3.5 h; ≥ 60 speakers; ≥ 150 clips |
| `test` | 2% | ~2.8 h → **H set 1.5–2.5 h** | 1.50–2.25 h human-verified H (target 1.70–2.10 h); 300–420 clips (target **360**) |
| `external_test` | locked FLEURS ur_pk official test | est. 0.5–0.8 h (299 rows in source; measure on Colab) | eval-only; never trained on; tier S; reported separately |

- Component assignment tolerance: each split's share of assignable core hours within ±0.5 percentage points of
  target (`splits/build_splits.py` `fraction_tolerance_abs = 0.005`).
- Test hard requirements: **≥ 120 speakers** (speaker components), **≤ 5 clips per speaker**, **no speaker
  > 5% of test hours**, **zero** speaker/content/audio overlap with train/dev, all test clips tier **H** after
  review. If human review cannot complete 300 clips, test is tier S "consensus-verified test" with
  `consensus_only_test_blocker_open` and the release blocker open (`label_tiers.md` §1 H).

### 3.2 Domain quotas

| Domain / stratum | Core mix (accepted hours) | Test strata (360 clips; floors at 300) |
|---|---|---|
| code-switched | 80–88 h | 50% (180; floor 150) — `domain=code_switched`, `english_ratio < 0.50` |
| pure Urdu | 45–56 h | 30% (108; floor 90) — `domain=pure_urdu` |
| Pakistani English / English-heavy | 0–6 h (US-EngPk conditional) | 20% (72; floor 60) — `domain=pakistani_english` or `code_switched` with `english_ratio ≥ 0.50` |

- Test stratum tolerance ±3 percentage points; dev stratified with the same 50/30/20 target (±5 pp); train
  inherits the remainder.
- Use the WP-SPEC classifier (`normalization_spec.md` §6): thresholds `english_ratio < 0.05` (pure),
  `0.05–0.50` (code-switched), `≥ 0.50` (English-heavy/PE), with the loanword whitelist. WP-SPLIT must override
  its defaults to `cs_min_ratio=0.05`, `english_heavy_min_ratio=0.50`.

### 3.3 Source caps and other caps

- Azizkhan (G): ≤ 10.4 h, one copy in release (2× oversampling only in the training sampler; never counted
  twice in hours, never stored twice). Azizkhan original validation (130 clips, 5 speakers) → `dev`/diagnostic
  only (`azizkhan_original_val`), never `test`.
- FLEURS ur_pk: official test → `external_test` only; train/validation rows may enter train/dev as tier S.
- US-CS 75–82 h, US-Std 46–53 h, US-EngPk 0–5.5 h (only after WP-ENG gate), Common Voice 0 h in v1.0.
- No single source > 60% of any split's hours (flag `source_dominance` if exceeded); no single category > 35% of
  test clips; no speaker > 2% of train hours (soft cap, flag `speaker_dominance`).
- Every clip duration ≤ 28.0 s; test clips 2.0–25.0 s per WP-TEST.

## 4. Assignment algorithm (deterministic)

1. **Pool:** accepted rows only (`qc_status` ∈ {accepted, repaired}, tier ∈ {G, S, H-candidate}); dropped/P rows
   never enter the graph. Compute `normalized_transcript`, `english_ratio`, `domain` with `norm-v1.0`.
2. **Lock external benchmark:** all FLEURS `source_split=test` rows → `external_test` (whole components; never
   assigned to train/dev/test).
3. **Edges + union-find:** build speaker, audio and content edges (§1); log every edge type and count; merge to
   components; compute per component: hours, clips, speakers, sources, domains, tiers, `has_azizkhan_val`.
4. **Component eligibility:** components containing any Azizkhan validation clip are diagnostic-only
   (dev-eligible, never test). Components touching `external_test` are excluded from core assignment.
5. **Seed:** `seed = 20261220` (`splits/build_splits.py` default; change requires new split version + freeze).
6. **Select `test_pool`** (target 360 clips, 1.5–2.5 h, ≥ 120 speakers, domain 50/30/20 ±3 pp, ≤ 5 clips per
   speaker, no speaker > 5% of test hours, category cap ≤ 35%): order components deterministically by a hash of
   `(seed, component_id)`; greedily add eligible components whose speakers have ≤ 5 clips total and that keep all
   constraints within bounds; skip components that would breach a cap; stop when clip target [300, 420] and hour
   window are met. If no feasible set exists, relax clips toward 300 before relaxing any hard cap.
7. **Select `dev`** from remaining components: target 2% of core hours (2.0–3.5 h), ≥ 60 speakers, ≥ 150 clips,
   same domain quotas (±5 pp), same speaker caps (≤ 5 clips/speaker, ≤ 5% dev hours), no overlap with test.
8. **Train:** all remaining components → `train`. Verify quotas/caps (§5); if a cap fails, restart with next
   seed candidate recorded in the split manifest (do not hand-edit assignments).
9. **Human verification:** WP-TEST samples from `test_pool` (plus a 120-clip reserve and a 60-clip double-review
   IAA subset) → human review → `test` (H). Rejected test clips are replaced from the reserve (same stratum,
   same speaker caps); replacements come from the same `test_pool` side of the freeze.
10. **Freeze** (§6) and hand off to WP-INT. Release split names: `test_pool` → `test`; `external_fleurs_test` →
    `external_test`.

## 5. Validation gates (hard; all must be zero / satisfied before freeze)

- **Speaker overlap:** `|speakers(train) ∩ speakers(dev)| = |speakers(train) ∩ speakers(test)| =
  |speakers(dev) ∩ speakers(test)| = 0` using `speaker_component_id`; same for `speaker_id` namespaces and for
  `speaker_component_id` vs `external_test` speakers.
- **Component overlap:** every `content_component_id` maps to exactly one split (incl. `external_test`).
- **Text overlap:** 0 exact `normalized_transcript` matches across splits; 0 shared 13-word shingles across
  splits (train/dev/test/external_test pairwise); 0 MinHash near-duplicate pairs (Jaccard ≥ 0.80) across splits.
- **Audio overlap:** 0 shared `audio_sha256` / `pcm_sha256`; 0 near-duplicate pairs (similarity ≥ 0.90 /
  Chromaprint match) across splits.
- **Quotas/caps:** shares within tolerance; test ≥ 120 speakers, ≤ 5 clips/speaker, max speaker hours share
  ≤ 5%, domain strata within ±3 pp, category cap ≤ 35%; dev caps satisfied; every clip ≤ 28.0 s.
- **Tier rules:** no G in test; no H outside test; external_test only FLEURS official test, tier S.
- **Leakage report:** counts of candidate pairs examined per edge family, merges, components dropped as
  duplicates (exact-text duplicates dropped rather than split across sides), and final overlap matrix — stored
  with the split artifacts (`splits/leakage_report.md`).

## 6. Freeze hash and versioning

**Release freeze hash (`split_freeze:v1`, canonical — computed by WP-INT and reproducible by WP-SPLIT):**

```python
rows = sorted(assignments, key=lambda r: r["clip_id"].encode("utf-8"))  # bytewise
canonical = "split_freeze:v1\n" + "".join(
    f"{r['clip_id']}\t{r['split']}\t{r['content_component_id']}\n" for r in rows
)
split_freeze_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

- Inputs: `(clip_id, split, content_component_id)` for **all** released clips including `external_test`; UTF-8,
  LF, tab-separated, trailing newline per row; `split` uses release names `train|dev|test|external_test`.
- Recorded identically in `splits/split_freeze.sha256` (`<hash>  split_freeze:v1\n`),
  `splits/split_manifest.json` → `split_freeze_sha256`, `CHANGELOG.md` → `### Freeze`, and the release record.
- **Intermediate artifacts hash (WP-SPLIT):** `splits/freeze.sha256` (`romanurdu-split-freeze-v1`) hashes the
  split-builder config, manifest, audio pairs, speaker map, and output files (`train.jsonl`, `dev.jsonl`,
  `test_pool.jsonl`, `external_fleurs_test.jsonl`, `leakage_report.md`). It is recorded as
  `split_artifacts_sha256` in `splits/split_manifest.json` and is **not** the release freeze hash.
- The split manifest also records: `split_version` (`split-v1.0`), `seed` (20261220), `builder_version`,
  `normalizer_version` (`norm-v1.0`), `spec_version` (`spec-v1.0`), counts/hours per split and per domain, caps
  observed, and the freeze timestamp (UTC).
- **Immutability:** once frozen, assignments do not change in place. Any change (added/dropped clip, label-tier
  change, test replacement, threshold change) creates a new `split_version`, recomputes both hashes, and is
  logged in `CHANGELOG.md`. WP-INT refuses to package if any speaker/component appears in two splits, any split
  is empty, or the recomputed `split_freeze_sha256` differs from the signed-off value.
- Test set is locked after freeze; benchmark results cite `split_freeze_sha256`.
