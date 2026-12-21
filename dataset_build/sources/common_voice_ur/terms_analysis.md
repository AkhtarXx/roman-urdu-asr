# WP-CV — Common Voice Urdu: Terms Analysis (CC0 vs Mozilla Data Collective terms)

**Status date:** 2026-12-20
**Scope:** Common Voice Scripted Speech 28.0 – Urdu (`ur`), MDC dataset `cmxnw61t500ct07o06hxm91cr` (CC0-1.0)
**Disclaimer:** engineering/compliance analysis of public terms, not legal advice. Governing law for MDC terms: England and Wales.

---

## 1. Executive answer

| Question | Answer |
|---|---|
| Can we download CV Urdu v28.0 to Colab and train/evaluate ASR models (including commercial)? | **YES.** CC0-1.0 for computational use; intended use is ASR training/evaluation. Conditions: no speaker identification/re-identification, no voice cloning/imitation (v28 restriction), no re-hosting/re-sharing. |
| Can we put CV Urdu **audio** (original MP3 or transcoded 16 kHz FLAC/Parquet, in whole or in part) into the public v1.0 dataset release (HF/Drive/GitHub)? | **NO — NO-GO.** The dataset's Forbidden Usage says *"It is forbidden to re-host or re-share this dataset"*, and the MDC ToU/FAQ prohibit mirroring/re-distributing the Dataset. CC0 does not waive these contract terms. |
| Can we publicly release **derived Roman-Urdu annotations only** (clip_id → romanized text, no audio) as a companion overlay? | **CONDITIONAL / AMBER — default NO-GO for v1.0 until written confirmation.** New annotations are our own machine-generated text over CC0 sentences, and MDC's ToU explicitly contemplates "derivative datasets" (with a machine-generated disclosure duty), but no clause explicitly permits redistributing a clip-keyed annotation file derived from the Dataset; the no-redistribution clause covers "the Dataset … in whole or in part". Ask Mozilla in writing (edge-case channel is explicitly offered) or publish on MDC. |
| Can we publish a CV-derived audio subset **on MDC itself**? | **Possible, platform-consistent route, but needs MDC approval.** Precedent: "MDC Curators" publishes derived accent-filtered CV 26.0 subsets on MDC under CC0-1.0 with "You agree not to rehost this dataset." Requires an approved uploader account (Profile → Uploads) and MDC review; not needed for v1.0. |
| Can we use third-party HF mirrors of older CV releases (v17, v22) to get "redistributable" audio? | **NO — NO-GO.** Unofficial mirrors, stale, predate the v28 validation-bug fix, and contradict MDC exclusivity. |
| Attribution required? | **No legal attribution requirement under CC0.** Citation is good practice and requested; credit "Mozilla Common Voice — Common Voice Scripted Speech 28.0 – Urdu (CC0-1.0), via Mozilla Data Collective", do not imply Mozilla endorsement. |

**Recommendation:** **GO for internal (Colab-only) use as a silver, pure-Urdu, read-speech source with a 45–55 h cap** — train/eval and model releases only. **NO-GO for including CV audio or CV-derived rows in the public v1.0 release.** Treat CV as a *train-only, non-redistributed* auxiliary corpus (or pursue written permission / MDC-hosted derived dataset as a separate v1.1 track). Because the v1.0 blueprint packages audio+transcripts per row, CV hours must **not** be counted toward the 135–150 h *released* core unless/until Mozilla confirms in writing that the derived overlay may be published (and even then, audio stays out).

---

## 2. The four layers of terms that apply

Accessing the dataset on MDC makes the downloader/account organisation party to **all** of these simultaneously:

