# Decision Notes — US-EngPk (WP-ENG)

**Date:** 2026-12-20
**Source:** `ASLP-lab/UrduSpeech`, `corpus/US-EngPk` (HF revision `16dd380cfd9049a3db7f06a98e878086916bf833`; CC-BY-4.0 per upstream card, subject to WP-LIC snapshot/reconciliation).
**Evidence:** live transcript-only census of all 21 `*_final_transcription.jsonl` files via the HF API (4,372 rows; no audio downloaded) plus the separate `benchmark/US-benchmark-EngPk` gold files. Tool: `audit_us_engpk.py`; protocol: `english_audit_plan.md`.

---

## 1. Bottom line

1. **Critical question answered: US-EngPk transcripts are English orthography (Latin script), not Urdu-script transliterations of English, and not Roman Urdu.**
   - **0 rows / 0 letters / 0 tokens** of Arabic-script (Urdu-script) text out of 4,372 rows, 279,713 letters, and 67,270 letter-tokens.
   - 3,807 rows are `latin_only`; 549 rows have no letters (184 empty, 364 bracket-tag-only, 1 digits-only).
   - Small mixed/non-English tail: 12 Devanagari rows (Hindi), 4 other-script rows (2 Mandarin, 2 Gurmukhi), 21 Latin-extended rows (diacritics), 2 Roman-Urdu-suspect rows (1 genuine Roman-Urdu sentence, 1 `na na na…` chant), 9 single-marker review rows (mostly false positives such as "table mat", "Tally Ho", plus one "aur I sound really nice" and one lyric line).
   - The upstream gold benchmark `US-benchmark-EngPk` (144 clips, 0.21 h, 11 speakers) confirms the convention: its `ground_truth` is English orthography; 2 raw `Transcription` rows contain Urdu-script fragments and the `ground_truth` strips them to English only.
2. **Do not romanize US-EngPk.** Passing English orthography through the Roman-Urdu romanizer would corrupt labels; the source belongs to a separate **`pakistani_english`** domain with English-orthography normalization only.
3. **Recommendation: include conditionally as `pakistani_english`, tier S, at ~4.3–4.7 h** if the audit gates in `english_audit_plan.md` §5–§6 pass; **exclude at 0 h** if any blocking gate fails (human English/orthography pass rate, ASR WER gate, audio QC, dedup, license) or if the release is scoped to Roman Urdu only.
   - Auto-pass candidate pool before human/ASR/LLM review: **3,393 clips / 4.657 h / 425 speakers** (short: 2,977 clips / 2.797 h; long: 416 clips / 1.860 h).
   - Remaining 979 rows / 2.691 h: 165 rows / 1.557 h >28 s; 549 rows / 0.694 h no real words; 157 rows / 0.292 h duplicate conflicts; 62 rows / 0.070 h low confidence; 12 rows / 0.028 h Devanagari; 9 rows / 0.026 h Roman-Urdu review; 19 rows / 0.016 h identical duplicate copies; 2 rows / 0.004 h Roman-Urdu suspect; 4 rows / 0.003 h other script.
   - The blueprint condition "include only if English orthography recovered" is **already met natively** (no restoration needed for the clean pool); the condition that remains is label quality + licensing + audio QC.

---

## 2. Premise correction (needs WP-CARD action)

Several workspace documents describe US-EngPk as Urdu-script:

- `dataset_build/README.md` line 23: "`US-Std`, `US-EngPk` … 59.2h + 7.3h, Urdu-script transcripts" — true for US-Std, **false for US-EngPk**.
- `dataset_build/BLUEPRINT.md` source table: "Audit first; include only if English orthography recovered" — the "recovered" wording implies restoration from Urdu-script; in reality the source is already English orthography and only needs auditing/cleaning.
- `dataset_build/card/README.md` §3.2 line 172: "**UrduSpeech US-EngPk:** Source transcripts are Urdu-script renderings of Pakistani-accented English. Romanizing them as Roman Urdu would produce the wrong target; inclusion requires recovering standard English orthography through a separate audited path." — the first sentence is **factually wrong** and must be corrected whether US-EngPk is included or excluded. The second sentence's conclusion (do not romanize; separate English path) remains right.

WP-ENG does not edit other WPs' files; this note is the handoff. Suggested replacement text is in §4 and §5 below.

---

## 3. Expected impact on v1.0

### 3.1 Hours and domain mix

