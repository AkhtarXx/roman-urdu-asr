# WP-CS — QA shard plan for UrduSpeech US-CS (`urduSpeech_roman.jsonl`)

Owner: WP-CS · Script: `make_qa_shards.py` (v1.0.0) · Index: `qa_shard_index.json` · Input: `data_backup/urduSpeech_roman.jsonl`
(16,021 rows / 67.529 h, sha256 `1c90c9496e4570a7c9a2bccd6efc5a586f646650941a8b309edfc89b3d55d9a8`, read-only).

## 1. Purpose

Split all **16,021 raw rows** into **16 deterministic shards** so 8–16 QA workers can audit US-CS in parallel
on CPU (no GPU needed for text QA; audio QA reads `/content/UrduSpeech/corpus/US-CS/...` on Colab only).
Shards include **every** row (kept and dropped), so workers can audit accepted rows *and* measure filter precision on
rejected rows. The cleaned reference labels come from `clean_us_cs.py` v1.0.0 (default options: ≤28.0 s, non-ASCII script,
short <2 words, long ≥200 words, repetition loop, numeric loop, length-ratio <0.5 or >2.0, exact dedup, 13-gram cross-split dedup).

## 2. Deterministic rule

1. **Canonical order:** sort rows by `(category, split, clip)` ASCII-ascending, where `clip` is the unique `.wav` basename
   (`SPEAKER_NNNN_CATEGORY_NNNNNN.wav`). Category order is therefore fixed:
   `COMEDY_SHOW, DRAMA, FILM, FOOD, INTERVIEW, NEWS, PODCAST, POETRY, PROSES, ROADSIDE_INTERVIEW, VLOGS, YOUTUBE_REVIEW`;
   within each category, `test` precedes `train`, each sorted by `clip`.
   `canonical_index` = 0-based position in this order. Order fingerprint (sha256 of newline-joined clip names in canonical order):
   `7a840e2c4f9f5d1b0f5e3f2ea351d68b2fbf63dfb2d43cbde9efd2bf3b838fc5`.
2. **Assignment:** for `S` shards (`S = 16` default, any `S >= 1` allowed, e.g. 8):
   `shard(row) = canonical_index % S`, `shard_id = "shard_%02d" % shard(row)`.
   Each shard's rows are stored in ascending `canonical_index` order, so `qa_id = "us_cs_qa_s%02d_%04d"` is stable.
3. **Why not manifest order or contiguous clip-sorted blocks?** The manifest is grouped by audio path/category and is not sorted
   by clip. Contiguous blocks of clip-sorted order are balanced in rows (1,001–1,002) but badly skewed in workload and domain:
   block 0 has 5.38 h / 12 categories while the last block has 1.57 h and only DRAMA/FILM, and the final block is 100% DRAMA.
   The stratified `index % S` rule gives every shard **all 12 categories, 61–64 test rows, 4.10–4.33 h and 1,001–1,002 rows**.

## 3. Shard boundaries (S = 16, default)

Each shard `s` contains canonical indices `i ≡ s (mod 16)`; the table lists the first..last such index.
`clip_sha256` is the SHA-256 of the shard's clip names (in shard order, newline-terminated); use it to verify a materialized shard.