| Layer | What it is | Where |
|---|---|---|
| **L1. License: CC0 1.0 Universal** | Public-domain dedication of the recordings and sentences; no copyright; no attribution required; commercial use allowed. | https://creativecommons.org/publicdomain/zero/1.0/ · https://creativecommons.org/publicdomain/zero/1.0/legalcode.en |
| **L2. Common Voice Legal Terms** (effective 2025-10-31) | Contributor-side terms + Mozilla's statement that CV datasets are available to the public exclusively through MDC and request not to post/distribute/mirror. | https://commonvoice.mozilla.org/terms |
| **L3. MDC Data Consumer Terms of Use** (updated 2026-10-28) + **Appendix 1 Supplemental Dataset Use Terms** | Contract governing the MDC account and every dataset accessed through MDC. | https://mozilladatacollective.com/terms/consumers |
| **L4. Dataset datasheet terms** (v28.0 Urdu page: "Considerations" / "Forbidden Usage" / "Licence") | Dataset-specific restrictions the downloader accepts before download. | https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr |

MDC's own FAQ says the applicable terms are *"the license specified for that dataset, the additional restrictions or prohibited uses included on the datasheet, and the Terms of Use governing your access to and use of the Mozilla Data Collective website"*, and that *"the additional terms on a datasheet and the license on a dataset are considered additive. In places where there is a conflict … the more restrictive of the two should be used."* (https://community.mozilladatacollective.com/faq-what-are-the-main-points-of-the-mdc-terms-of-use/)

**Not applicable:** the **MDC Data Licence Agreement 1.0 (MDC-DLA-1.0)** is the license for MDC-commissioned/proprietary datasets (e.g. the paid Urdu TTS datasets on MDC, "MDC Datasets" org). CV Urdu is `CC0-1.0`, not `MDC-DLA-1.0`. Its "Derived Data" definition is still a useful signal of MDC's thinking (see §5) but it does not govern CV Urdu.

---

## 3. Key clauses (verbatim) and what they mean

### 3.1 L1 — CC0 1.0 (the license)

- CC0 deed: *"The person who associated a work with this deed has dedicated the work to the public domain by waiving all of his or her rights to the work worldwide under copyright law … You can copy, modify, distribute and perform the work, even for commercial purposes, all without asking permission."*
- Caveat in the deed: *"In no way are the patent or trademark rights of any person affected by CC0, nor are the rights that other persons may have in the work or in how the work is used, such as publicity or privacy rights."*
- Common Voice data-rights docs: *"Recordings and sentences in a language dataset are released under CC0."* (https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/)

**Meaning:** copyright-wise, CV audio and sentences are unrestricted, including derivatives and commercial use. CC0 is **not** a contract with MDC; the restrictions below come from contract (L2–L4) that the downloader accepts. A breach of L3/L4 is a breach of contract, not copyright infringement — but it can still lead to account termination, injunctions, and takedowns, and it is the organisation's name on the account.

### 3.2 L2 — Common Voice Legal Terms (2025-10-31)

> *"Lastly, Mozilla makes the Common Voice datasets available to the general public exclusively through MDC under a Creative Common Zero (CC0) license, unless otherwise specified. Consistent with our data stewardship principles we ask that you not post, distribute, or mirror any Common Voice dataset, in whole or in part, on other platforms or services, and that access by others take place only through MDC."* — https://commonvoice.mozilla.org/terms (§2)

**Meaning:** "in whole or in part" is explicit. The wording here is "we ask", but L3/L4 harden it into binding contract terms.

### 3.3 L3 — MDC Data Consumer ToU (2026-10-28) and Appendix 1

