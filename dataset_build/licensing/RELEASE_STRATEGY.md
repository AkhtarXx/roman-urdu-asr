# RELEASE_STRATEGY.md — Model and dataset release decisions under the UrduSpeech license conflict

Project: Pakistani Roman-Urdu ASR Dataset v1.0 — WP-LIC follow-up
Written: 2026-12-20 (UTC). Facts live-verified 2026-12-20 UTC; revisions and snapshots in `source_registry.json`, `snapshots/`, `licenses/`.
**This is a fact-based licensing analysis, not legal advice.** I am not a lawyer. For any commercial release, have counsel review the exact repo, card and files.

---

## 0. Decision summary

| Deliverable | Decision NOW | Exact license label | Access | Upgrade path |
|---|---|---|---|---|
| **Model A: Qwen3-ASR-1.7B fine-tune** (base Apache-2.0) | Publish **gated** with base-license notices + **non-commercial research-only Additional Use Terms pending ASLP clarification** + data-provenance disclosure | HF YAML `license: other`, `license_name: apache-2.0-with-additional-noncommercial-terms`, `license_link` → `USE_POLICY.md`; include `LICENSE-APACHE-2.0.txt` (base) | gated (manual or auto) | If ASLP confirms CC-BY-4.0 governs with no NC: drop NC addendum, re-release under pure `apache-2.0` |
| **Model B: Whisper large-v3-turbo fine-tune** (base MIT) | Same approach | HF YAML `license: other`, `license_name: mit-with-additional-noncommercial-terms`, `license_link` → `USE_POLICY.md`; include `LICENSE-MIT.txt` (base) | gated | Same as Model A |
| **Dataset 1: FLEURS `ur_pk` subset** (audio + new Roman-Urdu annotations) | **Release NOW**; train+dev (2,376 clips) with new annotations; official test (299 clips) locked as eval benchmark | `license: cc-by-4.0` | public | Add eval-only benchmark file |
| **Dataset 2: annotations-only repo** (no audio) | **Release NOW**; per-file licenses; per-clip pointers to source audio | Repo YAML `license: other`, `license_name: mixed-cc-by-4.0-and-cc-by-nc-4.0`; per-file: Azizkhan annotations `cc-by-4.0`; UrduSpeech US-CS/US-Std/US-EngPk-derived annotations `cc-by-nc-4.0`; scripts `apache-2.0` | public | Merge into full audio release if ASLP clears |
| **Dataset 3: full ~140 h audio dataset** (US-CS, US-Std, US-EngPk, Azizkhan, FLEURS) | **HOLD** — do not publish UrduSpeech/Azizkhan audio yet | Target `cc-by-4.0` **only after** ASLP written confirmation/permission; `cc-by-nc-4.0` research-only **only if** ASLP expressly permits audio redistribution | — | Primary path after ASLP reply |
| **Option (iv): full audio under CC-BY-4.0 now with attribution + risk** | **Do NOT** | — | — | — |
| **Common Voice Urdu** | Not in v1.0; ask Mozilla whether annotations-only (no audio) may be released | Audio: CC0-1.0 under MDC terms; derived annotations: ask Mozilla | MDC account | Fallback clean audio if Mozilla permits |

**One-line answer:** publish **models gated with base-license notices + an explicit non-commercial research-only addendum + full provenance/conflict disclosure**; publish **FLEURS audio + annotations under CC-BY-4.0** and **annotations-only packages (Azizkhan CC-BY-4.0; UrduSpeech-derived CC-BY-NC-4.0; no audio)** now; **hold the full ~140 h audio release** until ASLP-lab answers in writing.

---

## A. Public release of the fine-tuned ASR models

### A.1 Verified facts

