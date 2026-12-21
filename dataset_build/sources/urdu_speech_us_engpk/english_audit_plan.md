# US-EngPk English-Orthography Audit Plan (WP-ENG)

**Source:** `ASLP-lab/UrduSpeech`, subset `corpus/US-EngPk` (Pakistani-accented English, 7.3 h upstream).
**HF revision inspected:** `16dd380cfd9049a3db7f06a98e878086916bf833` (last modified 2026-06-04; accessed 2026-12-20).
**License:** CC-BY-4.0 per upstream card; WP-LIC must still pin a license snapshot and reconcile the
CC-BY-NC-4.0 mirror note in `dataset_build/card/README.md` §3.4 before release.
**Colab path:** `/content/UrduSpeech/corpus/US-EngPk` (repo layout `corpus/US-EngPk/{short,long}/<category>/`).
**Tooling:** `dataset_build/sources/urdu_speech_us_engpk/audit_us_engpk.py` (stdlib-only Colab script).
**Related notes:** `dataset_build/sources/urdu_speech_us_engpk/decision_notes.md` (v1 impact + card language).

---

## 0. TL;DR — the critical question is already answered by live data

**Are US-EngPk transcripts English orthography, Urdu-script transliterations of English, or mixed?**

> **English orthography, written in Latin script — not Urdu-script transliterations, not Roman Urdu.**
> A full transcript-only census of all 21 `*_final_transcription.jsonl` files (4,372 rows), fetched live
> through the Hugging Face API on 2026-12-20 without downloading audio, found:
>
> - **0 rows and 0 tokens with Arabic-script (Urdu-script) letters** out of 279,713 letters / 67,270 letter-tokens.
> - **3,807 / 4,372 rows are `latin_only`**; 549 rows contain no letters at all (184 empty + 364 bracket-tag-only
>   like `[Laughter]`/`[Music]` + 1 digits-only `24`).
> - A **small non-English/mixed tail exists and must be quarantined**: 12 rows with Devanagari (Hindi) text,
>   4 rows in other scripts (2 Mandarin Chinese, 2 Gurmukhi), 21 rows with Latin-extended diacritics
>   (e.g., `Milošević`, `café`), 2 Roman-Urdu-suspect rows (1 genuine Roman-Urdu sentence, 1 `na na na…` chant),
>   and 9 single-marker review rows (mostly false positives such as "table mat" and "Tally Ho").
> - **US-benchmark-EngPk** (separate 144-clip / 0.21 h / 11-speaker human-corrected benchmark) uses
>   English orthography in `ground_truth`: 2 raw `Transcription` rows contain Urdu-script fragments and the
>   `ground_truth` field strips them to English only. The upstream gold convention for EngPk is therefore
>   **English-only orthography**.
>
> **Consequences:** US-EngPk must **never** be sent through the Roman-Urdu romanizer. It is either
> (a) included as a separate **`pakistani_english`** domain with English-orthography normalization
> (tier S; auto-pass candidate pool **3,393 clips / 4.657 h / 425 speakers**), or (b) excluded from a
> Roman-Urdu-only v1.0 at **0 h**. The blueprint condition "include only if English orthography recovered"
> is already satisfied natively — no restoration is needed for the clean pool; the remaining gates are
> label quality (human/ASR/LLM audit), audio QC, dedup, and licensing.