| shard | rows | hours | train | test | kept | kept train | kept test | dropped hard | dropped dedup | canonical indices | clip_sha256 (12) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| shard_00 | 1002 | 4.10 | 940 | 62 | 772 | 719 | 53 | 204 | 26 | 0..16016 (≡0 mod 16) | `53941bb5b43d` |
| shard_01 | 1002 | 4.14 | 939 | 63 | 788 | 738 | 50 | 184 | 30 | 1..16017 (≡1 mod 16) | `e04777aef34d` |
| shard_02 | 1002 | 4.21 | 939 | 63 | 769 | 718 | 51 | 201 | 32 | 2..16018 (≡2 mod 16) | `906ded97c884` |
| shard_03 | 1002 | 4.18 | 939 | 63 | 767 | 717 | 50 | 208 | 27 | 3..16019 (≡3 mod 16) | `fbad3826a261` |
| shard_04 | 1002 | 4.27 | 940 | 62 | 754 | 709 | 45 | 212 | 36 | 4..16020 (≡4 mod 16) | `5c8f5dadeaea` |
| shard_05 | 1001 | 4.33 | 940 | 61 | 754 | 707 | 47 | 221 | 26 | 5..16005 (≡5 mod 16) | `1ea7a21d9e8e` |
| shard_06 | 1001 | 4.20 | 938 | 63 | 775 | 728 | 47 | 202 | 24 | 6..16006 (≡6 mod 16) | `74440adb76a9` |
| shard_07 | 1001 | 4.19 | 938 | 63 | 769 | 721 | 48 | 205 | 27 | 7..16007 (≡7 mod 16) | `db9a82070855` |
| shard_08 | 1001 | 4.26 | 937 | 64 | 763 | 714 | 49 | 208 | 30 | 8..16008 (≡8 mod 16) | `14c0a7af676b` |
| shard_09 | 1001 | 4.25 | 938 | 63 | 771 | 722 | 49 | 209 | 21 | 9..16009 (≡9 mod 16) | `a79750a1f5f1` |
| shard_10 | 1001 | 4.24 | 938 | 63 | 769 | 718 | 51 | 203 | 29 | 10..16010 (≡10 mod 16) | `c42172288116` |
| shard_11 | 1001 | 4.18 | 938 | 63 | 774 | 725 | 49 | 200 | 27 | 11..16011 (≡11 mod 16) | `fad140bf30bf` |
| shard_12 | 1001 | 4.21 | 939 | 62 | 758 | 709 | 49 | 214 | 29 | 12..16012 (≡12 mod 16) | `54e13e5903bc` |
| shard_13 | 1001 | 4.25 | 938 | 63 | 768 | 720 | 48 | 207 | 26 | 13..16013 (≡13 mod 16) | `32265ee65f13` |
| shard_14 | 1001 | 4.22 | 940 | 61 | 766 | 717 | 49 | 211 | 24 | 14..16014 (≡14 mod 16) | `462a70341ab1` |
| shard_15 | 1001 | 4.29 | 940 | 61 | 757 | 711 | 46 | 219 | 25 | 15..16015 (≡15 mod 16) | `037a8cf3fd71` |
| **total** | **16,021** | **67.529** | **15,021** | **1,000** | **12,274** | **11,493** | **781** | **3,308** | **439** | 0..16,020 | — |

Definitions: `kept` = survives the default `clean_us_cs.py` pipeline (11,493 train + 781 test); `dropped hard` = fails a per-row
hard filter (duration, script, short, long, repetition, numeric, ratio); `dropped dedup` = passed hard filters but removed by exact
dedup or 13-gram cross-split dedup (439 = 235 within-train + 16 within-test + 71 cross-split exact + 117 cross-split 13-gram).
Full per-category counts per shard are in `qa_shard_index.json` → `shards[].categories`.

**8-shard option** (`--num-shards 8`): every shard has 2,002–2,003 rows, 8.36–8.59 h, 124–126 test rows, 1,512–1,559 kept rows
(94–102 kept test rows), all 12 categories. Use 8 shards for 8 workers; 16 shards for 16 workers (or two rounds of 8).

## 4. Materializing and verifying shards

```bash
# from the repo root (local CPU, ~10 s)
python dataset_build/sources/urdu_speech_us_cs/make_qa_shards.py \
  --out-dir dataset_build/sources/urdu_speech_us_cs/qa_shards

# 8 shards
python dataset_build/sources/urdu_speech_us_cs/make_qa_shards.py \
  --num-shards 8 --out-dir dataset_build/sources/urdu_speech_us_cs/qa_shards_8

# Colab (input on /content, outputs on /content; never download audio locally)
python make_qa_shards.py --input /content/urduSpeech_roman.jsonl \
  --out-dir /content/qa_shards/us_cs --index-out /content/qa_shards/us_cs/qa_shard_index.json
```

