# blockers.md — Unresolved licensing terms, questions, and release holds

Project: **Pakistani Roman-Urdu ASR Dataset v1.0** (WP-LIC)
Last verified: **2026-12-20 UTC**. Evidence and snapshots: `source_registry.json`, `snapshots/`, `notes/`.

## Status at a glance

| ID | Severity | Topic | Affected assets | Status |
|---|---|---|---|---|
| B-01 | **CRITICAL** | UrduSpeech license conflict (HF CC-BY-4.0 vs MDC CC-BY-NC-4.0 + no-redistribution + third-party broadcast audio) | US-CS, US-Std, US-EngPk, US-benchmark; Azizkhan22 (100% derived) | **OPEN — release blocked** |
| B-02 | **HIGH** | Common Voice: can a derived Roman-Urdu dataset be redistributed? | Common Voice Urdu v28 (+40–75 h) | **OPEN — Phase 2 only** |
| B-03 | **HIGH** | Azizkhan22 derivative chain and benchmark-split contamination | Azizkhan22/roman-urdu-cs-asr | **OPEN — follows B-01** |
| B-04 | MEDIUM | IndicVoices gate text not reviewed + Indian-Urdu domain mismatch | ai4bharat/IndicVoices (Urdu) | **OPEN — OOD eval only** |
| B-05 | MEDIUM | No-license datasets | urdu-asr/csalt-voice, shunyalabs/urdu-speech-dataset | **CLOSED for v1.0 — exclude** |
| B-06 | MEDIUM | Qwen2.5-3B-Instruct is non-commercial (Qwen Research License) | candidate romanizer/judge | **RESOLVED — do not use; swap model** |
| B-07 | MEDIUM | Llama gating/license conditions vs ≥3 distinct model families for romanization | candidate romanizer/judge | **OPEN — optional only** |
| B-08 | LOW | zaltahir romanizer provenance chain / no LICENSE file; local merged romanizer provenance | zaltahir model, `romanizer-lora-merged` | **OPEN (minor)** |
| B-09 | LOW | Whisper per-checkpoint license labels differ (Apache-2.0 vs MIT) | Whisper models | **RESOLVED — record per card** |
| B-10 | LOW | FLEURS README prose says "CC-BY" (generic) while YAML says cc-by-4.0 | FLEURS ur_pk | **RESOLVED — YAML cc-by-4.0 governs** |

---

## B-01 (CRITICAL) — UrduSpeech license conflict and third-party broadcast audio

**What we verified (2026-12-20):**

1. **Hugging Face** — `ASLP-lab/UrduSpeech`, revision `16dd380cfd9049a3db7f06a98e878086916bf833` (last modified 2026-06-04), not gated, no YAML `license:` field, no LICENSE file. README section "Licensing": *"This dataset is released under the Creative Commons Attribution 4.0 International (CC-BY-4.0) license."* README "Data Collection": *"Sources: YouTube and Pakistan Television (PTV) archival content spanning 1980s to present"*.
2. **Mozilla Data Collective** — dataset `cmvl58msc01v807o52scz27un` (release date **2026-10-23**, steward *"Audio Speech Language Processing lab(ASLP NPU)"*, point of contact **Lei Xie**, 71.87 GB, same 156 h / 71,792 utterances / 12-dimension metadata / US-Std, US-CS, US-EngPk): **License: CC-BY-NC-4.0**.
   - *"Non-Commercial Research Only: The dataset is released strictly for non-commercial research and academic purposes under the Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0) license. Commercial deployment, monetization, or integration into paid products is strictly prohibited."*
   - *"No Unauthorized Redistribution: Users may not host, re-publish, or redistribute the raw dataset or its subsets to third parties without explicit prior acceptance and written permission from the dataset authors."*
   - *"Commercial Exploitation: It is forbidden to use this dataset, its paralinguistic metadata, or any derivative models trained directly upon it for commercial products, monetization, or paid services."*
   - *"Under no circumstances may this corpus be used to train commercial foundation models, power for-profit software products, or support any system intended for commercial monetization."*
   - *"Redistribution: Re-hosting or secondary distribution of the raw audio outside the authorized research platform is strictly prohibited."*
   - Audio legal basis: *"The underlying .wav speech files are sourced from publicly available, official Pakistani television channel broadcasts hosted on YouTube. The dataset creators claim no copyright or intellectual property over these original broadcasts. Audio distribution is conducted strictly under the Fair Dealing exception of Pakistan's Copyright Ordinance, 1962 (Section 57(1)(a)), which permits the use of copyrighted material solely for non-commercial 'research or private study.'"*
