# Note: UrduSpeech license conflict (HF CC-BY-4.0 vs MDC CC-BY-NC-4.0)

Checked live: 2026-12-20 UTC. Snapshots: `snapshots/hf_readme_aslp-lab_urduspeech.md`, `snapshots/mdc_urduspeech_page.txt`, `snapshots/hf_api_metadata.json`.
Verdict: **BLOCKED** for public redistribution / commercial use. See `blockers.md` B-01.

## Two primary sources, two licenses

| | Hugging Face | Mozilla Data Collective (MDC) |
|---|---|---|
| URL | https://huggingface.co/datasets/ASLP-lab/UrduSpeech | https://mozilladatacollective.com/datasets/cmvl58msc01v807o52scz27un |
| Revision / ID | `16dd380cfd9049a3db7f06a98e878086916bf833` | Dataset ID `cmvl58msc01v807o52scz27un` |
| Dates | created 2026-05-25, last modified 2026-06-04 | release date 2026-10-23 |
| License | **CC-BY-4.0** (README prose only; no YAML field, no LICENSE file) | **CC-BY-NC-4.0** (SPDX CC-BY-NC-4.0) |
| Access | not gated | Request Access / Download Sample |
| Steward / POC | ASLP-lab org | "Audio Speech Language Processing lab(ASLP NPU)" / Lei Xie |
| Size | 73,728 files; 156 h; 71,792 utterances; US-Std 59.2 h, US-CS 89.4 h, US-EngPk 7.3 h | 71.87 GB, .wav + .jsonl, same 156 h / 71,792 utterances / 12-dim metadata |

The arXiv paper (arXiv:2605.17846, submitted 2026-05-18) is CC-BY-4.0 as a paper and only says "The corpus and code are open-sourced"; it does not state dataset license terms.

## What the MDC datasheet adds (same authors)

- **Non-Commercial Research Only** — "Commercial deployment, monetization, or integration into paid products is strictly prohibited."
- **No Unauthorized Redistribution** — "Users may not host, re-publish, or redistribute the raw dataset or its subsets to third parties without explicit prior acceptance and written permission from the dataset authors."
- **Commercial Exploitation** (Forbidden Usage) — "It is forbidden to use this dataset, its paralinguistic metadata, or any derivative models trained directly upon it for commercial products, monetization, or paid services."
- **Usage Constraints 1.3** — "Both the audio files and associated annotations are restricted exclusively to non-commercial academic research." / "Under no circumstances may this corpus be used to train commercial foundation models, power for-profit software products, or support any system intended for commercial monetization." / "Re-hosting or secondary distribution of the raw audio outside the authorized research platform is strictly prohibited."
- **Audio provenance** — "The underlying .wav speech files are sourced from publicly available, official Pakistani television channel broadcasts hosted on YouTube. The dataset creators claim no copyright or intellectual property over these original broadcasts. Audio distribution is conducted strictly under the Fair Dealing exception of Pakistan's Copyright Ordinance, 1962 (Section 57(1)(a)) … solely for non-commercial 'research or private study.'"
- Other restrictions: no voice cloning/deepfakes; no speaker deanonymization; no stitching clips to reconstruct broadcasts; takedown on speaker/copyright-holder request; no commercial use.

## Why the HF CC-BY-4.0 statement does not settle it

1. **Later, more specific statement by the same steward.** The MDC listing is dated 2026-10-23, after the HF snapshot (2026-06-04), and is maintained by the same lab with the same point of contact. It explicitly chooses CC-BY-NC-4.0 and explains the legal rationale.
2. **The audio is third-party broadcast content.** The authors say they claim no copyright over the YouTube/PTV broadcasts and rely on a non-commercial fair-dealing exception. A CC-BY-4.0 label from a party without rights in the audio does not grant CC-BY-4.0 rights to the audio.
3. **The HF README has no license metadata or LICENSE file** — only one prose sentence; easy to miss or have been an earlier intent that was changed.

## Impact on our dataset

- Direct: US-CS (75–82 h expected), US-Std (46–53 h), US-EngPk (0–5.5 h), US-benchmark (eval) — the core of v1.0.
- Indirect: `Azizkhan22/roman-urdu-cs-asr` is 100% UrduSpeech audio + source_text; its own CC-BY-4.0 applies only to its Roman-Urdu annotations (see `notes/azizkhan_derivative_chain.md`).
- Model release: any model fine-tuned on this data (e.g. `qwen3-asr-1.7b-roman-clean`, Whisper LoRAs) is a derivative model; MDC forbids commercial use of derivative models trained directly on the corpus. Internal research use is the only defensible interim use.

## What would unblock it

Written clarification from the ASLP authors (file under `licensing/snapshots/`):

- (a) confirm which license applies to the HF snapshot and whether CC-BY-4.0 was superseded;
- (b) explicitly permit (or refuse) redistribution of derived ≤28 s clips in a public dataset and commercial use;
- (c) confirm the legal basis/rights for the broadcast audio (if only non-commercial fair dealing, no commercial or redistribution permission is possible).

Until then: internal non-commercial research only; do not ship UrduSpeech-derived audio in a CC-BY-4.0 release.
