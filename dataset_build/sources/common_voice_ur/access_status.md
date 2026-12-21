# WP-CV — Mozilla Common Voice Urdu: Access Status

**Owner:** WP-CV (`dataset_build/sources/common_voice_ur/`)
**Status date:** 2026-12-20
**Data downloaded for this report:** none (metadata/terms pages only; no archive fetched, nothing written outside this folder)

---

## 0. TL;DR

| Item | Value | Status |
|---|---|---|
| Current dataset | **Common Voice Scripted Speech 28.0 – Urdu (`ur`)** | Verified 2026-12-20 (MDC API + page) |
| MDC dataset ID | `cmxnw61t500ct07o06hxm91cr` | Verified |
| MDC slug | `common-voice-scripted-speech-28-0-urdu-e4c00e10` | Verified |
| Dataset page | https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr | Verified |
| Release / cut-off | Released 2026-12-14; cut-off 2026-12-04 (`cv-corpus-28.0-2026-12-04`) | Verified |
| Archive | `common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz` — 6,224,182,581 bytes (5.80 GiB), MP3 + TSV | Verified (API) |
| Checksum (API `checksum`) | `1f96ca44da51d9cda02852382b959aa9c032307e19ca41968fec9ce60f637bac` | Verified; algorithm not labelled in API JSON (treat as SHA-256, confirm in SDK response) |
| License | CC0-1.0 (free; no payment) | Verified |
| Datasheet size | 251,090 clips · **295.16 h recorded** · **74.68 h validated** · 509 speakers · 91,674 sentences · avg clip 4.232 s | Verified (datasheet) |
| Validated clip count | 63,530 clips (25.3% of clips) | Verified (datasheet) |
| Access route | **Mozilla Data Collective (MDC) only** — web download, REST API, or official Python SDK `datacollective` | Verified |
| Auth required | Free MDC account (18+), profile complete, **dataset terms accepted in web UI**, API key (`MDC_API_KEY`). HF token is *not* used. | Verified |
| Rate limit | Free account: **7 dataset downloads/day** (resets midnight UTC); 1 download needed | Verified |
| HF official repo | `mozilla-foundation/common_voice_17_0` is an **empty stub** (2.88 kB); CV ≥ 23.0 is MDC-exclusive | Verified |
| **Hard blocker** | No MDC account / API key / terms acceptance exists yet; only the account holder can accept terms (web UI only). Also **redistribution of audio is prohibited** — see `terms_analysis.md`. | Open |

**Bottom line:** the data is reachable in one free download (~6.2 GB) to Colab with an MDC account + API key, and the v28.0 Urdu validated set is **74.68 h** (not 77 h; v27.0 was 79.85 h). Using it for training/eval and models is fine; putting its audio (or a repackaged subset) into the public v1.0 release is **not** allowed under MDC terms. See `terms_analysis.md` and `ingest_plan.md`.

---

## 1. What exists (release inventory)

### 1.1 Current release — v28.0 (authoritative)

Verified via `GET https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr` and the dataset page HTML on 2026-12-20:

- **Name:** Common Voice Scripted Speech 28.0 – Urdu
- **Steward / org:** Mozilla Common Voice (`mozilla-common-voice-d7c62f37`); point of contact `commonvoice@mozilla.com`
- **Release date:** 2026-12-14 (`createdAt: 2026-12-14T23:16:19.241Z`)
- **Archive:** `common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz`, `sizeBytes: 6224182581`, `format: MP3`, `task: ASR`, `isPaid: false`
- **Checksum (API field `checksum`):** `1f96ca44da51d9cda02852382b959aa9c032307e19ca41968fec9ce60f637bac`
- **License field:** `Creative Commons Zero v1.0 Universal (CC0-1.0)`; Croissant `license`: `https://spdx.org/licenses/CC0-1.0.html`
- **DOI:** none (`doi: null`); Croissant `citeAs`: `common-voice-scripted-speech-28-0-urdu-e4c00e10`
- **Croissant metadata:** `GET https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr/metadata` (public, no auth)