| Item | Verified status (2026-12-20) | Source |
|---|---|---|
| Base model A: `Qwen/Qwen3-ASR-1.7B` | Revision `7278e1e70fe206f11671096ffdd38061171dd6e5`, not gated, **Apache-2.0** (README YAML; no LICENSE file in repo tree), `lastModified` 2026-01-30 | https://huggingface.co/Qwen/Qwen3-ASR-1.7B |
| Base model B: `openai/whisper-large-v3-turbo` | Revision `41f01f3fe87f28c78e2fbf8b568835947dd65ed9`, not gated, **MIT** (README YAML), `lastModified` 2024-10-04 | https://huggingface.co/openai/whisper-large-v3-turbo |
| Training data 1: `Azizkhan22/roman-urdu-cs-asr` | Revision `bf56492c325c716a5d0adf4aedc7def1433a3c3a`, **CC-BY-4.0** (YAML `license: cc-by-4.0` + README), 4,596 train + 130 val = 4,726 clips (10.64 h). README: *"The audio and the original Urdu-script transcripts belong to the UrduSpeech authors"*; Roman-Urdu transcripts/corrections/selection are the uploader's work under CC-BY-4.0 | https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr |
| Training data 2: `ASLP-lab/UrduSpeech` US-CS | HF revision `16dd380cfd9049a3db7f06a98e878086916bf833`, `lastModified` 2026-06-04, not gated. **No YAML `license:` field, no HF license tag, no LICENSE file**; only README prose: *"This dataset is released under the Creative Commons Attribution 4.0 International (CC-BY-4.0) license."* README "Data Collection": *"Sources: YouTube and Pakistan Television (PTV) archival content spanning 1980s to present"* | https://huggingface.co/datasets/ASLP-lab/UrduSpeech |
| Same corpus on MDC: `cmvl58msc01v807o52scz27un` | Release date **2026-10-23**, steward "Audio Speech Language Processing lab(ASLP NPU)", POC Lei Xie, **CC-BY-NC-4.0**. Datasheet: *"Non-Commercial Research Only… Commercial deployment, monetization, or integration into paid products is strictly prohibited."* / *"It is forbidden to use this dataset, its paralinguistic metadata, or any derivative models trained directly upon it for commercial products, monetization, or paid services."* / *"Under no circumstances may this corpus be used to train commercial foundation models, power for-profit software products, or support any system intended for commercial monetization."* / *"No Unauthorized Redistribution: Users may not host, re-publish, or redistribute the raw dataset or its subsets to third parties without explicit prior acceptance and written permission from the dataset authors."* | https://mozilladatacollective.com/datasets/cmvl58msc01v807o52scz27un |
| Audio legal basis per MDC datasheet | *"The underlying .wav speech files are sourced from publicly available, official Pakistani television channel broadcasts hosted on YouTube. The dataset creators claim no copyright or intellectual property over these original broadcasts. Audio distribution is conducted strictly under the Fair Dealing exception of Pakistan's Copyright Ordinance, 1962 (Section 57(1)(a)) … solely for non-commercial 'research or private study.'"* | same |
| MDC Terms (Last Updated 2026-10-28) | Licenses are granted by the Data Provider (§1(e)); Appendix 1 is additive; *"Data Consumer may use the Dataset solely for purposes set forth in the Data Consumer License"*; *"Synthetic Dataset and Model Outputs: Data Consumer shall ensure that any synthetic data, derivative datasets, or model outputs generated using the Dataset (a) do not contain personal data, copyrighted material without authorization, harmful or unlawful speech, or other prohibited content, and (b) are clearly disclosed to downstream users as machine-generated."* MDC FAQ: datasheet + license *"are additive. In places where there is a conflict … the more restrictive of the two should be used."* | https://mozilladatacollective.com/terms ; snapshots `mdc_terms_2026-10-28.txt`, `mdc_faq_main_terms.md` |

**Open factual question for the team:** confirm whether the Colab `UrduSpeech/corpus/US-CS` copy was downloaded from **Hugging Face** or from **MDC**. If any copy came from MDC, that downloader accepted MDC's Data Consumer Terms and the MDC datasheet restrictions directly. Record the download source and date in the model card provenance file either way.

### A.2 What the licenses actually say about derivatives and model weights

**CC-BY-4.0** (`licenses/CC-BY-4.0.txt`):
- §2(a)(1)(b): grant to *"produce, reproduce, and Share Adapted Material"* — no NonCommercial restriction.
- §2(a)(5)(b): *"You may not offer or impose any additional or different terms or conditions on, or apply any Effective Technological Measures to, the Licensed Material if doing so restricts exercise of the Licensed Rights by any recipient of the Licensed Material."*
- §3(a): attribution, link to license, indicate modifications, retain notices.
- If CC-BY-4.0 is the controlling license, commercial use and derivatives are permitted with attribution.

**CC-BY-NC-4.0** (`licenses/CC-BY-NC-4.0.txt`):
- §1(a) *Adapted Material*: *"material subject to Copyright and Similar Rights that is derived from or based upon the Licensed Material and in which the Licensed Material is translated, altered, arranged, transformed, or otherwise modified in a manner requiring permission under the Copyright and Similar Rights held by the Licensor."*
- §1(i) *NonCommercial*: *"not primarily intended for or directed towards commercial advantage or monetary compensation."*
- §2(a)(1): grant to *"reproduce and Share the Licensed Material, in whole or in part, for NonCommercial purposes only"* and *"produce, reproduce, and Share Adapted Material for NonCommercial purposes only."*
- §3(a): attribution/link/indicate changes conditions.

**Creative Commons' own guidance on AI training** (not law, but the licensor's stated conservative reading; snapshot `snapshots/cc_using_cc_licensed_works_for_ai_training_excerpt.md`):
- *"If AI training data includes the NonCommercial restriction, then following the NC restriction would require that all stages, from copying the data during training to sharing the trained model, must not be for commercial gain."* (CC, "Using CC-Licensed Works for AI Training", 2025-05-15.)
- CC FAQ: whether a modification is an *adaptation* *"depends primarily on the applicable copyright law"*; for BY-NC material, *"your adapter's license should also contain the NC restriction."*
- CC also stresses that CC licenses apply only when copyright permission is required; training may fall under fair use / TDM exceptions in some jurisdictions, so the analysis is fact- and jurisdiction-specific.

**Is a model weight file "Adapted Material"?** Unsettled. There is no court decision holding that fine-tuned weights are a derivative work of training data; many commentators doubt weights are an adaptation of any single work; CC says it is fact-specific. **However**, the MDC UrduSpeech datasheet does not rely on copyright alone: it explicitly purports to restrict *"any derivative models trained directly upon it"* from commercial use. That is a contractual-style term (binding if the MDC terms apply to the downloader). Even if weights are not "Adapted Material" under copyright, this clause shows the authors' stated position and creates real commercial-use risk.

