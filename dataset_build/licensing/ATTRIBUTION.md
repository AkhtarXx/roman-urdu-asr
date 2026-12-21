# ATTRIBUTION.md — Ready-to-use attribution lines and license summary

Project: **Pakistani Roman-Urdu ASR Dataset v1.0** (WP-LIC)
Verification date: **2026-12-20** (all facts fetched live; see `source_registry.json` and `snapshots/`).

> **STATUS BANNER — read before using anything below.**
> Public release of the v1.0 core (UrduSpeech US-CS / US-Std / US-EngPk + Azizkhan22 re-transcription) is **ON HOLD**.
> The ASLP-lab UrduSpeech Hugging Face README says CC-BY-4.0, but the same authors' newer Mozilla Data Collective listing for the same 156-hour corpus is **CC-BY-NC-4.0** with a **no-redistribution** clause and a non-commercial fair-dealing rationale for the broadcast audio. See `blockers.md` B-01.
> Common Voice is CC0 for computational use but MDC terms forbid re-hosting/re-sharing; redistribution of a derived dataset containing CV audio is **unresolved** (`blockers.md` B-02).
> Only **FLEURS ur_pk** is currently clean for a CC-BY-4.0 public release. The attribution lines below are ready to paste **once each source is cleared** (or for internal provenance files now).

---

## 1. Copy-paste NOTICE block (for the dataset card / NOTICE file)

Use only the lines for sources actually present in a release. Do not include lines for blocked sources unless they are cleared in writing.

```text
Roman-Urdu ASR Dataset v1.0 — Attribution and License Notice
============================================================

New material created by this project (Roman-Urdu annotations, corrections, confidence
metadata, speaker/content components, splits and packaging) is released under the
Creative Commons Attribution 4.0 International license (CC-BY-4.0),
https://creativecommons.org/licenses/by/4.0/ — to the extent permitted by the upstream
source licenses below. Upstream audio and original transcripts remain the property of
their respective authors and are redistributed only where their licenses permit it.

[INCLUDED WHEN CLEARED] FLEURS (ur_pk)
  FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech.
  Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia,
  Jason Riesa, Clara Rivera, Ankur Bapna. arXiv:2205.12446 (2022).
  Dataset: google/fleurs, config ur_pk, Hugging Face revision
  70bb2e84b976b7e960aa89f1c648e09c59f894dd. License: CC-BY-4.0.
  Changes: 16 kHz mono conversion/QC, segmentation <= 28 s, and new Roman-Urdu
  transcriptions (machine-generated candidates + consensus verification).

[ON HOLD — DO NOT SHIP WITHOUT WRITTEN UPSTREAM CLARIFICATION] UrduSpeech
  UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic
  Annotations. Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie.
  arXiv:2605.17846 (2026). Hugging Face: ASLP-lab/UrduSpeech, revision
  16dd380cfd9049a3db7f06a98e878086916bf833. Mozilla Data Collective: dataset
  cmvl58msc01v807o52scz27un (CC-BY-NC-4.0). See blockers.md B-01.

[ON HOLD — DO NOT SHIP WITHOUT WRITTEN UPSTREAM CLARIFICATION] Azizkhan22 re-transcription
  Audio and original Urdu-script transcripts: UrduSpeech (see above).
  Roman-Urdu transcripts, corrections and selection: "Roman-Urdu / English
  code-switched speech (UrduSpeech, re-transcribed)", Azizkhan22/roman-urdu-cs-asr,
  Hugging Face revision bf56492c325c716a5d0adf4aedc7def1433a3c3a, CC-BY-4.0.

[PHASE 2 — NOT CLEARED FOR REDISTRIBUTION] Mozilla Common Voice
  Mozilla Common Voice — Common Voice Scripted Speech 28.0 - Urdu
  (cv-corpus-28.0-2026-12-04). Mozilla Foundation. License: CC0-1.0. Obtained via
  Mozilla Data Collective, dataset ID cmxnw61t500ct07o06hxm91cr.
  Citation: R. Ardila, M. Branson, K. Davis, M. Henretty, M. Kohler, J. Meyer,
  R. Morais, L. Saunders, F. M. Tyers, G. Weber, "Common Voice: A Massively-Multilingual
  Speech Corpus", LREC 2020. See blockers.md B-02.

[OPTIONAL OOD EVAL ONLY] IndicVoices
  IndicVoices: Towards building an Inclusive Multilingual Speech Dataset for Indian
  Languages. Tahir Javed et al. Findings of ACL 2024.
  AI4Bharat/IndicVoices, Hugging Face revision c96f9088f138cf89d419da7e8e643e1f05c00a87.
  License: CC-BY-4.0 (gated; access accepted via Hugging Face).

Tools and models used for annotation / QC (not training data):
  - zaltahir/qwen3.5-0.8b-urdu-romanizer (Apache-2.0), fine-tuned from
    Qwen/Qwen3.5-0.8B (Apache-2.0), Hugging Face revision
    dfeb24222b09d1b8b09e6c4515c3796e63e5715a. Source corpus: Mehreen Alam and
    Sibt ul Hussain, "Roman-Urdu-Parl: Roman-Urdu and Urdu Parallel Corpus for Urdu
    Language Understanding", ACM TALLIP 21(1), 2022, DOI 10.1145/3464424.
  - Qwen3.5 / Qwen3 / Qwen2.5 (Apache-2.0 checkpoints only; see notes/model_licenses.md),
    Qwen3-ASR-1.7B / Qwen3-ASR-0.6B / Qwen3-ForcedAligner-0.6B (Apache-2.0),
    OpenAI Whisper large-v3 (Apache-2.0 per model card) / large-v3-turbo (MIT per
    model card) / medium / small (Apache-2.0 per model card).
  - [If used] Llama 3.2 / 3.1 (Llama Community License, gated) — "Built with Llama."

Full license texts: licensing/licenses/ (see licenses/manifest.json).
License status and evidence: licensing/source_registry.json, licensing/snapshots/.
```