**Datasheet (embedded in the dataset page; verified 2026-12-20):**

> "This datasheet is for cv-corpus-28.0-2026-12-04 of the Mozilla Common Voice Scripted Speech dataset for Urdu [اردو - `ur`]. The dataset contains 251090 clips representing 295.16 hours of recorded speech (74.68 hours validated) from 509 speakers, recorded from a text corpus of 91,674 sentences."

| Bucket | Clips | Share |
|---|---:|---:|
| Validated | 63,530 | 25.3% |
| Invalidated | 8,122 | 3.2% |
| Other (unresolved) | 179,438 | 71.5% |
| **Total** | **251,090** | 100% |

| Official split (CorporaCreator) | Clips | Share of validated |
|---|---:|---:|
| Train | 6,674 | 10.5% |
| Dev | 4,762 | 7.5% |
| Test | 4,762 | 7.5% |
| **Covered by train/dev/test** | **16,198** | **25.5%** |

> The official splits cover only 25.5% of validated clips (47,332 validated clips are not in train/dev/test). Plan to select from `validated.tsv`, not from `train.tsv` (see `ingest_plan.md`).

- **Average clip duration:** 4.232 s (all clips).
- **Text corpus:** 91,674 sentences total — 21,900 validated; 69,774 unvalidated (69,451 pending, 323 rejected); 430 sentences reported for review.
- **Sentence sources:** `sentence-collector` 16,306 (74.5%); `github.com/naeem9/urdu-sentences` 1,799 (8.2%); `news` 811 (3.7%); `data.mendeley.com/datasets/834vsxnb99/3` 265 (1.2%); Other 2,719 (12.4%).
- **Text domains (`sentence_domain`):** essentially untagged — only ~136 clips carry any domain (`general` 51 clips, `healthcare` 57, `agriculture_food` 11, `history_law_government` 11, `nature_environment` 11, `media_entertainment` 6). Treat domain as "read/general" and derive code-switched vs pure-Urdu from transcript content.
- **Sample sentences (5 random from datasheet):** Urdu script with punctuation, e.g. `کرے ‘ ہماری بلا سے۔`, `سادہ عبارتوں کو پڑھنا آسان ہے` — expect stray quotes/`۔` that need normalisation; CV is read speech (mostly plain Urdu + English loanwords), not conversational code-switching.

### 1.2 Previous release — v27.0 (superseded; indexed snapshot only)

From the indexed MDC page (search-engine snapshot, 2026-12-20); the MDC API `GET /api/datasets?locale=ur` returns only v28.0 for Common Voice, and a direct API fetch of the v27 ID failed, so v27 appears unlisted/superseded (**unverified whether v27 is still downloadable**):

- Dataset ID `cmu5x1w3400cyo107st8cgsoq`; released 2026-09-17; archive `common-voice-scripted-speech-27-0-urdu-19469962.tar.gz` (5.79 GB)
- `cv-corpus-27.0-2026-09-11`: 250,981 clips · 294.98 h recorded · **79.85 h validated** · 506 speakers · 73,617 sentences
- Accents table: same single `-` row (53,169 clips / 21.2%; 88 speakers / 17.4%)

**Reconciling the brief's "303 h recorded / 77 h validated":** close to v27/v28 but superseded. Use **v28.0: 295.16 h recorded / 74.68 h validated**. The validated-hours drop from 79.85 h (v27) to 74.68 h (v28) is explained by Mozilla's v28 vote-counting bug fix (since Corpus 8.0 a vote was counted once per accent a speaker listed; 303,551 clips / 396.7 h across 127 languages moved from validated to other). Source: https://community.mozilladatacollective.com/common-voice-v28/ and https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/CHANGELOG.md

### 1.3 Older releases (v22.0 and earlier)

