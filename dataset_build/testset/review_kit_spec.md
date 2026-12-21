# Review Kit Specification (v1.0)

Companion to [`plan.md`](plan.md) and [`test_manifest_schema.json`](test_manifest_schema.json).
Purpose: a Colab-hosted human review UI for (a) 360-clip human-verified test labels, (b) 60-clip
blinded IAA double review and adjudication, and (c) 300–500 clip silver train audit.

This document specifies behavior, columns, shortcuts, and export formats. It does not require a
particular web framework; the reference implementation may be a single-page HTML/JS app served by
FastAPI/Flask on Colab, or an equivalent Gradio/Streamlit app that implements the same fields and
invariants.

## 1. Runtime, security, and data boundaries

- **Runs on Colab** (`/content/testset/kit/`), with audio streamed from `/content/testset/audio/`
  through an authenticated port-forward/tunnel. No audio download button; no public link; no
  third-party upload. Browser caching is not a data deliverable.
- **No local audio** and no large artifacts in the repo. Only small text artifacts go to
  `dataset_build/testset/`. Raw review exports remain in `/content/testset/review_exports/` (and
  approved Drive backup); repo receives aggregate reports and freeze text only.
- **No HF token in the browser, logs, URLs, or exports.** The kit does not call Hugging Face.
- **No raw reviewer identity.** The server maps a login/session to
  `reviewer_id_hash = HMAC-SHA256(salt, reviewer_id)` (64 lowercase hex). The salt is outside the
  repo and never sent to the client. Exports contain only hashes and random session IDs.
- **Blinding is server-enforced.** In IAA mode, the client receives no primary transcript, flags,
  timing, or reviewer hash for the current clip. Other reviewers' exports are never bundled into
  the page. `blinded=true` is recorded.
- **Append-only.** Final saves and events append to JSONL; drafts may be overwritten server-side,
  but every final save has a unique revision and is never mutated. Corrections require a new
  revision.
- **Audio format served:** 16 kHz mono 16-bit FLAC (browser decodes for playback), with a
  precomputed waveform peak JSON (e.g., 1,000 min/max pairs). Display duration is the probed FLAC
  duration; playback uses that duration.
- **Offline assets:** fonts, JS, and CSS are served from Colab; no external CDN or telemetry.

## 2. Inputs and sidecar format

The kit loads a pool/assignment file and a review sidecar keyed by `clip_id`.

### 2.1 `test_pool.jsonl` (one row per candidate)

Required fields used by the kit:

| Field | Purpose |
|---|---|
| `clip_id` | Stable ID; joins to manifest and exports |
| `pool_role` | `active` or `reserve` |
| `source_dataset`, `source_revision`, `source_split`, `source_file` | Provenance header |
| `source_license`, `license_attribution` | Provenance footer |
| `audio_path`, `audio_sha256`, `duration_sec` | Audio and integrity |
| `speaker_id`, `original_speaker_id`, `speaker_component_id` | Speaker context (not shown as PII) |
| `content_component_id`, `audio_component_id`, `split_component_id` | Disjointness context |
| `domain_pre` | `code_switched`, `pure_urdu`, or `english_heavy_or_pakistani_english` |
| `original_transcript`, `original_script`, `source_urdu_transcript` | Source panel; `source_urdu_transcript` may be null |
| `consensus_transcript` | Prefilled editable transcript |
| `confidence`, `confidence_features` | Prefill confidence (not human confidence) |
| `number_flags`, `flags_pre` | Precomputed number and English-island hints |

### 2.2 `review_sidecar.jsonl` (one row per candidate)