- §1(e): *"All licenses for access to and use of Datasets are granted to you directly by the applicable Data Provider … in order to access or download a Dataset, you must first review and accept the applicable Data Consumer License provided by the Data Provider. Your rights to use any Dataset are solely as granted in that Data Consumer License."*
- §2(b)(i): you shall not *"reproduce, duplicate, modify, copy, distribute, transmit, display, sell, transfer, publish, create derivative works from or otherwise exploit for any purpose the content, software, or a Dataset (except as expressly permitted in the Data Consumer License)"*.
- §2(b)(vii): *"access, copy, download or use a Dataset outside the scope of your Data Consumer License"*.
- §2(b)(ix): *"copy, scrape, download or otherwise acquire any Dataset or portion thereof from the Platform for the purpose of (A) mirroring, duplicating or reproducing the Dataset in whole or in substantial part, or (B) hosting, storing or making the Dataset available on any platform, server or repository other than the Platform, except as expressly permitted under the applicable Data Consumer License for that Dataset"*.
- §2(b)(x): *"use automated tools, bots, crawlers or similar technologies to systematically access, extract or index Dataset with the intent to republish or redistribute them outside of the Platform"*.
- §2(b)(xi): *"circumvent or bypass any technical measures that control access to a Dataset or limit their download, reproduction or redistribution"*.
- Appendix 1 §5: *"Data Consumer may use the Dataset solely for purposes set forth in the Data Consumer License. Data Consumer shall not use the Dataset for any other purpose."*
- Appendix 1 §8: *"Data Consumer shall not, and shall not permit any third party to, bypass or attempt to bypass any security, technical, or access controls relating to the Dataset; scrape, mirror, or redistribute the Dataset; or otherwise misuse the Dataset."*
- Appendix 1 §10: *"Data Consumer shall ensure that any synthetic data, derivative datasets, or model outputs generated using the Dataset (a) do not contain personal data, copyrighted material without authorization, harmful or unlawful speech, or other prohibited content, and (b) are clearly disclosed to downstream users as machine-generated."*
- §1(c): account holder must be **at least 18**; §2(c): reasonable safeguards against unauthorised access/use/disclosure; §5(b): on termination, delete/destroy copies of Datasets.

