# WP-CV — Common Voice Urdu v28.0: Ingest Plan

**Status date:** 2026-12-20
**Target:** Common Voice Scripted Speech 28.0 – Urdu (`ur`), MDC dataset `cmxnw61t500ct07o06hxm91cr`, `cv-corpus-28.0-2026-12-04` (CC0-1.0 + MDC datasheet restrictions)
**Companion docs:** `access_status.md` (how to get it) · `terms_analysis.md` (what may be released)

> **Gating rule (read first).** Under current terms, CV Urdu may be used **inside Colab for training/eval and model development only**; its audio and CV-derived rows are **excluded from the public v1.0 release** (`terms_analysis.md` §4–§7). This plan therefore defines:
> - **Plan A (default, no permission needed):** ingest → QC → Roman-Urdu labels → train/eval artifacts on Colab; public release gets only aggregate stats + model weights (+ optional clip-ID/split recipe).
> - **Plan B (only after written permission from Mozilla/MDC, or via an MDC-hosted derived dataset):** publish the annotations-only overlay (no audio) or MDC-hosted subset.
> Nothing in this plan authorizes uploading CV audio to HF, GitHub, or public Drive.

---

## 0. Constants and budget

| Constant | Value | Source |
|---|---|---|
| MDC dataset ID / slug | `cmxnw61t500ct07o06hxm91cr` / `common-voice-scripted-speech-28-0-urdu-e4c00e10` | MDC API |
| Archive | `common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz` | MDC API |
| Archive size (bytes) | `6224182581` | MDC API |
| Archive checksum (API `checksum`) | `1f96ca44da51d9cda02852382b959aa9c032307e19ca41968fec9ce60f637bac` | MDC API |
| Corpus folder (after extract) | `cv-corpus-28.0-2026-12-04/ur/` | cv-dataset README |
| Validated bucket | `validated.tsv` — 63,530 rows, **74.68 h** | v28 datasheet |
| All clips | 251,090 · 295.16 h recorded · 509 speakers · avg 4.232 s | v28 datasheet |
| Official train/dev/test | 6,674 / 4,762 / 4,762 clips = 16,198 (25.5% of validated) | v28 datasheet |
| **Contribution cap** | **45–55 h accepted** (blueprint range 40–60 h); hard stop at 60.0 h | Blueprint + this plan |
| Source namespaces | `cv_ur:<client_id>` (speaker), `cv_ur:<path>` (clip) | Blueprint stage 2 |
| Label tier | **S** (consensus-verified silver; never G or H unless human-audited) | Blueprint |
| Output format | 16 kHz mono 16-bit FLAC; hard cap 28.0 s; 16 kHz resample from MP3 | Blueprint stage 2 |

Why 45–55 h and not 60 h: 74.68 h is the whole validated Urdu corpus; 60 h = 80% of it. Leaving ~20 h untouched preserves a held-out margin, limits speaker over-capture, and keeps the contribution inside the blueprint band even if QC drops 5–10%.

---

## 1. Colab setup and download (no local downloads, no printed secrets)

Everything below runs on the Colab runtime under `/content/common_voice_ur/`. Local `dataset_build/` receives only small text/JSON artifacts.

```python
# Cell 1 — install (SDK 0.8.1, 2026-11-24; Python >= 3.11)
!pip -q install "datacollective>=0.8.1"

# Cell 2 — credentials from Colab Secrets (never print the key)
import os
from google.colab import userdata
os.environ["MDC_API_KEY"] = userdata.get("MDC_API_KEY")
os.environ["MDC_DOWNLOAD_PATH"] = "/content/common_voice_ur/raw"

# Cell 3 — metadata check (public, no key), then download + extract (resumable)
from datacollective import get_dataset_details, download_dataset
info = get_dataset_details("cmxnw61t500ct07o06hxm91cr")
assert info.sizeBytes == 6224182581, info.sizeBytes
root = download_dataset("cmxnw61t500ct07o06hxm91cr", extract=True, max_download_attempts=10)
print("extracted to:", root)
```

Preconditions (must already be true — see `access_status.md` §3.1): MDC account created and email-verified; profile complete; dataset terms accepted on the dataset page in a browser; API key created at `/profile/credentials`; key stored as Colab secret `MDC_API_KEY`. Free tier allows 7 downloads/day; we need 1; interrupted downloads resume without consuming a new download.