The generator is deterministic (no randomness, stdlib only). It writes `shard_00.jsonl` … `shard_15.jsonl` (QA input schema below)
and `qa_shard_index.json`. Shard files are ~2.2 MB each (~36 MB total, each row carries `text`, `text_eval`, `roman_raw`, `text_roman`, `source_text`)
and are **not committed**; regenerate them with the command above.
`qa_shard_index.json` (committed) holds boundaries, counts, `clip_sha256` per shard and the canonical-order hash.

Verification invariants (assert in any QA harness):
- total rows across shards = 16,021; `clip` and `qa_id` unique across all shards;
- every row has `canonical_index % 16 == int(shard_id[-2:])`;
- per-shard `rows`, `hours`, `kept_test_rows` and `clip_sha256` match `qa_shard_index.json`;
- `kept` rows total 12,274 = 11,493 train + 781 test, identical to `cleaned_train.jsonl` + `cleaned_test.jsonl` (`clip_id` sets).

## 5. QA input shard schema (`shard_XX.jsonl`, one JSON object per line)

| field | type | description |
|---|---|---|
| `qa_id` | str | stable ID, `us_cs_qa_s{shard:02d}_{line:04d}` |
| `shard_id` | str | `shard_00` … `shard_15` |
| `canonical_index` | int | 0..16,020 position in the canonical `(category, split, clip)` order |
| `clip_id` | str | `us_cs:<clip stem>` (e.g. `us_cs:SPEAKER_0001_COMEDY_SHOW_000012`) |
| `clip` | str | original `.wav` basename (unique key) |
| `split` | str | original manifest split, `train` or `test` (test = official benchmark rows) |
| `category` | str | one of the 12 categories |
| `speaker_id` | str | namespaced `us_cs:<original speaker>` |
| `original_speaker_id` | str | e.g. `COMEDY_SHOW/SPEAKER_0001` |
| `duration_s` | float | clip duration in seconds |
| `audio` | str | original Colab audio path (`/content/UrduSpeech/corpus/US-CS/...`) |
| `text` | str | cleaned transcript from `clean_us_cs.py` normalization of `roman_raw` (lowercase, ASCII apostrophes kept, other punctuation removed, split contractions restored) |
| `text_eval` | str | evaluation normal form (lowercase, apostrophes deleted, non-alnum → space) |
| `roman_raw` | str | original romanizer output (provenance; may contain apostrophes and non-ASCII) |
| `text_roman` | str | original lossy ASCII fold (provenance; apostrophes split, non-ASCII deleted) |
| `source_text` | str | original Urdu-script source transcript (provenance) |
| `clean_status` | str | `kept` (in cleaned train/test), `dropped_hard` (per-row filter), or `dropped_dedup` (exact / 13-gram dedup) |
| `hard_flags` | list[str] | why `dropped_hard`: subset of `duration_over_cap`, `non_ascii_script`, `short_lt_min_words`, `long_ge_max_words`, `repetition_loop`, `numeric_loop`, `length_ratio_outlier` |
| `qc_flags` | list[str] | soft warnings on kept rows: `short_le_3_words`, `word_run_3`, `long_ge_150_words`, `numeric_run_soft`, `ratio_borderline_low`, `ratio_borderline_high` |
| `qc` | object | `words`, `source_words`, `length_ratio`, `apostrophes`, `split_pairs_restored`, `digit_tokens`, `max_word_run`, `max_bigram_run`, `max_trigram_run` |

Example (truncated):

```json
{"qa_id":"us_cs_qa_s00_0000","shard_id":"shard_00","canonical_index":0,"clip_id":"us_cs:SPEAKER_0030_COMEDY_SHOW_000812",
 "clip":"SPEAKER_0030_COMEDY_SHOW_000812.wav","split":"test","category":"COMEDY_SHOW",
 "speaker_id":"us_cs:COMEDY_SHOW/SPEAKER_0030","original_speaker_id":"COMEDY_SHOW/SPEAKER_0030","duration_s":2.2,
 "audio":"/content/UrduSpeech/corpus/US-CS/short/comedy_show/audio/SPEAKER_0030_COMEDY_SHOW_000812.wav",
 "text":"good night allah hafiz","text_eval":"good night allah hafiz","roman_raw":"good night allah hafiz",
 "text_roman":"good night allah hafiz","source_text":"Good night اللہ حافظ","clean_status":"kept","hard_flags":[],
 "qc_flags":[],"qc":{"words":4,"source_words":4,"length_ratio":1.0,"apostrophes":0,"split_pairs_restored":0,
 "digit_tokens":0,"max_word_run":1,"max_bigram_run":1,"max_trigram_run":1}}
```