(https://mozilladatacollective.com/terms/consumers)

**Meaning:**
1. "Use the Dataset" is bounded by the Data Consumer License = CC0 + datasheet terms. The permitted purposes on the datasheet are *"training and evaluating automatic speech recognition (ASR) models"* and CALL/heritage applications.
2. "scrape, mirror, or redistribute the Dataset" is flatly prohibited in Appendix 1 §8 — no "in substantial part" qualifier there.
3. §10 is the only place "derivative datasets" appear: they are contemplated as an output, must contain no personal data / unauthorised copyrighted material / harmful content, and must be **"clearly disclosed to downstream users as machine-generated."** §10 does not say "you may redistribute derivative datasets that contain the Dataset's transcripts or audio"; it is a duty of care, not a grant.

### 3.4 L4 — Dataset datasheet (v28.0 Urdu)

- **Specifics → Licensing:** Creative Commons Zero v1.0 Universal (CC0-1.0), https://spdx.org/licenses/CC0-1.0.html
- **Considerations → Restrictions/Special Constraints:** *"Do not use this dataset to clone or imitate any speaker's voice."*
- **Considerations → Forbidden Usage:** *"It is forbidden to attempt to determine the identity of speakers in the Common Voice datasets. It is forbidden to re-host or re-share this dataset."*
- **Intended Use:** *"This dataset is intended to be used for training and evaluating automatic speech recognition (ASR) models. It may also be used for applications relating to computer-aided language learning (CALL) and language or heritage revitalisation."*
- **Licence footer:** *"This dataset is released under the Creative Commons Zero (CC-0) licence. By downloading this data you agree to not determine the identity of speakers in the dataset."*

(https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr — content verified 2026-12-20; the Restrictions/Forbidden Usage text is from the indexed page snapshot of the same URL)

**Meaning:** three dataset-specific prohibitions bind the downloader: (1) no re-host/re-share, (2) no speaker identification, (3) no voice cloning/imitation. (3) is new in v28 relative to older releases and rules out TTS/voice-cloning experiments on this data; ASR fine-tuning is unaffected.

### 3.5 MDC FAQs (interpretive guidance published by MDC)

- **Re-hosting (2025-10-06):** *"CC0 remains the license for computational use, whilst not allowing mirroring the datasets is a platform term."* … *"If you have an edge case that might need support, we're always happy to connect and discuss. You can reach us at commonvoice@mozilla.org or mozilladatacollective@mozillafoundation.org."* — https://community.mozilladatacollective.com/faq-why-cant-i-re-host-or-share-common-voice-datasets-that-i-download-from-mdc/
- **Terms FAQ (2025-11-13):** *"The terms and conditions applicable to all downloads from Mozilla Data Collective specifically prohibit rehosting, re-sharing, or otherwise re-distributing the datasets beyond the permissions given by the dataset license and its additional restrictions."* … *"Am I allowed to mirror or host a dataset that I downloaded to make it available to my community? No."* — https://community.mozilladatacollective.com/faq-what-are-the-main-points-of-the-mdc-terms-of-use/
- **Third-party platforms (2025-08-19):** *"Common Voice datasets are exclusively available through Mozilla Data Collective."* — https://community.mozilladatacollective.com/faq-can-i-get-the-common-voice-or-other-mdc-datasets-from-other-platforms-like-github-or-hugging-face/
- **Account termination:** *"you must stop using the datasets that you downloaded … you must also delete the copies that you have in your possession."* (same Terms FAQ)

**Meaning:** MDC explicitly frames "no mirroring" as a platform term layered on top of CC0, and explicitly invites edge-case discussion. That is the channel to use for a written answer on annotation overlays.

---

## 4. Applying the terms to each artifact we might produce

### 4.1 Audio clips (MP3, or transcoded 16 kHz FLAC / Parquet / WebDataset shards)

- Copying CV clips into the public release is **re-hosting/re-sharing the dataset "in whole or in part"** (L2, L4) and **"hosting, storing or making the Dataset available on any platform, server or repository other than the Platform"** (L3 §2(b)(ix)), and **"mirror, or redistribute the Dataset"** (Appendix 1 §8).
- Re-encoding MP3→FLAC, trimming silence, chunking, renaming, or embedding in Parquet does **not** change this: the clips remain the Dataset's audio. Removing/replacing the transcript does not cure it either (the audio is still the Dataset).
- A subset (e.g. 50 h of 74.68 h, or 50 clips) is still "in part" / "portion thereof".
- **Verdict: NO-GO** for any public or shared release of CV audio (HF, GitHub, public Drive, Kaggle, torrent, etc.). Private Colab `/content` working copies are fine during the project; delete on account termination; do not persist to public/shared storage.

### 4.2 Derived Roman-Urdu annotation overlay (clip_id/filename → romanized text; no audio)

This is the only artifact that could plausibly be released without the audio. Both readings:

**Arguments that it is permitted (or at least contemplated):**
- The underlying `sentence` text is CC0; a Roman transliteration is a new, machine-generated annotation (our own text) and CC0 allows derivative works.
- Appendix 1 §10 explicitly contemplates *"derivative datasets … generated using the Dataset"* and regulates them (no personal data/unauthorised copyrighted material/harmful content; must be disclosed as machine-generated) rather than banning them.
- An annotations-only file with no audio does not let anyone reconstruct the recordings; it is closer to "Trained Models and Outputs"/"Derived Data" than to a mirror of the Dataset.
- The CV sentences themselves are already public-domain text; the incremental disclosure is the Romanization, not the Urdu sentence.

**Arguments that it is not (or is risky):**
- Appendix 1 §8 prohibits to *"scrape, mirror, or redistribute the Dataset"* without a "substantial part" qualifier; L2/L4 say "in whole or in part". A file mapping thousands of CV clip IDs to their transcripts reproduces a substantive part of the Dataset's TSV (minus audio) and is keyed to the Dataset.
- §2(b)(i) prohibits *"create derivative works from or otherwise exploit for any purpose … a Dataset (except as expressly permitted in the Data Consumer License)"*. The datasheet's intended use is ASR training/evaluation, not redistribution of annotations.
- MDC's own practice for derived CV subsets ("MDC Curators", e.g. `Common Voice Scripted Speech 26.0 - British English`, `… South Asian English`) is to host them **on MDC** under CC0-1.0 with *"You agree not to rehost this dataset"* — not to publish them on HF/GitHub. That is evidence that MDC treats derived repackagings as MDC-hosted artifacts.
- The v28 fix to the vote-counting bug shows Mozilla actively curates validation state; an overlay built on v28 could drift from future releases.

**Verdict: CONDITIONAL / AMBER.**
- **Default for v1.0: NO-GO** (do not ship CV-derived rows, not even annotations, in the public release until written confirmation).
- If we want the annotations public, do these in order:
  1. **Email Mozilla** (`commonvoice@mozilla.org`, cc `mozilladatacollective@mozillafoundation.org` / `support@mozilladatacollective.com`) describing the exact artifact: "a companion overlay of *new, machine-generated Roman-Urdu transliterations* keyed by CV clip filename for ~45–55 h of v28.0 Urdu validated clips; **no audio**, no verbatim Urdu transcript re-published beyond what is needed as `source_clip_id`, released under CC-BY-4.0, clearly labelled machine-generated/derived from CV 28.0 Urdu (CC0-1.0), with a pointer to MDC to obtain the audio." Ask explicitly: (a) is this permitted under the datasheet/ToU; (b) if not, can we publish the full derived subset (audio + Roman labels) on MDC as a Curators-style derived dataset; (c) what attribution/disclosure wording do you require.
  2. **Only if written OK:** release as a clearly separated "annotations-only / BYO-audio" companion (no audio, no original Urdu transcript required — keep `source_clip_id` = CV filename), with: `derived_from = Common Voice Scripted Speech 28.0 – Urdu (cv-corpus-28.0-2026-12-04), MDC dataset cmxnw61t500ct07o06hxm91cr, CC0-1.0`; `machine_generated = true`; `not_human_verified` unless audited; link to MDC for audio; no Mozilla endorsement implied; and a note that the overlay is excluded from any audio bundle.
  3. **Alternative if permission is refused:** release only the *recipe* (selection script, clip-ID list with SHA-256 hashes, prompts, normalizer, split assignments) plus model weights; users reproduce the overlay locally from their own MDC download. A list of clip IDs + split assignments is lower-risk than transcripts but still references the Dataset — confirm with Mozilla if in doubt.

### 4.3 Model weights fine-tuned on CV Urdu

- Training/fine-tuning on CV is the datasheet's stated intended use and "computational use" under CC0. Released weights are "Trained Models and Outputs" in MDC's framing.
- Caveat: MDC-DLA-1.0 (not applicable here, but indicative) conditions model/output freedom on not permitting a third party to *"readily reverse engineer, reconstruct, access, or discern the Licensed Data"*; Appendix 1 §10 applies to "model outputs" too. A model fine-tuned on 50 h of read speech will not memorise the corpus in any practical sense, but avoid releasing checkpoints that verbatim-reproduce long tail training clips (standard memorisation hygiene; report any measured extraction rate honestly).
- Do **not** use CV Urdu to train TTS/voice-cloning or speaker-identification models (L4 restriction + Forbidden Usage).
- **Verdict: GO** (ASR fine-tuning/eval, model release), with the no-cloning and no-re-identification constraints.

### 4.4 Datasets derived from CV but hosted on MDC

- MDC Curators (an MDC organisation) publishes accent-/gender-filtered subsets of CV 26.0 (e.g. British English, Australian English, South Asian English, American English Male/Female, Netherlands Dutch) as CC0-1.0 datasets with Forbidden Usage *"You agree not to rehost this dataset"*. Example: https://mozilladatacollective.com/datasets/cmrt70sar001umm07jwxzhw89 (112,099 validated clips; 166.00 h; derived from CV 26.0 `en`).
- This is the **only observed pattern for publicly distributing CV-derived audio**: on MDC, as a distinct dataset with its own datasheet, behind the same terms.
- To do this we would need an MDC organisation with upload permission ("Request Access to Upload" at `/profile/uploads`; only API keys created after approval can upload) and MDC review. It also creates a separate artifact from our CC-BY-4.0 v1.0 release (v1.0 could cite it as an external companion).
- **Verdict: POSSIBLE v1.1 track, not v1.0.**

### 4.5 Third-party mirrors of older Common Voice releases

- Mirrors such as `fixie-ai/common_voice_17_0`, `mehmoodsheikh/common-voice-17-ur-merged`, `khawajaaliarshad/common-voice-urdu-processed`, `azeem-ahmed/Common_Voice_Corpus_22_0_Urdu` (HF) contain pre-v23 audio.
- They are not official, are not the version Mozilla supports, predate the v28 vote-counting fix (so their "validated" labels include clips that should have been "other"), and obtaining CV data from them rather than MDC contradicts the exclusivity/no-mirror terms.
- **Verdict: NO-GO.** Do not download, do not cite as provenance, do not use as a workaround.

---

## 5. Attribution and notice requirements

| Item | Requirement |
|---|---|
| Legal attribution (CC0) | **None required.** CC0 waives attribution. |
| Courtesy citation (recommended, and expected by Mozilla) | Cite: *Mozilla Common Voice — Common Voice Scripted Speech 28.0 – Urdu (cv-corpus-28.0-2026-12-04), MDC dataset ID `cmxnw61t500ct07o06hxm91cr`, CC0-1.0, accessed via Mozilla Data Collective on <date>.* Croissant `citeAs`: `common-voice-scripted-speech-28-0-urdu-e4c00e10` (no DOI). |
| Endorsement | Do not imply Mozilla/MDC endorsement of our dataset or models (CC0 deed; Mozilla trademarks). |
| Licence copy | Keep a snapshot of the v28.0 Urdu datasheet terms (Restrictions, Forbidden Usage, Licence) and the CC0 1.0 deed in the project licensing records (WP-LIC `licensing/licenses/`), and reference them in the CV-derived artifact. |
| Machine-generated disclosure | Required by MDC ToU Appendix 1 §10(b) for any synthetic data, derivative dataset, or model output generated using the Dataset: clearly disclose to downstream users as **machine-generated**. Our Roman-Urdu labels are machine-generated silver (tier S) anyway; say so. |
| Per-clip provenance (if CV rows ever appear in any artifact) | `source_dataset=common_voice_ur`, `source_revision=cv-corpus-28.0-2026-12-04`, `source_license=CC0-1.0 + MDC datasheet (no re-host/re-share; no speaker ID; no voice cloning)`, `source_url=https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr`, `access_date`, `dataset_checksum`. |
| No re-identification | Never attempt to link `client_id` to persons or across datasets; keep `client_id` hashed/pseudonymous; treat demographics as sensitive aggregates (publish only aggregate stats, k-anonymity-style). |

---

## 6. Go / No-Go matrix (summary)

| Use / artifact | Verdict | Basis |
|---|---|---|
| Download v28.0 Urdu to Colab (private) for the project | **GO** (after account + terms acceptance) | CC0 + intended use + ToU §1(e) |
| Train / fine-tune / evaluate ASR models on it | **GO** | Datasheet intended use; CC0 computational use |
| Release ASR model weights fine-tuned on it | **GO** (no cloning; standard memorisation hygiene) | CC0; ToU App.1 §10 |
| Use for TTS / voice cloning / speaker ID | **NO-GO** | v28 restriction "Do not use this dataset to clone or imitate any speaker's voice"; Forbidden Usage |
| Public release of CV audio (MP3/FLAC/Parquet, subset or full) | **NO-GO** | L4 "forbidden to re-host or re-share"; L3 §2(b)(ix), App.1 §8; L2 "in whole or in part" |
| Public release of CV-derived Roman-Urdu annotations only | **CONDITIONAL — default NO-GO for v1.0; requires written permission** | Ambiguous: App.1 §10 contemplates derivative datasets vs App.1 §8 / L4 no-redistribution |
| Publish derived CV subset (audio + labels) on MDC | **POSSIBLE v1.1** (needs upload approval + review) | MDC Curators precedent |
| Use third-party HF CV mirrors | **NO-GO** | Unofficial, stale, contradicts exclusivity terms |
| Count CV hours toward v1.0 *released* core (135–150 h) | **NO** under default plan | CV rows cannot be in the public audio package |
| Count CV hours toward internal training/ablation | **YES**, capped 45–55 h | `ingest_plan.md` |

---

## 7. Recommended path for WP-CV (concrete)

1. **Now (no permission needed):** create MDC account, accept terms, download v28.0 to Colab, run the ingest/QC/label pipeline in `ingest_plan.md` **inside `/content` only**; produce silver Roman-Urdu labels and train/eval models. Do not upload CV audio anywhere.
2. **In parallel (one email, no cost):** send the permission request in §4.2(1) to `commonvoice@mozilla.org` and `mozilladatacollective@mozillafoundation.org` (and `support@mozilladatacollective.com`). Save the reply verbatim in `dataset_build/sources/common_voice_ur/` (no secrets).
3. **v1.0 release:** exclude CV audio and CV-derived rows from the public Parquet/FLAC release. Report CV separately in the datasheet as "auxiliary training-only source (not redistributed), 45–55 h, CC0-1.0 via MDC; see MDC dataset `cmxnw61t500ct07o06hxm91cr`". Adjust the 135–150 h target accordingly (do not pad with CV hours).
4. **If written permission arrives:** add the annotations-only overlay (no audio) as a separate "companion overlay" artifact with machine-generated disclosure and MDC pointer, or (if Mozilla prefers) publish the derived subset on MDC as its own dataset.
5. **If no reply / refusal:** keep CV train-only; optionally release clip-ID lists + split assignments + scripts so third parties with their own MDC access can reproduce the CV-derived slice.
6. **Housekeeping:** record access date, terms snapshot, checksum, and the permission correspondence in `access_log.json` / this folder; delete Colab/Drive copies when done or if the MDC account is terminated.

---

## 8. Sources (all accessed 2026-12-20)

- CC0 1.0 deed & legal code: https://creativecommons.org/publicdomain/zero/1.0/ · https://creativecommons.org/publicdomain/zero/1.0/legalcode.en
- Common Voice Legal Terms (eff. 2025-10-31): https://commonvoice.mozilla.org/terms
- CV docs — Datasets: https://common-voice.github.io/common-voice-docs/en/datasets/
- CV docs — Your data and the dataset (CC0): https://common-voice.github.io/common-voice-docs/en/datasets/data-rights/
- MDC Data Consumer Terms of Use (updated 2026-10-28) incl. Appendix 1: https://mozilladatacollective.com/terms/consumers
- MDC Data Provider Terms (for reference): https://mozilladatacollective.com/terms/providers
- MDC Data Licence Agreement 1.0 (MDC-commissioned datasets; not CV): https://community.mozilladatacollective.com/mdc-data-licence-agreement-1-0/
- MDC v28.0 Urdu dataset page (datasheet, Restrictions, Forbidden Usage): https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr
- MDC API dataset JSON / Croissant: https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr · https://mozilladatacollective.com/api/datasets/cmxnw61t500ct07o06hxm91cr/metadata
- MDC FAQ — re-host/share CV: https://community.mozilladatacollective.com/faq-why-cant-i-re-host-or-share-common-voice-datasets-that-i-download-from-mdc/
- MDC FAQ — main points of MDC ToU: https://community.mozilladatacollective.com/faq-what-are-the-main-points-of-the-mdc-terms-of-use/
- MDC FAQ — CV from other platforms (GitHub/HF): https://community.mozilladatacollective.com/faq-can-i-get-the-common-voice-or-other-mdc-datasets-from-other-platforms-like-github-or-hugging-face/
- MDC FAQ — public API: https://community.mozilladatacollective.com/faq-what-is-the-mdc-public-api/
- MDC Curators org (derived CV subsets): https://mozilladatacollective.com/organization/cmm3fmi6i00icnt07jsxlpf5p
- MDC Curators example — South Asian English (CV 26.0 derived): https://mozilladatacollective.com/datasets/cmrt70sar001umm07jwxzhw89
- MDC Curators example — British English (CV 26.0 derived; pipe-delimited accents): https://mozilladatacollective.com/datasets/cmrt6zrob000zmm07yqwjlpwi
- CV v28 release blog (vote-counting fix): https://community.mozilladatacollective.com/common-voice-v28/
- CV Scripted Speech CHANGELOG: https://github.com/common-voice/cv-dataset/blob/main/datasets/scripted-speech/CHANGELOG.md
- MDC API docs (terms must be accepted in web UI): https://mozilladatacollective.com/api-reference/docs
- MDC SDK docs (upload requires approved access): https://mozilla-data-collective.github.io/datacollective-python/