Post-download checks (Cell 4):

```bash
cd /content/common_voice_ur/raw
ls -l common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz   # expect 6224182581 bytes
sha256sum common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz  # expect 1f96ca44...f637bac
UR=$(find /content/common_voice_ur/raw -type d -path '*cv-corpus-28.0-2026-12-04/ur' | head -1)
wc -l "$UR/validated.tsv" "$UR/invalidated.tsv" "$UR/other.tsv" "$UR/train.tsv" "$UR/dev.tsv" "$UR/test.tsv"
ls "$UR/clips" | wc -l     # expect 251090
head -2 "$UR/validated.tsv" | cut -c1-600   # inspect real column names/order before coding
```

- If the `sha256sum` does not match, stop: compare with the `checksum` returned by the SDK/API response and check whether the API uses a different digest; do not proceed on a mismatch.
- Keep a local (small) provenance record `dataset_build/sources/common_voice_ur/access_log.json` with: dataset ID, slug, archive filename, size, checksum, `downloaded_at_utc`, `terms_accepted_at_utc`, archive SHA-256, TSV row counts, SHA-256 of each TSV, and the Colab runtime ID. **No API key, no account email, no clip data.**

---

## 2. Archive contents to expect

```
cv-corpus-28.0-2026-12-04/ur/
├── README.md                  # v28 datasheet (archive copy; snapshot its hash)
├── clips/*.mp3                # 251,090 MP3 clips
├── validated.tsv              # 63,530 rows  <-- source for WP-CV
├── invalidated.tsv            # 8,122 rows   (do not use)
├── other.tsv                  # 179,438 rows (do not use)
├── train.tsv / dev.tsv / test.tsv   # official CorporaCreator splits (6,674 / 4,762 / 4,762)
├── reported.tsv               # 430 reported sentences (exclude their sentence_ids)
├── clip_durations.tsv         # clip, duration[ms]
├── validated_sentences.tsv    # 21,900 validated sentences
└── unvalidated_sentences.tsv  # 69,774 sentences (69,451 pending, 323 rejected)
```

TSV columns (per cv-dataset README, verify against the real header): `client_id`, `path`, `sentence_id`, `sentence`, `sentence_domain`, `up_votes`, `down_votes`, `age`, `gender`, `accents`, `variant`, `locale`, `segment`.

---

## 3. Row selection from `validated.tsv`

Use `validated.tsv` (63,530 rows, 74.68 h) as the candidate pool. **Do not** use `train.tsv` as the pool: the official split covers only 25.5% of validated clips (6,674 train clips), which would waste ~47k validated clips; WP-SPLIT will build speaker-disjoint splits across the union of sources anyway.

Selection filters, in order (each is a logged, counted rule):

| # | Rule | Rationale |
|---|---|---|
| S1 | Sanity: `up_votes >= 2` and `up_votes > down_votes` (matches CV "validated" definition; log any row that fails and drop it) | v28 fix means votes are no longer accent-weighted; this catches residual anomalies |
| S2 | Drop `sentence_id` present in `reported.tsv` (430 sentences) and in `unvalidated_sentences.tsv` with `status == rejected` (323) | Community-flagged text / rejected sentences |
| S3 | Drop empty/whitespace `sentence`, `sentence` without any Arabic-script letter, or `locale != ur` | Degenerate / wrong-language labels |
| S4 | Drop exact duplicate `(client_id, sentence_id)` retries: keep the row with the highest `(up_votes - down_votes)`, then longest duration ≤ 28 s | Same speaker re-recording the same sentence adds little and inflates speaker weight |
| S5 | Audio QC failures (§6): undecodable, duration < 0.4 s or > 28.0 s, silence/noise-only, clipped > threshold | Whisper hard cap 28 s; quality |
| S6 | Near-duplicate audio (Chromaprint / embeddings, WP-AUDIO) | Blueprint dedup |
| S7 | Language/script checks (§4) | Reject non-Urdu / mixed-script / garbage |
| S8 | Selection/caps (§7) | Budget 45–55 h, speaker cap, accent preference |