**Base-model licenses** (`licenses/Apache-2.0.txt`, `licenses/MIT-OpenAI-Whisper.txt`):
- Apache-2.0 §4: when distributing the Work or Derivative Works, give recipients a copy of the License, retain copyright/NOTICE notices, cause modified files to carry prominent change notices; §4(b): *"You may add Your own copyright statement to Your modifications and may provide additional or different license terms and conditions for use, reproduction, or distribution of Your modifications, or for any such Derivative Works as a whole, provided Your use, reproduction, and distribution of the Work otherwise complies with the conditions stated in this License."*
- MIT: include the copyright and permission notice; grants a broad right to use, copy, modify, publish, distribute, sublicense and sell. It has no clause expressly authorizing additional restrictions on the licensed base; rights recipients get in the base model persist.

### A.3 What the Hugging Face listing actually states

- **UrduSpeech HF:** the only license statement is README prose (CC-BY-4.0). There is **no `license:` YAML field**, so HF's API returns **no `license:*` tag** (verified: tags contain no license) and the repo page has no standard license badge; there is **no LICENSE file**. It is not gated. The MDC listing (later, 2026-10-23) is CC-BY-NC-4.0 with the clauses quoted above.
- **Azizkhan22 HF:** clean `license: cc-by-4.0` YAML + README section, not gated, rev `bf56492c…`; it explicitly says the audio and original Urdu-script transcripts belong to the UrduSpeech authors.
- **Our models:** neither HF repo nor the MDC page mentions models fine-tuned on UrduSpeech. The MDC datasheet's "derivative models trained directly upon it" clause is the only model-specific text found.

### A.4 Answers to your two questions

**Q1. Can we publish weights under the base model license (Apache-2.0 / MIT) with a data-provenance disclosure and NC conflict warning?**
**Yes, as far as the base-model license chain goes.** Our fine-tuned weights are a derivative of the base model (Qwen3-ASR-1.7B or Whisper large-v3-turbo), so we must distribute them with the base license text, notices and a statement of changes; Apache-2.0/MIT both permit that. Adding a `DATA_PROVENANCE.md` and an NC-conflict warning is necessary for honesty. **But a warning alone is not a use restriction:** if the model card says `license: apache-2.0` or `mit`, the badge tells downstream users commercial use is permitted, while the MDC listing says commercial use of derivative models is forbidden. That contradiction is the core problem.

**Q2. Should we add a use restriction (non-commercial) or not?**
**Recommended: yes — add an explicit non-commercial research-only condition on our fine-tuned delta (gated repo + `USE_POLICY.md` Additional Use Terms) until ASLP-lab clarifies in writing.** Reasons:
1. MDC datasheet explicitly forbids commercial use of *"any derivative models trained directly upon it"* and of models trained to power commercial products. If those terms apply (or if ASLP confirms them), an unrestricted commercial license from us would contradict the upstream terms.
2. CC's conservative guidance for NC training data says all stages, *"from copying the data during training to sharing the trained model, must not be for commercial gain."* An NC addendum is the closest practical compliance.
3. It makes our release internally consistent: base license notices are preserved, and the additional condition is clearly disclosed and accepted via gating.

**How to implement it cleanly on Hugging Face:**
- Model card YAML: `license: other`, `license_name: apache-2.0-with-additional-noncommercial-terms` (Qwen3-ASR) or `mit-with-additional-noncommercial-terms` (Whisper turbo), `license_link: https://huggingface.co/<repo>/blob/main/USE_POLICY.md`.
- Repo files: `LICENSE-APACHE-2.0.txt` (or `LICENSE-MIT.txt`) with the base license, `USE_POLICY.md` (Additional Use Terms), `DATA_PROVENANCE.md`, `NOTICE`.
- Set the repo **gated** (manual approval preferred; auto with acknowledgment acceptable) so users affirmatively accept the Additional Use Terms.
- In the card, state: base model is Apache-2.0 / MIT; our fine-tuned delta is released under the base license **subject to** the Additional Use Terms (non-commercial research only pending ASLP-lab clarification); commercial use requires written permission from the ASLP-lab authors.
- **If ASLP later confirms in writing that CC-BY-4.0 governs the HF snapshot with no NC restriction and that they have the rights to permit it:** remove the NC addendum and re-release under pure `apache-2.0` / `mit` with the same provenance. **If ASLP confirms CC-BY-NC-4.0 / no commercial use:** keep the NC addendum permanently (or take the weights down if they object to model release).

**Caveats to state in the card and to the team (uncertainty flags):**
- Whether model weights are "Adapted Material" under CC-BY-NC-4.0 is unsettled and jurisdiction-dependent; the MDC "derivative models" clause is contractual and only binds those subject to MDC's terms.
- Our NC addendum may not fully bind a recipient who relies on the base model's Apache-2.0/MIT rights (especially MIT, which has no express clause for additional terms); gating and the `other` license label make our condition explicit, but do not rewrite the base license.
- The largest unresolved risk is not the CC license label but the **third-party broadcast audio**: the ASLP authors say they claim no copyright in the YouTube/PTV broadcasts and rely on non-commercial fair dealing. No license from them can grant commercial rights they do not hold.
- Do **not** claim the models are "commercially usable", "CC-BY-4.0", or "trained only on CC-BY-4.0 data". Do **not** use "CC-BY-4.0" as the model license.