## 6. QA output schema (what each worker writes back)

Each worker writes **only** to `qa_out/shard_XX_verdicts.jsonl` (one verdict per reviewed row) and `qa_out/shard_XX_summary.json`.
Do not modify shard inputs or `data_backup/`.

### 6.1 Verdict record (`shard_XX_verdicts.jsonl`)

| field | type | required | description |
|---|---|---|---|
| `qa_id` | str | yes | from the shard row |
| `clip_id` | str | yes | from the shard row |
| `shard_id` | str | yes | `shard_00` … |
| `reviewer_id` | str | yes | hashed reviewer ID, `sha256("<name>:" + salt)[:12]` (never raw names in the manifest) |
| `reviewed_at` | str | yes | UTC ISO-8601, e.g. `2026-12-20T18:30:00Z` |
| `decision` | str | yes | `accept` (label is usable as-is), `repair` (usable with `corrected_text`), `drop` (label/audio unusable), `unsure` (needs second reviewer) |
| `issues` | list[str] | yes | controlled vocabulary, `[]` if none (see 6.3) |
| `corrected_text` | str \| null | yes | full corrected Roman-Urdu transcript when `decision == "repair"`, else `null` |
| `confidence` | float | yes | reviewer confidence 0.0–1.0 |
| `human_listened` | bool | yes | `true` only if the reviewer actually listened to the audio; text-only review must be `false` |
| `label_tier_suggested` | str \| null | yes | `H` if human-listened and verified, `S` if consensus-verified silver candidate, `null` if `drop`/`unsure` |
| `notes` | str | no | short free-text note (≤280 chars) |

### 6.2 Shard summary (`qa_out/shard_XX_summary.json`)

```json
{
  "shard_id": "shard_00",
  "shard_clip_sha256": "53941bb5b43d...",
  "reviewer_id": "a1b2c3d4e5f6",
  "started_utc": "2026-12-20T18:00:00Z",
  "finished_utc": "2026-12-20T19:10:00Z",
  "counts": {"reviewed": 99, "accept": 70, "repair": 12, "drop": 15, "unsure": 2},
  "by_stratum": {"kept_test": {"reviewed": 53, "accept": 45, "repair": 4, "drop": 3, "unsure": 1},
                 "kept_train": {"reviewed": 30, "accept": 23, "repair": 5, "drop": 2, "unsure": 0},
                 "dropped_hard": {"reviewed": 10, "accept": 1, "repair": 0, "drop": 8, "unsure": 1},
                 "dropped_dedup": {"reviewed": 6, "accept": 0, "repair": 0, "drop": 5, "unsure": 1}},
  "issue_counts": {"number_mismatch": 14, "repetition_loop": 6, "apostrophe_contraction": 3},
  "human_listened_hours": 2.3,
  "verdicts_sha256": "…"
}
```

### 6.3 Controlled `issues` vocabulary

| issue | meaning |
|---|---|
| `script_mixed` | non-Latin script or mangled fragment in the label (Arabic/Devanagari/Cyrillic/CJK/Bengali/Latin-extended) |
| `apostrophe_contraction` | split or wrong English contraction/possessive (`it s`, `i m`, `don t`, `ma am`, missing apostrophe) |
| `transliteration_error` | Urdu/Punjabi word romanized wrongly or inconsistently |
| `number_mismatch` | digits/number words disagree with `source_text` (e.g. number-word → digit drift, `24` for `peach`) |
| `number_loop` | numeric loop / giant digit token / arithmetic sequence |
| `repetition_loop` | repeated word/phrase loop |
| `truncation` | label omits spoken content present in `source_text` |
| `expansion_hallucination` | label adds content not present in `source_text` |
| `english_mismatch` | English island misspelled, mistranslated, or wrongly transliterated |
| `wrong_language` | speech is not Roman Urdu / Pakistani English (e.g. mostly Punjabi) |
| `unintelligible` | audio/label cannot be judged or is noise-only |
| `audio_missing` / `audio_corrupt` | only if listening: file absent or unreadable |
| `speaker_mismatch` | only if listening: different speaker than `original_speaker_id` suggests |
| `other` | anything else (explain in `notes`) |