Official splits (`train/dev/test.tsv`): do **not** mix them into the training pool blindly. If the team wants CV's official `test.tsv` (4,762 clips) as an external benchmark, then **exclude every clip belonging to any `client_id` that appears in `test.tsv`** from selection (official splits are speaker-disjoint only within train/dev/test; the same speaker may have other validated clips outside the split). Default recommendation: ignore official splits for training selection and let WP-SPLIT assign CV speakers to splits; log the decision.

Sentence punctuation: CV sentences contain Urdu full stop `۔`, stray quotes (e.g. `کرے ‘ ہماری بلا سے۔`), and occasional Latin tokens. Keep `original_transcript` verbatim; normalisation (lowercase, strip sentence punctuation, ASCII digits, English islands in standard spelling) is applied downstream per WP-SPEC, never by deleting the original.

---

## 4. Language / script / domain filtering

CV `ur` is Urdu in Arabic script (Nastaliq), mostly plain read sentences with English loanwords. The goal is to reject wrong-language or degenerate rows while tagging — not deleting — English/numbers.

1. **Script check:** compute Unicode script counts on `sentence` (NFC). Require ≥ 60% Arabic-script letters (range `\u0600-\u06FF`, `\u0750-\u077F`, `\uFB50-\uFDFF`, `\uFE70-\uFEFF`) and at least one Arabic-script letter. Reject rows with Devanagari, Gurmukhi, Bengali, Hebrew, Cyrillic, CJK, etc. Flag rows containing Latin letters as `has_latin=true` (keep; English islands).
2. **Language ID (secondary):** run a fast LID model (e.g. fastText `lid.176` or equivalent) on `sentence`; require Urdu (`ur`) as top-1 or top-2, or accept if script check passes and Latin-token share ≤ 50%. Reject rows LID calls Arabic/Persian/Sindhi/Pashto with high confidence **and** that contain script-specific letters (e.g. Sindhi `ٿ ڄ ڃ ڇ ڌ ڏ ڙ ڦ ڪ ڳ ڱ ڻ`, Pashto `ټ ډ ړ ږ ښ ګ ڼ ې ۍ`); log all rejections with reason. (Persian/Urdu overlap is large — do not auto-reject on LID alone.)
3. **Degenerate labels:** reject rows that are only digits/punctuation, repeated single token (`ہاں ہاں ہاں …`), or > 40 whitespace tokens; flag very short (1 token) rows.
4. **English ratio:** `english_ratio = latin_alpha_tokens / total_tokens`. Bucket: `pure_urdu` (0 Latin tokens), `urdu_with_english_islands` (0 < ratio ≤ 0.35), `english_heavy` (> 0.35, keep separately or drop if target is Roman Urdu; CV `ur` is not expected to be code-switched conversational speech). Do **not** count CV toward the blueprint's code-switched 80–88 h target; CV is expected to be almost entirely **pure Urdu read speech**.
5. **Domain tag:** `sentence_domain` is empty for ~99.9% of clips (datasheet: only ~136 tagged clips). Set `domain = read_general` (or `pure_urdu_read`) from source; carry `sentence_domain` verbatim if non-empty. Derive `english_ratio` bucket as above.
6. **Numbers:** flag tokens containing digits/Arabic-Indic digits (`۰-۹`, `٠-٩`); normalise per WP-SPEC downstream; keep `number_flags`.
7. **Recorded metadata for provenance:** `age`, `gender`, `accents`, `variant`, `segment` kept verbatim; `variant` is expected empty for `ur` (no variants).

---

## 5. Accent filtering and multi-accent labelling ("label multi-accent separately")

### 5.1 What we know (verified vs to verify)

- Verified (datasheet): **21.2% of clips (53,189) and 17.7% of speakers (90) have no accent value** (`-` row); the remaining 78.8% of clips / 82.3% of speakers are not enumerated in the datasheet.
- Verified (docs/MDC Curators): `accents` is a **pipe-delimited multi-select** field (`A|B|C`), renamed from `accent` in Corpus 17.0; Common Voice has **no preset accent list for `ur`** (legacy preset table lists only `ur / default / unspecified`), so values are self-reported free text.
- Indicative only (third-party CV17 mirror): 42 distinct accent values in older Urdu CV.
- **To verify immediately after download:** the actual tag histogram, delimiter behaviour (escaping, whitespace, commas inside tags), share of multi-tag rows, tag consistency per `client_id`, and whether any tags are non-Urdu (English descriptions, jokes, "no accent", city names, country names).