---

## 2. Per-source attribution lines (one line each, ready to paste into per-clip `license_attribution`)

| Source | Verdict | Attribution line |
|---|---|---|
| Azizkhan22/roman-urdu-cs-asr | **conditional** (upstream hold) | `Audio and original Urdu-script transcripts: UrduSpeech (Haq et al., arXiv:2605.17846, 2026). Roman-Urdu transcripts/corrections/selection: Azizkhan22/roman-urdu-cs-asr, HF rev bf56492c325c716a5d0adf4aedc7def1433a3c3a, CC-BY-4.0.` |
| ASLP-lab/UrduSpeech (US-CS, US-Std, US-EngPk, US-benchmark) | **blocked** | `UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations. Haq, Zhu, Hu, He, Xie. arXiv:2605.17846 (2026). HF: ASLP-lab/UrduSpeech rev 16dd380cfd9049a3db7f06a98e878086916bf833. MDC: cmvl58msc01v807o52scz27un (CC-BY-NC-4.0).` |
| google/fleurs (`ur_pk`) | **allowed** | `FLEURS (Conneau et al., arXiv:2205.12446, 2022), google/fleurs config ur_pk, HF rev 70bb2e84b976b7e960aa89f1c648e09c59f894dd, CC-BY-4.0.` |
| Mozilla Common Voice Urdu (v28) | **conditional** (no redistribution clearance) | `Mozilla Common Voice — Common Voice Scripted Speech 28.0 - Urdu (cv-corpus-28.0-2026-12-04), Mozilla Foundation, CC0-1.0, via Mozilla Data Collective dataset cmxnw61t500ct07o06hxm91cr. Ardila et al., LREC 2020.` |
| ai4bharat/IndicVoices | **conditional** (OOD eval only) | `IndicVoices (Javed et al., Findings of ACL 2024), AI4Bharat/IndicVoices, HF rev c96f9088f138cf89d419da7e8e643e1f05c00a87, CC-BY-4.0.` |
| urdu-asr/csalt-voice | **blocked** (no license) | Not used. No attribution line for use. (Paper: "WER We Stand: Benchmarking Urdu ASR Models", COLING 2025, https://aclanthology.org/2025.coling-main.397/.) |
| shunyalabs/urdu-speech-dataset | **blocked** (no license) | Not used. |
| zaltahir/qwen3.5-0.8b-urdu-romanizer | **allowed** (tool) | `Romanizer: zaltahir/qwen3.5-0.8b-urdu-romanizer (Apache-2.0), HF rev dfeb24222b09d1b8b09e6c4515c3796e63e5715a, fine-tuned from Qwen/Qwen3.5-0.8B (Apache-2.0), HF rev 2fc06364715b967f1860aea9cf38778875588b17, on zaltahir/roman-urdu-parl-clean; source corpus Roman-Urdu-Parl (Alam & Hussain, ACM TALLIP 21(1), 2022).` |

### BibTeX entries

```bibtex
@misc{haq2026urduspeech156hoururduspeech,
  title={UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations},
  author={Attia Nafees ul Haq and Zeyu Zhu and Jingbin Hu and ChunJiang He and Lei Xie},
  year={2026}, eprint={2605.17846}, archivePrefix={arXiv}, primaryClass={eess.AS},
  url={https://arxiv.org/abs/2605.17846}
}

@article{fleurs2022arxiv,
  title={FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech},
  author={Conneau, Alexis and Ma, Min and Khanuja, Simran and Zhang, Yu and Axelrod, Vera and Dalmia, Siddharth and Riesa, Jason and Rivera, Clara and Bapna, Ankur},
  journal={arXiv preprint arXiv:2205.12446}, url={https://arxiv.org/abs/2205.12446}, year={2022}
}

@inproceedings{javed2024indicvoices,
  author={Tahir Javed and Janki Nawale and Eldho Ittan George and Sakshi Joshi and Kaushal Santosh Bhogale and Deovrat Mehendale and Ishvinder Virender Sethi and Aparna Ananthanarayanan and Hafsah Faquih and Pratiti Palit and Sneha Ravishankar and Saranya Sukumaran and Tripura Panchagnula and Sunjay Murali and Kunal Sharad Gandhi and Ambujavalli R and Manickam K. M and C. Venkata Vaijayanthi and Krishnan Srinivasa Raghavan Karunganni and Pratyush Kumar and Mitesh M. Khapra},
  title={IndicVoices: Towards building an Inclusive Multilingual Speech Dataset for Indian Languages},
  booktitle={{ACL} (Findings)}, pages={10740--10782}, publisher={Association for Computational Linguistics}, year={2024}
}

@article{alam2022roman,
  title={Roman-urdu-parl: Roman-urdu and urdu parallel corpus for urdu language understanding},
  author={Alam, Mehreen and Hussain, Sibt Ul},
  journal={Transactions on Asian and Low-Resource Language Information Processing},
  volume={21}, number={1}, pages={1--20}, year={2022}, publisher={ACM New York, NY},
  doi={10.1145/3464424}
}

@article{radford2022whisper,
  title={Robust Speech Recognition via Large-Scale Weak Supervision},
  author={Radford, Alec and Kim, Jong Wook and Xu, Tao and Brockman, Greg and McLeavey, Christine and Sutskever, Ilya},
  journal={arXiv preprint arXiv:2212.04356}, year={2022}
}
```

---

## 3. Model / tool attribution lines

| Model | License (verified 2026-12-20) | HF revision | Ready-to-use line |
|---|---|---|---|
| Qwen/Qwen3.5-0.8B | Apache-2.0 (LICENSE file verified) | `2fc06364715b967f1860aea9cf38778875588b17` | `Qwen3.5-0.8B © Alibaba Cloud, Apache-2.0.` |
| Qwen/Qwen3.5-{2B,4B,9B,27B,35B-A3B,122B-A10B,397B-A17B} | Apache-2.0 | see registry | `Qwen3.5 © Alibaba Cloud, Apache-2.0.` |
| Qwen/Qwen3-1.7B, Qwen3-4B | Apache-2.0 (1.7B LICENSE file verified) | see registry | `Qwen3 © Alibaba Cloud, Apache-2.0.` |
| Qwen/Qwen2.5-1.5B-Instruct, Qwen2.5-7B-Instruct | Apache-2.0 | see registry | `Qwen2.5 © Alibaba Cloud, Apache-2.0.` |
| Qwen/Qwen2.5-3B-Instruct | **Qwen Research License — non-commercial only** | `aa8e72537993ba99e69dfaafa59ed015b17504d1` | `Qwen2.5-3B-Instruct © Alibaba Cloud, Qwen Research License Agreement (non-commercial).` |
| Qwen/Qwen3-ASR-1.7B, 0.6B; Qwen3-ForcedAligner-0.6B | Apache-2.0 (README YAML; no LICENSE file in repo) | see registry | `Qwen3-ASR / Qwen3-ForcedAligner © Alibaba Cloud, Apache-2.0. Qwen3-ASR Technical Report, arXiv:2601.21337.` |
| meta-llama/Llama-3.2-1B-Instruct, 3B-Instruct | Llama 3.2 Community License (gated manual) | see registry | `Llama 3.2 © Meta Platforms, Inc. Licensed under the Llama 3.2 Community License. Built with Llama.` |
| meta-llama/Llama-3.1-8B-Instruct | Llama 3.1 Community License (gated manual) | see registry | `Llama 3.1 © Meta Platforms, Inc. Licensed under the Llama 3.1 Community License. Built with Llama.` |
| openai/whisper-large-v3 | Apache-2.0 per HF card (no LICENSE file in repo) | `06f233fe06e710322aca913c1bc4249a0d71fce1` | `OpenAI Whisper large-v3, Apache-2.0 per model card (Radford et al., arXiv:2212.04356).` |
| openai/whisper-large-v3-turbo | MIT per HF card | `41f01f3fe87f28c78e2fbf8b568835947dd65ed9` | `OpenAI Whisper large-v3-turbo, MIT per model card (Radford et al., arXiv:2212.04356).` |
| openai/whisper-medium, whisper-small | Apache-2.0 per HF card | see registry | `OpenAI Whisper, Apache-2.0 per model card.` |

Apache-2.0 note: if we redistribute a fine-tuned / merged model (e.g. `romanizer-lora-merged`, `qwen3-asr-1.7b-roman-clean`), include the Apache-2.0 text, retain copyright/NOTICE notices, and state changes made.

---

## 4. License texts summary

Full canonical texts are stored in `licenses/` (see `licenses/manifest.json` for URL, byte size, SHA-256).

| License | SPDX | Key obligations | Commercial | Redistribution | Used by |
|---|---|---|---|---|---|
| Creative Commons Attribution 4.0 | `CC-BY-4.0` | Give appropriate credit, link to license, indicate changes; retain copyright/license/disclaimer notices; no extra legal/technical restrictions | Yes | Yes, with attribution | FLEURS, Azizkhan22 (own card), UrduSpeech (HF README only), IndicVoices |
| Creative Commons Attribution-NonCommercial 4.0 | `CC-BY-NC-4.0` | Same as CC-BY-4.0 but **non-commercial only** | **No** | Yes for non-commercial with attribution (further limited by MDC datasheet) | UrduSpeech MDC listing |
| Creative Commons Zero 1.0 | `CC0-1.0` | Public-domain dedication; no attribution legally required; no warranties; privacy/publicity rights unaffected | Yes | Yes (but see MDC platform/datasheet terms for Common Voice) | Common Voice (MDC) |
| Apache License 2.0 | `Apache-2.0` | Include license copy; retain copyright/NOTICE; state changes; patent grant; no trademark grant | Yes | Yes, with notice | Qwen3.5/Qwen3/Qwen2.5 (1.5B, 7B)/Qwen3-ASR/ForcedAligner, zaltahir romanizer, Whisper large-v3/medium/small (per cards) |
| MIT | `MIT` | Include copyright + permission notice | Yes | Yes, with notice | Whisper large-v3-turbo (per card); openai/whisper GitHub code |
| Llama 3.2 / 3.1 Community License | `llama3.2` / `llama3.1` | Gated; copy of agreement; "Built with Llama"; name distributed derivative models "Llama ..."; 700M MAU threshold; Acceptable Use Policy | Yes, under conditions | Yes, under conditions | Meta Llama 3.2 1B/3B, Llama 3.1 8B |
| Qwen Research License Agreement (2024-09-19) | `other` / `qwen-research` | Research/evaluation only; commercial use needs separate Alibaba Cloud license; redistribution requires agreement copy, change notices, attribution | **No** (without separate license) | Non-commercial only, with conditions | Qwen2.5-3B-Instruct only |

### CC-BY-4.0 obligations for our release (checklist)

1. Credit every included source with the lines in §1/§2 (creator names, title, URL, revision, license).
2. Link to the license: https://creativecommons.org/licenses/by/4.0/ and include a copy of the license text.
3. State that changes were made: 16 kHz mono FLAC, clips ≤ 28 s, silence trimming, new Roman-Urdu transcriptions, normalization, dedup, splits.
4. Retain any copyright/attribution notices from upstream (e.g. FLEURS citation).
5. Do **not** add legal terms or technological measures (DRM/TPM) that restrict recipients from exercising CC-BY-4.0 rights on the parts we license.
6. Keep per-clip `source_license`, `source_revision`, `license_attribution` fields populated (BLUEPRINT provenance fields).

### What we can and cannot license

- **Can:** our new Roman-Urdu annotations, corrections, confidence features, speaker/content components, split assignments and packaging — released under CC-BY-4.0 per BLUEPRINT, over sources whose upstream terms permit it.
- **Cannot:** relicense upstream audio or original Urdu-script transcripts under CC-BY-4.0 if the upstream terms are CC-BY-NC-4.0, no-redistribution, or absent (csalt-voice, shunyalabs). CC0 Common Voice audio is copyright-free, but MDC platform/datasheet terms separately restrict re-hosting/re-sharing — unresolved (B-02).
- **Must not:** claim "human-verified" for machine/consensus labels; mark new Roman-Urdu labels as machine-generated where required (MDC Appendix 1 requires machine-generated disclosure for derivative datasets generated using MDC data).
