# Attribution, Licensing, and Modifications Notice

## Pakistani Roman-Urdu ASR Dataset v1.0 (Draft)

> **DRAFT TEMPLATE — placeholders unresolved; not legal advice. PUBLIC RELEASE OF THE v1.0 CORE
> IS ON HOLD.** Prepared 2026-12-20. License snapshots, pinned revisions, and blockers are
> verified by WP-LIC in `dataset_build/licensing/` (`blockers.md`, `ATTRIBUTION.md`,
> `source_registry.json`, `snapshots/`, `licenses/`).
>
> - **B-01 (CRITICAL, OPEN):** the ASLP-lab UrduSpeech Hugging Face README says CC-BY-4.0 (prose
>   only; no YAML license or LICENSE file), but the same authors' newer Mozilla Data Collective
>   listing (`cmvl58msc01v807o52scz27un`, released 2026-10-23) is **CC-BY-NC-4.0** with a
>   **no-redistribution** clause and a non-commercial fair-dealing rationale for third-party
>   YouTube/PTV broadcast audio. Public redistribution/commercial use of UrduSpeech-derived
>   audio is **blocked** until written clarification is filed in `licensing/snapshots/`.
> - **B-03 (HIGH, OPEN):** `Azizkhan22/roman-urdu-cs-asr`'s own Roman-Urdu annotations,
>   corrections, and selection are CC-BY-4.0, but its audio and original Urdu-script transcripts
>   come from UrduSpeech and inherit B-01. It also includes 1,158 train + 130 validation
>   `US-benchmark-CS` clips, so US-benchmark must not be used as an external test while Azizkhan
>   is included.
> - **B-02 (HIGH, OPEN):** Mozilla Common Voice Urdu v28 is CC0-1.0 for computational use, but
>   MDC terms/datasheet forbid re-hosting, mirroring, and re-sharing the dataset (and speaker
>   identification/voice cloning); derived-dataset redistribution is unresolved. **Not in v1.0.**
> - **Only `google/fleurs_ur_pk` (CC-BY-4.0) is currently cleared for public release.** Do not
>   include lines for blocked sources in a public NOTICE unless they are cleared in writing.
>
> This notice does not claim ownership of upstream audio or original transcripts and does not
> imply endorsement by any upstream author or organization.

---

## 1. How to attribute a cleared release (CC-BY-4.0)

The **curation, new Roman-Urdu annotations, confidence metadata, split assignments, and
documentation** of this release are licensed under the **Creative Commons Attribution 4.0
International (CC-BY-4.0)** license: https://creativecommons.org/licenses/by/4.0/, **to the
extent permitted by upstream licenses and only for material that is cleared for release**.

When you use, share, or adapt the release, give appropriate credit, link to the license, and
**indicate changes**. You may not apply legal terms or technological measures that restrict
others from doing anything the license permits. Do not imply endorsement by the dataset
builders or upstream authors.

### 1.1 Attribution notice template — include only cleared sources