### 5.2 Rules

1. **Never discard accent metadata.** Store verbatim: `accents_raw` (exact TSV string), `accent_tags_raw` (split on `|`, trimmed, empties removed, original case preserved).
2. **Normalise a copy for analysis:** `accent_tags_norm` = lowercase, collapse whitespace, strip surrounding punctuation; keep a mapping back to raw.
3. **Multi-accent flags (per clip):**
   - `accent_count = len(accent_tags_raw)`
   - `multi_accent = (accent_count >= 2)`
   - `accent_missing = (accents_raw == "" or accents_raw is null)`
   - `accent_primary_raw = accent_tags_raw[0] if any else ""` — **display only, never a training label**
   - `accent_tags_norm` is the label set; a clip with 2 tags contributes to both families and is counted once as a multi-accent clip.
4. **Canonical accent families (multi-label set `accent_families`)** via a **hand-reviewed allowlist** applied to each raw tag (do not use blind substring matching; review the full tag list first, as MDC Curators did):
   - `punjabi` ← tags mentioning Punjabi / Lahori / Lahore / Punjabi-accented Urdu
   - `sindhi` ← Sindhi / Karachi (only if tag says so; Karachi is multi-ethnic — keep `karachi` separate if ambiguous)
   - `pashto` ← Pashto / Pakhtun / Pathan / Pukhto
   - `saraiki` ← Saraiki / Seraiki / Multani
   - `balochi` ← Balochi / Baloch
   - `urdu_native` ← Urdu / "standard Urdu" / "Urdu mother tongue"
   - `pakistani_other` ← Islamabad / Rawalpindi / Peshawar / Quetta / "Pakistani" without a family
   - `diaspora` ← tags naming a country other than Pakistan (UK, US, Canada, Saudi Arabia, UAE, etc.) — either alone or combined with a Pakistani family
   - `india` ← tags naming India / Indian Urdu / Hyderabad (Deccan) / Delhi / UP / Mumbai etc.
   - `other_country` ← any other country/region tag
   - `no_accent` ← "no accent", "neutral", "none"
   - `unmapped` ← anything not on the allowlist (keep the raw tag; review in a second pass; target < 5% of tags)
   - `unspecified` ← blank `accents_raw`
   Example: `"Punjabi|Pakistani|UK"` → `accent_families = {punjabi, pakistani_other, diaspora}`, `multi_accent=true`, `accent_count=3`.
5. **Speaker-level accent consistency:** for each `client_id`, collect the union of raw tags across all their clips and count clips per tag. Store `speaker_accent_tags_union`, `speaker_accent_consistent` (true if every clip of that speaker has the same raw tag set), and `speaker_accent_families_union`. If a speaker's clips disagree (profile edited over time), use the **majority tag set** for speaker-level reporting and keep clip-level raw values. Never let one speaker appear under two accent families in a way that splits their clips across accent groups in reporting.
6. **"Pakistani" slicing rule (soft, not hard):**
   - `accent_region` per clip: `pakistan` (any Pakistani family and no explicit non-Pakistan country tag), `pakistan_diaspora` (Pakistani family + diaspora tag), `india`, `other`, `unspecified`.
   - The **primary CV slice** = `pakistan` + `pakistan_diaspora` clips, **plus** a bounded share of `unspecified` clips (see §7), and **excluding** `india`/`other` clips from the "Pakistani" count. Keep `india`/`other` in a separate bucket `cv_ur_nonpk` (not used in v1.0 unless we want an OOD/accent-contrast eval slice; label it honestly as Indian/other-accent Urdu, not Pakistani).
   - Report coverage honestly: "X% of selected CV hours have self-declared Pakistani accent tags; Y% have no accent metadata; accent tags are self-reported free text, not linguistically verified." Never call the whole CV Urdu corpus "Pakistani".