- CV 22.0 and earlier were distributed on Hugging Face / commonvoice.mozilla.org. Those channels are closed: the official HF repo `mozilla-foundation/common_voice_17_0` is now empty ("The dataset is currently empty… Effective October 2025, Mozilla Common Voice datasets are now exclusively available through Mozilla Data Collective", 2.88 kB, checked 2026-12-20).
- Third-party HF mirrors exist (e.g. `fixie-ai/common_voice_17_0`, `mehmoodsheikh/common-voice-17-ur-merged`, `khawajaaliarshad/common-voice-urdu-processed`, `azeem-ahmed/Common_Voice_Corpus_22_0_Urdu`). They are **not official, stale (pre-v23), predate the v28 validation-bug fix, and are not a permitted access route** (MDC FAQ: CV datasets are exclusively available through MDC). Do not use them. See `terms_analysis.md` §3.5.

### 1.4 Other Urdu speech on MDC

`GET https://mozilladatacollective.com/api/datasets?locale=ur&limit=50` (2026-12-20) returns 5 datasets; only one is Mozilla Common Voice (v28.0 Scripted Speech). The others are three CC-BY-NC-4.0 Urdu text corpora and one paid MDC-DLA-1.0 Urdu TTS dataset (not usable: NC / paid / TTS). **No Urdu Spontaneous Speech or Code-Switching CV dataset exists on MDC as of 2026-12-20.**

---

## 2. Why Hugging Face is not the access mechanism anymore