Rules: `accept` → `issues == []` and `corrected_text == null`; `repair` → `issues` non-empty and `corrected_text` non-empty;
`drop` → `issues` non-empty; `unsure` → any, must be resolved by a second reviewer before aggregation.
Never set `human_listened: true` for text-only review (blueprint red flag).

## 7. QA workload and deterministic sampling

Per shard (S = 16), three strata; total ≈ 99 rows per shard (≈ 1,584 rows overall, ~4.5 h of audio for Tier 1):

| tier | stratum | sample per shard | total | purpose |
|---|---|---|---|---|
| T1 (mandatory) | `clean_status == "kept"` and `split == "test"` | **all** rows (45–53 per shard) | 781 rows / 2.045 h | 100% review of the cleaned test candidate pool; every `accept` with `human_listened: true` is an `H`-tier candidate |
| T2 | `clean_status == "kept"` and `split == "train"` | 30 random rows | 480 rows | estimate accepted-silver error rate (blueprint target 300–500 audit clips, ≤5% normalized WER) |
| T3a | `clean_status == "dropped_hard"` | 10 random rows | 160 rows | estimate hard-filter false-positive rate (should be ≈0) |
| T3b | `clean_status == "dropped_dedup"` | 10 random rows (or all if fewer) | ≈160 rows | verify dedup removals are genuinely redundant |

Deterministic sampling (so the sample can be regenerated and audited):
`random.Random(f"20261220:{shard_id}:{stratum}").sample(sorted_rows, k)` with `stratum` in
`kept_test`, `kept_train`, `dropped_hard`, `dropped_dedup`; T1 takes all rows. Reviewers must not replace sampled rows
without recording the substitution in `notes`.

Acceptance/gating (WP-QA to enforce):
- every shard returns a summary + verdicts file; merged verdicts cover 16,021-row shard universe with no duplicate `qa_id`;
- T1: 100% of 781 kept test rows reviewed; `drop`/`unsure` resolved before a test row is used for release claims;
- T2: normalized WER / semantic error on accepted silver within blueprint gates (≤5% target; >8% WER or >2–3% semantic error → tighten);
- T3a: false-positive rate of hard filters reported (if >2% of sampled dropped rows look usable, revisit thresholds in `clean_us_cs.py`);
- label tiers: only `human_listened: true` verdicts may be counted as `H`; text-only LLM review is a silver-consensus check, not human verification.

## 8. Handoff notes

- **Benchmark caveat:** the 1,000 `split == "test"` rows are exactly `benchmark_urduSpeech_test.jsonl` (`text == text_roman`, 185 rows >28 s).
  They are not content-disjoint from train (237 test rows share a 13-gram with train). T1 audits the cleaned test subset (781 rows, 0 exact/13-gram
  train overlap under `clean_us_cs.py --ngram-dedup cross`); WP-SPLIT must still build a speaker/content-disjoint release split.
- **Do not edit** `data_backup/` or other WP folders. This folder owns only `dataset_build/sources/urdu_speech_us_cs/`.
- **Re-run after changes:** if `clean_us_cs.py` thresholds change, regenerate `qa_shard_index.json` and shards with `make_qa_shards.py`;
  `clean_status`, `hard_flags` and `qc_flags` are derived from the current default `CleanConfig` (v1.0.0).
- **No downloads to local PC:** on Colab, materialize shards under `/content/qa_shards/us_cs` and write verdicts under `/content/qa_out/us_cs/`.