**Alternative if you do not want any NC restriction:** wait for ASLP's written reply before publishing weights (most conservative), or publish under pure base license with only a warning (defensible as to base license, but internally inconsistent with the MDC NC clause; not recommended).

### A.5 Ready-to-use model card wording

**YAML header (Qwen3-ASR-1.7B fine-tune):**
```yaml
license: other
license_name: apache-2.0-with-additional-noncommercial-terms
license_link: https://huggingface.co/<org>/<qwen3-asr-1.7b-roman-urdu>/blob/main/USE_POLICY.md
base_model: Qwen/Qwen3-ASR-1.7B
datasets:
  - Azizkhan22/roman-urdu-cs-asr
  - ASLP-lab/UrduSpeech
language: [ur, en]
pipeline_tag: automatic-speech-recognition
```

**YAML header (Whisper large-v3-turbo fine-tune):**
```yaml
license: other
license_name: mit-with-additional-noncommercial-terms
license_link: https://huggingface.co/<org>/<whisper-large-v3-turbo-roman-urdu>/blob/main/USE_POLICY.md
base_model: openai/whisper-large-v3-turbo
datasets:
  - Azizkhan22/roman-urdu-cs-asr
  - ASLP-lab/UrduSpeech
language: [ur, en]
pipeline_tag: automatic-speech-recognition
```

**Card body (paste at the top, before the description):**
```markdown
> **Upstream data-license status: UNRESOLVED — non-commercial research use only pending clarification.**
> These weights are fine-tuned from [Qwen/Qwen3-ASR-1.7B] (Apache-2.0, revision
> 7278e1e70fe206f11671096ffdd38061171dd6e5) / [openai/whisper-large-v3-turbo] (MIT,
> revision 41f01f3fe87f28c78e2fbf8b568835947dd65ed9).
> Training data includes Azizkhan22/roman-urdu-cs-asr (CC-BY-4.0 per its card, revision
> bf56492c325c716a5d0adf4aedc7def1433a3c3a) and UrduSpeech US-CS
> (ASLP-lab/UrduSpeech, revision 16dd380cfd9049a3db7f06a98e878086916bf833).
> **License conflict:** the UrduSpeech HF README says CC-BY-4.0, but the same authors'
> Mozilla Data Collective listing for the same corpus (dataset cmvl58msc01v807o52scz27un,
> released 2026-10-23) is CC-BY-NC-4.0 and states that commercial use of the corpus and of
> "any derivative models trained directly upon it" is forbidden, and that the audio is
> third-party YouTube/PTV broadcast material used under a non-commercial fair-dealing
> rationale. Azizkhan22's audio is 100% UrduSpeech audio.
> **Until the UrduSpeech authors clarify the governing license in writing, these weights
> are released for non-commercial research use only** (see USE_POLICY.md). We make no
> warranty that commercial use is permitted. Commercial users must obtain written
> permission from the ASLP-lab authors (and comply with the base-model license).

## Base model and license notices
- Base model: Qwen/Qwen3-ASR-1.7B, Apache-2.0 (README YAML; include LICENSE-APACHE-2.0.txt).
  Citation: Qwen3-ASR Technical Report, arXiv:2601.21337.
- Changes: full fine-tune on Roman-Urdu ASR data; new weights, same architecture.
- Base model: openai/whisper-large-v3-turbo, MIT (include LICENSE-MIT.txt).
  Citation: Radford et al., "Robust Speech Recognition via Large-Scale Weak Supervision", arXiv:2212.04356.
- Our fine-tuned delta is released under the base license subject to USE_POLICY.md.

## Training data and provenance
| Source | HF revision | License as stated | Conflict / note |
|---|---|---|---|
| Azizkhan22/roman-urdu-cs-asr | bf56492c325c716a5d0adf4aedc7def1433a3c3a | CC-BY-4.0 (YAML + README) | Audio + source_text from UrduSpeech; inherits upstream conflict |
| ASLP-lab/UrduSpeech US-CS | 16dd380cfd9049a3db7f06a98e878086916bf833 | CC-BY-4.0 (README prose only; no YAML/tag/LICENSE file) | MDC listing cmvl58msc01v807o52scz27un (2026-10-23): CC-BY-NC-4.0, no-redistribution, no commercial derivative models; audio = YouTube/PTV broadcasts under non-commercial fair dealing |
| UrduSpeech MDC listing | cmvl58msc01v807o52scz27un | CC-BY-NC-4.0 | https://mozilladatacollective.com/datasets/cmvl58msc01v807o52scz27un |

Download source of the training copy (HF vs MDC), training dates, and preprocessing scripts:
[link]. No Common Voice, csalt-voice, or shunyalabs data was used.

## Attribution
- UrduSpeech: Haq, Zhu, Hu, He, Xie, "UrduSpeech: A 156-Hour Urdu Speech Corpus with
  12-Dimension Paralinguistic Annotations", arXiv:2605.17846 (2026).
- Azizkhan22/roman-urdu-cs-asr: "Roman-Urdu / English code-switched speech (UrduSpeech,
  re-transcribed)", Hugging Face revision bf56492c325c716a5d0adf4aedc7def1433a3c3a, CC-BY-4.0.
- Qwen3-ASR / Whisper citations and license texts as above.

## Outputs
Model outputs are machine-generated ASR transcriptions and may contain errors. Disclose
outputs as machine-generated where applicable. Do not use for speaker identification,
voice cloning, impersonation, surveillance, or any unlawful purpose.
```

