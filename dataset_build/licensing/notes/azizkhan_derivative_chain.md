# Note: Azizkhan22/roman-urdu-cs-asr — clean own card, UrduSpeech-derived audio

Checked live: 2026-12-20 UTC. Snapshots: `snapshots/hf_readme_azizkhan22_roman-urdu-cs-asr.md`, `snapshots/hf_api_metadata.json`.
Verdict: **CONDITIONAL** (own license CC-BY-4.0; upstream UrduSpeech conflict blocks public audio release). See `blockers.md` B-01, B-03.

## Facts

- Repo: `Azizkhan22/roman-urdu-cs-asr`, revision `bf56492c325c716a5d0adf4aedc7def1433a3c3a`, created 2026-12-13T05:34:43Z, last modified 2026-12-13T05:34:59Z, not gated.
- Files: `README.md`, `.gitattributes`, `data/train-00000-of-00002.parquet`, `data/train-00001-of-00002.parquet`, `data/validation-00000-of-00001.parquet`.
- License: `cc-by-4.0` (YAML + README "License and credit"). README: *"This dataset is licensed CC-BY-4.0, the same as UrduSpeech. The audio and the original Urdu-script transcripts belong to the UrduSpeech authors. … The Roman-Urdu transcripts, the corrections and the selection are our work, released under the same license."*
- Size: train 4,596 clips / 10.21 h / 1,649 speakers; validation 130 clips / 0.43 h / 5 speakers. Total 4,726 clips / 10.64 h.
- Audio: 16 kHz mono FLAC, all < 30 s (8 s average).
- Fields: `audio, clip_id, text, text_tagged, source_text, speaker, category, duration_s, source, human_corrected, flagged`.

## Composition (from README)

| UrduSpeech subset | Clips | Hours | Notes |
|---|---:|---:|---|
| `benchmark/US-benchmark-CS` | 1,158 train + 130 validation | 2.89 + 0.43 | human-checked code-switched benchmark |
| `corpus` US-CS | 2,454 | 5.92 | code-switched |
| `corpus` US-Std | 492 | 0.85 | pure Urdu |
| `corpus` US-EngPk | 492 | 0.56 | Pakistani English |

100% of the audio and `source_text` come from `ASLP-lab/UrduSpeech`. The 130-clip validation split is 5 English-heavy speakers not in train.

## License chain

1. **Our use:** Azizkhan22 grants CC-BY-4.0 over its Roman-Urdu transcripts/corrections/selection.
2. **Upstream:** the audio and original Urdu-script transcripts belong to the UrduSpeech authors. HF README says CC-BY-4.0; the authors' later MDC listing (2026-10-23) is CC-BY-NC-4.0 with no-redistribution and a non-commercial fair-dealing rationale for the broadcast audio (see `notes/urdu_speech_license_conflict.md`).
3. Azizkhan22 cannot grant broader rights to the audio than it received. So the Azizkhan audio inherits the UrduSpeech hold.

## Benchmark-contamination caution

1,158 train clips + 130 validation clips are drawn from `benchmark/US-benchmark-CS`, which is the manually corrected benchmark portion of UrduSpeech. If any US-benchmark subset is used as an external evaluation set, Azizkhan train clips leak into it. The BLUEPRINT's locked external test is FLEURS official test; keep US-benchmark out of any external evaluation claim if Azizkhan train is used, or drop the benchmark-derived clips from training.

## What is safe now

- Internal non-commercial research experiments with attribution, at the project's own legal risk.
- The 130-clip validation slice as a diagnostic only (not the primary test set; BLUEPRINT already says this).
- Do not count Azizkhan 2× as hours (BLUEPRINT red flag); do not publish the audio under CC-BY-4.0 until B-01 is resolved in writing.