| Scenario | US-EngPk hours in v1.0 | Effect on v1.0 domain mix (blueprint: CS 80–88 h, pure Urdu 45–56 h, Pakistani English 0–6 h; total 135–150 h, target 140 h) |
|---|---:|---|
| **Excluded** (audit fails, license fails, or scope is Roman-Urdu-only) | **0 h** | Pakistani English domain is empty (0 of 0–6 h). Blueprint range upper bound falls from 150 h to 144 h (88 + 56); the 140 h target retains only 4 h of headroom at the top of the CS/pure-Urdu ranges, and the 135 h floor requires CS + pure Urdu + FLEURS to deliver ≥135 h. The 20% English-heavy test quota (blueprint stage 7) can then only be filled from code-switched sources (Azizkhan / US-CS English islands), which is a different construct from monolingual Pakistani English and must be described as such. |
| **Included as `pakistani_english`** (audit passes) | **≈4.3–4.7 h** expected (auto-pass 4.657 h; 90–100% audit pass), ceiling ≈4.9–5.0 h if duplicate conflicts are resolved; 0.29 h extra at most | Fills most of the conditional 0–6 h Pakistani English slot (≈72–86% of the 5.5 h planning figure, within the 0–6 h blueprint range). Total expected core hours move from ~135 h to ~139.5–140.5 h if CS and pure Urdu hit targets, giving the 140 h target a working margin instead of zero slack. English-heavy test clips can be drawn from 425 speakers (speaker-disjoint components, ≤5 clips/speaker), and monolingual English WER can be reported as a separate domain metric. |

Notes on the hours:

- 7.348 h upstream = 4,372 rows (4,261 unique clips). After dropping >28 s rows (168 rows / 1.583 h; 165 rows / 1.557 h after earlier rules) and no-word rows (549 rows / 0.694 h), the usable pool is ~4.66 h — i.e., the 0–5.5 h planning figure in the blueprint/card is consistent, with ~0.9 h of headroom never recovered because >28 s clips are dropped rather than chunked. Chunking >28 s clips would be needed to approach 5.5 h; **not recommended** for the English path (needs pause-aligned transcript verification, adds risk, and 1.56 h of long clips is mostly lecture-style content in `long/comedy_show`).
- These are upstream/transcript-level estimates; final accepted hours must be recomputed after Colab audio QC, cross-source dedup (Azizkhan is derived from UrduSpeech and may overlap US-EngPk audio), and speaker/content splitting. Hours are counted once per accepted clip.

### 3.2 Quality/label-tier impact

- **Tier S only.** Upstream labels are LLM-generated (Gemini 2.5 Pro pipeline) with manual validation and a 97.6% confidence claim; 3,815 / 4,372 rows carry `Confidence_score ≥ 0.98`. That is not human-verified gold and must not be labeled G or H.
- **No romanization step.** Unlike US-CS/US-Std, US-EngPk skips the multi-model Roman-Urdu consensus pipeline; its quality control is the English audit (script rules + LLM full-pool screen + 2-system ASR/LID + 150-clip stratified human review). This saves GPU time but means the English domain's audit evidence is separate from the Roman-Urdu silver audit.
- **Known label/content risks to disclose:** noisy category metadata (e.g., a statehood/secession lecture under `long/comedy_show`; song lyrics under `long/youtube_review`), 3 clips absent from repo audio (all already non-include), 1 cross-format clip, 111 duplicate clip IDs (87 with conflicting text), 21 rows with Latin diacritics, 380 rows with `[Music]`/`[Laughter]`-style tags. The script's flags and the human/LLM/ASR checks exist to filter these.
- **Training impact:** including ~4.5 h of English-orthography Pakistani-accented English helps preserve standard English spelling and English-island behavior for Whisper/Qwen3-ASR, and adds 425 speakers of English-heavy media speech. It must be tagged `domain=pakistani_english` with its own normalizer/metric; it must never enter the Roman-Urdu consensus pool or be counted as Roman Urdu hours.

### 3.3 Decision tree

```
Run audit_us_engpk.py on /content/UrduSpeech/corpus/US-EngPk
        │
        ├─ Arabic-script rows > 0 in Colab copy? ──► quarantine those rows; if the clean pool
        │                                            fails gates or Arabic rows are widespread,
        │                                            apply restoration Options B–D + human review
        │                                            or exclude (0 h)
        ├─ WP-LIC license snapshot incompatible? ──► EXCLUDE (0 h)
        ├─ Human sample: English+orthography <95% of clean-random, or median WER >8%,
        │  or semantic errors >3%, or ASR/LID disagreement unresolved? ──► tighten/drop failing
        │                                                                  strata or EXCLUDE (0 h)
        └─ All gates pass ──► INCLUDE as pakistani_english, tier S, ~4.3–4.7 h, English orthography
                              normalization, no romanization, separate domain metric
```

