# License Clarification Emails (drafts from WP-LIC)

Send these from your own email; they are not legal advice. Source: dataset_build/licensing/RELEASE_STRATEGY.md


## C. Clarification emails (drafts)

> Fill in `[Name]`, `[role/affiliation]`, `[email]`, `[repo URL]`. Keep the tone factual and respectful. Save replies verbatim under `licensing/snapshots/`.

### C.1 To ASLP-lab authors (Prof. Lei Xie and co-authors)

**To:** Prof. Lei Xie and co-authors, ASLP-lab (via the contact point listed on the Mozilla Data Collective UrduSpeech page and the Hugging Face `ASLP-lab` organization; corresponding author of arXiv:2605.17846)
**Subject:** Clarification request: license terms for UrduSpeech (HF CC-BY-4.0 vs. MDC CC-BY-NC-4.0) and derived Roman-Urdu annotations/models

Dear Prof. Xie and co-authors,

We are `[Name]`, `[role/affiliation]`, building an open Pakistani Roman-Urdu speech recognition dataset and models. We are writing to ask which license governs UrduSpeech and what uses you permit, because we found a conflict between your Hugging Face and Mozilla Data Collective listings.

- On Hugging Face (`ASLP-lab/UrduSpeech`, revision `16dd380cfd9049a3db7f06a98e878086916bf833`, last modified 2026-06-04), the README states: "This dataset is released under the Creative Commons Attribution 4.0 International (CC-BY-4.0) license." The repository has no license metadata field or LICENSE file.
- On Mozilla Data Collective (`cmvl58msc01v807o52scz27un`, released 2026-10-23), the same 156-hour corpus (US-Std, US-CS, US-EngPk) is listed under CC-BY-NC-4.0, with terms stating that commercial use is prohibited, that re-hosting or redistributing the raw dataset or its subsets requires your prior written permission, and that commercial use of derivative models trained directly on the corpus is forbidden. The datasheet also explains that the audio comes from YouTube/PTV broadcasts and is used under a non-commercial fair-dealing rationale.

We have used the Hugging Face copy to build:
1. new Roman-Urdu (Latin-script) transcripts for US-CS (and we plan US-Std and US-EngPk), with confidence scores and train/dev/test splits;
2. fine-tuned ASR models based on Qwen3-ASR-1.7B (Apache-2.0) and Whisper large-v3-turbo (MIT), trained on Azizkhan22/roman-urdu-cs-asr and Roman-Urdu-annotated US-CS.

We want to release these in a way that respects your rights and wishes. Could you please clarify in writing:

1. Which license governs the Hugging Face snapshot (`16dd380c…`): CC-BY-4.0, CC-BY-NC-4.0, or something else? Did the MDC listing supersede the Hugging Face README?
2. May we publicly release (a) our new Roman-Urdu annotations, transcripts, metadata and splits derived from UrduSpeech (with attribution to you), and (b) fine-tuned ASR model weights trained on UrduSpeech/Azizkhan? If yes, may they be used commercially, or non-commercial research only?
3. May we publicly release derived audio clips (e.g., 16 kHz mono, ≤28 s) from UrduSpeech as part of a research dataset, and if so under what license and conditions?
4. For the broadcast audio, do you hold permission from the YouTube/PTV rights holders, or is the legal basis limited to non-commercial fair dealing? If permission is required, what is the process?
5. Do the `benchmark/US-benchmark-*` files fall under the same terms as `corpus/`?

If the answer is non-commercial research only, we will follow that and label our releases accordingly. If any use requires your written permission, please let us know the terms and the preferred attribution wording. We are happy to include any citation or acknowledgement you specify.

Thank you for your work on UrduSpeech and for your help.

Sincerely,
`[Name]`
`[role/affiliation]`
`[email]` · `[repo URL]`

### C.2 To Mozilla Common Voice / Mozilla Data Collective

**To:** Common Voice team / Mozilla Data Collective (addresses shown in the MDC FAQ: `commonvoice@mozilla.com` / `commonvoice@mozilla.org`; `mozilladatacollective@mozillafoundation.org` / `mozilladatacollective@mozilla.org` — confirm the live address on the FAQ page before sending)
**Subject:** Clarification request: releasing derived Roman-Urdu annotations (no audio) from Common Voice Urdu under CC-BY-4.0

Dear Common Voice / MDC team,

We are `[Name]`, `[role/affiliation]`, building an open Pakistani Roman-Urdu speech recognition dataset. We are writing to ask what we may publicly release from Common Voice Scripted Speech 28.0 - Urdu (MDC dataset `cmxnw61t500ct07o06hxm91cr`, cv-corpus-28.0-2026-12-04, CC0-1.0).

We understand that the dataset is CC0-1.0, that the datasheet forbids re-hosting/re-sharing the dataset and re-identifying speakers, and that the MDC Data Consumer Terms of Use (last updated 2026-10-28, §2(b)(ix) and Appendix 1) prohibit mirroring/hosting a Dataset or substantial part on other platforms and require derivative datasets generated using the Dataset to contain no personal data and to be clearly disclosed as machine-generated.