**`USE_POLICY.md` (Additional Use Terms — short version):**
```markdown
# Additional Use Terms (pending upstream clarification)

These terms are added by the model publisher for its fine-tuned contributions and apply
in addition to the base-model license (Apache-2.0 for Qwen3-ASR-1.7B; MIT for
whisper-large-v3-turbo), which remains in force for the base model.

1. Permitted use: non-commercial research and evaluation only, until the UrduSpeech
   authors clarify in writing which license governs the corpus and whether commercial
   use of derivative models is permitted.
2. Commercial use (including paid products/services, commercial model training, or
   monetization) is not permitted without (a) written permission from the ASLP-lab
   authors for the UrduSpeech/Azizkhan training data and (b) compliance with the
   base-model license.
3. Prohibited: speaker re-identification/deanonymization, voice cloning or impersonation
   of speakers in the training data, surveillance, or unlawful/harmful use.
4. Outputs are machine-generated; disclose them as such.
5. No warranty of non-infringement or fitness; provided "as is". The publisher will
   comply with valid takedown or opt-out requests from rights holders or speakers.
6. If the upstream license is clarified as CC-BY-4.0 with permission for commercial use,
   the publisher may re-release the weights under the base license without these
   additional terms.
```

### A.6 Model release risk table

| Risk | Level now | Mitigation |
|---|---|---|
| ASLP/broadcast rights-holder objection or takedown | Medium | Gate repos; NC addendum; no commercial claims; remove "commercial-ready" language; commit to prompt takedown; send clarification email before/at release |
| License inconsistency (base badge says commercial, data terms say NC) | Medium | `license: other` + explicit addendum + `USE_POLICY.md`; explain base vs delta |
| Downstream commercial use of weights | Medium | Gating + NC addendum; residual because base license rights persist; state clearly in card |
| Model outputs reproducing personal data or broadcast content | Low–medium | Report ASR limitations; no verbatim long-form memorization claims; takedown process; disclose outputs as machine-generated |
| Reputational ("license laundering") | Low if disclosed | Full provenance table, conflict quotes, links, revisions, "not legal advice" note |

---

## B. Public release of the curated dataset

### B.1 Source status

| Source | License status | Audio releasable now? | New annotations releasable now? | Label to use |
|---|---|---|---|---|
| **FLEURS `ur_pk`** (rev `70bb2e84b976b7e960aa89f1c648e09c59f894dd`) | CC-BY-4.0 (YAML + README), not gated; train 2,109 / val 267 / test 299 = 2,675 clips | **Yes** (train+dev; test locked as eval) | **Yes** | `cc-by-4.0` |
| **Azizkhan22/roman-urdu-cs-asr** (rev `bf56492c…`) | CC-BY-4.0 for its Roman-Urdu transcripts/corrections/selection; audio + `source_text` from UrduSpeech | **No** (inherits UrduSpeech hold) | **Yes for Azizkhan's own Roman-Urdu text** (no audio, no `source_text`) | `cc-by-4.0` for Azizkhan Roman text + our additions; omit `source_text` (UrduSpeech metadata) |
| **UrduSpeech US-CS / US-Std / US-EngPk** (HF rev `16dd380c…`; MDC `cmvl58msc01v807o52scz27un`) | Disputed: HF README CC-BY-4.0 (no YAML/tag/LICENSE) vs MDC CC-BY-NC-4.0 + no-redistribution + non-commercial derivative models + broadcast-audio fair dealing | **No** | **Conditionally yes, non-commercial**: our new Roman-Urdu annotations under `cc-by-nc-4.0`, no audio, with pointers and machine-generated disclosure; residual risk remains until ASLP replies | `cc-by-nc-4.0` (our annotations); original Urdu-script transcripts only under `cc-by-nc-4.0` with attribution per MDC datasheet §1.1, or omit |
| **Common Voice Urdu v28** (MDC `cmxnw61t500ct07o06hxm91cr`) | CC0-1.0 + MDC terms/datasheet (no re-host/re-share, no mirroring, no speaker re-ID, no voice cloning) | **No** (no written clearance; not in v1.0) | **Ask Mozilla** (see email 2); do not release before reply | If cleared: annotations-only `cc-by-4.0` (or as Mozilla directs) |
| **IndicVoices** | CC-BY-4.0, gated auto, Indian Urdu | OOD eval only | OOD eval only | `cc-by-4.0` (after gate) |
| **csalt-voice, shunyalabs** | No license | **No** | **No** | Excluded |

### B.2 Evaluation of the five options