```json
{
  "clip_id": "urdu_speech_us_cs:000123",
  "schema_version": "review-sidecar-v1",
  "consensus_transcript": "yaar mujhe kal meeting mein jana hai",
  "consensus_method": "candidate_medoid_plus_backtransliteration_guard_v1",
  "romanization_candidates": [
    {"candidate_id": "c1", "model_id": "model-a@rev", "model_family": "family-a", "transcript": "yaar mujhe kal meeting mein jana hai"},
    {"candidate_id": "c2", "model_id": "model-b@rev", "model_family": "family-b", "transcript": "yaar mujhe kal ki meeting mein jana hai"},
    {"candidate_id": "c3", "model_id": "model-c@rev", "model_family": "family-c", "transcript": "yaar mujhe kal meeting me jana hai"},
    {"candidate_id": "c4", "model_id": "model-d@rev", "model_family": "family-a", "transcript": "yar mujhe kal mulakat mein jana hai"}
  ],
  "asr_hypotheses": [
    {"model_id": "asr-a@rev", "transcript": "yaar mujhe kal meeting mein jana hai", "normalized_wer_vs_consensus": 0.0},
    {"model_id": "asr-b@rev", "transcript": "yaar mujhe kal meeting me jana hai", "normalized_wer_vs_consensus": 0.142857}
  ],
  "low_agreement_spans": [
    {
      "span_id": "s1",
      "token_start": 2,
      "token_end": 4,
      "text": "kal meeting",
      "agreement": 0.5,
      "candidate_alternatives": ["kal meeting", "kal ki meeting"],
      "reason": "candidate_support_low"
    }
  ],
  "english_islands_pre": ["meeting"],
  "number_flags_pre": [],
  "flags_pre": {
    "low_agreement": true,
    "english_island_count": 1,
    "numbers_present": false,
    "code_switched": true
  }
}
```

Rules:
- Model IDs/revisions above are illustrative placeholders; the build records actual WP-VER model
  IDs and revisions. At least 4 candidates from >=3 model families and >=2 ASR hypotheses are
  required for a candidate to enter the active pool.
- `low_agreement_spans` indices refer to whitespace-separated tokens of
  `consensus_transcript` (0-based, `token_end` exclusive). The kit validates ranges at load and
  refuses to open a clip with invalid spans.
- `candidate_alternatives` are per-span strings extracted by WP-VER alignment; they are hints, not
  authoritative labels. The full candidate list remains visible.
- If a field is missing, the kit shows an "incomplete sidecar" error and does not allow `H` save;
  the candidate is skipped and logged.

## 3. Screen layout

```text
+--------------------------------------------------------------------------------------------------+
| [TEST REVIEW] clip urdu_speech_us_cs:000123 | source: urdu_speech_us_cs | 18.42s | 37/360 | 01:12 |
| reviewer: 9f2c... | role: primary | blind: no | kit: review-kit-v1.0 | [Help Alt+?]              |
+--------------------------------------------------------------------------------------------------+
| AUDIO:  [waveform ................................]  [Play Alt+P] [Replay Alt+R] [Loop Alt+O]     |
|         speed [0.75] [1.0] [1.25]  coverage [=====----] 82%  passes: 1   [no download button]    |
+----------------------------------------------------------+---------------------------------------+
| TRANSCRIPT (editable)                                    | SOURCE (read-only)                    |
| yaar mujhe [kal meeting] mein jana hai                   | original: ...                         |
|          ^ low agreement  ^ English island               | script: roman_urdu_latin              |
| numbers: (none)                                          | Urdu source: (none / RTL panel)       |
| [candidate popover when span focused]                    +---------------------------------------+
|                                                          | ASR HYPOTHESES (read-only)            |
|                                                          | asr-a@rev  ...   WER 0.00  [diff]     |
|                                                          | asr-b@rev  ...   WER 0.14  [diff]     |
|                                                          +---------------------------------------+
|                                                          | CANDIDATES (4; 3 families)            |
|                                                          | c1 family-a ... support 2/4           |
|                                                          | c2 family-b ... support 1/4           |
|                                                          | ...                                   |
+----------------------------------------------------------+---------------------------------------+
| FLAGS / DOMAIN: domain [code_switched v]  [x] English islands reviewed  [x] numbers reviewed   |
| [ ] source mismatch  [ ] audio issue  [ ] needs adjudication   notes: [........................] |
| [Accept unchanged Alt+U] [Save & next Ctrl+Enter] [Flag & next Alt+M] [Reject Alt+X] [Skip]     |
+--------------------------------------------------------------------------------------------------+
```

Panels may stack vertically on narrow screens, but the transcript editor and audio player must
remain visible together without scrolling at 1366x768. Low-agreement spans and flags must not rely
on color alone: use underline style + icon + text badge.

## 4. UI columns and controls

### 4.1 Header and status