- Since **Common Voice 23.0** (Sep 2025) all CV datasets are **exclusively on MDC** (https://common-voice.github.io/common-voice-docs/en/datasets/).
- `mozilla-foundation/common_voice_17_0` on HF: empty stub, 2.88 kB, banner pointing to MDC. Loading CV via `datasets.load_dataset("mozilla-foundation/common_voice_*")` no longer works.
- MDC FAQ "Can I get the Common Voice or other MDC datasets from other platforms like GitHub or Hugging Face?": *"Common Voice datasets are exclusively available through Mozilla Data Collective."* (https://community.mozilladatacollective.com/faq-can-i-get-the-common-voice-or-other-mdc-datasets-from-other-platforms-like-github-or-hugging-face/)
- The project's HF token (`~/.cache/huggingface/token`) is **not** needed for CV access; an **MDC API key** is a separate credential.

---

## 3. Exact access steps (no data downloaded yet)

### 3.1 One-time account setup (must be done by the account holder, web browser)

1. **Create an MDC account** at https://mozilladatacollective.com/auth/signup and verify the email. MDC ToU §1(c) requires you to be **at least 18 years old** and to give truthful registration info; §1(d) says do not share login credentials (https://mozilladatacollective.com/terms/consumers).
2. **Complete your profile** — the download endpoint returns `403 Profile incomplete` if it is not complete (API docs, "Create dataset download": https://mozilladatacollective.com/api-reference/docs).
3. **Open the dataset page and accept the dataset terms** in the web UI (button on https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr). This step **cannot be done via the API**: *"Users must agree to dataset terms through the web interface before downloading. API-only terms agreement is not supported."* (API docs, "Implementation Notes"; SDK docs).
4. **Create an API key** at https://mozilladatacollective.com/profile/credentials ("Get API Access"). Copy the secret once — it is not shown again. **Never paste/print/commit it.** Store it as a Colab secret or in an untracked env file.

### 3.2 Download on Colab (recommended: official Python SDK)

```python
# Colab cell 1 — install (SDK 0.8.1, released 2026-11-24; Python >= 3.11; MPL-2.0)
!pip -q install "datacollective>=0.8.1"

# Colab cell 2 — key from Colab Secrets (never printed)
import os
from google.colab import userdata
os.environ["MDC_API_KEY"] = userdata.get("MDC_API_KEY")   # or getpass.getpass()
os.environ["MDC_DOWNLOAD_PATH"] = "/content/common_voice_ur/raw"

from datacollective import download_dataset, get_dataset_details
info = get_dataset_details("cmxnw61t500ct07o06hxm91cr")   # public metadata, no key needed
print(info.name, info.sizeBytes, info.checksum)
dataset_dir = download_dataset(
    "cmxnw61t500ct07o06hxm91cr",
    extract=True,
    max_download_attempts=10,
)
print(dataset_dir)
```

- `download_dataset` is resumable automatically (partial `.part` + `.checksum` files; retries against the same presigned URL do **not** consume a new daily download). Default path is `~/.mozdata/datasets`; set `MDC_DOWNLOAD_PATH=/content/...` so nothing touches local disk.
- `load_dataset(...)` (DataFrame/HF) is **alpha and supports only certain datasets**; do **not** rely on it for CV — use `download_dataset(extract=True)` and parse the TSVs directly.
- SDK reference: https://mozilla-data-collective.github.io/datacollective-python/ · PyPI: https://pypi.org/project/datacollective/ · guide: https://community.mozilladatacollective.com/using-the-mdc-python-sdk-library-to-download-datasets/

### 3.3 Download on Colab (alternative: REST API)

```bash
# Step 1: get presigned URL (valid ~12 h) + checksum
curl -sS -X POST "https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr/download" \
  -H "Authorization: Bearer ${MDC_API_KEY}" | tee /content/common_voice_ur/download_response.json
# Response: accessRecordId, downloadToken, downloadUrl, expiresAt, sizeBytes, contentType, filename, checksum
# Step 2: stream to Colab with resume (do NOT pass the API key to the storage URL)
curl -L -C - -o /content/common_voice_ur/common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz "<downloadUrl>"
```

- Error codes to expect: `401` bad/missing key; `403` profile incomplete / terms not accepted; `410` dataset no longer available; `429` daily download quota reached (https://mozilladatacollective.com/api-reference/docs).
- Resumable via HTTP `Range`; if the presigned URL expires, request a new one and resume.
- The `/datasets/{id}/download/{token}` streaming endpoint was deprecated in Jan 2026 (returns 410) — use the presigned-URL flow above or the SDK.

### 3.4 Limits and costs

| Plan | Downloads/day | Cost | Needed for WP-CV? |
|---|---:|---|---|
| Free | 7 (resets midnight UTC) | $0 | **Yes — one download is enough** |
| Pro | 20 | $70/mo (min 3 months) | No |
| Enterprise | unlimited | $3,000/mo (min 6 months) | No |

Source: https://mozilladatacollective.com/pricing and https://community.mozilladatacollective.com/rate-limit-changes-on-mozilla-data-collective/

### 3.5 Post-download verification (on Colab)

1. File size == `6224182581` bytes.
2. SHA-256 == `1f96ca44da51d9cda02852382b959aa9c032307e19ca41968fec9ce60f637bac` (compare with the `checksum` returned by the SDK/API response; if the SDK labels it as a different algorithm, follow the SDK).
3. Extract; confirm layout `cv-corpus-28.0-2026-12-04/ur/{README.md, clips/, validated.tsv, invalidated.tsv, other.tsv, train.tsv, dev.tsv, test.tsv, reported.tsv, clip_durations.tsv, validated_sentences.tsv, unvalidated_sentences.tsv}` (archive layout per https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/README.md; since Corpus 25.0 the per-locale `README.md` datasheet is inside the archive).
4. Row counts: `validated.tsv` should have 63,530 rows; `wc -l clips/*.mp3` should be 251,090; `train+dev+test` = 16,198.
5. Save a small provenance JSON (dataset ID, archive checksum, download timestamp UTC, terms-acceptance timestamp, row counts, SHA-256 of TSVs) to `dataset_build/sources/common_voice_ur/access_log.json` — no secrets, no data.

---

## 4. Dataset composition (v28.0 datasheet, verified 2026-12-20)

### 4.1 Speakers and demographics (whole release, not just validated)

| Dimension | Value |
|---|---|
| Speakers | 509 |
| Gender declared | 195,350 clips (77.8%), 265 speakers (52.1%) |
| — male/masculine | 132,376 clips (52.7%), 211 speakers (41.5%) |
| — female/feminine | 62,974 clips (25.1%), 101 speakers (19.8%) |
| — unspecified | 55,740 clips (22.2%), 244 speakers (47.9%) |
| Age declared | 234,852 clips (93.5%), 336 speakers (66.0%) |
| — twenties | 230,300 clips (91.7%), 347 speakers (68.2%) |
| — teens / thirties / fourties / fifties / sixties | 758 / 1,082 / 2,626 / 81 / 5 clips; 10 / 13 / 16 / 2 / 1 speakers |
| — unspecified | 16,238 clips (6.5%), 173 speakers (34.0%) |

Implication: very young (≈92% of clips are twenties), male-skewed (2.1:1 clips), ~22% undeclared gender. Document as dataset bias; do not claim demographic balance.

### 4.2 Accents — the key uncertainty for "Pakistani" slicing

- The v28 datasheet **Accents** table has exactly **one row**: code `-`, accent blank, **53,189 clips (21.2%) / 90 speakers (17.7%)** — i.e. 21.2% of clips have no accent value. The other ~78.8% of clips / ~82.3% of speakers are not enumerated in the datasheet.
- Common Voice has **no preset accent list for `ur`** (the only `ur` entry in the legacy preset table is `default / unspecified`; https://discourse.mozilla.org/t/list-of-languages-with-variants-launched-on-common-voice/136407). Accents are self-reported free text.
- The `accents` column (renamed from `accent` in Corpus 17.0) is **pipe-delimited multi-select**, e.g. `United States English|southern United States` (cv-dataset README; MDC Curators dataset descriptions, e.g. https://mozilladatacollective.com/datasets/cmrt6zrob000zmm07yqwjlpwi).
- Evidence that Urdu accent values are free-form and numerous: the third-party CV 17.0 Urdu mirror `mehmoodsheikh/common-voice-17-ur-merged` shows `accent` with **42 distinct values** and blank values in first rows (HF dataset viewer; mirror — indicative only, unverified).
- Academic note: "Common Voice relies on optional, self-reported accent metadata with sparse coverage" (Interspeech 2026, https://doi.org/10.21437/interspeech.2026-1382).

**Unverified until download:** the actual distribution of `accents` values in `validated.tsv` for v28.0 Urdu (how many Pakistani vs Indian vs diaspora tags; share multi-tag; delimiter/escaping; consistency per `client_id`). The ingest plan must inspect this before claiming a "Pakistani accent" subset.

### 4.3 Estimated usable validated hours

| Step | Clips | Hours | Basis |
|---|---:|---:|---|
| Validated bucket (`validated.tsv`) | 63,530 | **74.68** | Datasheet (verified) |
| After basic QC (≤28 s cap, non-empty Urdu, drop reported sentences, corrupt/silent, duplicate retries, silence trim) | ~58,000–61,500 (est.) | **~68–72 h (est.)** | Estimate; v28 excludes over-length/corrupt clips since v25 bundling; must be measured |
| WP-CV contribution cap | ~40,000–48,000 (est.) | **45–55 h target** (blueprint range 40–60 h) | Selection policy in `ingest_plan.md` |

Caveats: 74.68 h is the ceiling; do not plan on more. A 60 h contribution would consume ~80% of all validated Urdu CV audio — prefer 45–55 h to leave margin and avoid near-total capture of a single small community corpus. Speaker count *within the validated bucket* is not published — measure it; the 509 figure is for the whole release.

---

## 5. Blockers and open questions

| # | Blocker / question | Impact | Owner / next action |
|---|---|---|---|
| B1 | **No MDC account, profile, terms acceptance, or API key in the project** | Cannot download | Account holder: sign up, complete profile, accept terms on the v28.0 Urdu page, create key, add as Colab secret `MDC_API_KEY` |
| B2 | **Terms prohibit re-hosting/re-sharing the dataset "in whole or in part"** (see `terms_analysis.md`) | CV audio cannot go into the public v1.0 Parquet/FLAC release; derived annotation overlay is legally ambiguous | Decide Plan A (train-only, no CV rows in public release) vs Plan B (seek written permission from `commonvoice@mozilla.com` + `mozilladatacollective@mozilla.org`; or publish derived subset on MDC) |
| B3 | Accent metadata distribution unknown (only the `-` row is published) | "Pakistani accent" filtering and multi-accent labels cannot be designed from metadata alone | Run the `validated.tsv` accent audit in `ingest_plan.md` §5 immediately after download |
| B4 | Validated-bucket speaker count / speaker skew unknown | Determines per-speaker cap and whether CV can help the ≥120-speaker test requirement | Measure top-1/top-10/top-20 speaker share after download |
| B5 | CV is read speech of a 91.7%-twenties, 52.7%-male-declared corpus, mostly sentence-collector text | Domain mix: adds **pure Urdu read speech**, almost no conversational code-switching | Classify `domain` from transcript; do not count CV toward the code-switched target (80–88 h) |
| B6 | v27.0 (79.85 h validated) appears unlisted; v28.0 is the only catalogued Urdu CV dataset | If v28's 74.68 h is insufficient, an older release would need a separate request to MDC | Not needed for the 40–60 h cap; note only |
| B7 | MDC account termination/cancellation requires stopping use and deleting copies | Colab runtime is ephemeral; any private Drive cache must be deleted on termination | Record in provenance log; do not mirror to public Drive/HF |
| B8 | MDC ToU governs the account holder (contract), CC0 governs copyright; not legal advice | Residual contractual risk if terms are stretched | Keep the release conservative; get written confirmation for any CV-derived public artifact |

---

## 6. Sources (all accessed 2026-12-20)

**Dataset / API**
- MDC dataset page (v28.0 Urdu): https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr
- MDC API dataset JSON: https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr
- MDC Croissant metadata: https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr/metadata
- MDC catalog query (locale=ur): https://mozilladatacollective.com/api/datasets?locale=ur&limit=50
- MDC API docs: https://mozilladatacollective.com/api-reference/docs
- MDC pricing: https://mozilladatacollective.com/pricing
- MDC rate-limit change: https://community.mozilladatacollective.com/rate-limit-changes-on-mozilla-data-collective/
- MDC SDK docs: https://mozilla-data-collective.github.io/datacollective-python/
- MDC SDK on PyPI (0.8.1, 2026-11-24): https://pypi.org/project/datacollective/
- MDC SDK guide: https://community.mozilladatacollective.com/using-the-mdc-python-sdk-library-to-download-datasets/
- MDC REST API change (presigned URL): https://community.mozilladatacollective.com/updates-to-mdc-rest-api-and-python-library/
- MDC llms.txt (presigned URLs valid 12 h; 7 downloads/day): https://mozilladatacollective.com/llms.txt

**Common Voice releases / docs**
- CV datasets docs (MDC-exclusive since 23.0; validated/other/splits definitions): https://common-voice.github.io/common-voice-docs/en/datasets/
- CV Scripted Speech README (archive layout, TSV fields, `accents` plural, validation categories): https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/README.md
- CV Scripted Speech CHANGELOG (v28 vote-counting fix; v23+; release dates): https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/CHANGELOG.md
- CV v28 release blog (validated-hours drop explained): https://community.mozilladatacollective.com/common-voice-v28/
- CV data rights / CC0: https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/
- CV FAQ: https://common-voice.github.io/common-voice-docs/en/faq/
- HF official repo stub: https://huggingface.co/datasets/mozilla-foundation/common_voice_17_0
- v27.0 Urdu indexed page: https://mozilladatacollective.com/datasets/cmu5x1w3400cyo107st8cgsoq
- MDC Curators derived CV subsets (precedent): https://mozilladatacollective.com/organization/cmm3fmi6i00icnt07jsxlpf5p
- Urdu accent presets (legacy table; `ur` = unspecified only): https://discourse.mozilla.org/t/list-of-languages-with-variants-launched-on-common-voice/136407
- Interspeech 2026 (sparse self-reported accent metadata): https://doi.org/10.21437/interspeech.2026-1382
- Third-party CV17 Urdu mirror (indicative only; NOT a permitted source): https://huggingface.co/datasets/mehmoodsheikh/common-voice-17-ur-merged