7. **Why not hard-filter on accent:** 21% have no accent at all; free-text tags are noisy and can be joke/English descriptions; hard filtering would discard valid Pakistani speakers and shrink the pool below the 45–55 h target. Soft labelling + bounded `unspecified` share keeps the data usable and the bias visible.
8. **Downstream:** the Roman-Urdu label pipeline (WP-ROM/WP-VER) may want accent as a stratification variable for human audit (e.g. audit at least N clips per accent family, including multi-accent and unspecified clips). Pass `accent_families`, `multi_accent`, `accent_region` in the manifest.

### 5.3 Manifest fields added by WP-CV (in addition to the blueprint's required per-clip fields)

`accents_raw`, `accent_tags_raw`, `accent_tags_norm`, `accent_count`, `multi_accent`, `accent_missing`, `accent_families`, `accent_region`, `accent_primary_raw`, `speaker_accent_tags_union`, `speaker_accent_consistent`, `source_demographics_raw` (age/gender verbatim), `up_votes`, `down_votes`, `sentence_id`, `cv_official_split` (`train|dev|test|none` from the official TSVs), `selection_stratum`.

---

## 6. Audio QC and conversion (Colab CPU workers)

Per clip, from `clips/<path>`:

1. Decode MP3 with `soundfile`/`librosa`/`ffmpeg`; resample to **16 kHz mono**; write **16-bit FLAC** (`flac`/`soundfile`) to `/content/common_voice_ur/processed/<split>/...` (never local).
2. **Duration hard cap 28.0 s** (blueprint red flag at > 30 s): CV clips average 4.232 s; drop > 28.0 s (log count) — chunking is not worth it for read single-sentence clips unless the clip is a valid sentence and chunking is requested by WP-SPLIT; default drop.
3. Reject: undecodable, duration < 0.4 s, > 2% clipped samples, RMS below silence threshold, or > 90% silence; trim leading/trailing silence (keep ≥ 100 ms pad).
4. Compute and store: `duration_sec` (post-trim), `audio_sha256` (FLAC bytes), `pcm_sha256` (optional), Chromaprint fingerprint (`fpcalc`), sample rate/channels/bit depth, `clip_durations.tsv` value vs measured (flag mismatch > 100 ms).
5. Cross-check against `clip_durations.tsv` (should cover all clips); log missing entries.
6. Audio dedup: exact `audio_sha256`, Chromaprint near-duplicate (WP-AUDIO), and (optional) embedding similarity — flag/drop duplicates keeping highest-voted.
7. Loudness: optional peak normalise to −1 dBFS or LUFS −23; keep it deterministic and recorded in the manifest (`loudness_norm` flag).

Expected: most clips pass (CV v28 already excludes over-length/corrupt clips during bundling since v25; the v28 datasheet reports 63,530 validated clips / 74.68 h / avg 4.232 s). Estimate 92–96% survival to ~68–72 h — **measure, do not assume**.

---

## 7. Selection algorithm: cap at 45–55 h, speaker-aware, accent-aware

Run after §3–§6 produce a clean candidate table on Colab (`pandas`/Polars; 63k rows is small). All thresholds are parameters in a config JSON so the run is reproducible.

### 7.1 Step 1 — measure, then set caps

```text
candidates = validated ∩ S1..S7 ∩ audio QC pass
print: total_hours, n_clips, n_speakers, top1/top5/top10/top20 speaker share of hours
print: accent_region distribution (hours, clips, speakers)
print: accent_missing share of hours; multi_accent share of hours
print: duration percentiles; up_votes/down_votes distribution
```

Decide `PER_SPEAKER_CAP_H` from the measured skew (starting proposal):
- default `PER_SPEAKER_CAP_H = 0.5 h` (30 min);
- if the top-10 speakers hold > 35% of candidate hours, tighten to 0.33 h (20 min) or use a soft cap `cap = max(0.25, 3 × median_speaker_hours)`;
- never let any single speaker exceed 5% of the selected CV hours (blueprint test-set rule; apply as hygiene for the whole slice).
Sanity: 50 h at 0.5 h/speaker needs ≥ 100 contributing speakers; at 0.33 h needs ≥ 150. The release has 509 speakers total (validated-bucket speaker count unknown until download).

### 7.2 Step 2 — strata and priorities

Build strata by `accent_region` × `accent_missing` × `multi_accent` × duration band (`0.4–2 s`, `2–10 s`, `10–28 s`) × vote quality (`down_votes == 0 && up_votes >= 2` first; then `up_votes > down_votes`).