| Column / control | Source | Editable | Notes |
|---|---|---|---|
| `clip_id` | pool | no | Monospace; copy allowed |
| `source_dataset`, `source_revision`, `source_split` | pool | no | Shown in provenance expander |
| `duration_sec` | pool/audio probe | no | 2 decimals; must be 2.0–25.0 |
| Progress (`accepted/target`, cell counts) | server | no | Never show other reviewers' labels in blind mode |
| Active timer | client | no | Starts on load, pauses when tab hidden; saves `review_time_sec` and `idle_time_sec` |
| `reviewer_id_hash` (short prefix) | session | no | Full hash in exports only |
| `reviewer_role`, `blinded` | assignment | no | `primary`, `second`, or `audit_primary` / `audit_second` |
| `kit_version`, `normalizer_version` | config | no | Recorded on every export |

### 4.2 Audio player

- Waveform with played-coverage overlay and a 250 ms bin grid (internal, not necessarily visible).
- Controls: play/pause, seek, replay last 2 s, loop toggle, speed 0.75x / 1.0x / 1.25x, volume.
- Coverage: union of 250 ms bins played while rate is in [0.75, 1.25] and the tab is visible.
  Seeking forward does not mark skipped bins as covered. Replaying fills gaps.
- `listened_full = coverage >= 0.95` and at least one play event. `listen_passes` counts play
  segments that reach `duration_sec - 0.25 s`.
- No download, no "open in new tab", no direct file URL exposed to the client beyond the streaming
  endpoint. Right-click save is disabled only as a UX hint; the real control is not serving a
  download URL.
- Playback auto-start is optional; browsers may block it. The player never sets `listened_full`
  without actual play events.

### 4.3 Transcript editor

| Column / element | Source | Editable | Notes |
|---|---|---|---|
| Prefilled text | `consensus_transcript` | yes | Plain text area / contenteditable; LTR; Unicode-aware token indexing |
| Low-agreement highlight | `low_agreement_spans` | no (text is editable) | Amber for agreement <0.60, red for <0.34 or ASR/source conflict; dotted underline + `!` badge; span popover lists alternatives |
| English-island underline | `english_islands_pre` + live lexicon | no (text is editable) | Blue wavy underline + `EN` badge; clicking toggles a flag note; reviewer confirms spelling |
| Number badge | `number_flags_pre` + live digit detector | no (text is editable) | `#` badge on numeric tokens; reviewer confirms digit vs word and value |
| Candidate alternatives | sidecar per span | apply button | `Alt+1..5` or click; applying replaces the span text and records `candidate_applied`; never auto-applied |
| Character/token count | client | no | Updates live; no hard length limit beyond source duration |
| Undo/redo | client | yes | `Ctrl+Z` / `Ctrl+Y`; edit events logged (not full transcript on every keystroke) |
| Diff vs prefill | client | no | Toggle to show token-level additions/deletions |

Editing rules:
- Normal typing uses normal keys. Global shortcuts use `Alt` or `Ctrl+Enter`; typing in the
  editor must not trigger play/pause/next/reject.
- When the reviewer edits text overlapping a low-agreement span, the span becomes `edited` (or
  `replaced_candidate` if applied) and is marked resolved only after the reviewer clicks "confirm
  span" or presses `Alt+Enter` while focused. For `accept_unchanged`, every low-agreement span must
  be explicitly confirmed (`confirmed` or `accepted_as_is`) after `listened_full`; a single
  "Confirm all spans" button is allowed only after `listened_full` and is logged as one action per
  span.
- `normalized_transcript` is computed server-side with the pinned WP-SPEC normalizer version at
  save time; the client does not normalize for export.

### 4.4 Source panel (read-only)

| Column | Source | Notes |
|---|---|---|
| `original_transcript` | pool | Labeled with `original_script` (`urdu_arabic`, `roman_urdu_latin`, `english_latin`, `mixed`) |
| `source_urdu_transcript` | pool | RTL rendering when Arabic script; if null show "No Urdu-script source available" |
| `source_file`, `source_split`, `source_revision` | pool | Provenance expander; never used as answer key |
| `license_attribution` | pool | Footer |

Reviewers judge what they hear; source text is context, not authority. A mismatch is flagged
`source_urdu_mismatch=true` with a note.

### 4.5 ASR hypotheses panel (read-only)

- One row per ASR hypothesis: model ID + revision, transcript, normalized WER vs current prefill
  (or vs current editor text, recomputed server-side on demand), and a token diff toggle.
- At least two systems required for pool eligibility. If the sidecar has fewer than two, the clip
  is ineligible and the kit displays an error.
- ASR rows are never editable and never copied by a button. Clicking an ASR row does not replace
  the editor.

### 4.6 Candidates panel (read-only + per-span apply)