| Option | What it is | License label | Pros | Cons / risks | Verdict |
|---|---|---|---|---|---|
| **(i) Annotations / manifests / scripts only, no audio** | Per-clip new Roman-Urdu transcripts, confidence, splits, source pointers (dataset, revision, file, clip ID, license); no audio bytes | Per-file: Azizkhan rows `cc-by-4.0`; UrduSpeech-derived rows `cc-by-nc-4.0`; scripts `apache-2.0`; repo `other` / `mixed-cc-by-4.0-and-cc-by-nc-4.0` | Can release now; avoids redistributing broadcast audio; respects NC reading; still useful for reproducible research; users fetch audio from original sources | Does not meet the 140 h audio goal; MDC "no redistribution of raw dataset or subsets" ambiguity (annotations ≠ raw audio, but not zero risk); PII in transcripts must be checked; original Urdu-script transcripts are UrduSpeech metadata (CC-BY-NC-4.0) — include with attribution or omit; must clearly disclose machine-generated labels | **Do now** (part of primary) |
| **(ii) FLEURS-only audio subset** | FLEURS `ur_pk` train (2,109) + val (267) = 2,376 clips with new Roman-Urdu annotations; official test (299) locked | `cc-by-4.0` | Clean, permissive, releasable immediately; demonstrates pipeline; real audio+Roman labels; no upstream conflict | Small (~2.8 h for all 2,675 clips per BLUEPRINT); read speech (Wikipedia), not code-switched conversational; not the target domain | **Do now** (part of primary) |
| **(iii) Wait for written clarification from ASLP** | Send email; hold full audio release; prepare everything else | Target `cc-by-4.0` (if confirmed); else `cc-by-nc-4.0` research-only if audio redistribution permitted | Avoids false license grant; preserves the 140 h path if ASLP confirms CC-BY-4.0 | Delay; no guarantee of reply; ASLP may confirm NC/no-redistribution or not own broadcast rights | **Required gate for full audio** (part of primary) |
| **(iv) Release full dataset on HF under CC-BY-4.0 with attribution + risk** | Publish ~140 h audio+annotations now as CC-BY-4.0 | `cc-by-4.0` | Meets 140 h target immediately | High risk: if MDC CC-BY-NC-4.0/no-redistribution reflects the authors' terms, this is a false license grant; authors admit audio is third-party YouTube/PTV content they don't own; CC-BY-4.0 forbids downstream restrictions; potential takedown, reputational and legal exposure; irreversible downstream commercial use | **Reject** |
| **(v) Other** | (a) Staged release = (i)+(ii)+(iii) [primary]; (b) gated research edition with audio only if ASLP permits research redistribution under custom terms; (c) replace lost audio with Common Voice (if Mozilla permits) or new recordings; (d) release models + annotations only | see below | (a) releases useful artifacts now and keeps the full path open; (c) can recover clean hours | (b) still needs ASLP permission; (c) needs Mozilla written clearance/time; (d) no audio | **(a) primary; (c) fallback** |

### B.3 Recommended primary + fallback

#### PRIMARY (recommended now): staged release

**Step 1 — send both clarification emails today** (Section C). Log sent date and set a 30-day review point (e.g., 2026-01-19).

**Step 2 — release `fleurs-ur-pk-roman-urdu` (HF dataset, public, `license: cc-by-4.0`)** containing:
- `train` (2,109 clips) + `validation` (267 clips) audio (16 kHz mono FLAC, ≤28 s) with original FLEURS Urdu transcript + our new Roman-Urdu transcript, normalized transcript, confidence, QC flags, `source_revision = 70bb2e84b976b7e960aa89f1c648e09c59f894dd`.
- Official `test` split (299 clips): keep locked as the external benchmark. Publish it only as an eval-only split (original FLEURS transcripts + audio; optionally our Roman-Urdu references once frozen); never train on it.
- Attribution: FLEURS (Conneau et al., arXiv:2205.12446) + CC-BY-4.0 + statement of changes.

**Step 3 — release `roman-urdu-asr-annotations` (HF dataset, public, NO audio)** containing:
- `annotations/azizkhan_roman_urdu.jsonl` — Azizkhan22's Roman-Urdu `text` / `text_tagged` + our normalized transcript/confidence/splits. License: **`cc-by-4.0`** (Azizkhan22's grant + our additions). **Omit `source_text`** (UrduSpeech metadata) from this file.
- `annotations/urduspeech_us_cs_roman_urdu.jsonl` (and US-Std, US-EngPk when ready) — our new Roman-Urdu annotations + confidence + splits + per-clip source pointer. License: **`cc-by-nc-4.0`**. Include `original_transcript` (Urdu script) only under `cc-by-nc-4.0` with attribution (MDC datasheet §1.1 permits sharing/adapting metadata for non-commercial purposes), or omit it and keep a pointer + SHA-256 if you want minimum surface.
- `annotations/fleurs_ur_pk_roman_urdu.jsonl` — optional duplicate of the FLEURS annotations under **`cc-by-4.0`** (also in the FLEURS repo).
- `scripts/` — our QC/romanization/verification/split code under **`apache-2.0`** (separate from data licenses).
- `manifest.jsonl` with per-clip: `clip_id, source_dataset, source_revision, source_file, source_split, source_clip_id, source_license, license_attribution, original_script, romanized_transcript, normalized_transcript, label_tier, human_verified, confidence, speaker_id, content_component_id, split, domain, english_ratio, qc_flags`; **no audio**, **no `audio_sha256` of unreleased files** (optional: hash of source file for provenance).
- Repo YAML: `license: other`, `license_name: mixed-cc-by-4.0-and-cc-by-nc-4.0`, `license_link` to the card; per-file license table in the card.
- Alternative if you prefer single-license repos: split into `azizkhan-roman-urdu-annotations` (`cc-by-4.0`) and `urduspeech-roman-urdu-annotations` (`cc-by-nc-4.0`). Do not put CC-BY-4.0 Azizkhan text under an NC-only label if you can avoid it.