```text
Pakistani Roman-Urdu ASR Dataset, version 1.0 ({{RELEASE_DATE}}), curated by
{{CREATOR_ORGANIZATION}}. URL: {{DATASET_URL}}. License: CC-BY-4.0
(https://creativecommons.org/licenses/by/4.0/).

New material created by this project (Roman-Urdu annotations, corrections, confidence metadata,
speaker/audio/content components, splits, and packaging) is released under CC-BY-4.0 to the
extent permitted by the upstream source licenses below. Upstream audio and original transcripts
remain the property of their respective authors and are redistributed only where their licenses
permit it.

[CLEARED] google/fleurs, ur_pk configuration (CC-BY-4.0),
  https://huggingface.co/datasets/google/fleurs, revision 70bb2e84b976b7e960aa89f1c648e09c59f894dd
  Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia,
  Jason Riesa, Clara Rivera, and Ankur Bapna. "FLEURS: Few-shot Learning Evaluation of
  Universal Representations of Speech." arXiv:2205.12446 (2022).
  Changes: 16 kHz mono conversion/QC, segmentation <= 28 s, new Roman-Urdu transcriptions
  (machine-generated candidates + consensus verification). Official test excluded and locked
  as external_test.

[ON HOLD - DO NOT SHIP WITHOUT WRITTEN ASLP CLARIFICATION] ASLP-lab/UrduSpeech
  (US-CS, US-Std, conditional US-EngPk)
  Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, and Lei Xie.
  "UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations."
  arXiv:2605.17846 (2026). Hugging Face: ASLP-lab/UrduSpeech, revision
  16dd380cfd9049a3db7f06a98e878086916bf833 (README prose CC-BY-4.0; no YAML/LICENSE file).
  Mozilla Data Collective: dataset cmvl58msc01v807o52scz27un (CC-BY-NC-4.0 + no-redistribution;
  released 2026-10-23). See licensing/blockers.md B-01.

[ON HOLD - DO NOT SHIP WITHOUT WRITTEN ASLP CLARIFICATION] Azizkhan22 re-transcription
  Audio and original Urdu-script transcripts: UrduSpeech (see above).
  Roman-Urdu transcripts, corrections, and selection: "Roman-Urdu / English code-switched
  speech (UrduSpeech, re-transcribed)", Azizkhan22/roman-urdu-cs-asr, Hugging Face revision
  bf56492c325c716a5d0adf4aedc7def1433a3c3a, CC-BY-4.0 (own annotations only). See B-03.

[EXCLUDED FROM v1.0 - DO NOT SHIP] Mozilla Common Voice Urdu
  Common Voice Scripted Speech 28.0 - Urdu (cv-corpus-28.0-2026-12-04), Mozilla Foundation,
  CC0-1.0, via Mozilla Data Collective dataset cmxnw61t500ct07o06hxm91cr. MDC terms forbid
  re-hosting/re-sharing; see B-02. Credit if ever included: Ardila et al., "Common Voice:
  A Massively-Multilingual Speech Corpus", LREC 2020.

Changes made by this release (for included material): subset selection; audio resampling/
transcoding to 16 kHz mono 16-bit FLAC; silence trimming; chunking or dropping of clips over
28.0 s; new Roman-Urdu transcriptions and N1 canonical normalization for S-tier material;
consensus verification and confidence scoring; cross-source deduplication (including
Azizkhan22/UrduSpeech overlap); whole-component resplitting; addition of provenance, QC, tier,
and split metadata. US-EngPk, if included after clearance, is not romanized (English orthography
path). See Section 3 for details.

No endorsement by Azizkhan22, the ASLP-lab UrduSpeech authors, Google, or Mozilla is implied.
```

The final release should include this notice as `ATTRIBUTION.md`/`NOTICE.md`, together with
`LICENSE` and upstream license snapshots. Use only lines for sources actually present and
cleared in writing.

---

## 2. Upstream sources — credit, URLs, licenses, verdicts, modifications

Verified by WP-LIC on **2026-12-20**; authoritative evidence is in
`dataset_build/licensing/blockers.md`, `source_registry.json`, `snapshots/`, and `licenses/`.
`source_dataset` keys match `spec/schema.json` and `release/manifest_schema.json`.

