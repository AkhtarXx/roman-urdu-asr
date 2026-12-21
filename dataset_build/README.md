# Roman Urdu ASR Dataset Build — Workspace

Goal: build a large, clean, permissively licensed Pakistani Roman-Urdu ASR dataset
(audio + Roman Urdu transcripts) end-to-end on Colab, for fine-tuning Whisper / Qwen3-ASR.

## Hard rules for every worker

1. **No downloads to the user's local PC.** All data, models, and large files stay on the
   Colab A100 runtime (`/content/...`) or Google Drive / Hugging Face when authorized.
   Local `dataset_build/` may hold only small text artifacts (reports, JSON, scripts, manifests).
2. **Never print, commit, or paste the Hugging Face token.** It is stored outside the repo at
   `~/.cache/huggingface/token` (local) and `/root/.cache/huggingface/token` (Colab).
3. **Do not modify another worker's files.** Write only inside your assigned folder.
4. **Cite sources and licenses** for every dataset/model used.
5. **Quality over volume:** no >28 s clips for Whisper, no degenerate/mixed-script labels,
   no speaker/content leakage across splits, no silver-reference claims presented as human gold.

## Status (2026-12-20)

- 15 work packages delivered (see `BLUEPRINT.md` for the expert plan, `A100_RUNBOOK.md` for
  the execution runbook, and each folder's `plan.md`/`report.md`).
- **Measured v1.0 core inventory: 52,296 clips / 100.4 h** (hard ≤28 s cap, text/script/degeneration
  cleaning applied per source):

| Source | Rows | Hours | Label tier | Notes |
|---|---:|---:|---|---|
| UrduSpeech US-CS | 12,274 | 37.45 | S-candidate | 11,493 train / 781 upstream test; single-romanizer labels; 1,902 speakers |
| Azizkhan22 resplit | 4,661 | 10.17 | G | speaker+content-disjoint components; original val kept diagnostic-only; no 2× duplication |
| UrduSpeech US-Std | 29,566 | 40.41 | pending romanization | pure Urdu; 3,250 speakers; 5,387 clips / 5.08 h audio-only orphans excluded |
| UrduSpeech US-EngPk | 3,336 | ~4.5 | S (English orthography) | English transcripts (0 Arabic-script rows); 13 >28 s and 34 no-Latin rows dropped |
| FLEURS `ur_pk` | 2,470 (11 >28 s dropped) | ~7.9 | pending romanization | official test locked as external benchmark; 1,588 TSV speaker ids (verify) |

- **To romanize:** US-Std + FLEURS ≈ 32k rows / 48.3 h (pending consensus voters; tier S needs
  ≥3 valid candidates from ≥2 families + independent back-transliteration per expert memo).
- **Audio dedup (Chromaprint + SHA-256):** 4,017 strong duplicate pairs; 2,182 clusters covering
  4,911 clips; cross-source pairs: US-CS↔US-Std 642, Azizkhan↔US-Std 347, Azizkhan↔US-EngPk 135,
  Azizkhan↔US-CS 105. 16,701 short clips had empty Chromaprint fingerprints (bandprint fallback pending).
- **WP-SPLIT dry run** on the romanized subset (US-CS + Azizkhan + US-EngPk, 20,301 rows / 51.7 h):
  train 18,986 clips / 49.44 h, dev 396 / 1.03 h, test_pool 402 / 1.24 h / 190 speakers;
  487 exact duplicates dropped; `verify_splits.py` **PASS 66/66** (zero speaker/content/audio leakage;
  test domain quota CS 49.0% / pure 33.0% / English-heavy 18.0%; max speaker share 2.17%).
- **Human verification:** blocked — no bilingual reviewer available. Test is consensus-only /
  silver-reference; must not be called human-verified.
- **License blocker (WP-LIC B-01):** ASLP-lab/UrduSpeech HF README says CC-BY-4.0, but the same
  authors' newer MDC listing (2026-10-23) is CC-BY-NC-4.0 with no-redistribution; Azizkhan audio
  inherits it. Only FLEURS `ur_pk` is clean for public CC-BY-4.0 audio release. Full audio release
  is **HOLD** pending written clarification; annotations-only/metadata release also needs review.
- **Expert decision memo (dataset engineering):** ship v1.0 as the measured ~100.6 h core,
  consensus-only, audio-held; defer pause-chunking (>28 s) to v1.1; do not spend GPU budget on
  orphans/FLEURS extra WAVs/Common Voice; priority romanization = FLEURS then US-Std with
  high-agreement subset (~30–34 h US-Std + ~6–7 h FLEURS).

## Key folders

- `spec/` — frozen `spec-v1.0` / `norm-v1.0` (schema, romanization/normalization specs, label tiers,
  split rules, 50 worked examples, `norm_v1_0.py` reference).
- `licensing/` — source registry, attribution, blockers, `RELEASE_STRATEGY.md`, license texts.
- `sources/` — per-source audits, cleaners, manifests (US-CS, US-Std, US-EngPk, Azizkhan, Common Voice).
- `dedup/audio/` — WP-AUDIO fingerprinting/dedup script + plan.
- `romanization/candidates/` — K=5 voter slate, prompts, resumable candidate generator.
- `romanization/verified/` + `calibration/` — consensus/verification scorer, calibration plan.
- `splits/` — union-find split builder + independent verifier (PASS 66/66 on dry run).
- `testset/` — 360-clip test plan, review-kit spec, manifest schema.
- `card/`, `qa/`, `release/` — dataset card draft, QA gates, packaging/upload plan.