3. **arXiv:2605.17846** (submitted 2026-05-18; paper license CC-BY-4.0 on arXiv): abstract says *"The corpus and code are open-sourced"* — it does not state a dataset license or mention non-commercial terms.

**Why this blocks v1.0:**

- The BLUEPRINT plans a public **CC-BY-4.0** release containing ~135–150 h derived from UrduSpeech (US-CS 75–82 h, US-Std 46–53 h, US-EngPk 0–5.5 h, plus Azizkhan's 10.6 h which is 100% UrduSpeech audio).
- The authors' newer, more specific MDC listing is **CC-BY-NC-4.0** and prohibits redistribution of the raw dataset/subsets and commercial use of derivative models. Even under the HF CC-BY-4.0 reading, the authors themselves say they do not own the broadcast audio and rely on a **non-commercial fair-dealing** exception, so a CC-BY-4.0 grant on the audio is not theirs to give.
- **US-EngPk** adds a non-license open question for WP-ENG: the card describes transcripts as Urdu-script normalized; it is unverified whether US-EngPk transcripts are English orthography or Urdu-script transliteration of English. This affects inclusion (0–5.5 h) but is secondary to B-01.

**Questions to send in writing to the ASLP authors** (via the MDC dataset page contact / HF org `ASLP-lab` / arXiv corresponding author; keep the reply):

1. Which license governs the Hugging Face snapshot `16dd380c…` — CC-BY-4.0 as in the README, or CC-BY-NC-4.0 as on MDC? Was the HF README license statement superseded?
2. Do the authors intend CC-BY-NC-4.0 + no-redistribution to apply to all copies and derivatives, including third-party re-transcriptions (e.g. Azizkhan22/roman-urdu-cs-asr)?
3. Can the authors grant written permission for (a) redistribution of derived clips (≤28 s, 16 kHz FLAC) inside a public research dataset, and/or (b) commercial use? If yes, under what attribution and terms?
4. For the broadcast audio: do the authors hold any license/permission from the YouTube/PTV rights holders, or is the only legal basis the non-commercial fair-dealing exception? (If the latter, no commercial use and no redistribution can be supported.)
5. Are the `benchmark/US-benchmark-*` files under the same terms as `corpus/`?

**Fallback options if no permissive written clarification is obtained:**

- **A (safest for a public CC-BY-4.0 release):** exclude all UrduSpeech-derived audio from the public release. Release only FLEURS ur_pk-derived material (2,675 clips, CC-BY-4.0) plus any new, cleanly licensed collection. This does not meet the 135–150 h target.
- **B (research-only release):** publish only if the authors confirm non-commercial research redistribution is permitted; release under CC-BY-NC-4.0 (not CC-BY-4.0) with audio-redistribution permission in writing, or publish annotations/manifests only (no audio) with download instructions to obtain UrduSpeech directly from the authors. Still not commercial-use safe.
- **C (internal only):** keep the UrduSpeech/Azizkhan-derived dataset internal for non-commercial research, do not publish audio; publish only models? (Model release trained on CC-BY-NC data is also restricted by the MDC datasheet for "derivative models trained directly upon it" — check before releasing `qwen3-asr-1.7b-roman-clean` or any fine-tuned Whisper/Qwen3-ASR weights commercially.)
- **D (new data):** collect or license new audio with documented consent/rights.

**Owner:** project lead / WP-LIC. **Do not** mark v1.0 "cleared" until a written reply is filed under `licensing/snapshots/`.

---

## B-02 (HIGH) — Mozilla Common Voice: can a derived Roman-Urdu dataset be redistributed?

**What we verified (2026-12-20):**

- HF `mozilla-foundation/common_voice_17_0` (rev `11dc88355e899d1bf2df74f01b904a8544a17b33`) is a **stub** (2 files) saying Common Voice datasets are exclusively available through Mozilla Data Collective (MDC) since October 2025.
- MDC **Common Voice Scripted Speech 28.0 - Urdu** (dataset `cmxnw61t500ct07o06hxm91cr`, released 2026-12-14): **CC0-1.0**, 5.80 GB MP3, **251,090 clips / 295.16 h recorded / 74.68 h validated / 509 speakers** (63,530 validated clips; train 6,674 / dev 4,762 / test 4,762).
- Datasheet restrictions: *"Do not use this dataset to clone or imitate any speaker's voice."* / *"It is forbidden to attempt to determine the identity of speakers in the Common Voice datasets. It is forbidden to re-host or re-share this dataset."* / *"By downloading this data you agree to not determine the identity of speakers in the dataset."*
- MDC Data Consumer Terms of Use (last updated **2026-10-28**):
  - §2(b)(ix): no copying/downloading a Dataset or portion *"for the purpose of (A) mirroring, duplicating or reproducing the Dataset in whole or in substantial part, or (B) hosting, storing or making the Dataset available on any platform, server or repository other than the Platform, except as expressly permitted under the applicable Data Consumer License"*.
  - Appendix 1: *"Data Consumer shall not … scrape, mirror, or redistribute the Dataset"*; *"Synthetic Dataset and Model Outputs: Data Consumer shall ensure that any synthetic data, derivative datasets, or model outputs generated using the Dataset (a) do not contain personal data, copyrighted material without authorization, harmful or unlawful speech, or other prohibited content, and (b) are clearly disclosed to downstream users as machine-generated."*
- MDC FAQ:
  - *"CC0 remains the license for computational use, whilst not allowing mirroring the datasets is a platform term."*
  - *"Mirroring, re-hosting, re-distributing, or otherwise re-sharing datasets that you download from Mozilla Data Collective is prohibited beyond the permissions given by the dataset license and its additional restrictions."*
  - Datasheet terms and the license *"are additive. In places where there is a conflict … the more restrictive of the two should be used."*
  - Account termination: must stop using downloaded datasets and delete copies.

**Answer to "can a derived Roman-Urdu dataset be redistributed?" — NOT CLEARLY. Treat as unresolved.**

- CC0-1.0 means the recordings/transcripts are free of copyright restrictions for computational use; we can train on them via an MDC account.
- But the datasheet bans re-hosting/re-sharing "this dataset", and MDC terms ban mirroring/hosting the Dataset or a **substantial part** on another platform. A curated release that includes CV Urdu audio clips (even resampled/trimmed) is arguably a re-share/mirror of a substantial part.
- The Appendix 1 "Synthetic Dataset and Model Outputs" clause suggests derivative datasets are contemplated, but conditions them (no personal data; machine-generated disclosure) and does not explicitly waive the mirroring ban.

**Questions to send Mozilla** (`commonvoice@mozilla.com`, `mozilladatacollective@mozilla.org` per MDC FAQ):

1. May a derived dataset containing Common Voice Urdu audio clips (16 kHz mono FLAC, ≤28 s, with new Roman-Urdu labels) be publicly released under CC-BY-4.0 with attribution and a link to the MDC source?
2. If not, may we publicly release only the derived Roman-Urdu transcripts/labels and metadata (no audio) keyed to Common Voice clip IDs, with users downloading the audio themselves from MDC?
3. Does "clearly disclosed … as machine-generated" apply to LLM/consensus-generated Roman-Urdu annotations, or only to synthetic audio?
4. Does the "no personal data" condition in Appendix 1 prevent including voice recordings (which may be personal data under GDPR) in a derivative dataset? What safeguards do you require?
5. Can we get written permission for a research release, and under what exact wording?

**Interim decision:** follow BLUEPRINT — **Phase 2 only**; do not include CV in v1.0 public release. Internal training use is permitted under CC0 through an MDC account. Record MDC account acceptance and dataset version.

---

## B-03 (HIGH) — Azizkhan22 derivative chain and benchmark-split contamination

- `Azizkhan22/roman-urdu-cs-asr` (rev `bf56492c325c716a5d0adf4aedc7def1433a3c3a`, 2026-12-13) is cleanly declared **CC-BY-4.0** for its own Roman-Urdu transcripts/corrections/selection (4,596 train + 130 validation = 4,726 clips, 10.64 h).
- However its README states: *"The audio and the original Urdu-script transcripts belong to the UrduSpeech authors"*; `source_datasets: [ASLP-lab/UrduSpeech]`. Composition: US-benchmark-CS 1,158 + 130 val; US-CS 2,454; US-Std 492; US-EngPk 492. Therefore it inherits **B-01**.
- **Benchmark contamination:** 1,158 train + 130 validation clips come from UrduSpeech `benchmark/US-benchmark-CS` (the manually corrected benchmark set). If any US-benchmark subset is used as an external evaluation set, Azizkhan train clips leak into it. BLUEPRINT already keeps the official FLEURS test locked and treats Azizkhan val as diagnostic only; add an explicit rule that US-benchmark is not an external test if Azizkhan/US-benchmark-CS train clips are used.
- The Azizkhan validation split is 5 English-heavy speakers (130 clips, 0.43 h), not in train — fine as a diagnostic slice, not as the primary test set (BLUEPRINT already says this).
- **Action:** same written clarification as B-01; if Azizkhan22 author is contacted, ask them to confirm license intent and whether they obtained any separate permission from ASLP authors. Until then: internal research use only, no public audio release.

---

## B-04 (MEDIUM) — IndicVoices: gate text not reviewed, Indian-Urdu domain mismatch

- License verified: **CC-BY-4.0** (HF API `license: cc-by-4.0`; public dataset page "License" section). Gated **auto** (login + agree to share HF information). Unauthenticated raw README is refused; the exact gate conditions were **not reviewed** because WP-LIC did not use the HF token. **Unverified:** whether the gate adds any terms beyond CC-BY-4.0.
- Urdu config: 255,626 train + 3,383 valid rows. Dataset is Indian-language (22 languages of India, 400+ Indian districts, 51K speakers), not Pakistani.
- **Decision:** BLUEPRINT excludes IndicVoices from the core; optional OOD evaluation only. If used for OOD eval, WP-CV/lead must accept the gate while logged in, save the gate text to `licensing/snapshots/`, and attribute per `ATTRIBUTION.md`. Do not label it Pakistani.

---

## B-05 (MEDIUM) — No-license datasets (CLOSED for v1.0: exclude)

- **`urdu-asr/csalt-voice`** (rev `6f0c4fdeea94c77b4b64c4b88d5887e087566a5f`, 471 validation rows): no license tag, no card license, no README prose, no LICENSE file; companion GitHub `sameearif/WER-We-Stand` has no LICENSE file. Companion paper: "WER We Stand: Benchmarking Urdu ASR Models", COLING 2025.
- **`shunyalabs/urdu-speech-dataset`** (rev `2c06031183352b58df03cb2a8249686854e50573`, 15,101 train + 267 validation + 299 test = 15,667 rows): no license tag, no card license, no README prose, no LICENSE file; no provenance or consent statement.
- **Decision:** excluded from v1.0, from any redistribution, and from released benchmarks. If the lead wants either dataset later, obtain a written license from the uploaders first and file it under `licensing/snapshots/`.

---

## B-06 (MEDIUM) — Qwen2.5-3B-Instruct is non-commercial (RESOLVED: do not use)

- `Qwen/Qwen2.5-3B-Instruct` (rev `aa8e72537993ba99e69dfaafa59ed015b17504d1`) is `license: other`, `license_name: qwen-research`. Its LICENSE file is the **Qwen Research License Agreement** (release date 2024-09-19): *"Non-Commercial shall mean for research or evaluation purposes only"*; grant is *"FOR NON-COMMERCIAL PURPOSES ONLY"*; *"If you are commercially using the Materials, you shall request a license from us."*
- **Resolution:** do not use Qwen2.5-3B-Instruct. Use `Qwen/Qwen2.5-1.5B-Instruct` or `Qwen/Qwen2.5-7B-Instruct` (both Apache-2.0) or `Qwen/Qwen3-1.7B` (Apache-2.0) instead. WP-ROM should check `model_manifest.json` for any 3B entry.

---

## B-07 (MEDIUM) — Llama gating/conditions and the ≥3-model-families requirement

- `meta-llama/Llama-3.2-1B-Instruct`, `Llama-3.2-3B-Instruct`, `Llama-3.1-8B-Instruct` are **gated "manual"** (Meta approval) under the Llama 3.2 / 3.1 Community License. Conditions include: provide a copy of the agreement; prominently display **"Built with Llama"**; include **"Llama"** at the beginning of any distributed model name if Llama materials or outputs were used to create/train/fine-tune/improve it; 700M MAU threshold; Acceptable Use Policy.
- BLUEPRINT stage 4 asks for K=4–5 romanization candidates from **≥3 distinct model families**. Qwen3.5, Qwen3, Qwen2.5 and the zaltahir model are all Qwen-derived (one family). With Llama gated and Whisper being ASR-only, the permissive non-Qwen family pool is thin.
- **Open question:** either (a) accept the Llama gate and comply with its conditions (record the gate acceptance and include Llama attribution in NOTICE and in model names if applicable), or (b) identify additional permissively licensed non-Qwen LLMs and have WP-LIC verify their licenses (not covered in this pass). Do not assume a model's license without a live check.

---

## B-08 (LOW) — Romanizer provenance chain and local merged model

- `zaltahir/qwen3.5-0.8b-urdu-romanizer` (rev `dfeb24222b09d1b8b09e6c4515c3796e63e5715a`): card declares **Apache-2.0**; repo has **no LICENSE file** (only README, config, tokenizer, chat template, 1.5 GB safetensors). Base `Qwen/Qwen3.5-0.8B` (rev `2fc06364…`) is Apache-2.0 with a verified LICENSE file.
- Training data: `zaltahir/roman-urdu-parl-clean` (rev `f1f7912d…`, Apache-2.0, 1,620,201 pairs + 1,000 validation) → `Mavkif/Roman-Urdu-Parl-split` (rev `b9ef6706…`, Apache-2.0) → original **Roman-Urdu-Parl** (Alam & Hussain, ACM TALLIP 21(1), 2022, DOI 10.1145/3464424). **Unverified:** the original corpus license from the original authors' distribution; the Apache-2.0 claim is from the third-party re-split. Not a blocker for using the model as a tool, but record it.
- Inventory item `romanizer-lora-merged` (Colab, 1.5 GB, "Qwen3.5-0.8B romanizer, Azizkhan-style"): provenance must be recorded by WP-ROM (base model revision, adapter, training data). If it is a derivative of Qwen3.5-0.8B, it can be released under Apache-2.0 with NOTICE and attribution; if trained on Azizkhan transcripts, that is text data (fine), not audio.
- **Action:** if we redistribute the zaltahir model or a merged derivative, ship the Apache-2.0 text (in `licenses/Apache-2.0.txt`) plus Qwen and zaltahir attribution.

---

## B-09 (LOW) — Whisper per-checkpoint license labels (RESOLVED: record per card)

- `openai/whisper-large-v3` HF card YAML: `license: apache-2.0` (no LICENSE file in repo).
- `openai/whisper-large-v3-turbo` HF card YAML: `license: mit`.
- `openai/whisper-medium` and `whisper-small` HF cards: `license: apache-2.0`.
- `openai/whisper` GitHub repository code: MIT.
- All are permissive. **Resolution:** record the per-checkpoint card license in model manifests and include the corresponding license text and attribution. No blocker.

---

## B-10 (LOW) — FLEURS "CC-BY" prose vs YAML (RESOLVED)

- FLEURS README "Additional Information" says *"All datasets are licensed under the Creative Commons license (CC-BY)"* with a generic link; the card YAML and HF API both say `cc-by-4.0`. **Resolution:** license is CC-BY-4.0. Attribute Conneau et al. (2022) and link to https://creativecommons.org/licenses/by/4.0/.

---

## Release-level decision required

1. **Do not publish the v1.0 core under CC-BY-4.0 while B-01 is open.** A CC-BY-4.0 label on data that is CC-BY-NC-4.0 / no-redistribution upstream would be a false license grant and the single biggest legal risk in the project.
2. The only source currently clean for a public CC-BY-4.0 release is **FLEURS ur_pk** (2,675 clips; official test locked).
3. Recommended sequence:
   - Send the B-01 letter to ASLP authors now; keep training/eval internal (non-commercial) meanwhile.
   - Send the B-02 questions to Mozilla in parallel (CV is the only large CC0 source that could replace lost hours).
   - Keep csalt-voice and shunyalabs out.
   - Have WP-ROM record the exact base/adapter/data provenance of `romanizer-lora-merged` and remove Qwen2.5-3B-Instruct from any candidate list.
   - Prepare two release branches in WP-INT: (i) "cleared-only" (FLEURS + any newly licensed data) and (ii) "UrduSpeech/Azizkhan" held until written permission is filed.
4. Any written replies (permission, clarification, license grant) must be saved verbatim under `licensing/snapshots/` and referenced in `source_registry.json` before the verdicts are changed.