| `source_dataset` | Credit line | URL and pinned revision | License / verdict (WP-LIC) | Modifications (summary) | Required / recommended citation |
|---|---|---|---|---|---|
| **`Azizkhan22/roman-urdu-cs-asr`** | Roman-Urdu transcripts, corrections, selection: **Azizkhan22**. Audio and original Urdu-script transcripts: **ASLP-lab UrduSpeech authors** (Haq, Zhu, Hu, He, Xie). | https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr — rev `bf56492c325c716a5d0adf4aedc7def1433a3c3a` | Own annotations/corrections/selection: **CC-BY-4.0**. Audio + original transcripts inherit UrduSpeech terms: **ON HOLD — B-01/B-03** (do not ship publicly without written clarification). | Resplit by speaker/content component; sample audit; N1 normalization; chunk/drop >28 s; cross-source dedup with UrduSpeech; no 2x rows; original val diagnostic only (excluded from train/dev/test); upstream flags not mapped to `human_verified=true`; US-benchmark not an external test while included. | Cite Azizkhan22 dataset and Haq et al. (2026), arXiv:2605.17846, for underlying audio and source transcripts. |
| **`UrduSpeech/US-CS`**, **`UrduSpeech/US-Std`**, **`UrduSpeech/US-EngPk`** (and US-benchmark) | **Attia Nafees ul Haq, Zeyu Zhu, Jingbin Hu, ChunJiang He, Lei Xie** (ASLP-lab). Upstream card describes audio from YouTube and Pakistan Television (PTV) archival content. | https://huggingface.co/datasets/ASLP-lab/UrduSpeech — HF rev `16dd380cfd9049a3db7f06a98e878086916bf833`; MDC listing `cmvl58msc01v807o52scz27un` | **CONFLICT — BLOCKED for public redistribution/commercial use (B-01).** HF README prose CC-BY-4.0 (no YAML/LICENSE file) vs newer MDC **CC-BY-NC-4.0 + no-redistribution**; audio = third-party broadcasts under non-commercial fair dealing. | US-CS/US-Std: resume/complete ingest, 16 kHz mono FLAC QC/trim, chunk/drop >28 s, multi-model Roman-Urdu consensus, N1 normalization, dedup, resplit. US-EngPk: transcripts are **English orthography (Latin script), not Urdu-script; do not romanize**; separate `pakistani_english` English-orthography audit; conditional ~4.3–4.7 h or 0 h. | Haq et al. (2026), arXiv:2605.17846 (BibTeX in Section 4). |
| **`google/fleurs_ur_pk`** | **Google / FLEURS authors:** Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia, Jason Riesa, Clara Rivera, Ankur Bapna. | https://huggingface.co/datasets/google/fleurs — rev `70bb2e84b976b7e960aa89f1c648e09c59f894dd` | **CC-BY-4.0 — ALLOWED.** YAML/API `cc-by-4.0` governs (README prose says generic "CC-BY"). **Only source currently cleared for public CC-BY-4.0 release.** | Use `ur_pk` train + validation; romanize, N1 normalize, dedup, resplit; exclude and lock official test as `external_test` (eval-only, not in core totals). | Conneau et al. (2022), arXiv:2205.12446 (BibTeX in Section 4). |
| **`mozilla/common_voice_ur`** (not in v1.0) | **Mozilla Foundation and Common Voice contributors.** | Common Voice Scripted Speech 28.0 – Urdu (`cv-corpus-28.0-2026-12-04`), MDC dataset `cmxnw61t500ct07o06hxm91cr`, released 2026-12-14; https://mozilladatacollective.com/datasets/cmxnw61t500ct07o06hxm91cr | **CC0-1.0 + MDC terms — NOT PERMITTED for public audio re-hosting (B-02).** MDC terms/datasheet forbid re-hosting, mirroring, re-sharing, speaker identification, and voice cloning; derived-dataset redistribution unresolved. | **None in v1.0 (0 h).** Phase 2 only after written Mozilla clearance; no CV audio or CV-derived rows in v1.0. | Suggested credit: Mozilla Common Voice, Urdu, v28.0; cite Ardila et al., LREC 2020. |

### 2.1 Excluded or non-v1.0 sources

- **Mozilla Common Voice Urdu v28:** excluded from v1.0 public release (0 h; B-02). v28 has
  74.68 h validated / 63,530 validated clips / 509 speakers, but MDC terms prohibit re-hosting.