---

## 4. What the dataset card MUST say if US-EngPk is EXCLUDED (0 h)

WP-CARD owns `dataset_build/card/README.md`; the following are required changes/additions if the final
decision is exclusion (whatever the reason: audit gate failed, license unresolved, or scope decision).

1. **At-a-glance / domain table (§2.1):** Pakistani English final hours `0`, final clips `0`; footnote:
   "US-EngPk was audited and excluded from v1.0 (reason: …); no Pakistani-accented English corpus is
   included." The design target remains 0–6 h conditional; do not show any placeholder that implies
   inclusion. Replace `{{PAKISTANI_ENGLISH_HOURS}}` / `{{PAKISTANI_ENGLISH_CLIPS}}` with `0` / `0`.
2. **Source table (§3.1), `urduspeech_us_engpk` row:** status "**Excluded** — 0 h; audited, not included
   (reason: …)"; `{{US_ENGPK_HOURS}}` = 0; keep the URL, pinned revision, CC-BY-4.0 attribution and
   citation for transparency. Do not list US-EngPk as an included source or in Croissant distributions.
3. **Source-specific notes (§3.2) — correct the false premise and state the audit facts:**
   > **UrduSpeech US-EngPk (excluded, 0 h):** Live transcript census (4,372 rows, 7.348 h, revision
   > `16dd380c…`, 2026-12-20) found the source transcripts are **English orthography in Latin script**,
   > not Urdu-script renderings: 0 Arabic-script rows/tokens; 12 Devanagari rows; 4 other-script rows
   > (Mandarin, Gurmukhi); 2 Roman-Urdu-suspect rows; 549 empty/bracket-only rows; 168 rows >28 s; 111
   > duplicate clip IDs (87 conflicting text). The clean candidate pool was 3,393 clips / 4.657 h / 425
   > speakers. It was **excluded** because [insert final reason: e.g., human/ASR audit below gate,
   > license reconciliation unresolved, or v1.0 scoped to Roman-Urdu/code-switched speech only]. It was
   > not romanized. No US-EngPk audio, transcripts, or derived labels are included in v1.0.
4. **Modifications (§3.2) / pipeline:** note that US-EngPk was audited with `audit_us_engpk.py` and
   quarantined; no Roman-Urdu labels were generated from it.
5. **Intended use / out-of-scope (§7):** explicitly state that English-only ASR evaluation, Pakistani
   English WER benchmarking, and claims about Pakistani-accented English ASR are **not supported** by
   v1.0. The English-heavy test stratum, if retained, is composed of code-switched clips with English
   islands, not monolingual English, and must be labeled as such.
6. **Known biases and limitations (§8):** replace the current "Limited Pakistani English" bullet with:
   > **No Pakistani English data:** US-EngPk was audited (candidate pool 3,393 clips / 4.657 h / 425
   > speakers, English orthography) and excluded because [reason]. v1.0 contains no monolingual
   > Pakistani-accented English domain; English-heavy evaluation is limited to code-switched speech.
7. **Test set description (§1.1 / §2.2 / test-set sections):** if the 20% English-heavy test quota is
   reduced or filled from code-switched sources, say so and adjust the quota description; do not claim
   monolingual English test coverage. Any human-verification status is unaffected.
8. **Attribution / NOTICE:** keep ASLP-lab/UrduSpeech attribution and the Haq et al. (2026) citation for
   US-CS, US-Std, and any Azizkhan overlap; add a line that US-EngPk audio was not included. Azizkhan's
   small upstream US-EngPk-derived subset, if present in Azizkhan rows, remains governed by the Azizkhan
   source row (tier G), not by this exclusion.
9. **Numbers consistency:** all totals, Croissant counts, and checksum manifests must exclude US-EngPk
   (0 rows, 0 h, no `us_engpk:*` speaker IDs).

---

## 5. What the dataset card MUST say if US-EngPk is INCLUDED (for contrast / drafting)

If the audit gates pass and the source is included, the card must say all of the following:

1. **Source table:** `urduspeech_us_engpk` — included, tier **S**, `domain=pakistani_english`, final hours
   from the frozen manifest (expected ≈4.3–4.7 h, 3,393 clips / 425 speakers auto-pass), license
   CC-BY-4.0 (with WP-LIC snapshot), revision pinned, role: "Pakistani-accented English in **English
   orthography (Latin script)**; separate domain; **not romanized**; English-only normalization".
