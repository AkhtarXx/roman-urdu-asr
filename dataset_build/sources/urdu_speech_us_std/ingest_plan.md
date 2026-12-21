# US-Std Ingest Plan (WP-STD)

**Owner:** WP-STD (`dataset_build/sources/urdu_speech_us_std/`)
**Source:** `ASLP-lab/UrduSpeech` → `corpus/US-Std` (Standard Pakistani Urdu, pure Urdu)
**License:** CC-BY-4.0
**Status:** plan + parser + metadata snapshot complete (2026-12-20); parser not yet executed on Colab audio.

| File in this folder | Purpose |
|---|---|
| `ingest_plan.md` | This document: structure, rules, policy, expected counts, QA gates, US-CS combination |
| `parse_us_std.py` | Colab-ready stdlib-only parser: transcripts + WAV header probes → manifest / rejects / orphans / stats |
| `repo_snapshot.json` | Measured HF-repo snapshot (rev `16dd380c…`) that `parse_us_std.py` reconciles against |
| `romanization_notes.md` | US-Std vs US-CS romanization differences, register notes, QA thresholds |

---

## 0. TL;DR (measured on the live HF repo, not estimated)

Inspection method: HF tree API (file names + byte sizes of all 36,293 files under `corpus/US-Std`), the 21
`*_final_transcription.jsonl` files, and 64-byte HTTP Range reads of 4 WAV headers. **No audio was downloaded.**
Durations below are *measured* (`(bytes − 44) / 176400`), which the parser reproduces from the real WAV header.
`parse_us_std.py` was replayed on this metadata + the real transcripts; `repo_snapshot.json` records the result
and the parser checks 73 assertions against it on every run.

| Quantity | Clips | Hours |
|---|---:|---:|
| WAV files on disk (`short` + `long`, 12 categories) | 36,251 | **57.115** |
| — `short/` (files 0.3–12.1 s) | 31,584 | 30.798 |
| — `long/` (files 3.3–35.0 s) | 4,667 | 26.318 |
| Audio files with **no transcript row** (`short/interview`, `short/news`, `short/proses` have no JSONL) | 5,387 | 5.075 |
| Transcript-covered clips with audio (unique) | 30,864 | 52.040 |
| Rejected: measured duration **> 28.0 s** (all in `long/`) | 1,217 | 11.514 |
| Rejected: non-Urdu script contamination (Devanagari/Gurmukhi) | 56 | 0.084 |
| Rejected: bracket/non-speech-only text (`[آلاپ]`, `[موسیقی]`, …) | 23 | 0.027 |
| Rejected: same clip also present in the other split (`roadside_interview` ×2) | 2 | 0.006 |
| **Accepted after hard gates (input to romanization)** | **29,566** | **40.410** |
| — `short/` | 26,127 | 25.647 |
| — `long/` | 3,439 | 14.763 |

- Accepted speakers: **3,250** namespaced speakers (`us_std:{category}/{SPEAKER_xxxx}`).
- README claims **59.2 h** for US-Std; the files only contain **57.115 h**, of which **40.41 h** survives the
  hard gates. The blueprint's 46–53 h assumption for US-Std is **not reachable** from this snapshot (see §6.4).
- Do **not** trust `Duration_seconds` in the JSONL: 76 clips report ≤ 28 s but measure > 28 s (up to 35.0 s);
  3 clips report > 28 s but measure ≤ 28 s; 3,631 accepted clips differ by > 0.75 s.
- **License blocker (WP-LIC):** HF README says CC-BY-4.0, but the same lab's Mozilla Data Collective listing says
  CC-BY-NC-4.0 (no re-hosting, non-commercial only). Ingest/internal research is unaffected; **do not ship
  US-Std-derived audio publicly** until WP-LIC's blocker B-01 is resolved (`licensing/notes/urdu_speech_license_conflict.md`).

---

## 1. Source, license, provenance

| Field | Value |
|---|---|
| Dataset | `ASLP-lab/UrduSpeech` — "UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations" |
| Authors / paper | Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie — arXiv:2605.17846 (2026) |
| URL | https://huggingface.co/datasets/ASLP-lab/UrduSpeech |
| HF revision (main) | `16dd380cfd9049a3db7f06a98e878086916bf833` (lastModified 2026-06-04T12:43:17Z) |
| Subset used | `corpus/US-Std/` only (Standard Pakistani Urdu; 12 categories) |
| License | **CC-BY-4.0** as stated in the HF README (no YAML license field, no LICENSE file). **Caveat owned by WP-LIC:** `licensing/notes/urdu_speech_license_conflict.md` + `licensing/blockers.md` B-01 record that the Mozilla Data Collective listing by the same lab states **CC-BY-NC-4.0** (non-commercial, no re-hosting) → ingest and internal research proceed, but public redistribution of US-Std-derived audio is **BLOCKED** pending written clarification from the ASLP authors. `source_license` on manifest rows records the HF README statement (`CC-BY-4.0`); WP-LIC owns the release gate. |
| Attribution string stamped on every row | `UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations (Attia Nafees ul Haq et al., ASLP-lab; arXiv:2605.17846), CC-BY-4.0` |
| Origin (per README) | YouTube + Pakistan Television (PTV) archival content, 1980s–present; diarized; transcripts produced by an LLM pipeline (Gemini 2.5 Pro) with "model-generated and manually-validated" transcriptions; reported mean confidence 0.976, MOS 4.64 |
| Claimed size | 59.2 h US-Std; 71,792 segments across all three subsets |
| Measured size | 36,251 WAVs / 36.27 GB / 57.115 h; 32,588 transcript rows; 29,566 clips / 40.41 h after hard gates |

**Not ingested (explicitly out of scope for this manifest):**
- `benchmark/` (`US-benchmark-Std`, `US-benchmark-CS`, …): a separate 9 h manually corrected benchmark with
  `clean_transcription.jsonl` files. It is a different release artifact and its clips overlap the corpus;
  mixing it in would double-count audio and contaminate the benchmark. Keep it out of the training manifest.
- `corpus/US-CS` and `corpus/US-EngPk`: other WPs (WP-CS, WP-ENG); see §9 for combination rules.
- `{category}_paralinguistic.jsonl` (21 files): model-generated 12-dimension metadata (gender, age, emotion,
  …). **Not used** for the transcript manifest. Optional later: `gender`/`age` for stratified audit sampling,
  keyed by `Audio_Clip`; treat as model estimates, not ground truth.

**BibTeX (for NOTICE / dataset card):**
```bibtex
@misc{haq2026urduspeech156hoururduspeech,
  title={UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations},
  author={Attia Nafees ul Haq and Zeyu Zhu and Jingbin Hu and ChunJiang He and Lei Xie},
  year={2026}, eprint={2605.17846}, archivePrefix={arXiv}, primaryClass={eess.AS},
  url={https://arxiv.org/abs/2605.17846}}
```

**Label tier:** source transcripts are Urdu-script, LLM-generated and (per the authors) spot-validated; they are
**not** human gold. Every accepted clip is stamped `label_tier = "S_candidate"`, `original_script = "arabic"` (Urdu script per `spec/schema.json` enum),
`domain = "pure_urdu"`. It becomes tier **S** only after WP-ROM/WP-VER consensus verification (§7, G10).