- **IndicVoices Urdu:** not included in v1.0 core (CC-BY-4.0, gated; mostly Indian Urdu, not
  Pakistani Urdu; optional out-of-distribution evaluation only, 0 h).
- **`urdu-asr/csalt-voice`, `shunyalabs/urdu-speech-dataset`:** no license; excluded.
- **Tier P model outputs / self-training pseudo-labels:** excluded from v1.0.
- **FLEURS official test:** excluded from core splits/totals; `external_test` only, locked.
- **Azizkhan22 duplicate 2x rows:** not materialized; oversampling is a training-time option.
- **US-benchmark as external test:** excluded while Azizkhan/US-benchmark-CS clips are included.

---

## 3. Modifications made to upstream material

CC-BY-4.0 requires indicating changes. This release modifies cleared upstream material as
follows (blocked sources are listed for transparency but must not ship until cleared).

### 3.1 Modifications applied across included/cleared sources

- **Selection/subsetting:** only clips passing the license gate, audio QC, transcript QC, and
  consensus/audit acceptance thresholds are included; other upstream clips are omitted.
- **Audio processing:** resampling/transcoding to 16 kHz mono 16-bit FLAC; silence trimming;
  clips over 28.0 s chunked at pauses with aligned transcripts or dropped. No accepted clip
  exceeds 28.0 s; test clips are 2.0–25.0 s. Audio hashes/fingerprints and durations are recorded.
- **New annotations:** for S-tier material, new Roman-Urdu transcripts are produced by
  multi-model candidates from at least 3 model families, automatic validation,
  alignment/medoid consensus, back-transliteration checks, ASR cross-checks, targeted repair,
  and calibrated confidence scoring. These are **consensus-verified silver labels, not
  human-verified labels**.
- **Normalization (frozen `norm-v1.0`):** N1 release canonical (`romanized_transcript`) is
  lowercase, printable ASCII, no sentence punctuation, ASCII apostrophes only in allowlisted
  English contractions/forms, decimal dot → ` point `, symbols expanded to words, other
  punctuation/symbols → space, English islands in standard English spelling. N2 evaluation
  normal form (`normalized_transcript = normalize_eval(romanized_transcript)`) removes
  apostrophes, canonicalizes number words/digits, and applies a 1:1 spelling-variant map. See
  `dataset_build/spec/normalization_spec.md`.
- **Provenance and metadata:** per-clip source, revision, source file, source license, original
  transcript/script, label tier, confidence/features, QC/number flags, speaker/audio/content
  components, split, and attribution are added.
- **Deduplication and resplitting:** exact and near-text dedup (13-word shingles, MinHash/LSH),
  audio fingerprint/embedding dedup, and speaker/audio/text graph union-find components; whole
  components are resplit into train/dev/test. Upstream splits are not preserved as release
  splits. FLEURS official test is `external_test` (locked, excluded from core totals).

### 3.2 Source-specific modifications

- **`Azizkhan22/roman-urdu-cs-asr` (on hold, B-01/B-03):** retained clips are resplit by
  speaker/content component (original train/validation splits discarded for release); a sample
  is audited; text is normalized to N1; clips over 28.0 s are chunked or dropped; cross-source
  duplicates with UrduSpeech are removed; no 2x duplicate rows are created. Upstream
  `human_corrected`/`flagged` flags are not treated as `human_verified=true`. Upstream
  `text_tagged` bracketed formatting is not a release field; the release uses
  `romanized_transcript`/`normalized_transcript` with `english_ratio`. Original validation is
  diagnostic only and excluded from train/dev/test; original train clips may become H test
  candidates after human review, not G.
- **`UrduSpeech/US-CS` / `US-Std` (on hold, B-01):** Urdu-script transcripts are preserved as
  `original_transcript`; new Roman-Urdu labels are generated and consensus-verified; audio is
  QC'd, trimmed, chunked/dropped over 28.0 s, deduplicated, and resplit. US-CS 1,000-clip test
  and existing clean test splits are not automatically the v1.0 test set.