**Step 4 — HOLD `roman-urdu-asr-v1` (full ~140 h audio)** until ASLP replies in writing:
- If ASLP confirms **CC-BY-4.0** governs the HF snapshot (and the MDC listing is not intended to supersede it, or they grant permission for derived audio redistribution and confirm rights): release the full audio dataset under **`cc-by-4.0`** with attribution to FLEURS + UrduSpeech + Azizkhan, statement of changes, and the written clarification saved in `licensing/snapshots/`.
- If ASLP confirms **CC-BY-NC-4.0 + no-redistribution**: do **not** release the UrduSpeech/Azizkhan audio. Keep annotations-only (CC-BY-NC-4.0) + FLEURS audio (CC-BY-4.0). Only release audio if they give explicit written permission for research redistribution, and then under **`cc-by-nc-4.0`** with a custom no-redistribution/no-commercial/no-re-ID addendum, gated, research-only.
- If ASLP confirms **CC-BY-4.0 only for non-commercial use** or gives no permission for audio: same as above; full audio stays internal.

#### FALLBACK (if ASLP confirms NC/no-redistribution, or no reply by the 30-day review point)

- **Keep public:** `fleurs-ur-pk-roman-urdu` (`cc-by-4.0`, train+dev audio; test locked) and `roman-urdu-asr-annotations` (no audio; Azizkhan rows `cc-by-4.0`, UrduSpeech-derived rows `cc-by-nc-4.0`).
- **Do not release** UrduSpeech/Azizkhan audio.
- **Pursue Common Voice written clearance** (email 2). If Mozilla permits annotations-only: add `commonvoice_ur_roman_urdu.jsonl` under the license Mozilla approves (target `cc-by-4.0` for our annotations; no audio). If Mozilla permits derived audio: add CV Urdu (74.68 h validated) under CC0-1.0 / whatever Mozilla specifies, with required attribution/disclosure. If not: no CV.
- **Grow clean audio only from clean sources:** FLEURS + (if permitted) CV + new recordings with documented consent; or other permissively licensed Pakistani speech sources vetted by WP-LIC.
- **Models:** keep the NC addendum; if ASLP confirms NC, models remain non-commercial research only.

### B.4 Dataset-card wording templates

#### B.4.1 `fleurs-ur-pk-roman-urdu` (public, CC-BY-4.0)

```yaml
license: cc-by-4.0
language: [ur, en]
task_categories: [automatic-speech-recognition]
pretty_name: FLEURS ur_pk with Roman-Urdu annotations
source_datasets: [google/fleurs]
```

```markdown
# FLEURS ur_pk with Roman-Urdu annotations

Audio: FLEURS config ur_pk (google/fleurs, revision 70bb2e84b976b7e960aa89f1c648e09c59f894dd).
New: Roman-Urdu transcripts (machine-generated candidates + consensus verification),
normalized transcripts, confidence features, QC flags and splits.

## License
- Upstream audio and original Urdu-script transcripts: CC-BY-4.0 (FLEURS).
- New Roman-Urdu annotations, confidence metadata and splits: CC-BY-4.0.
- Full license text: https://creativecommons.org/licenses/by/4.0/ (copy in LICENSE-CC-BY-4.0.txt).

## Attribution
FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech.
Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia,
Jason Riesa, Clara Rivera, Ankur Bapna. arXiv:2205.12446 (2022).
Dataset: google/fleurs, config ur_pk, revision 70bb2e84b976b7e960aa89f1c648e09c59f894dd, CC-BY-4.0.

## Changes made
16 kHz mono FLAC conversion, silence trimming, segmentation to <= 28 s, new Roman-Urdu
transcriptions, normalization, confidence scoring, and split assignment. Official FLEURS
test split is held out as an evaluation benchmark and was not used for training.

## Label provenance
Roman-Urdu labels are machine-generated (multi-model candidates) and consensus-verified;
they are not original human ground truth. `label_tier` and `human_verified` record the
verification level per clip.
```

#### B.4.2 `roman-urdu-asr-annotations` (public, NO audio, mixed per-file licenses)

```yaml
license: other
license_name: mixed-cc-by-4.0-and-cc-by-nc-4.0
license_link: https://huggingface.co/<org>/roman-urdu-asr-annotations/blob/main/README.md
language: [ur, en]
task_categories: [automatic-speech-recognition]
```