---

## 2. Exact folder and transcript structure

### 2.1 Layout (verified on HF, 24 groups, 50 directories)

```
corpus/US-Std/
├── short/                                  # 31,584 WAVs, 30.80 h (files 0.3–12.1 s)
│   ├── comedy_show/  drama/  film/  food/  podcast/  poetry/  roadside_interview/  vlogs/  youtube_review/
│   │      ├── audio/SPEAKER_0001_POETRY_000002.wav
│   │      ├── poetry_final_transcription.jsonl        # 11 fields, see §2.2
│   │      └── poetry_paralinguistic.jsonl             # not used
│   └── interview/  news/  proses/          # AUDIO ONLY — no JSONL of either kind (5,387 WAVs, 5.075 h)
└── long/                                   # 4,667 WAVs, 26.32 h (files 3.3–35.0 s)
    └── <same 12 categories>/  audio/ + {category}_final_transcription.jsonl + {category}_paralinguistic.jsonl
```

- **12 categories (folder names, canonical, snake_case):** `comedy_show`, `drama`, `film`, `food`, `interview`,
  `news`, `podcast`, `poetry`, `proses`, `roadside_interview`, `vlogs`, `youtube_review`.
- **21 transcript files** exist (12 in `long/`, 9 in `short/`). `short/interview`, `short/news`, `short/proses`
  contain only `audio/` (4,408 + 393 + 586 files). There is no alternative transcript location anywhere in the
  repo for them → they are **audio-only orphans** and cannot enter v1.0 (no transcript = no label).
- No stray files, no hidden files other than root `.gitattributes`; all 36,251 audio files are `.wav` (lowercase).

### 2.2 Audio inventory per group (measured, 44.1 kHz stereo 16-bit PCM, duration = (size − 44) / 176400)

| Split | Category | WAVs | Hours | > 28.0 s | Transcript file | Accepted clips | Accepted h |
|---|---|---:|---:|---:|---|---:|---:|
| short | comedy_show | 4,891 | 4.56 | 0 | yes | 4,880 | 4.548 |
| short | drama | 10,000 | 9.64 | 0 | yes | 9,960 | 9.599 |
| short | film | 3,713 | 3.45 | 0 | yes | 3,705 | 3.446 |
| short | food | 706 | 0.72 | 0 | yes | 706 | 0.718 |
| short | **interview** | 4,408 | 3.85 | 0 | **NO** | 0 | 0 |
| short | **news** | 393 | 0.47 | 0 | **NO** | 0 | 0 |
| short | podcast | 902 | 0.84 | 0 | yes | 902 | 0.836 |
| short | poetry | 2,557 | 3.44 | 0 | yes | 2,553 | 3.430 |
| short | **proses** | 586 | 0.75 | 0 | **NO** | 0 | 0 |
| short | roadside_interview | 1,840 | 1.73 | 0 | yes | 1,836 | 1.729 |
| short | vlogs | 1,295 | 1.08 | 0 | yes | 1,293 | 1.076 |
| short | youtube_review | 293 | 0.27 | 0 | yes | 292 | 0.265 |
| long | comedy_show | 493 | 2.38 | 65 | yes | 427 | 1.775 |
| long | drama | 1,051 | 5.42 | 237 | yes | 809 | 3.137 |
| long | film | 292 | 1.34 | 32 | yes | 260 | 1.056 |
| long | food | 176 | 1.16 | 70 | yes | 106 | 0.490 |
| long | interview | 519 | 2.76 | 105 | yes | 412 | 1.768 |
| long | news | 529 | 3.40 | 176 | yes | 353 | 1.764 |
| long | podcast | 127 | 0.71 | 30 | yes | 97 | 0.430 |
| long | poetry | 674 | 3.69 | 141 | yes | 532 | 2.362 |
| long | proses | 473 | 3.62 | 280 | yes | 193 | 0.923 |
| long | roadside_interview | 178 | 0.81 | 14 | yes | 162 | 0.675 |
| long | vlogs | 65 | 0.36 | 16 | yes | 49 | 0.211 |
| long | youtube_review | 90 | 0.66 | 51 | yes | 39 | 0.172 |
| **Total** | | **36,251** | **57.115** | **1,217** | 21 / 24 groups | **29,566** | **40.410** |

Note the `long/` folder is misnamed: it contains clips from 3.3 s to 35.0 s (not only > 10 s), and `short/`
contains files up to 12.1 s. Folder membership is **not** a duration guarantee; the only duration gate is the
measured 28.0 s cap.

### 2.3 Transcript JSONL format (21 files, 32,588 rows, 0 invalid JSON lines)

One JSON object per line, 11 keys in fixed order:

| Key | Observed type(s) | Example | Trust / rule |
|---|---|---|---|
| `Speaker_id` | str | `SPEAKER_0001` | Per-category diarization cluster → namespace (§4.6) |
| `Audio_category` | str | `POETRY`, `COMEDY`, `ROADSIDE`, `YOUTUBE` | **Do not use.** Variants differ from folder (`comedy_show`→`COMEDY`, `roadside_interview`→`ROADSIDE`, `youtube_review`→`YOUTUBE`). Use folder name |
| `Audio_Clip` | str | `SPEAKER_0001_POETRY_000002.wav` | Basename, always `.wav` lowercase in all 32,588 rows. Resolve against the group's `audio/` dir, case-insensitive (§3) |
| `audio_id` | str | `PODCAST_000110` vs `COMEDY_SHOW` | **Do not use.** Sometimes clip number, sometimes constant category token |
| `Duration_seconds` | str 14,028 / float 16,430 / int 2,130 | `"2.6"`, `0.5`, `12` | **Do not trust for gating.** Coerce with `float()`; store as `duration_reported_s` only (§4.5) |
| `Word_count` | str 13,883 / int 18,705 | `"17"` | Unreliable (12,067 rows disagree with `len(text.split())`); recompute |
| `Character_count` | str 13,883 / int 18,705 | `"66"` | Unreliable (23,268 rows disagree with `len(text)`); recompute |
| `Transcription` | str (never empty) | `ٹھیک ہے خود کو ہم بدلتے ہیں …` | Urdu script (Nastaliq); the source label |
| `Confidence_score` | str 13,877 / float 18,711 | `"0.98"`, `1.0` | LLM self-confidence, mean 0.977, min 0.60, max 1.00; 25,136 rows at 0.98; < 0.90: 410 rows. Weak feature only |
| `Audio_format` | str | `short`, `long`, `over-limit` (34 rows, all > 35 s declared) | Informational; folder + measured duration govern |
| `Accuracy_level` | str | `Highly Accurate` 32,178, `reliable` 283, `good` 79, `acceptable` 48 | LLM self-rating; weak feature only |

Quirks confirmed in the data:
- **Mixed numeric types** in the same file (`"Duration_seconds": "2.6"` next to `12.0`) — coerce everything.
- **Duplicate rows** inside a file: 898 duplicate rows across 898 clips (`short/roadside_interview` 785,
  `short/comedy_show` 74, `long/roadside_interview` 35, `long/comedy_show` 1); **702** of these clips have
  different text between the copies (two LLM passes; e.g. `SPEAKER_0001_ROADSIDE_INTERVIEW_000007.wav`:
  "بنس روڈ" vs "بنز روڈ", "کونسا" vs "کون سا").