- **`UrduSpeech/US-EngPk` (conditional; on hold, B-01):** transcripts are **English orthography
  in Latin script, not Urdu-script transliterations** (WP-ENG census: 4,372 rows, 7.348 h, 0
  Arabic-script rows; 549 no-letter rows, 12 Devanagari, 4 other-script, 21 Latin-extended, 2
  Roman-Urdu-suspect; 168 rows >28 s; 111 duplicate clip IDs). **Do not romanize.** It is a
  separate `pakistani_english` domain with English-orthography normalization and audit;
  candidate pool 3,393 clips / 4.657 h / 425 speakers; expected ~4.3–4.7 h if license + audit
  gates pass, otherwise 0 h. Never tier G or H at source.
- **`google/fleurs_ur_pk` (cleared, CC-BY-4.0):** `train` and `validation` are romanized, N1
  normalized, deduplicated, and resplit; official `test` is not included in core splits and is
  locked as `external_test` (eval-only).
- **`mozilla/common_voice_ur` (excluded from v1.0; B-02):** no modifications in v1.0; 0 h.
  Phase 2 only after written Mozilla clearance; no CV audio or CV-derived rows in v1.0.

### 3.3 What this project does not claim

- It does not claim authorship or ownership of upstream audio or original transcripts.
- It does not claim that G-tier labels are this project's annotations; they are upstream
  Azizkhan22 work, redistributed (when cleared) with attribution, normalization, resplitting,
  and audit.
- It does not claim that S-tier labels are human-verified, that the test set is human-verified,
  or that any model/benchmark result is state-of-the-art.
- It does not claim that upstream authors or Mozilla endorse this release.
- It does not claim that UrduSpeech/Azizkhan audio is CC-BY-4.0 while B-01 is open.

---

## 4. Upstream citations (BibTeX)

### 4.1 UrduSpeech (also cite for Azizkhan22's underlying audio and source transcripts)

```bibtex
@misc{haq2026urduspeech156hoururduspeech,
      title={UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations},
      author={Attia Nafees ul Haq and Zeyu Zhu and Jingbin Hu and ChunJiang He and Lei Xie},
      year={2026},
      eprint={2605.17846},
      archivePrefix={arXiv},
      primaryClass={eess.AS},
      url={https://arxiv.org/abs/2605.17846},
}
```

### 4.2 Azizkhan22/roman-urdu-cs-asr

```bibtex
@misc{azizkhan22_roman_urdu_cs_asr,
  author       = {{Azizkhan22}},
  title        = {Roman-Urdu / English code-switched speech (UrduSpeech, re-transcribed)},
  year         = {2026},
  howpublished = {\url{https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr}},
  note         = {Hugging Face dataset, rev bf56492c325c716a5d0adf4aedc7def1433a3c3a;
                  own Roman-Urdu annotations CC-BY-4.0; audio and original Urdu-script
                  transcripts from ASLP-lab/UrduSpeech (cite Haq et al., 2026);
                  public release on hold under WP-LIC B-01/B-03}
}
```

`Azizkhan22` is the Hugging Face account shown on the dataset card; the card does not list a
separate personal name. The dataset card reports 4,596 train clips (10.21 h, 1,649 speakers) and
130 validation clips (0.43 h, 5 speakers).

### 4.3 FLEURS

```bibtex
@article{fleurs2022arxiv,
  title = {FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech},
  author = {Conneau, Alexis and Ma, Min and Khanuja, Simran and Zhang, Yu and Axelrod, Vera and Dalmia, Siddharth and Riesa, Jason and Rivera, Clara and Bapna, Ankur},
  journal = {arXiv preprint arXiv:2205.12446},
  url = {https://arxiv.org/abs/2205.12446},
  year = {2022},
}
```

### 4.4 Mozilla Common Voice (excluded from v1.0; cite if ever included)