Target composition of the 45–55 h (recommended: **50 h**):
- `accent_region == pakistan` or `pakistan_diaspora`: ~80–85% of hours (diaspora ≤ 15% of hours, tagged separately);
- `unspecified` accent: ≤ 15–20% of hours (enough for coverage without letting the 21% missing-accent pool dominate);
- `india` / `other`: **0 h** in the v1.0 slice (store as `cv_ur_nonpk` if an accent-contrast eval is wanted later);
- `multi_accent` clips: kept and labelled, ≤ ~20–25% of hours (whatever their natural share is, unless it explodes);
- pure Urdu read speech: ~100% expected; `english_heavy` clips excluded (or ≤ 5% if they exist and are genuinely Urdu-English).

### 7.3 Step 3 — greedy round-robin selection

```text
target_h = 50.0
for each stratum in priority order (pakistan first, then pakistan_diaspora, then unspecified):
    sort candidates within stratum by:
        1) down_votes == 0 and up_votes >= 2   (higher up_votes first)
        2) speaker_current_hours ascending      (round-robin fairness)
        3) duration closeness to 5 s
        4) deterministic hash of clip path      (tie-break, reproducible)
    take clip if speaker_hours[client_id] + dur <= PER_SPEAKER_CAP_H
              and stratum_hours[stratum] + dur <= stratum_budget
              and total_hours + dur <= target_h
    stop when total_hours >= target_h or no eligible clips remain
```

- Then compute post-selection stats and, if needed, run a **top-up pass** (same rules, next strata) to reach at least 45.0 h; hard-stop at 60.0 h (never).
- Keep a **reserve pool** (next ~10 h by the same rules) recorded as `selection_status=reserve` in case QC/label verification drops accepted clips; do not ship reserve rows.
- All drops are logged with reason codes (`S1..S8`, `audio_*`, `accent_region_excluded`, `cap_speaker`, `cap_stratum`, `cap_total`).

### 7.4 Step 4 — freeze and hand off

- Freeze `cv_ur_selected.parquet` (manifest only, no audio) + `cv_ur_selection_config.json` + `cv_ur_selection_report.md` (stats) on Colab; copy only the small manifest/report/config to `dataset_build/sources/common_voice_ur/` (text/JSON only).
- Hand clip list + `original_transcript` (Urdu, NFC) + `accents` fields to WP-ROM/WP-VER for Roman-Urdu candidate generation and verification (tier S). Keep original Urdu transcript for provenance; final Roman label = `romanized_transcript` / `normalized_transcript` per WP-SPEC.
- WP-SPLIT: speakers namespaced `cv_ur:<client_id>`; no `cv_ur:` speaker may share a content component with another source (sentences from `sentence-collector` may coincide with other corpora — dedup by 13-gram/MinHash as usual); whole speaker goes to one split. If the official CV `test.tsv` speakers are used as an external benchmark, mark them `cv_official_test=true` and exclude them from train/dev selection.

---

## 8. Expected outcome and acceptance gates for WP-CV

| Metric | Expected / gate |
|---|---|
| Validated pool | 63,530 clips / 74.68 h (verified) |
| After QC | ~68–72 h (estimate; measure) |
| Selected for labelling | **45–55 h** (target 50 h), hard cap 60 h |
| Speakers contributing | ≥ 100 (target ≥ 150) if 0.5 h cap; measure skew |
| Per-speaker share | ≤ 5% of selected hours (hard), ≤ 0.5 h default cap |
| Accent coverage | `pakistan`/`pakistan_diaspora` ≥ 80% of hours; `unspecified` ≤ 20%; `india`/`other` = 0 h in v1.0 slice |
| Multi-accent | every clip with ≥ 2 tags flagged `multi_accent=true` and kept in all families; never collapsed to one label |
| Labels | 100% ≤ 28.0 s, 16 kHz mono 16-bit FLAC, no empty/non-Urdu, tier S only |
| Provenance | every row carries `source_dataset`, `source_revision`, `source_file`, `source_license`, `source_split`, `original_transcript`, `original_script`, `original_speaker_id`, `up_votes`, `down_votes`, `accents_raw`, `accent_*`, `audio_sha256`, `audio_fingerprint` |
| Release | Plan A: CV audio and CV rows **not** in public v1.0 package; aggregate stats + optional recipe only. Plan B: only with written permission / MDC-hosted. |
| Secrets | `MDC_API_KEY` never printed, never written to disk in the repo, never logged; access log has no secrets |