We would like to create and publicly release **new Roman-Urdu (Latin-script) transcripts, confidence scores and train/dev/test splits** for Common Voice Urdu, keyed to Common Voice clip IDs. We are considering releasing **annotations and metadata only, with no audio**, and pointing users to MDC to download the audio themselves under your terms.

Could you please clarify:

1. May we publicly release derived Roman-Urdu annotations/transcripts and metadata (no audio) keyed to Common Voice clip IDs, under CC-BY-4.0 (or another license you prefer), with attribution and a link to the MDC dataset? Does this count as re-sharing or mirroring the dataset?
2. If yes, what attribution and disclosure wording do you require? Does the Appendix 1 requirement to disclose derivative datasets as machine-generated apply to LLM/consensus-generated Roman-Urdu annotations?
3. What must we do to satisfy the "do not contain personal data" condition in Appendix 1 for a derived annotations dataset (e.g., excluding demographic fields, pseudonymizing speaker IDs, PII review)?
4. If we later wish to include Common Voice audio clips (16 kHz mono FLAC, ≤28 s) in a derived dataset, is that permitted under any conditions, or prohibited?
5. Are there any registration, reporting or notification requirements for derivative works?

We want to comply with your terms and will follow your guidance. If a different license or format is preferable, please let us know.

Thank you for your time.

Sincerely,
`[Name]`
`[role/affiliation]`
`[email]` · `[repo URL]`

---

## D. Sources, revisions, and tracking

| Item | Revision / ID | URL | Snapshot |
|---|---|---|---|
| ASLP-lab/UrduSpeech (HF) | `16dd380cfd9049a3db7f06a98e878086916bf833` | https://huggingface.co/datasets/ASLP-lab/UrduSpeech | `snapshots/hf_readme_aslp-lab_urduspeech.md` |
| UrduSpeech (MDC) | `cmvl58msc01v807o52scz27un` | https://mozilladatacollective.com/datasets/cmvl58msc01v807o52scz27un | `snapshots/mdc_urduspeech_page.txt` |
| Azizkhan22/roman-urdu-cs-asr | `bf56492c325c716a5d0adf4aedc7def1433a3c3a` | https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr | `snapshots/hf_readme_azizkhan22_roman-urdu-cs-asr.md` |
| google/fleurs | `70bb2e84b976b7e960aa89f1c648e09c59f894dd` | https://huggingface.co/datasets/google/fleurs | `snapshots/hf_fleurs_readme_license_excerpt.txt` |
| Common Voice 28.0 Urdu (MDC) | `cmxnw61t500ct07o06hxm91cr` | https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr | `snapshots/mdc_cv28_urdu_page.txt` |
| MDC Data Consumer Terms | Last Updated 2026-10-28 | https://mozilladatacollective.com/terms | `snapshots/mdc_terms_2026-10-28.txt` |
| MDC FAQ (re-host/share) | Updated 2026-05-14 | https://community.mozilladatacollective.com/faq-why-cant-i-re-host-or-share-common-voice-datasets-that-i-download-from-mdc/ | `snapshots/mdc_faq_rehost_share.md` |
| MDC FAQ (main terms) | 2025-11-13 | https://community.mozilladatacollective.com/faq-what-are-the-main-points-of-the-mdc-terms-of-use | `snapshots/mdc_faq_main_terms.md` |
| Qwen3-ASR-1.7B | `7278e1e70fe206f11671096ffdd38061171dd6e5` | https://huggingface.co/Qwen/Qwen3-ASR-1.7B | `snapshots/hf_api_metadata.json` |
| whisper-large-v3-turbo | `41f01f3fe87f28c78e2fbf8b568835947dd65ed9` | https://huggingface.co/openai/whisper-large-v3-turbo | `snapshots/hf_api_metadata.json` |
| CC-BY-4.0 / CC-BY-NC-4.0 texts | — | https://creativecommons.org/licenses/by/4.0/ ; https://creativecommons.org/licenses/by-nc/4.0/ | `licenses/CC-BY-4.0.txt`, `licenses/CC-BY-NC-4.0.txt` |
| CC guidance on AI training | 2025-05-15 | https://creativecommons.org/using-cc-licensed-works-for-ai-training-2/ | `snapshots/cc_using_cc_licensed_works_for_ai_training_excerpt.md` |

**Tracking checklist**
- [ ] Record whether the Colab UrduSpeech copy came from HF or MDC (and acceptance date if MDC).
- [ ] Send email C.1 to ASLP-lab; save sent copy; log date.
- [ ] Send email C.2 to Mozilla; save sent copy; log date.
- [ ] Set 30-day review point (target 2026-01-19) for fallback decision.
- [ ] When a reply arrives: save verbatim under `snapshots/`, add SHA-256 to `snapshots/manifest.json`, update `source_registry.json` verdicts, then update this strategy.
- [ ] Before any model or dataset push: verify no HF token is embedded in files/notebooks; verify card/repo files match the templates above.