```bibtex
@inproceedings{ardila2020commonvoice,
  title     = {Common Voice: A Massively-Multilingual Speech Corpus},
  author    = {Ardila, Rosana and Branson, Megan and Davis, Kelly and Henretty, Michael and Kohler, Michael and Meyer, Josh and Morais, Reuben and Saunders, Lindsay and Tyers, Francis M. and Weber, Gregor},
  booktitle = {Proceedings of the Twelfth Language Resources and Evaluation Conference (LREC 2020)},
  year      = {2020},
  url       = {https://aclanthology.org/2020.lrec-1.520/}
}
```

Dataset version if ever cleared for Phase 2: Common Voice Scripted Speech 28.0 – Urdu
(`cv-corpus-28.0-2026-12-04`), Mozilla Foundation, CC0-1.0, via Mozilla Data Collective dataset
`cmxnw61t500ct07o06hxm91cr`.

### 4.5 This release (placeholder)

```text
{{CITATION}}
```

Use the final citation at `{{DATASET_URL}}` and contact `{{CONTACT_EMAIL}}`. Until release and
sign-off, label any reference to this documentation as "v1.0 draft".

---

## 5. License scope, obligations, and verified blockers

### 5.1 Scope of this release's CC-BY-4.0

- **Covered by this release's CC-BY-4.0:** curation, new Roman-Urdu annotations (S-tier labels
  and any H-tier labels produced by this project), confidence metadata, split assignments, and
  documentation, to the extent rights subsist in them and only for material cleared for release.
- **Not owned by this project:** upstream audio, upstream metadata, and original transcripts
  (owned/controlled by upstream authors and subject to upstream licenses/terms); G-tier
  Roman-Urdu labels and corrections (upstream Azizkhan22 work, redistributed under CC-BY-4.0
  with credit when the audio hold is cleared).
- **Per-clip control:** `source_license` and `license_attribution` identify the upstream license
  and credit for each clip. If upstream terms differ from this summary, upstream terms control
  for that material. Nothing in this release imposes extra restrictions on CC-BY-4.0 material.
  `release_eligible=true` requires WP-LIC clearance in addition to QC/split gates.

### 5.2 Obligations for users

1. Credit this release and the relevant upstream sources (Section 1).
2. Link to CC-BY-4.0 and indicate changes made to the material.
3. Comply with upstream licenses and access terms:
   - **FLEURS (CC-BY-4.0):** attribution, license link, change indication, no additional
     restrictions/TPM. Official test is locked as `external_test`; do not train/tune on it.
   - **UrduSpeech/Azizkhan (blocked for public release, B-01/B-03):** do not redistribute or
     use commercially until written clarification is obtained; if a future cleared release is
     published, comply with its confirmed license/terms and attribution.
   - **Common Voice (excluded from v1.0, B-02):** if ever accessed via MDC, comply with MDC
     terms/datasheet (no re-hosting/re-sharing/mirroring, no speaker identification, no voice
     cloning) and any written permission obtained.
4. Do not attempt to identify speakers or use the data for prohibited out-of-scope purposes
   (see `README.md` §7 and §9).
5. No warranty: data and documentation are provided "as is", without warranties of
   merchantability, fitness, non-infringement, or accuracy.

### 5.3 Verified blockers and open licensing checks (not legal advice; owned by WP-LIC)

