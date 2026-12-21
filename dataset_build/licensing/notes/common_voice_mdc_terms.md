# Note: Common Voice is MDC-only; CC0 for computation, but no re-hosting/re-sharing

Checked live: 2026-12-20 UTC. Snapshots: `snapshots/mdc_cv28_urdu_page.txt`, `snapshots/mdc_terms_2026-10-28.txt`, `snapshots/mdc_faq_rehost_share.md`, `snapshots/mdc_faq_main_terms.md`, `snapshots/mdc_faq_other_platforms.md`, `snapshots/hf_readme_mozilla-foundation_common_voice_17_0.md`.
Verdict: **CONDITIONAL** — internal computational use OK; redistribution of audio/derived dataset unresolved. See `blockers.md` B-02.

## Access has moved

- HF `mozilla-foundation/common_voice_17_0` (rev `11dc88355e899d1bf2df74f01b904a8544a17b33`) contains only `.gitattributes` and a README: *"Effective October 2025, Mozilla Common Voice datasets are now exclusively available through Mozilla Data Collective."*
- MDC FAQ: *"Common Voice datasets are exclusively available through Mozilla Data Collective."* No third-party hosting/mirroring.
- Programmatic access is via the MDC public API with MDC credentials (FAQ: automated scraping outside the API is prohibited).

## Current Urdu dataset (verified)

| Field | Value |
|---|---|
| Name | Common Voice Scripted Speech 28.0 - Urdu |
| MDC URL / ID | https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr / `cmxnw61t500ct07o06hxm91cr` |
| Release date | 2026-12-14 |
| Corpus version | cv-corpus-28.0-2026-12-04 |
| License | **CC0-1.0** |
| Download | `common-voice-scripted-speech-28-0-urdu-e4c00e10.tar.gz`, 5.80 GB, MP3 + TSV |
| Size | 251,090 clips; 295.16 h recorded; **74.68 h validated**; 509 speakers; 91,674 sentences |
| Clip buckets | 63,530 validated / 8,122 invalidated / 179,438 unresolved; avg 4.232 s |
| Validated splits | Train 6,674 / Dev 4,762 / Test 4,762 |
| Datasheet restrictions | "Do not use this dataset to clone or imitate any speaker's voice." "It is forbidden to attempt to determine the identity of speakers in the Common Voice datasets. It is forbidden to re-host or re-share this dataset." "By downloading this data you agree to not determine the identity of speakers in the dataset." |

(Note: the older MDC URL for v27.0 Urdu, `cmu5x1w3400cyo107st8cgsoq`, now returns "Dataset removed". Use v28.)

## The controlling terms

MDC Data Consumer Terms of Use, last updated **2026-10-28** (https://mozilladatacollective.com/terms):

- §2(b)(ix): you shall not *"copy, scrape, download or otherwise acquire any Dataset or portion thereof from the Platform for the purpose of (A) mirroring, duplicating or reproducing the Dataset in whole or in substantial part, or (B) hosting, storing or making the Dataset available on any platform, server or repository other than the Platform, except as expressly permitted under the applicable Data Consumer License for that Dataset"*.
- §2(b)(x): no automated tools to systematically access/extract/index with intent to republish or redistribute.
- Appendix 1 — Dataset Misuse and Enforcement: *"Data Consumer shall not … scrape, mirror, or redistribute the Dataset"*.
- Appendix 1 — Synthetic Dataset and Model Outputs: *"Data Consumer shall ensure that any synthetic data, derivative datasets, or model outputs generated using the Dataset (a) do not contain personal data, copyrighted material without authorization, harmful or unlawful speech, or other prohibited content, and (b) are clearly disclosed to downstream users as machine-generated."*
- Appendix 1 — Permitted and Prohibited Uses: *"Data Consumer may use the Dataset solely for purposes set forth in the Data Consumer License."*

MDC FAQ (community.mozilladatacollective.com):

- *"CC0 remains the license for computational use, whilst not allowing mirroring the datasets is a platform term."*
- *"Mirroring, re-hosting, re-distributing, or otherwise re-sharing datasets that you download from Mozilla Data Collective is prohibited beyond the permissions given by the dataset license and its additional restrictions."*
- *"The additional terms on a datasheet and the license on a dataset are considered additive. In places where there is a conflict … the more restrictive of the two should be used."*
- On account termination: stop using downloaded datasets and delete copies.

## Can a derived Roman-Urdu dataset be redistributed?

**Not clearly. Treat as unresolved until Mozilla answers in writing.**

- **Allowed:** download via MDC account, train/evaluate models internally on CV Urdu (CC0 "for computational use"); no attribution legally required under CC0, but we attribute anyway.
- **Prohibited/unclear:** re-hosting CV files, mirroring, or re-sharing the dataset; releasing a derivative dataset that bundles CV audio (potentially "a substantial part" of the dataset hosted on another platform); using it for voice cloning/imitating speakers; re-identifying speakers.
- **Derivative labels only (no audio):** the Appendix 1 clause suggests derivative datasets are contemplated, but conditions them (no personal data; clear machine-generated disclosure) and does not explicitly override the mirroring ban. Needs Mozilla confirmation.
- **Personal data:** Appendix 1 forbids personal data in derivative datasets; voice recordings can be personal data under GDPR. Needs Mozilla's view on what safeguards satisfy this.

## Questions sent / to send

To `commonvoice@mozilla.com` and `mozilladatacollective@mozillafoundation.org` (addresses from MDC FAQ):

1. May we publicly release a derived dataset containing CV Urdu audio clips (16 kHz mono FLAC, ≤28 s, new Roman-Urdu labels) under CC-BY-4.0 with attribution and link to the MDC source?
2. If not, may we release derived Roman-Urdu transcripts/labels/metadata only (no audio), keyed by CV clip IDs, with users downloading audio from MDC?
3. Does "clearly disclosed … as machine-generated" apply to LLM/consensus Roman-Urdu annotations?
4. What do we need to do to satisfy "do not contain personal data" for a derivative dataset?
5. Can written permission be granted for a research release, and with what wording?

## Recommendation

- v1.0: **do not include CV** (BLUEPRINT Phase 2). It is the best large CC0 fallback if UrduSpeech cannot be cleared (74.68 h validated vs 40–60 h assumed in the BLUEPRINT), but only after written clarification. Do not download via scraping or re-host from third-party mirrors.