- **Transcript rows without audio**: 829 rows / 826 unique clips (`short/drama` 779, `short/poetry` 16,
  `short/roadside_interview` 14, `short/vlogs` 13, `short/comedy_show` 7).
- **Two clips exist in both splits**: `SPEAKER_0004_ROADSIDE_INTERVIEW_000223.wav` (1,914,160 B, 10.85 s) and
  `SPEAKER_0033_ROADSIDE_INTERVIEW_001049.wav` (1,937,972 B, 10.99 s) have identical byte size in
  `short/roadside_interview/audio/` and `long/roadside_interview/audio/`, with slightly different transcripts.

---

## 3. Audio format and path mapping

**Verified WAV header** (HTTP Range read of 4 files across short/long, poetry/podcast):
`RIFF`/`WAVE`, `fmt ` tag 1 (PCM), **44,100 Hz, 2 channels, 16-bit → byte_rate 176,400 B/s**, `data` chunk last.
On Colab the audio QC stage converts accepted clips to **16 kHz mono 16-bit FLAC** (Blueprint stage 2); the
manifest keeps source format fields (`sample_rate`, `channels`, `bits`) for provenance.

**Filename grammar (all 36,251 files match, 0 exceptions):**
```
^(SPEAKER_\d{4})_([A-Z_]+)_(\d{6})\.wav$      e.g. SPEAKER_0001_POETRY_000002.wav
   group 1 = original_speaker_id               group 2 = category token == folder.upper()
```
Clip numbers are shared across `short/` and `long/` within a category (short has `…_000002`, long has
`…_000000, …_000003`), i.e. a clip ID belongs to exactly one split.

**Path mapping rule (implemented in `parse_us_std.py`):**
```
audio_dir   = <root>/<split>/<category>/audio/                 split ∈ {short, long}
lookup_key  = lower(basename(Audio_Clip))
actual_name = audio_index[audio_dir][lookup_key]               # case-insensitive fallback
audio_path  = audio_dir / actual_name
audio_relpath = corpus/US-Std/<split>/<category>/audio/<actual_name>
```
- Rows whose `Audio_Clip` is absent from the group's `audio/` dir → reject `missing_audio` (826 clips).
- Files present in `audio/` but never referenced by a transcript row → written to
  `us_std_audio_orphans.jsonl` with measured duration (5,387 files: all of `short/interview`, `short/news`,
  `short/proses`; zero strays elsewhere).
- Cross-split duplicate basenames (same category, same basename in `short/` and `long/`) → keep the `short/`
  copy, reject the `long/` copy as `cross_split_duplicate` (2 clips, 0.006 h).

---

## 4. Parsing and normalization rules (as implemented)

### 4.1 Row parsing
1. Decode JSONL as `utf-8-sig`; skip blank lines; each non-empty line must parse as a JSON object containing
   `Audio_Clip` and `Transcription`. Unparseable lines → counted in `bad_json_lines` (0 in snapshot) and skipped;
   parseable but key-incomplete rows → reject `malformed_row`.
2. Coerce `Duration_seconds`, `Confidence_score`, `Word_count`, `Character_count` with `float()`/`round()`;
   invalid or missing numeric values become `null` (never crash).
3. Group key = `(split, category, lower(basename(Audio_Clip)))`; canonical `category` and `split` always come
   from the folder path, never from `Audio_category`/`Audio_format`.