2. **Source-specific note (§3.2):**
   > **UrduSpeech US-EngPk (included, tier S, `pakistani_english`):** Transcripts are English orthography
   > in Latin script (live census: 0 Arabic-script rows/tokens; 12 Devanagari, 4 other-script, 2
   > Roman-Urdu-suspect, 9 review, 549 empty/bracket-only, 168 >28 s, 111 duplicate clip IDs — all
   > quarantined or dropped). No romanization was applied; labels follow the English-orthography
   > normalization path (lowercase, ASCII apostrophes, ASCII digits, no sentence punctuation; Latin
   > diacritics ASCII-folded/retained per spec). Upstream labels are LLM-generated with manual
   > validation (upstream 97.6% confidence claim), **not human-verified by this project**; audit sample
   > N=150 (human-confirmed English/orthography X%, median ASR WER Y%), 2-system ASR + LID checks, and
   > cross-source dedup results are reported in [audit report path].
3. **Conventions (§4):** state that US-EngPk uses a separate English-orthography path and is excluded
   from Roman-Urdu transliteration, consensus romanization, and the Roman-Urdu normalizer; English
   spelling is preserved; loanwords/names follow WP-SPEC English rules.
4. **Limitations (§8):** ~4–5 h only; 425 speakers; media/YouTube/PTV content; category skew
   (`youtube_review`, `podcast`, `interview`, `vlogs` dominate the clean pool; `long/comedy_show`
   contains lecture content); 1.56 h of >28 s clips dropped; 0.29 h duplicate conflicts quarantined;
   upstream confidence scores are inflated; music/lyrics and mislabeled categories filtered by audit;
   no human-verified gold in this domain unless the H protocol was run.
5. **Metrics / evaluation:** report English-domain WER separately with an explicitly named English
   normalizer; do not merge it with Roman-Urdu or code-switched WER; state that S-tier English labels
   are upstream silver, not human gold. If any English clips enter the human-verified test set, they
   become tier H only after the WP-TEST human protocol and are reported separately.

---

## 6. Recommended next actions (owners)

| Owner | Action |
|---|---|
| **WP-ENG / Colab operator** | After the download completes, run `audit_us_engpk.py --root /content/UrduSpeech/corpus/US-EngPk --out-dir /content/audit_us_engpk --sample-size 150 --seed 20261220`; verify stats against §1; run full-pool LLM classifier + 2-system ASR/LID + 150-clip human review; write `english_accept_manifest.jsonl` or an empty manifest with exclusion reason. |
| **WP-LIC** | Pin HF revision `16dd380cfd9049a3db7f06a98e878086916bf833`, CC-BY-4.0 snapshot, and resolve the CC-BY-NC-4.0 mirror note; if incompatible → exclude at 0 h regardless of audit. |
| **WP-CARD** | Correct §3.2 line 172 (source is English orthography, not Urdu-script) **now**; then apply §4 (if excluded) or §5 (if included) once the decision is final. |
| **WP-TEST / WP-SPLIT** | Decide the English-heavy test stratum: draw from `pakistani_english` speakers (if included) or from code-switched sources (if excluded, with adjusted wording); keep US-EngPk speakers `us_engpk:*` in whole speaker/content components; do not let Azizkhan/US-CS overlap leak across splits. |
| **WP-QA** | Add gates: 0 non-Latin-script labels in accepted English pool; English-domain WER reported separately; no "human-verified" claim without reviewer records; exclusion reason documented if 0 h. |

---

## 7. Sources

- ASLP-lab/UrduSpeech (HF): https://huggingface.co/datasets/ASLP-lab/UrduSpeech — revision `16dd380cfd9049a3db7f06a98e878086916bf833` (last modified 2026-06-04; accessed 2026-12-20). Live API: dataset metadata, `corpus/US-EngPk` recursive tree, `benchmark/US-benchmark-EngPk` recursive tree, raw `README.md`, 21 `corpus/US-EngPk/**/*_final_transcription.jsonl`, 11 `benchmark/US-benchmark-EngPk/**/clean_transcription.jsonl`.
- Haq, A. N., Zhu, Z., Hu, J., He, C., & Xie, L. (2026). *UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations.* arXiv:2605.17846. https://arxiv.org/abs/2605.17846
- License: CC-BY-4.0 per upstream card (WP-LIC to pin snapshot; see `dataset_build/card/README.md` §3.4 open checks).
- Workspace: `dataset_build/BLUEPRINT.md`, `dataset_build/README.md`, `dataset_build/card/README.md` (draft; §3.2 line 172 needs correction), `dataset_build/sources/urdu_speech_us_engpk/english_audit_plan.md`, `dataset_build/sources/urdu_speech_us_engpk/audit_us_engpk.py`.