- **B-01 (CRITICAL, OPEN): UrduSpeech license conflict and third-party broadcast audio.**
  - HF `ASLP-lab/UrduSpeech`, rev `16dd380cfd9049a3db7f06a98e878086916bf833` (last modified
    2026-06-04), not gated, no YAML `license:` field, no LICENSE file; README prose says
    CC-BY-4.0; "Data Collection" says YouTube and Pakistan Television (PTV) archival content.
  - MDC dataset `cmvl58msc01v807o52scz27un` (released 2026-10-23, same ASLP lab/POC Lei Xie,
    same 156 h / 71,792 utterances / US-Std, US-CS, US-EngPk) is **CC-BY-NC-4.0** with
    non-commercial research-only, no-unauthorized-redistribution, no-commercial-derivative-model,
    and no-rehosting terms. Its audio provenance says the authors claim no copyright in the
    broadcasts and rely on Pakistan's non-commercial fair-dealing exception.
  - **Why blocked:** the later, more specific MDC listing conflicts with the HF README; the
    audio is third-party broadcast content the authors say they do not own; a CC-BY-4.0 label
    cannot be granted by a party without rights in the audio. Public release under CC-BY-4.0
    while B-01 is open would be a false license grant.
  - **What unblocks it:** written clarification from the ASLP authors filed under
    `dataset_build/licensing/snapshots/`: which license governs the HF snapshot; whether
    CC-BY-NC/no-redistribution applies to derivatives; permission (or refusal) for derived
    ≤28 s clips in a public research dataset and/or commercial use; broadcast-rights basis; and
    US-benchmark terms.
- **B-02 (HIGH, OPEN): Common Voice MDC terms.** v28.0 Urdu (`cv-corpus-28.0-2026-12-04`, MDC
  `cmxnw61t500ct07o06hxm91cr`, released 2026-12-14; 74.68 h validated / 63,530 validated clips
  / 509 speakers) is CC0-1.0, but MDC terms/datasheet forbid re-hosting, mirroring, and
  re-sharing the dataset, speaker identification, and voice cloning; derived-dataset
  redistribution is unresolved. **No CV audio or CV-derived rows in v1.0.** Phase 2 only after
  written Mozilla clearance.
- **B-03 (HIGH, OPEN): Azizkhan22 derivative chain and benchmark contamination.** Azizkhan22's
  own annotations are CC-BY-4.0, but audio/original transcripts inherit B-01. Its 1,158 train +
  130 validation `US-benchmark-CS` clips mean US-benchmark must not be used as an external test
  while Azizkhan is included.
- **Model/tool licenses (annotation tools, not training data):** Qwen2.5-3B-Instruct is
  non-commercial and must not be used (B-06); Llama models are gated/conditional (B-07); the
  ≥3-model-family requirement for S-tier romanization must be met with permissively licensed
  models. Full model/tool attribution lines are in `dataset_build/licensing/ATTRIBUTION.md`;
  final model list is in `{{MODEL_MANIFEST_URL}}`.
- **License texts and registry:** canonical texts in `dataset_build/licensing/licenses/`
  (shipped as `licenses/` in the release); registry in
  `dataset_build/licensing/source_registry.json` (shipped as
  `licenses/source_registry_snapshot.json`).

---

## 6. Corrections, takedown requests, and contact

- Contact: `{{CONTACT_EMAIL}}` (maintainer: `{{CREATOR_ORGANIZATION}}`).
- For a correction, privacy/PII concern, or takedown request, include the `clip_id`, source
  dataset, URL/file path if known, and the reason. We will review the request and coordinate
  with upstream maintainers where applicable. Removing material from this release does not
  remove copies held by others or upstream datasets.
- Version/date of this notice: `1.0-draft`, prepared 2026-12-20; final release metadata:
  `{{RELEASE_DATE}}`, `{{DATE_MODIFIED}}`.

---

## 7. Placeholder note

All double-brace placeholder tokens are unresolved until release freeze. The full register is
in `README.md` §13. In particular, `{{CREATOR_ORGANIZATION}}`, `{{RELEASE_DATE}}`,
`{{DATASET_URL}}`, `{{CITATION}}`, `{{CONTACT_EMAIL}}`, `{{MODEL_MANIFEST_URL}}`,
`{{TEST_HUMAN_VERIFICATION_STATUS}}`, `{{TEST_RELEASE_STATUS}}`, and `{{DATE_MODIFIED}}` must
be replaced and the notice reviewed before publication.