### 4.2 Dedupe inside a group (keep-best)
- For each duplicate clip key: keep the row with **highest `Confidence_score`**, tie → **longer transcription**,
  tie → **first row**. (Among the 895 duplicated clips that have audio: first row had higher confidence in 168,
  second row in 170, equal in 560; the second copy's text was longer in 327.)
- Every dropped row goes to `us_std_rejects.jsonl` with `reason = "duplicate_row"`, `duplicate_of`, both
  confidence values and its text (audit trail). 898 rows.
- The kept row is flagged `dup_source_rows`; if any copy's text differs it is also flagged `dup_text_conflict`
  (893 / 697 accepted clips, 0.90 / 0.76 h). These are alternate LLM passes; the kept text is not guaranteed
  better, so treat `dup_text_conflict` as an audit stratum (or exclude with `--exclude-flags dup_text_conflict`,
  yielding 28,869 clips / 39.65 h).

### 4.3 Cross-split dedupe
Same `(category, lower(basename))` in both splits → keep `short/`, reject `long/` as `cross_split_duplicate`.

### 4.4 Audio existence and integrity
- Existence via directory index (§3). Missing → `missing_audio`.
- **Header-only probe** (pure stdlib, reads ~64 bytes + chunk table, never decodes): returns sample rate,
  channels, bits, fmt tag, actual data bytes, declared data bytes, measured duration, `truncated` flag.
  - Not RIFF/WAVE, no `fmt ` chunk, no `data` chunk, non-positive rate/channels/bits, 0 data bytes → `corrupt_audio`.
  - Data chunk declared size > 98 % larger than bytes actually present → `truncated_audio` (reject).
  - Duration = `actual_data_bytes / byte_rate` (falls back to `sr × ch × bits/8` if header byte_rate ≤ 0).
- Full decode / silence / clipping / SNR checks belong to the audio-QC stage (G12), not this parser.

### 4.5 Duration normalization and the ≤ 28 s policy
- `duration_s` in the manifest is **always measured from the WAV header** (3 decimals). `duration_reported_s`
  is kept for provenance only. `|reported − measured| > 0.75 s` adds the soft flag `reported_duration_mismatch`
  (3,631 accepted clips, 5.54 h; e.g. the README's own example `SPEAKER_0001_POETRY_000002.wav` reports 8.33 s
  and measures 8.995 s).
- **Hard cap: `duration_s > 28.0` → reject `over_max_duration`.** Evidence that metadata gating is unsafe:
  - **76** clips report `Duration_seconds ≤ 28` but measure **> 28.0 s** (e.g. `SPEAKER_0129_COMEDY_SHOW_003587.wav`
    reports 28.0 s, measures 35.0 s; `SPEAKER_0301_DRAMA_003474.wav` reports 14.5 s, measures 35.0 s).
  - **3** clips report > 28 s but measure ≤ 28 s (`SPEAKER_0839_DRAMA_008656.wav` 29.0 vs 25.87 s; …).
  - 1,217 clips / 11.514 h are dropped; 1,112 of them are > 30 s; max 35.0 s. `proses` (280 of 473) and
    `drama` (237 of 1,051) lose the most long clips.
- **No chunking in v1.0.** Source transcripts are sentence-level LLM outputs without word timestamps; splitting
  a 28–35 s clip at a pause and slicing the transcript would require forced alignment + re-verification and risks
  mid-sentence truncation. Dropping is the deterministic, auditable choice.
- **Phase-2 recovery option (not v1.0):** pause-chunk the 1,217 long clips (11.5 h gross) with a forced aligner
  and back-transliteration check; only if WP-VER accepts the alignment quality. Alternatively transcribe the
  5,387 orphan short clips — ASR-only labels are tier **P** and are excluded from v1.0.
- Minimum duration: reject `too_short` if `< 0.30 s` (0 clips in snapshot; min accepted 0.313 s). `< 1.0 s`
  is only a soft flag `very_short` (48 clips).

### 4.6 Speaker normalization
- `speaker = "us_std:{category}/{Speaker_id}"`, e.g. `us_std:poetry/SPEAKER_0001`; `original_speaker_id`
  keeps `SPEAKER_0001`.
- **Why category-scoped:** `SPEAKER_0001` exists in every category and is a per-category diarization cluster,
  not a global identity. Within one category, `short/` and `long/` share the same namespace (e.g. drama:
  1,441 accepted speakers across both splits, union of short 1,397 + long 450 raw IDs).
- Snapshot: 3,330 raw `(category, speaker)` namespaces across all transcript rows; **3,250** accepted.
  Distribution is healthy: 580 speakers have 1 accepted clip, 1,358 have ≤ 3, the largest speaker has 260 clips
  (0.8 % of accepted hours), top-10 speakers = 5.85 % of hours. Good for a ≥ 120-speaker test set.
- **Caveat:** the same real person may appear under two category namespaces (e.g. a news anchor also in
  `interview`) and diarization can over-split one person. Cross-category speaker identity must be resolved by
  audio fingerprint/embedding clustering in WP-AUDIO/WP-SPLIT; do not merge namespaces by ID alone.
- Speaker IDs are namespaced separately from US-CS (`us_cs:…`) so the two sources can never collide.

### 4.7 Text normalization (provenance-preserving; romanization comes later)
Applied to `Transcription` → `source_text` (the `source_text_raw` is preserved in rejects; for accepted rows the
only edits are Unicode NFC, whitespace collapse, trim):
1. **NFC** normalize; flag `non_nfc_fixed` if changed (77 accepted clips).
2. Collapse all whitespace (`\n`, `\r`, `\t`, runs of spaces) to single spaces; flag `newline_collapsed`
   (7 accepted clips: 6 poetry verse line breaks + 1 drama).
3. **Keep** Urdu punctuation (`۔ ، ؟ ؛`), ASCII punctuation, and digits as-is in `source_text`; flag
   `has_digits` (137 accepted; 185 ASCII-digit clips and 4 Urdu-Indic-digit clips overall) and
   `urdu_indic_digits` (4 accepted: `۷۲`, `۳۱`, `۹۴`, `۲۰۱۲`). Digit normalization (Urdu-Indic → ASCII) and
   punctuation stripping happen in the romanization/spec stage, not here.
4. **Script allowlist:** printable ASCII + Arabic block (`U+0600–06FF`, `0750–077F`, `08A0–08FF`, `FB50–FDFF`,
   `FE70–FEFF`) + curly quotes/dashes/ellipsis/ZWNJ/ZWJ/NBSP. **Any other character** (Devanagari, Gurmukhi,
   Bengali, CJK, emoji, control chars …) → reject `non_urdu_script_contamination`; the flag records counts by
   script. Snapshot: 66 clips any-reason (65 Devanagari, 1 Devanagari+Gurmukhi), 56 as primary reason
   (10 of the 66 are also > 28 s or missing audio). Examples: `… کاکروچ کی जैसी चाल थी …`,
   `… रخصتی होगी तो वह ਆਪਣੇ گھر میں اترے گی …`. These are LLM language slips (Hindi dialogue transcribed in
   Devanagari) — a pure-Urdu Urdu-script source cannot verify them; reject, do not repair.
5. **Non-speech tags:** `[...]`, `(...)`, `{...}` spans (e.g. `[قہقہہ]`, `[آلاپ]`, `[موسیقی]`, `(چیخ و پکار)`,
   `[کوا بول رہا ہے]`). If **nothing lexical remains** after stripping them → reject `nonlexical_only`
   (23 clips: `[آلاپ]`, `[موسیقی]`, `[رونے کی آواز]`, …). If text remains → keep the raw tag in `source_text`,
   set `has_nonlexical_tags = true` and flag `inline_nonlexical_tags` (5 accepted clips); the romanization
   prompt strips bracket spans.
6. **Must contain Urdu-script letters:** text with zero Arabic-block letters (e.g. `Only English here`) →
   reject `no_urdu_letters` (0 in snapshot; rule kept for safety).
7. **Latin tokens** (already-Roman English/fillers in the Urdu text): preserved verbatim in `source_text`,
   listed in `english_tokens`, counted in `latin_token_count`, flagged `latin_tokens` (256 accepted clips,
   374 tokens, 85 distinct; dominated by fillers `um, Oh, So, no, oh, Hi, uh`, plus `TV, Wi-Fi, It's, 90s,
   Ma'am, UK, T20, as a, as it is, I am, K se`). 29,310 of 29,566 accepted clips have zero Latin tokens.
8. `word_count` and `char_count` are recomputed from `source_text` (source `Word_count`/`Character_count` are
   ignored).

### 4.8 Reject reasons and soft flags

**Hard rejects** (primary reason = first match in this priority; `all_reasons` lists every trigger):

| Priority | Reason | Snapshot clips | Hours | Meaning |
|---:|---|---:|---:|---|
| 1 | `missing_audio` | 826 | — | `Audio_Clip` not found in the group's `audio/` |
| 2 | `corrupt_audio` | 0 | — | WAV header unreadable / not PCM RIFF / zero data |
| 3 | `truncated_audio` | 0 | — | data chunk ≥ 2 % shorter than declared |
| 4 | `empty_transcription` | 0 | — | blank text |
| 5 | `over_max_duration` | 1,217 | 11.514 | measured `duration_s > 28.0` |
| 6 | `too_short` | 0 | — | measured `< 0.30 s` |
| 7 | `non_urdu_script_contamination` | 56 | 0.084 | any character outside ASCII/Urdu/punctuation allowlist (66 any-reason) |
| 8 | `nonlexical_only` | 23 | 0.027 | only bracket/non-speech tags or punctuation |
| 9 | `no_urdu_letters` | 0 | — | no Arabic-script letter in text |
| 10 | `cross_split_duplicate` | 2 | 0.006 | same clip in `short/` and `long/` (long copy rejected) |
| 11 | `excluded_flag:<flag>` | 0 (default) | — | optional `--exclude-flags` policy |
| — | `duplicate_row` (sidecar) | 898 rows | — | alternate row for a duplicated clip (kept row survives) |

Totals: 3,022 reject records = 2,124 rejected clips + 898 duplicate rows. 31,690 unique clip keys − 2,124 = 29,566 accepted.

**Soft flags on accepted clips** (kept by default, never silently dropped; `qc_flags` is a sorted list):

| Flag | Clips | Hours | % clips | Rule |
|---|---:|---:|---:|---|
| `reported_duration_mismatch` | 3,631 | 5.541 | 12.3 % | `|reported − measured| > 0.75 s` (metadata-only warning) |
| `dup_source_rows` | 893 | 0.897 | 3.0 % | clip appeared ≥ 2 times in the JSONL |
| `dup_text_conflict` | 697 | 0.760 | 2.4 % | duplicate copies had different text |
| `single_word` | 524 | 0.311 | 1.8 % | 1 whitespace token (e.g. `آہ`, `واہ`, `جی`) |
| `accuracy_not_high` | 342 | 0.477 | 1.2 % | `Accuracy_level != "Highly Accurate"` |
| `low_confidence` | 342 | 0.477 | 1.2 % | `Confidence_score < 0.90` |
| `latin_tokens` | 256 | 0.416 | 0.87 % | ≥ 1 Latin token in text |
| `has_digits` | 137 | 0.472 | 0.46 % | ASCII or Urdu-Indic digit |
| `non_nfc_fixed` | 77 | 0.174 | 0.26 % | raw text was not NFC |
| `very_short` | 48 | 0.007 | 0.16 % | measured `< 1.0 s` |
| `newline_collapsed` | 7 | 0.025 | 0.02 % | raw text contained newline/tab |
| `inline_nonlexical_tags` | 5 | 0.011 | 0.02 % | inline `[...]`/`(...)` tag with lexical text remaining |
| `urdu_indic_digits` | 4 | 0.008 | 0.01 % | Urdu-Indic digits present |

Optional stricter policies (via `--exclude-flags`): `dup_text_conflict` → 28,869 clips / 39.65 h;
`low_confidence` → 29,224 / 39.93 h; `latin_tokens` → 29,310 / 39.99 h; `dup_text_conflict low_confidence`
→ 28,548 / 39.19 h; `dup_text_conflict low_confidence latin_tokens has_digits inline_nonlexical_tags`
→ 28,183 / 38.35 h.

---

## 5. Manifest schema (`us_std_manifest.jsonl`, one JSON object per line, UTF-8)

| Field | Type | Description |
|---|---|---|
| `clip_id` | str | `us_std:{stem}` e.g. `us_std:SPEAKER_0001_POETRY_000002` (globally unique) |
| `source` | str | Always `"US-Std"` (required field) |
| `source_dataset` | str | `"UrduSpeech/US-Std"` (canonical ID per `spec/schema.json` enum; HF repo is `ASLP-lab/UrduSpeech`) |
| `source_subset` | str | `"US-Std"` |
| `source_revision` | str | HF commit sha (auto-detected from git clone, `--revision`, or snapshot) |
| `source_license` | str | `"CC-BY-4.0"` |
| `source_url` | str | HF dataset URL |
| `source_file` | str | `corpus/US-Std/{split}/{category}/{category}_final_transcription.jsonl` |
| `source_split` | str | `"short"` or `"long"` (original folder) |
| `category` | str | One of the 12 folder names |
| `domain` | str | `"pure_urdu"` |
| `clip` | str | Audio basename with extension (required field) |
| `audio` | str | Absolute path on the machine running the parser (`/content/UrduSpeech/corpus/US-Std/…`) |
| `audio_relpath` | str | Repo-relative POSIX path `corpus/US-Std/{split}/{category}/audio/{clip}` |
| `duration_s` | float | **Measured** from WAV header, seconds, 3 decimals (≤ 28.0) |
| `duration_reported_s` | float \| null | Coerced `Duration_seconds` from JSONL (provenance only) |
| `sample_rate`, `channels`, `bits` | int | Source WAV format (44100 / 2 / 16) |
| `speaker` | str | `us_std:{category}/{Speaker_id}` (required field; matches release `speaker_id` pattern `^[a-z][a-z0-9_]*:[A-Za-z0-9][A-Za-z0-9_./-]{0,79}$`, parallel to WP-CS `us_cs:COMEDY_SHOW/SPEAKER_0060`) |
| `original_speaker_id` | str | Raw `Speaker_id` |
| `source_text` | str | NFC, whitespace-collapsed Urdu-script transcription (required field) |
| `original_script` | str | `"arabic"` = Urdu script (`spec/schema.json` enum: `arabic`/`roman`/`mixed`) |
| `label_tier` | str | `"S_candidate"` (not human gold; promoted to S only after consensus verification) |
| `confidence_source` | float \| null | Source LLM `Confidence_score` (weak feature) |
| `accuracy_level` | str \| null | Source `Accuracy_level` (weak feature) |
| `word_count`, `char_count` | int | Recomputed from `source_text` |
| `latin_token_count` | int | Number of Latin tokens in `source_text` |
| `english_tokens` | list[str] | The Latin tokens in order (usually `[]`) |
| `has_digits`, `has_nonlexical_tags` | bool | Convenience flags |
| `qc_flags` | list[str] | Sorted soft flags (§4.8); `[]` for clean rows |
| `license_attribution` | str | Attribution string (§1) |
| `ingest_date` | str | ISO date stamped by the parser |

Example (real row from the snapshot replay; `audio` shown as it will look on Colab):

```json
{"clip_id": "us_std:SPEAKER_0001_POETRY_000002", "source": "US-Std", "source_dataset": "UrduSpeech/US-Std",
 "source_subset": "US-Std", "source_revision": "16dd380cfd9049a3db7f06a98e878086916bf833", "source_license": "CC-BY-4.0",
 "source_url": "https://huggingface.co/datasets/ASLP-lab/UrduSpeech",
 "source_file": "corpus/US-Std/short/poetry/poetry_final_transcription.jsonl", "source_split": "short", "category": "poetry",
 "domain": "pure_urdu", "clip": "SPEAKER_0001_POETRY_000002.wav",
 "audio": "/content/UrduSpeech/corpus/US-Std/short/poetry/audio/SPEAKER_0001_POETRY_000002.wav",
 "audio_relpath": "corpus/US-Std/short/poetry/audio/SPEAKER_0001_POETRY_000002.wav",
 "duration_s": 8.995, "duration_reported_s": 8.33, "sample_rate": 44100, "channels": 2, "bits": 16,
 "speaker": "us_std:poetry/SPEAKER_0001", "original_speaker_id": "SPEAKER_0001",
 "source_text": "ٹھیک ہے خود کو ہم بدلتے ہیں خود کو ہم بدلتے ہیں شکریہ مشورت کا چلتے ہیں",
 "original_script": "arabic", "label_tier": "S_candidate", "confidence_source": 0.98, "accuracy_level": "Highly Accurate",
 "word_count": 17, "char_count": 71, "latin_token_count": 0, "english_tokens": [], "has_digits": false,
 "has_nonlexical_tags": false, "qc_flags": [], "license_attribution": "UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations (Attia Nafees ul Haq et al., ASLP-lab; arXiv:2605.17846), CC-BY-4.0",
 "ingest_date": "2026-12-20"}
```

Companion outputs in the same `--out-dir`:
- `us_std_rejects.jsonl` — every rejected clip and every dropped duplicate row, with `reason`, `all_reasons`,
  measured/reported duration, `confidence_source`, `source_text`, `qc_flags` (and `duplicate_of` for dup rows).
- `us_std_audio_orphans.jsonl` — audio files on disk with no transcript row (`audio`, `audio_relpath`, `split`,
  `category`, `clip`, `duration_s`, format, `note` = `group_has_no_transcript_file` / `not_referenced_by_transcript`).
- `us_std_stats.json` — full stats, policy, per-group tables, and `snapshot_check` (73 assertions vs
  `repo_snapshot.json`; PASS = repo unchanged).

**Mapping to the frozen release schema (`spec/schema.json`, `spec-v1.0`)** — the ingest manifest is an
intermediate; WP-ROM/WP-VER/WP-INT add the release fields (`romanized_transcript`, `normalized_transcript`,
`confidence*`, `audio_sha256`, `pcm_sha256`, `audio_fingerprint`, `speaker_component_id`,
`content_component_id`, `audio_component_id`, `split`, `english_ratio`, `number_flags`, `qc_status`, …):

| Ingest manifest field | Release schema field | Note |
|---|---|---|
| `clip_id` (`us_std:SPEAKER_0001_POETRY_000002`) | `clip_id` / `source_clip_id` (`SPEAKER_0001_POETRY_000002.wav`) | prefix `us_std:` matches WP-CS `us_cs:` convention |
| `source` + `source_dataset` + `source_subset` | `source_dataset` | ingest already emits canonical `"UrduSpeech/US-Std"` |
| `clip` | `source_clip_id` | basename with `.wav` |
| `audio` / `audio_relpath` | `audio_path` (release path is set by WP-INT after FLAC conversion) | `audio_relpath` is repo-relative POSIX |
| `source_file` | `source_file` | repo-relative JSONL path |
| `source_split` (`short`/`long`) | `source_split` | provenance only; release `split` is assigned by WP-SPLIT |
| `source_text` | `original_transcript` | already NFC + whitespace-collapsed |
| `original_script` (`arabic`) | `original_script` | `spec/schema.json` enum: `arabic` = Urdu script |
| `duration_s` | `duration_sec` | measured source duration; after resampling, `duration_sec = total_samples / 16000` |
| `sample_rate`, `channels`, `bits` | `sample_rate`, `channels`, `bits_per_sample` | release values are 16000 / 1 / 16 after audio QC |
| `speaker` (`us_std:poetry/SPEAKER_0001`) | `speaker_id` | matches release pattern `^[a-z][a-z0-9_]*:[A-Za-z0-9][A-Za-z0-9_./-]{0,79}$` |
| `original_speaker_id` | `original_speaker_id` | raw `SPEAKER_0001` |
| `label_tier` (`S_candidate`) | `label_tier` (`S`) | promoted to `S` only after WP-VER consensus verification passes; otherwise drop (never `P` in v1.0) |
| `confidence_source`, `accuracy_level` | `confidence_features.source_confidence` (provenance) | never used as the release `confidence` |
| `qc_flags` | `qc_flags` (ingest flags carried alongside release flags) | `dup_text_conflict`, `latin_tokens`, … |
| `source_license`, `source_revision`, `license_attribution` | same names | WP-LIC owns license evidence + blocker B-01 |

---

## 6. Expected hours and clips

### 6.1 Waterfall (measured)

```
57.115 h   all WAVs on disk                                    (36,251 clips)
 −5.075 h  audio-only orphans, no transcript (3 short groups)  ( 5,387 clips)
=52.040 h  transcript-covered clips with audio                 (30,864 clips)
−11.514 h  measured duration > 28.0 s                          ( 1,217 clips)
=40.526 h
 −0.084 h  non-Urdu script contamination                       (    56 clips)
 −0.027 h  bracket/non-speech only                             (    23 clips)
 −0.006 h  cross-split duplicates (long copies)                (     2 clips)
=40.410 h  ACCEPTED → romanization candidates                  (29,566 clips)
```
Not in the waterfall: 826 transcript clips with no audio file (missing_audio); 898 duplicate rows removed before
gating (kept rows remain in the 30,864).

### 6.2 Accepted distribution

| Dimension | Clips | Hours | Share of hours | Speakers |
|---|---:|---:|---:|---:|
| `short/` | 26,127 | 25.647 | 63.5 % | 2,858 |
| `long/` | 3,439 | 14.763 | 36.5 % | 1,277 |
| drama | 10,769 | 12.735 | 31.5 % | 1,441 |
| comedy_show | 5,307 | 6.323 | 15.6 % | 269 |
| poetry | 3,085 | 5.792 | 14.3 % | 154 |
| film | 3,965 | 4.501 | 11.1 % | 498 |
| roadside_interview | 1,998 | 2.404 | 6.0 % | 238 |
| interview | 412 | 1.768 | 4.4 % | 131 |
| news | 353 | 1.764 | 4.4 % | 145 |
| vlogs | 1,342 | 1.288 | 3.2 % | 185 |
| podcast | 999 | 1.266 | 3.1 % | 40 |
| food | 812 | 1.208 | 3.0 % | 65 |
| proses | 193 | 0.923 | 2.3 % | 23 |
| youtube_review | 331 | 0.437 | 1.1 % | 61 |
| **Total** | **29,566** | **40.410** | 100 % | **3,250** |

Speakers per split overlap (same category namespace appears in both `short/` and `long/`), so 2,858 + 1,277 ≠
3,250. Duration of accepted clips: min 0.313 s, p25 1.907 s, median 3.173 s, p75 5.990 s, p95 15.070 s,
max 27.996 s, mean 4.920 s; 48 clips < 1.0 s.

### 6.3 Realistic post-romanization yield

40.41 h is the ceiling before romanization QA. Under the frozen `norm-v1.0` §4 text-QC, ~1,119 accepted clips /
1.49 h already trip `repetition_loop` (identical-token run ≥ 4 or bigram/trigram run ≥ 3) or `short_lt_min_words`
(< 2 tokens) on source tokens → **28,447 clips / 38.92 h** enter romanization. With WP-VER acceptance of roughly
85–95 % of candidates (see `romanization_notes.md` §5) expect **33–37 h of tier-S Roman-Urdu labels** from
US-Std. Budget the pure-Urdu target accordingly.

### 6.4 Reconciliation with README and blueprint

| Claim | Value | Reality |
|---|---:|---|
| README US-Std hours | 59.2 h | 57.115 h measured on disk; 52.04 h transcript-covered; 40.41 h after hard gates. The 2.1 h gap cannot be reconciled from public files (reported-duration sums give 52.14 h for transcript clips and 57.2 h including orphans). Use measured numbers. |
| Blueprint expected US-Std contribution | 46–53 h | **Not achievable** without recovery work: maximum with hard gates is 40.41 h. |
| Blueprint pure-Urdu domain target | 45–56 h | US-Std 40.41 h + FLEURS ur_pk ~2.8 h = ~43.2 h ceiling before text-QC/romanization QA (~36–40 h after: 33–37 h US-Std + ~2.5 h FLEURS). Short by ~2–20 h. |

**Recovery options for the coordinator (all outside the default parser run; decide explicitly):**
1. **Pause-chunk the 1,217 clips > 28 s** (11.51 h gross, 8–10 h realistically recoverable). Needs forced
   alignment + transcript re-verification; phase-2 only; never include any piece > 28 s.
2. **Transcribe the 5,387 orphan short clips** (5.07 h, `short/interview`, `short/news`, `short/proses`).
   ASR-only labels are tier **P** (excluded from v1.0); human transcription of a sample would be new annotation
   work and needs budget.
3. **Common Voice Urdu Phase 2** (+40–60 h per blueprint, licensing/Data-Collective check pending WP-CV).
4. **US-EngPk** (0–5.5 h, conditional on WP-ENG English orthography audit).
5. Keep the blueprint's "consensus-verified silver" acceptance honest: do not pad hours by counting rejected
   clips or by loosening the 28 s cap.

---

## 7. QA gates

Status column = result of the snapshot replay (metadata + real transcripts); audio-side gates run on Colab.

| Gate | Check | Threshold / action | Snapshot status |
|---|---|---|---|
| G1 License / provenance | CC-BY-4.0 source, revision pinned, attribution on every row | 100 % rows have `source_license`, `source_revision`, `license_attribution`; WP-LIC records license copy | PASS by construction |
| G2 Structure | 24 groups, 21 transcript files, 36,251 WAVs, 0 bad JSON lines | Any change vs `repo_snapshot.json` → `snapshot_check` fails, re-inspect before ingesting | PASS (73/73 assertions) |
| G3 Audio existence | `Audio_Clip` resolves case-insensitively in group `audio/` | Missing → reject `missing_audio` | 826 rejected |
| G4 Audio integrity | RIFF/WAVE PCM, fmt sane, data chunk ≥ 98 % of declared | Corrupt/truncated → reject; full decode + clipping/silence/SNR + 16 kHz mono FLAC conversion in audio-QC stage (G12) | 0 in metadata; to be confirmed by decode on Colab |
| G5 Duration cap | measured `duration_s ≤ 28.0` | Reject `over_max_duration`; **never** gate on `Duration_seconds` | 1,217 rejected (11.51 h); 76 metadata-danger clips caught |
| G6 Script purity | allowlist ASCII + Arabic block + punctuation only | Any Devanagari/Gurmukhi/other → reject `non_urdu_script_contamination` | 66 any-reason (56 primary) rejected |
| G7 Lexical content | ≥ 1 Urdu/Latin letter after stripping `[...]`, `(...)`, `{...}`; ≥ 1 Urdu letter overall; non-empty | Reject `nonlexical_only` / `no_urdu_letters` / `empty_transcription` | 23 rejected |
| G8 Dedupe | keep-best per clip; cross-split duplicate resolved to `short/` | Log dropped rows to rejects; flag `dup_source_rows`, `dup_text_conflict` | 898 dup rows dropped; 2 cross-split rejected; 697 accepted flagged |
| G9 Soft-flag budgets | Monitor rates on accepted set; investigate if any budget doubles after a repo update | `latin_tokens` ≤ 2 % clips (now 0.87 %), `low_confidence` ≤ 2 % (1.2 %), `dup_text_conflict` ≤ 3 % (2.4 %), `single_word` ≤ 3 % (1.8 %), `has_digits` ≤ 2 % (0.46 %), `very_short` ≤ 0.5 % (0.16 %) | PASS |
| G10 Romanization verification (WP-ROM/WP-VER) | K = 4–5 candidates from ≥ 3 model families; Latin-only output; back-transliteration vs `source_text`; length-ratio and repetition checks; no refusals/meta text | Per `romanization_notes.md` §5; failures → repair or drop; tier stays `S_candidate` until passed | Downstream |
| G11 Split hygiene (WP-SPLIT) | Union-find on speaker + 13-gram text shingles + audio fingerprints across US-Std ∪ US-CS ∪ others; whole components to one split; zero speaker/text/audio overlap; test ≥ 120 speakers | US-Std offers 3,250 speakers; 1,313 exact-duplicate short strings and 812 repeated ≥ 40-char prefixes (1,859 clips) must be linked into content components, not dropped blindly | Downstream |
| G12 Audio QC (audio stage / WP-AUDIO) | Decode every accepted WAV; resample 44.1 kHz stereo → 16 kHz mono FLAC; detect clipped/silent/noise-only; compute SHA-256 + Chromaprint/embeddings | Reject failures; hashes feed dedupe and release manifests | Downstream (needs Colab audio) |
| G13 Source-label audit (WP-QA) | Stratified human audit of accepted silver incl. US-Std strata | ≤ 5 % normalized WER target; > 8 % WER or > 2–3 % semantic error → tighten/repair/drop; audit US-Std source transcripts separately (they are LLM-generated) | Downstream |
| G14 Release provenance (WP-INT) | Every released row carries `clip_id`, `source_*`, `original_transcript`, `romanized_transcript`, `label_tier`, hashes, split, confidence | Per blueprint stage 8 | Downstream |

---

## 8. Colab runbook

The dataset is public (not gated), so **no HF token is needed** for US-Std; never echo or commit a token if one
is present in the environment.

```bash
# On Colab, once /content/UrduSpeech is downloaded (WP-CS/lead already downloading):
#   corpus/US-Std must exist under /content/UrduSpeech/corpus/
ls /content/UrduSpeech/corpus/US-Std/short /content/UrduSpeech/corpus/US-Std/long

# Run the parser (stdlib only, ~5-15 s for 36k header probes on Colab disk):
python dataset_build/sources/urdu_speech_us_std/parse_us_std.py \
    --root /content/UrduSpeech \
    --out-dir /content/work/us_std
# Outputs:
#   /content/work/us_std/us_std_manifest.jsonl     (29,566 rows, ~40.41 h)
#   /content/work/us_std/us_std_rejects.jsonl      (3,022 records)
#   /content/work/us_std/us_std_audio_orphans.jsonl (5,387 rows)
#   /content/work/us_std/us_std_stats.json
```

- `--root` accepts `/content/UrduSpeech`, `/content/UrduSpeech/corpus`, or `…/corpus/US-Std`.
- The script auto-detects the HF revision from a git clone (`.git/HEAD`) and otherwise uses the pinned snapshot
  revision; `--revision <sha>` overrides. If the repo was re-downloaded at a newer revision, `snapshot_check`
  will list mismatches — inspect them before trusting the run.
- Useful flags: `--exclude-flags dup_text_conflict low_confidence …` (stricter manifest), `--max-dur 28.0`,
  `--min-dur 0.30`, `--limit-rows N` (smoke test), `--no-snapshot-check`, `--quiet`.
- Writes are atomic (temp file + `os.replace`) and rows are emitted in deterministic order (`short` then `long`,
  alphabetical categories, file order), so reruns are reproducible and diffable.
- Console output is ASCII-only; Urdu text is never printed to the terminal (avoids cp1252 issues), only written
  to UTF-8 files.
- **Handoff to WP-ROM/WP-VER:** consume `us_std_manifest.jsonl` filtered on `source == "US-Std"` and
  `label_tier == "S_candidate"`; romanize `source_text`; keep `clip_id` as join key; carry `qc_flags`,
  `category`, `source_split`, `speaker`, `duration_s`, `audio`, `audio_relpath`, `source_revision`,
  `license_attribution` through to the final manifest. Stripping inline `[...]` tags and normalizing digits is
  the romanization-prep step's job.

---

## 9. How US-Std combines with US-CS

US-CS (`corpus/US-CS`) has the **same repository layout**: `{short,long}/{12 categories}/audio/ +
{category}_final_transcription.jsonl + {category}_paralinguistic.jsonl` (verified for `short/poetry`,
`long/poetry`, `short/comedy_show`). WP-CS owns US-CS; this package only defines how the two merge.

| Aspect | US-Std (this package) | US-CS (WP-CS) |
|---|---|---|
| Domain label | `pure_urdu` | `code_switched` |
| Source transcripts | Urdu script throughout; 0.87 % of accepted clips carry Latin tokens (mostly fillers) | Urdu script with far more English; existing `urduSpeech_roman.jsonl` (16,021 rows) is uncleaned 0.8B-romanizer output — a weak voter, not silver/gold |
| Speaker namespace | `us_std:{category}/{SPEAKER_xxxx}` (e.g. `us_std:poetry/SPEAKER_0001`) | `us_cs:{CATEGORY}/{SPEAKER_xxxx}` as used by WP-CS (e.g. `us_cs:COMEDY_SHOW/SPEAKER_0060`); prefixes never collide |
| `source` value | `"US-Std"` | `"US-CS"` |
| `clip_id` prefix | `us_std:` | `us_cs:` |
| Hard gates | identical (existence, measured ≤ 28 s, script purity, lexical, dedupe) | identical, plus code-switch specific handling |
| Romanization route | fresh candidates from Urdu script; pure transliteration, minimal English-island logic | fresh candidates; English-island preservation is a first-class requirement |
| On-disk inventory (per README) | 36,251 clips / 57.1 h (40.41 h accepted) | 16,021 clips / 67.5 h on Colab (45 GB); repo README claims 89.4 h |

**Combination rules**
1. **Shared schema, disjoint namespaces.** Concatenate the two manifests (plus FLEURS, Azizkhan, US-EngPk if
   accepted) into one JSONL. `clip_id` and `speaker` prefixes guarantee uniqueness; `source` and `domain`
   distinguish the subsets; `label_tier` semantics are identical (`S_candidate` → S after consensus).
2. **Same parser contract.** `parse_us_std.py` can be pointed at `corpus/US-CS` with `--root` for a structural
   dry run (it hard-codes `source = "US-Std"` and `us_std` tags, so WP-CS should either keep its own manifest
   builder or parametrize the constants; do not overwrite this package's outputs).
3. **Dedupe and splits run on the union, never per source.** Same TV/YouTube shows may feed both subsets, and
   diarization IDs are per-category per-subset. WP-SPLIT must build union-find components over speaker graph +
   13-word text shingles + audio fingerprints/embeddings across **all** sources, so a US-Std clip and a US-CS
   clip of the same scene cannot land on opposite sides of a split. Among the 29,566 accepted clips, 1,119
   exact-duplicate text strings cover 2,816 clips (top: `آہ` ×44, `واہ واہ واہ واہ` ×22, `وعلیکم السلام` ×17,
   `اچھا` ×15, `السلام علیکم` ×14, `نہیں` ×13, `ہاں` ×12) and 696 repeated ≥ 40-char prefixes cover 1,589 clips
   (e.g. news headlines and poetry couplets repeated across clips) — these are mostly legitimate domain
   repeats, so link them into content components rather than deleting them.
4. **Test set.** US-Std's 3,250 speakers easily satisfy the ≥ 120-speaker test requirement. Draw the test's
   pure-Urdu quota (blueprint: 30 % of 360 clips) from whole US-Std speaker/content components, cap
   ≤ 5 clips per speaker, no speaker > 5 % of test hours. Keep FLEURS `ur_pk` official test locked as the
   external benchmark; do not mix it into train/dev. The US-CS 1,000-clip clean test stays under WP-CS/WP-TEST
   ownership.
5. **Romanization.** Both subsets go through the same K-candidate consensus machinery, but US-Std candidates
   need tighter length-ratio windows and no English-island leniency (see `romanization_notes.md`); US-CS
   needs English-island detection and spelling checks. Keep per-source QA thresholds and report per-source WER
   in the human audit.
6. **Hours arithmetic vs blueprint (135–150 h, target 140 h):** Azizkhan 9.8–10.4 (G) + US-CS 75–82 (S) +
   **US-Std 40.4** (S, ceiling before text-QC/romanization QA) + FLEURS ~2.8 (S) + US-EngPk 0–5.5 (conditional)
   = **128–141 h pre-romanization-QA**. After frozen `norm-v1.0` text-QC on US-Std (38.9 h entering
   romanization) and a realistic 85–95 % consensus acceptance on the two UrduSpeech subsets (US-CS → ~64–78 h;
   US-Std → ~33–37 h), the total is roughly **110–133 h**. The blueprint's 140 h target therefore depends on
   (a) US-CS reaching the top of its range, (b) US-EngPk inclusion, and/or (c) recovering some of US-Std's
   11.5 h of > 28 s clips or the 5.1 h of orphan clips, or Common Voice Phase 2. Flag this to the coordinator
   before release planning; do not relax the 28 s cap or count rejected clips to close the gap.

---

## 10. Risks and open issues

1. **Hours gap (blocking for the 140 h target):** US-Std yields at most 40.41 h, not 46–53 h. Needs a
   coordinator decision on recovery options (§6.4) or adjusting the domain target.
2. **README hours discrepancy:** 59.2 h claimed vs 57.115 h on disk vs 52.04 h transcript-covered. Snapshot is
   pinned to revision `16dd380c…`; a repo update may change counts (the parser's `snapshot_check` will flag it).
3. **Source transcript quality is unverified by us:** LLM-generated (Gemini 2.5 Pro) with 0.98-confidence
   clustering and known script slips (66 clips). The 40.41 h must be audited as silver, not gold (G13);
   `dup_text_conflict`, `low_confidence`, `poetry`, and `drama` are the highest-risk strata.
4. **Drama/comedy multi-speaker clips:** transcripts often contain several speaker turns inside one clip
   (e.g. drama dialogue); the diarized `Speaker_id` is the clip's primary speaker cluster, not necessarily the
   only voice. Do not derive speaker-attributed labels from these transcripts.
5. **Diarization identity:** per-category clusters; cross-category duplicates of the same person are likely.
   Resolve by audio embeddings in WP-AUDIO/WP-SPLIT, not by ID.
6. **Audio QC not yet run on real audio:** header probes confirm format and duration only. Full decode,
   clipping/silence/SNR, and resampling to 16 kHz mono FLAC happen in the audio stage (G12). The parser's
   `corrupt_audio` / `truncated_audio` paths are unit-tested on synthetic WAVs.
7. **Fillers and single-word clips:** 524 accepted clips are single-token (`آہ`, `واہ`, `جی`, `ہاں`, `نہیں`);
   they are legitimate speech but low-value for ASR and dominate exact-text repeats. Consider down-weighting
   during split/test sampling, not deleting (they are real utterances).
8. **English tokens inside "pure Urdu":** 256 clips contain Latin tokens (`um`, `Oh`, `So`, `Hi`, `TV`, `Wi-Fi`,
   `It's`, `as a`, …). They are preserved and flagged; the romanization spec must say whether to keep them
   lowercase as-is (recommended) or map fillers to standard forms.
9. **Paralinguistic files unused:** available for optional stratified audit sampling (gender/age), but they are
   model-generated and must not be released as ground truth.
10. **`benchmark/` overlap:** excluded here; if the 9 h US-benchmark is ever added as a separate gold source,
    audio-hash dedupe against US-Std is mandatory (its clips are drawn from the same corpus).