---

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Accent tags turn out too noisy / mostly blank beyond the 21.2% (e.g. many "no accent", country-only, or English-text tags) | Run §5 audit first; if Pakistani-taggable hours < 35 h, widen `unspecified` share (≤ 25%) or include `pakistan_diaspora`; report limitation; do not mislabel |
| Speaker skew (few speakers hold most hours) | Measure top-N share; tighten per-speaker cap; use round-robin; report contributing-speaker count |
| Validated-bucket speaker count much lower than 509 | Lower per-speaker cap; accept fewer hours (min 40 h per blueprint); document |
| CV text duplicates other sources (sentence-collector text reused elsewhere) | WP-SPLIT 13-gram/MinHash union-find across all sources; speaker graph |
| Read speech adds little code-switching | Treat CV as pure-Urdu source only; do not count toward 80–88 h code-switched target |
| Terms breach by accidental upload | Keep CV files under `/content/common_voice_ur/` only; release checklist explicitly forbids `source_dataset=common_voice_ur` rows in the public package; `grep` release manifest before publishing |
| MDC account termination | Delete Colab/Drive copies; keep only derived annotations/models if permitted and non-disclosing |
| v28→v29 drift | Pin `source_revision=cv-corpus-28.0-2026-12-04`; if v29 arrives before release, re-check validated hours and re-run accent audit (do not silently mix releases) |

---

## 10. Immediate next steps (for the parent session)

1. **Account holder:** MDC signup → profile → accept terms on https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr → API key → Colab secret `MDC_API_KEY`.
2. **Colab run:** §1 download + verify + §3–§5 audit report (accent histogram, speaker skew, QC survival) — first artifact: `cv_ur_audit_report.md` + `access_log.json` copied to this folder.
3. **Send permission email** (`terms_analysis.md` §4.2) in parallel.
4. **Decide v1.0 accounting:** CV hours are train-only unless written permission arrives; adjust released-core target accordingly.

---

## 11. Sources (accessed 2026-12-20)

- MDC v28.0 Urdu dataset page / API / Croissant: https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr · https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr · https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr/metadata
- MDC API docs (download endpoint, 403/429, terms via web UI): https://mozilladatacollective.com/api-reference/docs
- MDC SDK docs (download_dataset, extract, resume, env vars): https://mozilla-data-collective.github.io/datacollective-python/
- MDC SDK on PyPI (0.8.1): https://pypi.org/project/datacollective/
- MDC pricing / rate limits: https://mozilladatacollective.com/pricing · https://community.mozilladatacollective.com/rate-limit-changes-on-mozilla-data-collective/
- CV Scripted Speech README (archive layout, TSV fields, `accents` multi-select, validation categories, split coverage caveat): https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/README.md
- CV Scripted Speech CHANGELOG (v28 vote-counting fix, v25+ bundling QC): https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/CHANGELOG.md
- CV v28 release blog: https://community.mozilladatacollective.com/common-voice-v28/
- CV docs — Datasets (validated/other definitions): https://common-voice.github.io/common-voice-docs/en/datasets/
- CV docs — data rights (CC0): https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/
- MDC Curators derived CV subset (pipe-delimited `accents` evidence; derived-subset precedent): https://mozilladatacollective.com/datasets/cmrt6zrob000zmm07yqwjlpwi · https://mozilladatacollective.com/datasets/cmrt70sar001umm07jwxzhw89
- Urdu accent presets (legacy; `ur` = unspecified only): https://discourse.mozilla.org/t/list-of-languages-with-variants-launched-on-common-voice/136407
- Interspeech 2026 (sparse self-reported accent metadata): https://doi.org/10.21437/interspeech.2026-1382
- MDC ToU / Appendix 1 (machine-generated disclosure, no mirror/redistribute): https://mozilladatacollective.com/terms/consumers
- MDC FAQ — re-host/share CV (edge-case contacts): https://community.mozilladatacollective.com/faq-why-cant-i-re-host-or-share-common-voice-datasets-that-i-download-from-mdc/