**Premise correction for other WPs (do not edit their files from here):**
`dataset_build/README.md` line 23 ("US-Std, US-EngPk … Urdu-script transcripts"),
`dataset_build/BLUEPRINT.md` ("include only if English orthography recovered"), and especially
`dataset_build/card/README.md` §3.2 line 172 ("Source transcripts are Urdu-script renderings of
Pakistani-accented English") are **not accurate for US-EngPk**. They are accurate for US-Std and US-CS.
WP-CARD must correct that sentence regardless of the include/exclude decision; see `decision_notes.md`.

---

## 1. Source facts and live census (transcript-only, all rows)

### 1.1 Repo layout (HF API tree, 2026-12-20)

- `corpus/US-EngPk/short/<category>/` for all 12 categories: `comedy_show`, `drama`, `film`, `food`,
  `interview`, `news`, `podcast`, `poetry`, `proses`, `roadside_interview`, `vlogs`, `youtube_review`.
- `corpus/US-EngPk/long/<category>/` for 9 categories: `comedy_show`, `drama`, `film`, `interview`, `news`,
  `podcast`, `roadside_interview`, `vlogs`, `youtube_review` (no long `food`, `poetry`, `proses`).
- Each category dir has `audio/`, `<category>_final_transcription.jsonl`, `<category>_paralinguistic.jsonl`.
- Totals: **21 transcript files, 21 paralinguistic files, 4,259 WAV files** (≈4.55 GB in the HF tree).
- Benchmark sibling: `benchmark/US-benchmark-EngPk/` (144 WAVs, 0.21 h, 11 speakers, 11
  `clean_transcription.jsonl` files with `Transcription` + `ground_truth`).

### 1.2 Transcript row schema

```json
{"Speaker_id":"SPEAKER_0001","Audio_category":"PODCAST","Audio_Clip":"SPEAKER_0001_PODCAST_000068.wav",
 "audio_id":"PODCAST_000068","Duration_seconds":"12.78","Word_count":"41","Character_count":"250",
 "Transcription":"Right. And it's interesting because you you weren't just focused on the Pakistani market…",
 "Confidence_score":"0.98","Audio_format":"long","Accuracy_level":"Highly Accurate"}
```

- `Duration_seconds`, `Word_count`, `Character_count`, `Confidence_score` are sometimes JSON strings,
  sometimes numbers → parse defensively.
- **Do not trust upstream `Word_count` / `Character_count`**: 624 rows differ from the actual token count
  and 1,552 from actual character length (tolerance >2). The audit script recomputes both.
- `Audio_format` values: `short` (3,698 rows / 3.515 h), `long` (664 rows / 3.721 h),
  `over-limit` (10 rows / 0.112 h, all >35 s, audio sits in `long/<category>/audio/`).

### 1.3 Headline census (4,372 rows; 4,261 unique clips; 532 speakers; 7.348 h)

| Metric | Value |
|---|---:|
| Transcript rows | 4,372 |
| Unique `Audio_Clip` IDs | 4,261 |
| Unique `Speaker_id`s | 532 |
| Sum of `Duration_seconds` | 7.348 h |
| WAV files in HF tree | 4,259 |
| Rows with Arabic-script letters | **0** |
| Rows with Devanagari letters | 12 |
| Rows with other-script letters (Chinese 2, Gurmukhi 2) | 4 |
| Rows with Latin-extended diacritics | 21 |
| Rows with no letters (empty / bracket-only / digits-only) | 549 (184 / 364 / 1) |
| Arabic letters / total letters | **0 / 279,713 (0.000000)** |
| Latin letters / total letters | 279,434 (99.900%) |
| Arabic letter-tokens / letter-tokens | **0 / 67,270 (0.000000)** |
| Latin letter-tokens / letter-tokens | 67,135 (99.799%) |
| Devanagari letter-tokens | 122 (0.181%) |
| Other-script letter-tokens | 13 (0.019%) |
| Mixed-script letter-tokens | 0 |
| Duplicate clip IDs | 111 groups, all size 2 (24 identical text, 87 conflicting text) |
| Rows > 28.0 s | 168 (1.583 h); 10 of them > 35 s |
| Rows with `Confidence_score` < 0.90 | 64 (0.071 h) |
| Clips in transcripts but absent from repo audio tree | 3 (all already non-include: empty, `[laughter]`, low conf) |
| Clips stored under a different format dir | 1 (`SPEAKER_0113_ROADSIDE_INTERVIEW_002258.wav` in `short/…/audio/`) |

**Script classes (audit script naming):** `latin_only` 3,807; `no_letters` 549;
`latin_mixed_devanagari` 5; `devanagari_dominant_mixed_latin` 4; `devanagari_only` 1;
`latin_mixed_other` 3; `other_script_only` 1; `latin_dominant_minor_other` 2.

### 1.4 Automatic decision census (script rules, no human/ASR input yet)

| Decision | Rows | Hours | Unique clips | Speakers |
|---|---:|---:|---:|---:|
| `include_candidate_english` (auto-pass) | **3,393** | **4.657** | 3,393 | 425 |
| `quarantine_over_28s` | 165 | 1.557 | 163 | 36 |
| `drop_no_real_words_bracket_only` | 364 | 0.432 | 356 | 189 |
| `quarantine_duplicate_conflict` | 157 | 0.292 | 79 | 24 |
| `drop_no_real_words_empty` | 185 | 0.262 | 184 | 122 |
| `quarantine_low_confidence` | 62 | 0.070 | 62 | 52 |
| `quarantine_devanagari_mixed` | 12 | 0.028 | 12 | 11 |
| `quarantine_roman_urdu_review` | 9 | 0.026 | 9 | 6 |
| `drop_duplicate_clip` (identical-text duplicate copy) | 19 | 0.016 | 19 | 14 |
| `quarantine_roman_urdu_suspect` | 2 | 0.004 | 2 | 2 |
| `quarantine_other_script` | 4 | 0.003 | 4 | 4 |
| **Total** | **4,372** | **7.348** | 4,261 | 532 |

Auto-pass pool split: `short` 2,977 rows / 2.797 h; `long` 416 rows / 1.860 h. The 3 missing-audio clips
are all already caught by earlier rules, so `quarantine_missing_audio` adds 0 rows in the live census
(the script keeps the check for the Colab copy).

### 1.5 Concrete contamination examples (from live transcripts)

| Clip | Issue | Transcript (truncated) |
|---|---|---|
| `SPEAKER_0178_COMEDY_SHOW_005306.wav` | **Roman Urdu** (Latin script, Urdu language) | `abhi ek recent unfortunate event hua wahan par. Australia mai? abhi woh jo firing kar di thi beach Bondi Beach pe jo abhi ek recent` |
| `SPEAKER_0174_FILM_002686.wav` | non-English chant | `na na na na na na na na na na na na na na na na` |
| `SPEAKER_0103_VLOGS_002242.wav` | pure Devanagari (Hindi) | `यार फॉलो कराई हुई है लेकिन निदा निदा नहीं है। …` |
| `SPEAKER_0040_PODCAST_003660.wav` | Hindi-English mixed (Devanagari) | `but eventually result निकल आता है अब आप देख लें ना … privatization …` |
| `SPEAKER_0271_COMEDY_SHOW_008348.wav` | Mandarin + **LLM meta-commentary leak** | `跳. 跳. 我的心为你跳. (Note: The spoken language is Mandarin Chinese, which differs from the 'Urdu' language specified in the constraints. The transcription is provided…` |
| `SPEAKER_0202_VLOGS_003662.wav` | Mandarin only | `请打开看一下` |
| `SPEAKER_0080_FILM_000858.wav` | Gurmukhi (Punjabi) + English | `ਵੇ ਤੇਜੋ ਆਈ ਆ, oh love a baby, baby ਤੇਜੋ ਆਈ ਆ` |
| `SPEAKER_0158_ROADSIDE_INTERVIEW_002773.wav` | Gurmukhi + English | `ਵੇਖੋ ਵੇਖੋ thank you very much` |
| `SPEAKER_0149_VLOGS_003014.wav` | Spanish song lyrics + Devanagari | `Cell. size medium होगा cada día de tu vida te he rechazado y tú me amaste…` |
| `SPEAKER_0292_ROADSIDE_INTERVIEW_004503.wav` | song lyrics / religious phrase | `Alhamdulillah for all that I have for all that I lose still leads to you for the nights that I'm down` |
| `SPEAKER_0042_YOUTUBE_REVIEW_000637.wav` | digits only, no words | `24` |

**False-positive traps for Roman-Urdu detection (do NOT flag as Roman Urdu):**
`chai`, `nihari`, `naan`, `paratha`, `lassi`, `bazaar`, `rupee(s)`, `Sahab`/`Sahib`, `Allah`,
`Alhamdulillah` (lyrics aside), `mat` = "table mat", `ho` = "Tally Ho", `ji` as a name suffix.
The script uses a strong-marker lexicon, an ambiguous-marker list (review only), a loanword allow-list,
and an English-stopword-ratio feature. On the live census this yields 2 suspect + 9 review rows, of which
only 1 suspect row is genuinely Roman Urdu.

**Content/category anomalies (flag for metadata, not language):** `long/comedy_show` includes a long
lecture series on statehood/secession (`SPEAKER_0291_COMEDY_SHOW_*`, mostly >28 s); `long/youtube_review`
includes song-lyric clips (`SPEAKER_0023_YOUTUBE_REVIEW_*`, `SPEAKER_0292_ROADSIDE_INTERVIEW_004503.wav`).
Category labels are noisy and must not be used as a clean domain/stratum signal without review.

---

## 2. Classification taxonomy and decision rules

Every transcript row gets exactly one **script class** and one **decision**.

| Code | Class | Operational definition (script + lexicon) | Live count | Default action |
|---|---|---|---:|---|
| **E0** | English orthography | `latin_ratio == 1.0`, `arabic_ratio == 0`, `devanagari_ratio == 0`, `other_ratio == 0`, no Roman-Urdu flags, has real words | 3,393 auto-pass candidates (includes E1) | Include candidate (tier S, `pakistani_english`) after audit gates |
| **E1** | English orthography + loanwords/diacritics | E0 plus Latin-extended letters (é, í, ç, š, ć, …) or Pakistani loanwords/proper nouns in Latin | 21 rows flagged `latin_extended_chars`; many more loanword rows unflagged | Include candidate; ASCII-fold diacritics or keep per WP-SPEC English path; keep loanword spelling as spoken |
| **A** | Urdu-script transliteration of English **or** Urdu-script language | `arabic_letters > 0` (`arabic_ratio > 0`, flag `transliteration_suspect`); script ratios cannot tell phonetic English-in-Urdu-script from Urdu-language text | **0** | Quarantine; never auto-include; never romanize; resolve only via human/LLM/ASR review or restoration Option B–D |
| **M** | Mixed script | ≥2 script families present (`mixed_script`), e.g. `latin_mixed_arabic`, `latin_mixed_devanagari`, `latin_mixed_other` | 14 rows (16 non-Latin rows minus 2 pure non-Latin rows: 1 Devanagari-only + 1 Mandarin-only) | Quarantine; drop unless human re-transcription |
| **D/O** | Devanagari / other non-Latin language | `devanagari_letters > 0` or `other_letters > 0` (Hindi, Punjabi/Gurmukhi, Mandarin, …) | 12 Devanagari + 4 other | Quarantine → drop from English domain |
| **R** | Roman Urdu (Latin script, Urdu language) | Latin-only but `roman_urdu_suspect` (strong markers ≥2; or 1 strong marker with English-stopword ratio <0.20 or marker density ≥8%; or ≥3 ambiguous markers at ≥30% density) | 2 (1 genuine Roman Urdu + 1 chant) | Quarantine; never enter English domain; not "English orthography" |
| **R?** | Roman-Urdu review | Single strong or ambiguous marker (`roman_urdu_review`), including false positives (`mat`, `ho`, `ji`, `par`, `aur`, `alhamdulillah`) | 9 | Quarantine pending LLM/human review; clear or drop |
| **RT** | Phonetic Roman transliteration of English | Latin script, English audio, non-English spelling (`ai donot spik`). Not observed live. Detect via low English stopword ratio, ASR/LID mismatch, LLM/human | 0 expected | Quarantine; restore only via English-restoration options B–D |
| **X** | Non-speech / empty | No letters after removing `[...]` tags: empty, bracket-only (`[Music]`, `[Laughter]`, `[Humming]`, …), digits-only | 549 (184 empty, 364 bracket-only, 1 digits-only) | Drop from ASR training |
| **U** | Uncertain / metadata risk | `Confidence_score < 0.90`, duration >28 s or <0.5 s, duplicate conflict, missing audio, LLM meta-commentary, music/lyrics suspect, mislabeled category | 165 + 157 + 62 + 9 + 4 + … | Quarantine pending review or drop |

### 2.1 Thresholds used by `audit_us_engpk.py`

| Gate | Threshold / rule | Rationale |
|---|---|---|
| Script ratio | `latin_ratio = latin_letters / (latin+arabic+devanagari+other letters)`; same for `arabic_ratio`, `devanagari_ratio`, `other_ratio`; token ratios computed on letter-tokens after removing `[tags]` | Script counts exclude bracket tags (non-speech annotations are not words) |
| Transliteration flag | `arabic_script_present` → `transliteration_suspect`; `urdu_script_dominant` if `arabic_ratio ≥ 0.5` | Any Arabic script in US-EngPk is either English rendered in Urdu script or Urdu-language text; both are non-English-orthography |
| Mixed script | ≥2 script families present in letters → `mixed_script` | Mixed-script labels are rejected by blueprint quality rules |
| Roman-Urdu suspect | `strong_hits ≥ 2` OR (`strong_hits ≥ 1` AND (`english_stopword_ratio < 0.20` OR `strong_hits / words ≥ 0.08`)) OR (`ambiguous_hits ≥ 3` AND `ambiguous_hits / words ≥ 0.30`) | Tuned on live census: catches the real Roman-Urdu sentence and `na na na`, avoids loanword false positives |
| Roman-Urdu review | Not suspect AND (`strong_hits ≥ 1` OR `ambiguous_hits ≥ 1`) | Conservative: single hit goes to review, not auto-include |
| Duration | Include only `0.5 s ≤ duration ≤ 28.0 s` (hard cap 28.0 s); >35 s flagged `over_35s`; `Audio_format=over-limit` rows flagged | Blueprint hard cap and Whisper window |
| Confidence | Include candidate only if `Confidence_score ≥ 0.90` | Upstream confidence is LLM-produced and inflated (3,815 / 4,372 rows ≥0.98), so this is a weak floor, not evidence of quality |
| Dedup | Group by `Audio_Clip`; identical text → keep canonical (has words > ≤28 s > confidence > fewer tags > more words > earlier row), drop copies; differing text → quarantine all rows in the group (`quarantine_duplicate_conflict`) | 111 duplicate groups: 24 identical, 87 conflicting |
| Audio presence | If audio exists under root, index basenames (case-insensitive), verify presence and WAV header duration within 1.0 s of metadata | Catches 3 missing clips and cross-format storage |
| LLM meta-commentary | Regex for `Note:`, `spoken language`, `constraints`, `as an AI`, `I cannot`, `transcription is provided`, … | Caught 1 real leak in the live census |

### 2.2 Manual/human classification rules (when script rules are ambiguous)

- **English orthography:** spoken content is English (including Pakistani-accented English, disfluencies,
  and incidental Urdu loanwords/names), transcript spells it in standard English orthography.
- **Urdu-script transliteration of English:** audio is English but transcript uses Arabic-script Urdu
  letters phonetically (e.g., `آئی ڈونٹ نو`). Classify as `A`, quarantine; only English-restoration
  options B–D can recover it.
- **Urdu-language speech:** audio is Urdu (whether transcribed in Urdu script or Roman Urdu). Classify as
  `A`/`R`; it belongs to neither the English domain nor (without provenance) the Roman-Urdu consensus
  pipeline; drop from US-EngPk.
- **Mixed:** either the transcript mixes scripts or the audio mixes English with a non-English language
  beyond incidental loanwords. Quarantine; do not auto-include.

---

## 3. Audit execution on Colab

The audit script is stdlib-only, makes no network calls, and never reads or prints the HF token.
Run it after the download finishes:

```bash
# default root: /content/UrduSpeech/corpus/US-EngPk (falls back to .../UrduSpeech-EngPk)
python dataset_build/sources/urdu_speech_us_engpk/audit_us_engpk.py \
    --root /content/UrduSpeech/corpus/US-EngPk \
    --out-dir /content/audit_us_engpk \
    --sample-size 150 --seed 20261220
```

Optional flags: `--audio-check {auto,on,off}` (default `auto`: on when audio files are indexed),
`--no-wav-headers`, `--no-benchmark`, `--benchmark-root`, `--max-dur 28.0`, `--min-dur 0.5`,
`--min-conf 0.90`, `--quiet`.

**Outputs (in `--out-dir`):**

| File | Contents |
|---|---|
| `audit_manifest.jsonl` | One JSON row per transcript row: original fields + script counts/ratios, token counts/ratios, bracket tags, Roman-Urdu hits, flags, `script_class`, `row_decision`, `decision`, duplicate/canonical fields, audio presence/path/duration, metadata mismatch flags |
| `audit_stats.json` | Provenance (file list + sha256 + row counts), thresholds, totals, decision table, script classes, letter/token totals & shares, flag counts, duplicate stats, by-format/by-category tables, duration/confidence buckets, sample strata, audio-check stats, optional benchmark stats |
| `audit_report.md` | Human-readable version of the stats + flagged examples |
| `audit_sample.jsonl` | Deterministic stratified review sample (default 150) with `sample_id`, `stratum`, review fields (blank/pending) |
| `audit_sample_review.csv` | Same sample as a CSV template for human/LLM/ASR review (`utf-8-sig`) |
| `benchmark_engpk_stats.json` | Optional: script/ground-truth stats for `US-benchmark-EngPk` if found next to the corpus root |

**What to verify after the run:** totals match §1.3 (or explain any difference from an incomplete
download); `arabic_script_present` rows = 0; `devanagari_present` = 12; `other_script_present` = 4;
`roman_urdu_suspect` = 2; `roman_urdu_review` = 9; `include_candidate_english` ≈ 3,393 rows / 4.657 h /
425 speakers; `missing_audio` rows = 3; audio duration mismatches reported; benchmark stats show 144 rows,
0.21 h, 2 raw Arabic-script rows stripped in `ground_truth`.

---

## 4. Sampling plan — 150 clips, stratified, deterministic

**Why 150:** the candidate English pool is 3,393 clips / 4.657 h; 150 clips is ~4.4% of clips and ~4.7%
of candidate hours, covers **every rare stratum exhaustively**, and is small enough for a bilingual human
to listen to in one sitting (~0.25–0.35 h of audio). The blueprint's 300–500 clip silver audit targets the
Roman-Urdu consensus pipeline; US-EngPk has no romanization step, so 150 clips + full-pool LLM/LID checks
is proportionate. If no human is available, label results "automatic + LLM/ASR checks only" and keep the
human gate open.

**Strata and expected live composition (seed 20261220, `--sample-size 150`):**

| # | Stratum | Cap | Expected live rows | Selection rule |
|---|---|---|---:|---|
| 1 | `arabic_script` | 60 | 0 | All rows with any Arabic-script letters |
| 2 | `devanagari_mixed` | 60 | 12 | All rows with Devanagari letters |
| 3 | `other_non_latin_script` | 30 | 4 | All rows with other-script letters (Chinese, Gurmukhi) |
| 4 | `llm_meta_commentary` | 15 | 0 (already captured by stratum 3) | Rows matching LLM meta/refusal patterns |
| 5 | `roman_urdu_suspect` | 30 | 2 | All suspect rows |
| 6 | `roman_urdu_review` | 20 | 9 | All single-marker review rows |
| 7 | `duplicate_conflict` | 20 | 20 (10 groups × 2) | Whole conflicting pairs kept together so reviewers compare annotations of the same audio |
| 8 | `low_confidence` | 20 | 20 | `Confidence_score < 0.90` |
| 9 | `over_28s` | 15 | 15 | `Duration_seconds > 28.0` |
| 10 | `no_real_words` | 15 | 15 | Empty / bracket-only / digits-only |
| 11 | `latin_extended` | 10 | 10 | Non-ASCII Latin letters (diacritics, names) |
| 12 | `clean_english_random` | fill | ≈43 | Remaining slots filled round-robin across all 21 format×category groups from `include_candidate_english` rows |
| | **Total** | | **≈150** | |

Notes:
- The script fills rare strata first, skips duplicate `clip_id`s outside the duplicate-conflict stratum,
  then fills the remainder by shuffled round-robin over `(format, category)` groups so both short and long
  clips and all categories (including tiny ones like `short/food`, `short/poetry`, `long/drama`) appear.
- Every sampled row carries `stratum`, `stratum_reason`, `script_class`, ratios, flags, `decision`, and
  `audio_relpath` so reviewers can locate the WAV under `/content/UrduSpeech/corpus/US-EngPk/...`.
- **Optional calibration set (not part of the corpus):** the 144-clip `US-benchmark-EngPk` gold set
  (0.21 h, 11 speakers, English-orthography `ground_truth`). Use it to calibrate ASR WER floor and
  normalizer behavior; do **not** mix it into train/validation/test. Note its raw `Transcription` has 2
  Urdu-script rows stripped in `ground_truth` — use `ground_truth` as reference.

---

## 5. Human, ASR, and LLM checks

### 5.1 Human review (blocking gate; bilingual Pakistani English/Urdu listener)

- **Scope:** all 150 sampled clips; 20-clip overlap between two reviewers for agreement (if only one
  reviewer exists, record that and keep the gate "single-reviewer, not IAA").
- **Protocol:** listen to the WAV, read the transcript, fill `audit_sample_review.csv` (or
  `audit_sample.jsonl`):
  - `reviewer_is_english_orthography` — `yes` / `no` (is the transcript standard English spelling?)
  - `reviewer_spoken_language` — `english` / `urdu` / `hindi` / `punjabi` / `mandarin` / `mixed` /
    `music_or_singing` / `other`
  - `reviewer_has_non_english_speech` — `yes` / `no` (beyond incidental loanwords/names)
  - `reviewer_wer_0_1` — fraction of words wrong/missing/extra (or error count + reference length)
  - `reviewer_notes` — short free text (truncation, noise, overlap, mislabel, etc.)
  - `reviewer_id_hashed` — hashed reviewer ID (never raw names)
- **Agreement:** target Cohen's κ ≥ 0.70 on `reviewer_is_english_orthography` and on spoken-language
  category over the 20-clip overlap; report disagreements and adjudicate.
- **Pass criteria on the sample:**
  - Human-confirmed English + English orthography ≥ 95% of the 43 clean-random clips (i.e., ≤2 failures)
    and ≥ 90% of all non-quarantined sampled clips.
  - Zero clips with Arabic-script / Roman-Urdu / Devanagari / other-script labels accepted.
  - Median human WER ≤ 8% (target ≤ 5%); mean WER ≤ 12%; semantic errors (wrong meaning, hallucinated
    span, wrong language) ≤ 3% of clips. If any gate fails → tighten thresholds, drop failing strata or
    the whole source, or invoke restoration Options B–D and re-audit.

### 5.2 ASR cross-checks (two independent systems)

- **Systems (choose two distinct families, whichever is available on Colab):** Whisper large-v3 (or
  faster-whisper large-v3) and Qwen3-ASR-1.7B (or Parakeet/Canary English); run on the 150 sample, and
  optionally on the full 3,393-clip candidate pool for WER features.
- **Language ID:** run Whisper LID (or fastText `lid.176`) on the sample; record `p_english`; flag clips
  with `p_english < 0.80` for review.
- **WER normalization:** lowercase, strip punctuation, ASCII apostrophes, expand or normalize numbers
  consistently (state the normalizer; do not mix with the Roman-Urdu normalizer), compare against source
  transcript and against `ground_truth` on the benchmark calibration set.
- **Flags:** `asr_low_agreement` if both systems disagree with the source transcript on a content word
  span (normalized WER > 0.25 or matching semantic divergence); `lid_non_english` if LID says non-English;
  `asr_benchmark_wer_floor` from the 144-clip gold benchmark to contextualize system error.
- **Gate:** on the 43 clean-random sample clips, median ASR-vs-source WER ≤ 8% and no clip with
  `lid_non_english`; if the ASR disagreement rate is > 15% mean or > 3% semantic errors, quarantine the
  affected clips (or the source) and re-check the upstream label quality claim.

### 5.3 LLM checks (cheap full-pool screen + targeted judge)

- **Full-pool text classifier (all 4,372 rows, no audio):** JSON-only prompt returning
  `language_label` ∈ {`english`, `roman_urdu`, `urdu_script`, `hindi_devanagari`, `other_language`,
  `mixed`, `non_speech`}, `is_english_orthography` (bool), `is_transliteration_of_english` (bool),
  `has_non_english_words` (bool), `confidence` (0–1), `rationale` (≤20 words). Record model name,
  revision, prompt, temperature (0), and date in the stats.
- **Cross-check:** compare LLM labels with script-ratio classes and flags. Any disagreement on
  `english` vs non-English, or any LLM flag on an auto-pass row, goes to `quarantine` for human review.
  (Script rules and LLM use different signals; agreement is evidence, not proof.)
- **Targeted judge (flagged spans only):** duplicate-conflict pairs (choose the better transcript or
  "neither"), `roman_urdu_review` rows, low-confidence rows, ASR/LID disagreements, music/lyrics
  suspects. Judge output is a repair/reject recommendation, not a human label.
- **Never:** treat LLM output as human gold; use an LLM to translate Urdu speech into English; use the
  Roman-Urdu romanizer on English transcripts.

### 5.4 Combined acceptance matrix

| Script rule | LLM | LID / ASR | Human (if sampled) | Final |
|---|---|---|---|---|
| E0/E1 clean | english, not transliteration | English, WER within gate | English + orthography ok | **Include (tier S, `pakistani_english`)** |
| E0/E1 clean | any disagreement | any flag | — | Quarantine → human/LLM adjudication |
| Any Arabic script | any | any | any | Quarantine; never auto-include; restore only via Options B–D + human review |
| Devanagari / other script | any | any | any | Quarantine → drop from English domain |
| Roman-Urdu suspect/review | any | any | any | Quarantine; drop from English domain |
| No real words / empty / bracket-only | any | any | any | Drop |

---

## 6. Include / quarantine / drop criteria

### 6.1 Include in `pakistani_english` (tier S) — all must hold

1. **Transcript:** `has_real_words == True`; `latin_ratio == 1.0` (or only Latin-extended letters and
   `arabic_ratio == devanagari_ratio == other_ratio == 0`); no `roman_urdu_suspect`/`roman_urdu_review`
   unresolved; no `llm_meta_commentary_suspect`; LLM says English orthography; not flagged non-English by
   LID.
2. **Duration/audio:** `0.5 s ≤ duration ≤ 28.0 s`; audio file exists, decodes, is normalized to 16 kHz
   mono 16-bit FLAC, passes audio QC (not corrupt/clipped/noise-only/music-only, silence trimmed);
   WAV header duration within 1.0 s of metadata.
3. **Labels:** `Confidence_score ≥ 0.90` (human-verified override allowed only with reviewer ID + notes);
   ASR cross-check within the §5.2 gate; no unresolved duplicate conflict; canonical row only.
4. **Dedup/splits:** unique `Audio_Clip`, audio hash, Chromaprint/embedding and 13-gram text dedup against
   all sources (Azizkhan is derived from UrduSpeech and can overlap); whole speaker/content components
   split by WP-SPLIT; namespace speaker IDs `us_engpk:SPEAKER_xxxx`.
5. **License/provenance:** WP-LIC license gate passed; source URL, revision `16dd380cf…`, CC-BY-4.0
   snapshot, access date, attribution (ASLP-lab; Haq et al. 2026, arXiv:2605.17846) recorded.
6. **Normalization:** English-orthography path only — lowercase, ASCII apostrophes, ASCII digits, no
   sentence punctuation, English spelling preserved; Latin diacritics ASCII-folded (e.g.,
   `Milošević → milosevic`) or retained per WP-SPEC; **never romanized**.
7. **Metadata:** `domain="pakistani_english"`, `label_tier="S"`, `human_verified=false` (unless the clip
   separately passes the H protocol), `label_source="upstream_llm_generated_manually_validated"`,
   `original_transcript`, `original_script="latin"`, `normalized_transcript`, `english_ratio=1.0`,
   `romanization_models=[]`, `qc_flags`, `confidence`, provenance fields.

### 6.2 Quarantine (not in release until resolved; keep in `audit_manifest.jsonl`)

- Any Arabic-script row (`quarantine_arabic_script`) — potential transliteration/Urdu text; never
  auto-include.
- Devanagari or other-script rows (`quarantine_devanagari_mixed`, `quarantine_other_script`).
- Roman-Urdu suspect or review rows (`quarantine_roman_urdu_suspect`, `quarantine_roman_urdu_review`).
- LLM meta-commentary/refusal leakage (`quarantine_llm_meta_commentary`).
- Duration > 28.0 s (`quarantine_over_28s`) — 165 rows / 1.557 h. Do **not** chunk for the English path
  unless pause-aligned transcripts are produced and verified; default is drop. Duration < 0.5 s.
- `Confidence_score < 0.90` (`quarantine_low_confidence`); missing audio (`quarantine_missing_audio`).
- Duplicate clip IDs with conflicting text (`quarantine_duplicate_conflict`) — 157 rows / 0.292 h; can be
  resolved by human/LLM comparison of the pair (choose one or drop both), adding at most ~0.29 h.
- Music/lyrics suspect, mislabeled category, ASR/LID disagreement, human WER above threshold.

### 6.3 Drop

- No real words: empty, bracket-only (`[Music]`, `[Laughter]`, `[Humming]`, …), digits-only — 549 rows /
  0.694 h.
- Identical-text duplicate copies (19 rows / 0.016 h) after canonical selection.
- Clips that fail audio QC, fail cross-source dedup, are non-English after review, or remain unresolved
  after quarantine review.

### 6.4 Expected yield after audit

- Auto-pass candidate: **3,393 clips / 4.657 h / 425 speakers**.
- After human/ASR/LLM audit (assuming 90–100% pass on clean candidates): **≈4.2–4.7 h**.
- Optional resolution of duplicate conflicts adds ≤ 0.29 h → ceiling ≈ **4.9–5.0 h** (still under the
  blueprint's 0–5.5 h conditional cap). Dropping >28 s rows costs 1.56 h; chunking them is not
  recommended for the English path and would exceed the 5.5 h cap if fully recovered.
- If the audit fails (human English/orthography <95%, WER gate fails, license gate fails, or scope
  decision is Roman-Urdu-only): **0 h**, exclude the source, and follow `decision_notes.md` §4.

---

## 7. Fallback English-restoration options

Only relevant if Arabic-script transliteration rows appear in the Colab copy (none in the live census) or
if WP-ENG decides to salvage the small quarantined tail. **Romanizing English into Roman Urdu is never an
option.** Translating Urdu-language speech into English is also out of scope.

| Option | When to use | Procedure | Labeling / gate |
|---|---|---|---|
| **A. Exclude (default)** | Always valid; default for the 12 Devanagari, 4 other-script, 2 Roman-Urdu, 549 no-word rows | Drop/quarantine; no restoration | 0 h from these rows; no risk |
| **B. ASR-based English restoration** | Arabic-script (or mixed) rows where audio is English but transcript is Urdu-script transliteration | Run 2 independent English-capable ASR systems (e.g., Whisper large-v3, Qwen3-ASR/Parakeet); align hypotheses to source; accept only spans where both agree and a back-transliteration/alignment check agrees; keep source for provenance | `english_restored=true`, `restoration_method="asr_consensus"`, `label_tier="S"` (never H), 100% human review if restored pool <1 h (else 50% + audit); drop if human WER >8% |
| **C. LLM orthography restoration** | Arabic-script transliteration of English where ASR consensus is insufficient and volume justifies it | Prompt LLM with transcript + context to output standard English orthography; forbid translating Urdu-language content; require JSON rationale; cross-check with ASR + back-transliteration; human adjudicate every clip | `english_restored=true`, `restoration_method="llm_restored"`, tier S, keep out of test; never call human-verified/gold; record model/prompt/params |
| **D. Human re-transcription** | Any row destined for the test set or benchmark; preferred whenever a bilingual human is available | Human listens and types English orthography under WP-SPEC conventions; second reviewer checks | Can become tier H (`human_verified=true`, hashed reviewer ID) after the H protocol |

Restoration safeguards: record original transcript and restored transcript separately; never overwrite
provenance; evaluate restored clips against human references before inclusion; if the restored pool fails
the same WER/agreement gates, drop it. The 144-clip `US-benchmark-EngPk` gold set can calibrate ASR
restoration quality (use `ground_truth`, not raw `Transcription`).

---

## 8. Step-by-step checklist for the Colab run

1. Wait for `/content/UrduSpeech/corpus/US-EngPk` download to complete; confirm 21
   `*_final_transcription.jsonl` files and `audio/` dirs exist.
2. Run `audit_us_engpk.py` (§3). Save `audit_stats.json` / `audit_report.md`; compare to §1.3–§1.4.
3. Run the full-pool LLM classifier (§5.3) on `audit_manifest.jsonl`; merge labels into a copy of the
   manifest (do not overwrite the raw audit outputs).
4. Run two ASR systems + LID on `audit_sample.jsonl` (150 clips) and optionally the candidate pool; write
   per-clip WER/LID features; calibrate on `US-benchmark-EngPk` (144 clips, `ground_truth`).
5. Human review of the 150-clip sample using `audit_sample_review.csv` (20-clip overlap; κ reported).
6. Apply §6 gates; produce `english_accept_manifest.jsonl` (or empty if excluded) with per-clip
   provenance, `domain=pakistani_english`, `label_tier=S`, `qc_flags`, `audit_*` fields.
7. Hand off: WP-LIC (license snapshot), WP-CARD (correction + included/excluded language from
   `decision_notes.md`), WP-SPLIT (speaker/content components, 425 speakers), WP-TEST (English-heavy
   test stratum decision), WP-QA (gate report).
8. Record final decision (included hours / excluded) in `decision_notes.md` or a sibling
   `english_audit_result.json`; do not claim human verification unless step 5 was actually completed.

---

## 9. Sources

- ASLP-lab/UrduSpeech on Hugging Face: https://huggingface.co/datasets/ASLP-lab/UrduSpeech
  (revision `16dd380cfd9049a3db7f06a98e878086916bf833`, accessed 2026-12-20). Live API fetches:
  `/api/datasets/ASLP-lab/UrduSpeech`, `/tree/main/corpus/US-EngPk?recursive=true`,
  `/tree/main/benchmark/US-benchmark-EngPk?recursive=true`, raw `README.md`, and the 21
  `corpus/US-EngPk/**/*_final_transcription.jsonl` + 11 `benchmark/US-benchmark-EngPk/**/clean_transcription.jsonl`
  files (in-memory; no audio downloaded).
- Haq, A. N., Zhu, Z., Hu, J., He, C., & Xie, L. (2026). *UrduSpeech: A 156-Hour Urdu Speech Corpus
  with 12-Dimension Paralinguistic Annotations.* arXiv:2605.17846. https://arxiv.org/abs/2605.17846
- Upstream license: CC-BY-4.0 (per HF dataset card); WP-LIC must pin the snapshot and reconcile the
  CC-BY-NC-4.0 mirror note in `dataset_build/card/README.md` §3.4.
- Project blueprint and workspace rules: `dataset_build/BLUEPRINT.md`, `dataset_build/README.md`.