```markdown
# Roman-Urdu ASR annotations (no audio) — Azizkhan22 + UrduSpeech + FLEURS

This repository contains **new Roman-Urdu annotations, normalized transcripts,
confidence features, splits and source pointers only. It contains NO audio.**
To obtain the audio, download each source from its original location under its own terms
(links and revisions below).

## Files and licenses (per file)
| File | Content | License |
|---|---|---|
| annotations/azizkhan_roman_urdu.jsonl | Roman-Urdu text from Azizkhan22/roman-urdu-cs-asr (rev bf56492c325c716a5d0adf4aedc7def1433a3c3a) + our normalized/confidence/split fields; no `source_text` | CC-BY-4.0 |
| annotations/urduspeech_us_cs_roman_urdu.jsonl | New Roman-Urdu annotations of ASLP-lab/UrduSpeech US-CS (HF rev 16dd380cfd9049a3db7f06a98e878086916bf833) + confidence/splits | CC-BY-NC-4.0 |
| annotations/urduspeech_us_std_roman_urdu.jsonl | same, US-Std | CC-BY-NC-4.0 |
| annotations/urduspeech_us_engpk_roman_urdu.jsonl | same, US-EngPk (if included) | CC-BY-NC-4.0 |
| annotations/fleurs_ur_pk_roman_urdu.jsonl | FLEURS ur_pk annotations (also in the FLEURS repo) | CC-BY-4.0 |
| scripts/ | QC, romanization, verification and split scripts | Apache-2.0 |

## Why the mixed license (upstream conflict — read before use)
- ASLP-lab/UrduSpeech HF README (rev 16dd380c..., last modified 2026-06-04) says CC-BY-4.0
  in prose only; the repo has no license field and no LICENSE file.
- The same authors' Mozilla Data Collective listing for the same 156-hour corpus
  (cmvl58msc01v807o52scz27un, released 2026-10-23) is CC-BY-NC-4.0 and states that
  commercial use and re-hosting/redistribution of the raw dataset or its subsets require
  written permission, and that the audio is third-party YouTube/PTV broadcast material
  used under a non-commercial fair-dealing rationale.
- Until the authors clarify in writing, we license our UrduSpeech-derived annotations
  under CC-BY-NC-4.0 (the more restrictive reading) and do not redistribute the audio.
- Azizkhan22's own Roman-Urdu transcripts are CC-BY-4.0 per its dataset card. Its audio
  and `source_text` come from UrduSpeech; we omit `source_text` and audio here.

## What is NOT in this repository
- No audio files.
- No Common Voice data (MDC terms forbid re-hosting/re-sharing; under clarification).
- No csalt-voice or shunyalabs data (no license).
- No original Urdu-script transcripts from UrduSpeech in the CC-BY-4.0 file.

## Labels are machine-generated + consensus-verified
Roman-Urdu transcripts are machine-generated (multiple candidate models) and
consensus-verified, not human-transcribed, except where `label_tier` is G or H and
`human_verified` is true. Disclose machine-generated annotations where applicable.

## How to obtain the audio (not included)
- Azizkhan22/roman-urdu-cs-asr: https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr (rev bf56492c...)
- ASLP-lab/UrduSpeech: https://huggingface.co/datasets/ASLP-lab/UrduSpeech (rev 16dd380c...); MDC listing: https://mozilladatacollective.com/datasets/cmvl58msc01v807o52scz27un
- FLEURS: https://huggingface.co/datasets/google/fleurs (rev 70bb2e84...), config ur_pk

## Attribution
- UrduSpeech: Haq, Zhu, Hu, He, Xie, arXiv:2605.17846 (2026).
- Azizkhan22/roman-urdu-cs-asr (rev bf56492c325c716a5d0adf4aedc7def1433a3c3a), CC-BY-4.0.
- FLEURS: Conneau et al., arXiv:2205.12446 (2022), CC-BY-4.0.

## Takedown / corrections
Contact: [email]. We will honor valid takedown or opt-out requests from rights holders
or speakers and correct or remove affected rows.
```

#### B.4.3 Full-audio release card (use ONLY after ASLP written confirmation of CC-BY-4.0/permission)

```yaml
license: cc-by-4.0
language: [ur, en]
task_categories: [automatic-speech-recognition]
```

```markdown
# Roman-Urdu ASR Dataset v1.0

## License
- New Roman-Urdu annotations, corrections, confidence metadata, speaker/content
  components, splits and packaging: CC-BY-4.0.
- Upstream audio and original transcripts: FLEURS ur_pk CC-BY-4.0; UrduSpeech
  (US-CS, US-Std, US-EngPk) CC-BY-4.0 per [written confirmation dated YYYY-MM-DD,
  filed in licensing/snapshots/]; Azizkhan22 Roman-Urdu annotations CC-BY-4.0.
- License texts: LICENSE-CC-BY-4.0.txt and upstream license copies in licenses/.

## Attribution
[FLEURS citation; UrduSpeech citation; Azizkhan22 citation; per-clip license_attribution]

## Changes made
16 kHz mono FLAC, <= 28 s clips, silence trimming, new Roman-Urdu transcriptions
(machine-generated candidates + consensus verification), normalization, deduplication,
speaker/content-disjoint splits. Official FLEURS test split is an external benchmark
and was not trained on.

## Provenance
Per-clip: source_dataset, source_revision, source_file, source_split, source_license,
original_transcript, romanized_transcript, label_tier, human_verified, confidence,
audio_sha256, split. See manifest.jsonl.
```

### B.5 What NOT to do

- Do **not** publish the full ~140 h audio under `cc-by-4.0` while B-01 is open (option iv).
- Do **not** include Common Voice audio or derived CV data before Mozilla answers.
- Do **not** include `csalt-voice` or `shunyalabs/urdu-speech-dataset` (no license).
- Do **not** put Azizkhan's CC-BY-4.0 text under an NC-only label without preserving its CC-BY-4.0 status (use per-file licenses).
- Do **not** include UrduSpeech's original Urdu-script transcripts (`source_text` / `original_transcript`) in a file labeled CC-BY-4.0 — they are UrduSpeech metadata (CC-BY-NC-4.0 under MDC §1.1) or omit them.
- Do **not** describe consensus/machine labels as "human-verified"; reserve that for tier H (and G where audited).
- Do **not** call any release "cleared" until written replies are filed under `licensing/snapshots/` and `source_registry.json` is updated.

---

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