- Lists all K candidates (4–5; >=3 model families) with `candidate_id`, `model_id`, `model_family`,
  transcript, and support count for each low-agreement span.
- Whole-transcript candidates are read-only; reviewers may apply a candidate only to a focused
  low-agreement span (replacing that span, not the whole transcript) via button or `Alt+1..5`.
- Candidate use is logged (`candidate_applied`) and recorded in the export (`candidate_used`).

### 4.7 Flags and domain panel

| Field | Prefill | Editable | Rules |
|---|---|---|---|
| `domain_final` | `domain_pre` | dropdown | `code_switched`, `pure_urdu`, `english_heavy_or_pakistani_english`; required before save |
| `domain_confirmed` | false | checkbox | Must be true for accept |
| `english_islands` | prefill list | token editor | Reviewer can add/remove; confirmed via `english_islands_reviewed` |
| `english_islands_reviewed` | false | checkbox | Must be true for accept |
| `number_flags` | prefill list | token editor | Reviewer can add/remove; confirmed via `numbers_reviewed` |
| `numbers_present` | prefill | auto/checkbox | Must agree with non-empty `number_flags` |
| `numbers_reviewed` | false | checkbox | Must be true for accept |
| `low_agreement_spans_resolved` | from spans | per-span resolution | All resolved for accept |
| `source_urdu_mismatch` | false | checkbox | Allowed on accepted H with note; triggers adjudication |
| `audio_issue` | false | checkbox | Must be false for accept; choose reject instead |
| `needs_adjudication` | false | checkbox | `Alt+M` sets true and saves draft/flag; not final H until adjudicated |
| `reviewer_notes` | empty | free text | Required for reject_other and source mismatch; optional otherwise |

### 4.8 Decision bar

- **Accept unchanged** (`Alt+U`): enabled only when `listened_full=true`, domain confirmed, all
  low-agreement spans resolved, English islands and numbers reviewed, no audio issue, and editor
  text equals prefill. If active time is <15 s, the save is flagged and cannot become H without a
  documented QC override or re-review; if coverage is 0.95–<1.0, show a confirmation prompt.
- **Save & next** (`Ctrl+Enter`): accepts edited transcript when all requirements hold; if no
  edits and not `listened_full`, disabled. This is the normal accept-edited action.
- **Flag & next** (`Alt+M`): saves a draft with `needs_adjudication=true`; clip stays out of final
  H until adjudicated.
- **Reject & next** (`Alt+X`): opens a small reason menu: `reject_audio`, `reject_unintelligible`,
  `reject_other` (note required). Rejections are recorded with audio coverage/time.
- **Skip** (`Alt+K`): moves on without a final decision; skipped candidates return to the queue.
  Not counted as accepted or rejected.

## 5. Keyboard shortcuts

Global shortcuts work while focus is in the transcript editor. Shortcuts are defaults; the help
overlay lists them and buttons are always available. If a browser/OS reserves a combo, the button
remains authoritative and the build records the effective keymap.

| Shortcut | Action |
|---|---|
| `Alt+P` | Play / pause |
| `Alt+R` | Replay last 2 seconds |
| `Alt+O` | Toggle loop |
| `Alt+,` / `Alt+.` | Speed down / up (0.75x, 1.0x, 1.25x) |
| `Alt+1` … `Alt+5` | Apply candidate alternative 1–5 to focused low-agreement span; with no span focused, open the alternatives popover |
| `Alt+J` / `Alt+K` | Previous / next clip (unsaved changes prompt; blind mode still hides all other reviewers' data) |
| `Alt+C` | Focus transcript editor |
| `Alt+S` | Toggle source / ASR / candidates side panel |
| `Alt+Enter` | Confirm focused low-agreement span |
| `Alt+U` | Accept unchanged & next (only when enabled) |
| `Ctrl+Enter` | Save & next (accept edited) |
| `Alt+M` | Flag for adjudication & next |
| `Alt+X` | Reject & next (reason menu) |
| `Alt+?` | Shortcut/help overlay |
| `Esc` | Close popover/dialog |
| `Ctrl+Z` / `Ctrl+Y` | Undo / redo in editor |

## 6. Review state machine and timing

States: `loaded -> listening -> listened_full -> resolved -> saved(accept_unchanged | accept_edited | reject_* | flagged) -> merged`.

Rules:
- Timer starts at `clip_loaded`; pauses when `document.visibilityState == "hidden"`; resumes on
  visible. `review_time_sec` = active wall seconds from load to final save; `idle_time_sec` =
  hidden seconds. Target active time 45–90 s; kit flags `<15 s` and `>180 s` (hard clips may exceed
  180 s with note).
- `audio_played_sec` = cumulative media seconds played; `audio_coverage` = unique 250 ms bins
  played / total bins; `listen_passes` = passes reaching end.
- Accept is blocked unless `listened_full=true` (coverage >=0.95), except a QC override by the QC
  lead which must include `qc_override=true`, reason, and QC hash; overrides are counted in the
  report and should be rare. Saves with active `review_time_sec < 15` are auto-flagged and require
  QC override or re-review before they can become H.
- A save writes one JSONL line to `review_export_v1.jsonl` and a `final_saved` event. Drafts are
  synced server-side every 3 s (debounced) and on blur, not treated as final.
- Reject/flag decisions also write final records (with `final_transcript=null` for reject) and
  events. A flagged clip can later be adjudicated; a rejected clip is not edited in place.

## 7. Export formats

All exports are UTF-8 JSONL, one object per line, LF line endings, no trailing spaces. Final
exports are append-only. Paths on Colab:

```text
/content/testset/review_exports/
  {reviewer_id_hash}/
    {session_id}.review_export_v1.jsonl
    {session_id}.events.jsonl
  adjudication/
    {adjudicator_id_hash}.adjudication_export_v1.jsonl
  audit/
    {auditor_id_hash}/
      {session_id}.audit_export_v1.jsonl
      {session_id}.events.jsonl
  merged/
    review_merged_v1.jsonl
    adjudication_merged_v1.jsonl
    audit_merged_v1.jsonl
```

### 7.1 `review_export_v1.jsonl` fields

| Field | Type | Required | Description |
|---|---|---|---|
| `schema_version` | string | yes | `"review-export-v1"` |
| `revision` | integer | yes | 1, 2, ... per clip/reviewer; corrections append a new revision |
| `clip_id` | string | yes | Pool clip ID |
| `reviewer_id_hash` | string(64 hex) | yes | HMAC-SHA256 of reviewer ID |
| `reviewer_role` | enum | yes | `primary`, `second` |
| `blinded` | boolean | yes | True for IAA second review |
| `session_id` | string | yes | Random UUID |
| `started_at_utc`, `saved_at_utc` | date-time | yes | UTC ISO-8601 |
| `review_time_sec` | number | yes | Active seconds; target 45–90 |
| `idle_time_sec` | number | yes | Hidden-tab seconds |
| `audio_played_sec` | number | yes | Cumulative media seconds |
| `audio_coverage` | number 0–1 | yes | Unique 250 ms bins covered |
| `listen_passes` | integer | yes | Passes reaching end |
| `listened_full` | boolean | yes | Coverage >=0.95 and play event |
| `review_decision` | enum | yes | `accept_unchanged`, `accept_edited`, `reject_audio`, `reject_unintelligible`, `reject_other`, `flag_for_adjudication` |
| `reject_reason` | string/null | yes | Required for reject_other |
| `consensus_transcript` | string | yes | Prefill shown |
| `final_transcript` | string/null | yes | Human transcript for accepts/flag; null for rejects |
| `normalized_transcript` | string/null | yes | WP-SPEC normalizer output; null for rejects |
| `normalizer_version` | string | yes | Pinned normalizer version |
| `domain_pre` | enum | yes | Pre-review domain |
| `domain_final` | enum/null | yes | Reviewer-confirmed domain; null for reject |
| `domain_confirmed` | boolean | yes | True for accepts |
| `english_ratio_final` | number/null | yes | Computed from final normalized transcript; null for reject |
| `flags` | object | yes | See below |
| `edit_ops_count` | integer | yes | Number of editor operations |
| `edit_distance_chars` | integer | yes | Levenshtein distance vs consensus |
| `candidate_used` | array of strings | yes | `candidate_id`s applied |
| `span_resolutions` | array of objects | yes | One per low-agreement span: `span_id`, `resolution` (`confirmed`, `accepted_as_is`, `replaced_candidate`, `edited`), `candidate_id` or null, `final_text` |
| `qc_override` | boolean | yes | False normally; true only for documented QC override |
| `qc_override_reason` | string/null | yes | Required if override |
| `kit_version` | string | yes | e.g. `review-kit-v1.0` |
| `audio_sha256` | string(64 hex) | yes | From pool; server verifies |
| `transcript_sha256` | string(64 hex)/null | yes | SHA-256 of UTF-8 `final_transcript`; null for reject |

`flags` object (review-export shape; it extends the manifest `flags` with nested `number_flags`,
which the merge job maps to the manifest top-level `number_flags`):
```json
{
  "low_agreement": true,
  "low_agreement_spans": [
    {"span_id": "s1", "token_start": 2, "token_end": 4, "text": "kal meeting", "agreement": 0.5,
     "candidate_alternatives": ["kal meeting", "kal ki meeting"], "reviewer_resolved": true}
  ],
  "english_islands": ["meeting"],
  "english_islands_reviewed": true,
  "number_flags": [],
  "numbers_present": false,
  "numbers_reviewed": true,
  "code_switched": true,
  "domain_confirmed": true,
  "source_urdu_mismatch": false,
  "audio_issue": false,
  "needs_adjudication": false,
  "reviewer_notes": ""
}
```

Example record (pretty-printed for readability; actual export is one line):

```json
{
  "schema_version": "review-export-v1",
  "revision": 1,
  "clip_id": "urdu_speech_us_cs:000123",
  "reviewer_id_hash": "9f2c4d7e1a6b8c0d3e5f7a9b1c2d4e6f8a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d",
  "reviewer_role": "primary",
  "blinded": false,
  "session_id": "6f1e2d3c-4b5a-4c6d-8e7f-901234567890",
  "started_at_utc": "2026-12-20T10:15:02Z",
  "saved_at_utc": "2026-12-20T10:16:14Z",
  "review_time_sec": 72.0,
  "idle_time_sec": 0.0,
  "audio_played_sec": 20.1,
  "audio_coverage": 1.0,
  "listen_passes": 1,
  "listened_full": true,
  "review_decision": "accept_edited",
  "reject_reason": null,
  "consensus_transcript": "yaar mujhe kal meeting mein jana hai",
  "final_transcript": "yaar mujhe kal ki meeting mein jana hai",
  "normalized_transcript": "yaar mujhe kal ki meeting mein jana hai",
  "normalizer_version": "wp-spec-normalizer-v1.0",
  "domain_pre": "code_switched",
  "domain_final": "code_switched",
  "domain_confirmed": true,
  "english_ratio_final": 0.142857,
  "flags": {
    "low_agreement": true,
    "low_agreement_spans": [
      {"span_id": "s1", "token_start": 2, "token_end": 4, "text": "kal meeting", "agreement": 0.5,
       "candidate_alternatives": ["kal meeting", "kal ki meeting"], "reviewer_resolved": true}
    ],
    "english_islands": ["meeting"],
    "english_islands_reviewed": true,
    "number_flags": [],
    "numbers_present": false,
    "numbers_reviewed": true,
    "code_switched": true,
    "domain_confirmed": true,
    "source_urdu_mismatch": false,
    "audio_issue": false,
    "needs_adjudication": false,
    "reviewer_notes": "heard clear ki before meeting; candidate c2 matches"
  },
  "edit_ops_count": 1,
  "edit_distance_chars": 3,
  "candidate_used": ["c2"],
  "span_resolutions": [
    {"span_id": "s1", "resolution": "replaced_candidate", "candidate_id": "c2", "final_text": "kal ki meeting"}
  ],
  "qc_override": false,
  "qc_override_reason": null,
  "kit_version": "review-kit-v1.0",
  "audio_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "transcript_sha256": "0a85d52478ab3c81060a7e589575c69d3770a35784eaf7ac43a4359156f14b68"
}
```

### 7.2 `events.jsonl` fields

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | `"review-events-v1"` |
| `event_id` | string | UUID |
| `session_id` | string | Same as export |
| `reviewer_id_hash` | string | Hashed reviewer |
| `clip_id` | string | Clip |
| `event_type` | enum | `clip_loaded`, `audio_play`, `audio_pause`, `audio_ended`, `audio_seek`, `audio_rate_changed`, `editor_focus`, `editor_change`, `candidate_viewed`, `candidate_applied`, `span_resolved`, `flag_toggled`, `domain_changed`, `draft_saved`, `final_saved`, `rejected`, `skipped`, `visibility_hidden`, `visibility_visible`, `help_opened` |
| `event_at_utc` | date-time | UTC |
| `audio_position_sec` | number/null | Media position at event |
| `duration_sec` | number/null | Clip duration |
| `playback_rate` | number/null | 0.75, 1.0, 1.25 |
| `payload` | object | Small event-specific data (e.g., span_id, candidate_id, decision); never full transcript on keystrokes |

Events are the audit trail for `listened_full`, time, candidate use, and QC. They are not used to
reconstruct labels except for consistency checks.

### 7.3 `adjudication_export_v1.jsonl` fields

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | `"adjudication-export-v1"` |
| `clip_id` | string | Clip |
| `adjudicator_id_hash` | string(64 hex) | Hashed adjudicator |
| `adjudicated_at_utc` | date-time | UTC |
| `reviewer_a_id_hash`, `reviewer_b_id_hash` | string(64 hex) | Hashed R1/R2 |
| `transcript_a`, `transcript_b` | string | Pre-adjudication final transcripts |
| `normalized_wer_ab` | number | Symmetric normalized WER between A and B |
| `exact_match_ab` | boolean | Normalized A == normalized B |
| `adjudicated_transcript` | string | Final gold transcript |
| `normalized_adjudicated_transcript` | string | WP-SPEC normalized gold |
| `adjudication_changed` | boolean | Gold differs from A or B |
| `change_from_a`, `change_from_b` | boolean | Directional change flags |
| `adjudication_reason` | string | Short reason; required if changed |
| `flags_final` | object | Final flags after adjudication |
| `audio_played_sec`, `audio_coverage`, `listened_full` | number/bool | Adjudicator's own listen evidence |
| `kit_version` | string | Version |

Adjudicators listen to the clip (same coverage rule), see both transcripts side by side, and choose
or type the gold transcript. Adjudication must never overwrite A/B records; it writes only to the
adjudication export.

### 7.4 `audit_export_v1.jsonl` fields (silver train audit mode)

| Field | Type | Description |
|---|---|---|
| `schema_version` | string | `"audit-export-v1"` |
| `revision` | integer | 1, 2, ... |
| `clip_id` | string | Silver train clip ID |
| `auditor_id_hash` | string(64 hex) | Hashed auditor |
| `auditor_role` | enum | `audit_primary`, `audit_second` |
| `blinded` | boolean | True for second audit |
| `session_id`, `started_at_utc`, `saved_at_utc` | string/date-time | Session and time |
| `review_time_sec`, `idle_time_sec`, `audio_played_sec`, `audio_coverage`, `listen_passes`, `listened_full` | number/bool | Same listening audit |
| `silver_transcript` | string | Prefilled silver label |
| `corrected_transcript` | string | Human-corrected transcript (gold for audit) |
| `normalized_silver_transcript`, `normalized_corrected_transcript` | string | Normalized forms |
| `normalized_wer_silver_vs_human` | number | WER of silver vs corrected |
| `cer_silver_vs_human` | number | CER |
| `exact_match` | boolean | Normalized equality |
| `semantic_error` | boolean | Human-marked meaning-changing error |
| `semantic_error_categories` | array of enum | `negation`, `number_quantity`, `named_entity`, `polarity_intent`, `omission`, `hallucination`, `other` |
| `semantic_error_note` | string | Examples/notes |
| `source_urdu_mismatch`, `audio_issue` | boolean | Flags |
| `flags` | object | English islands, numbers, domain confirmation, notes |
| `kit_version` | string | Version |
| `silver_audio_sha256` | string(64 hex) | Audio integrity |

Audit mode uses the same layout, with banner `SILVER AUDIT — TRAIN — NOT TEST`, silver transcript
prefilled, and semantic-error fields required before save. Audit clips never enter the test
manifest or IAA subset.

## 8. Merge and validation rules

A Colab merge job (`merge_review.py`) reads all reviewer exports and events:

1. Verify JSON schema of each record, 64-hex hashes, `clip_id` in pool, and `audio_sha256` match.
2. Reject duplicate `(clip_id, reviewer_role, revision)` or lower-revision overwrite; latest
   revision wins only for the same reviewer/clip, and all revisions stay in the raw log.
3. Enforce accept invariants:
   - `listened_full=true` unless `qc_override=true` with reason and QC hash.
   - `domain_confirmed=true`, `english_islands_reviewed=true`, `numbers_reviewed=true`.
   - All low-agreement spans resolved; `needs_adjudication=false` for final H.
   - `accept_unchanged` has `final_transcript == consensus_transcript` (prefer `edit_ops_count == 0`;
     edits that were undone are allowed but logged).
   - `accept_edited` has `final_transcript != consensus_transcript`.
   - Rejects have `final_transcript=null`; `reject_other` has a note.
   - `normalized_transcript` recomputed server-side matches export (using pinned normalizer).
4. For IAA clips, require both `primary` and `second` exports with `blinded=true` for second, and an
   adjudication record; compute pre-adjudication IAA from A/B only.
5. Merge into `merged/review_merged_v1.jsonl`, sorted by `clip_id`, canonical JSON, and compute
   `review_export_merged_sha256` for the freeze. Merge adjudication and audit separately.
6. Produce `review_report.json`: counts, median/percentile times, coverage distribution, unchanged
   accept rate, rejects by reason, QC overrides, flags, per-reviewer and per-cell summaries. Do not
   include raw reviewer IDs.

## 9. Modes

| Mode | Pool | Prefill | Blinding | Export |
|---|---|---|---|---|
| `test_primary` | Active + reserve test pool | WP-VER consensus | No (other reviewers hidden) | `review_export_v1` (role primary) |
| `test_iaa_second` | Pre-registered 60 IAA clips | Same consensus | Yes; no R1 data in client | `review_export_v1` (role second, blinded true) |
| `adjudication` | IAA + flagged clips | Both transcripts side by side | Adjudicator sees A/B | `adjudication_export_v1` |
| `audit_primary` / `audit_second` | 320 main + 80 enriched silver train clips (420 + 80 after Stage 2) | Silver label | Second audit blinded | `audit_export_v1` |

The assignment service enforces that a `test_iaa_second` session cannot request a clip outside the
60-clip IAA list and cannot fetch primary exports. It also enforces that `audit_*` sessions cannot
open test-pool clips.

## 10. QC dashboard and alarms

The kit exposes a read-only QC dashboard (Colab only) with:

- Per reviewer: clips saved, median/90th-percentile time, coverage <0.95 count, saves <15 s,
  unchanged-accept rate (rolling 20), reject reasons, QC overrides.
- Per cell (`source x domain`): accepted/needed, pending, rejected, replacements remaining, speaker
  count, duration-band counts, hour totals.
- IAA status: 60/60 double-reviewed, adjudicated, changed rate; no labels shown before both saved.
- Audit status: main/enriched counts, weighted WER, semantic error rate, CIs, Stage 2 trigger.
- Alarms: save <15 s; coverage <0.95 accepted; unchanged rate >70% in rolling 20; median time <30 s;
  speaker >5 clips; cell overshoot; IAA second reviewer opened a non-IAA clip; audit clip opened in
  test mode.

## 11. Accessibility and ergonomics

- Transcript and controls use at least 16 px text; high-contrast theme; flags use icon + underline,
  not color alone.
- Source Urdu panel uses `dir="rtl"` and an Urdu-capable font; transcript editor remains LTR.
- Audio player supports keyboard-only use; visible focus ring; no drag-only interaction.
- Session timer/breaks: after 60 min the kit shows a break reminder; after 90 min it stops opening
  new clips until the reviewer acknowledges a break (existing draft is saved).
- All buttons have tooltips with shortcuts; help overlay (`Alt+?`) lists conventions and rejection
  rules.

## 12. Implementation checklist (acceptance for the kit)

- [ ] Loads `test_pool.jsonl` + `review_sidecar.jsonl`; validates spans, 4–5 candidates from >=3
      model families, and >=2 ASR hypotheses.
- [ ] Streams FLAC from Colab; no download URL; waveform + 250 ms coverage bins.
- [ ] Prefills consensus; renders low-agreement spans, source script/Urdu, ASR diffs, candidates,
      English-island and number badges.
- [ ] Enforces `listened_full`, domain confirmation, span resolution, reviewed flags for accept.
- [ ] Implements all shortcuts and buttons; no shortcut fires while typing plain text.
- [ ] Writes append-only `review_export_v1`, `adjudication_export_v1`, `audit_export_v1`, and
      `events` JSONL with hashed reviewer IDs and no token/PII.
- [ ] Enforces IAA blinding and mode separation server-side.
- [ ] Merge job validates invariants, computes `review_export_merged_sha256`, and emits
      `review_report.json`.
- [ ] QC dashboard/alarms work; no raw audio or exports are copied to the repo.
