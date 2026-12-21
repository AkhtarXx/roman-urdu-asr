# Note: IndicVoices (ai4bharat/IndicVoices)

Checked live: 2026-12-20 UTC. Snapshots: `snapshots/hf_api_metadata.json`, `snapshots/hf_indicvoices_gated_notice.txt`.
Verdict: **CONDITIONAL** — CC-BY-4.0, gated auto; Indian Urdu, not Pakistani → OOD evaluation only per BLUEPRINT.

## Facts

- Repo: `ai4bharat/IndicVoices`, revision `c96f9088f138cf89d419da7e8e643e1f05c00a87`, created 2025-03-06, last modified 2026-06-15, **gated: "auto"**, total file size ~745 GB.
- License: **CC-BY-4.0** (HF API `license: cc-by-4.0`; public dataset page "License" section: *"This dataset is released under the CC BY 4.0."*).
- Gate: *"You need to agree to share your Hugging Face information to access this dataset"* — login + accept required. Unauthenticated raw README fetch returns "Access to dataset ai4bharat/IndicVoices is restricted…". The exact gate text was **not reviewed** (no HF token used) → **unverified** whether the gate adds terms beyond CC-BY-4.0.
- Paper: arXiv:2403.01926; ACL Findings 2024 (Javed et al.). Contacts on card: tahir@cse.iitm.ac.in, miteshk@cse.iitm.ac.in.
- Content: 23.7K hours total (8% read, 76% extempore, 15% conversational), 11.2K hours transcribed as of 2025-12-23, 51K speakers, 400+ Indian districts, 22 languages of India.
- Urdu config: **255,626 train + 3,383 valid** rows. Features include `audio_filepath, text, duration, lang, samples, verbatim, normalized, speaker_id, scenario, task_name, gender, age_group, job_type, qualification, area, district, state, occupation, verification_report, unsanitized_verbatim, unsanitized_normalized`.
- Full-length audio also offered as `v1..v5_<LANGUAGE>_train.tgz` archives on `iv-release.objectstore.e2enetworks.net`.

## Assessment

- License is permissive CC-BY-4.0; attribution required; no non-commercial clause found.
- Domain mismatch: Indian Urdu (India, 22 scheduled languages), not Pakistani Roman-Urdu. BLUEPRINT: skip core; optional OOD eval only. Do not label it Pakistani.
- Gate acceptance is a condition; if used, accept while logged in, save the gate text into `licensing/snapshots/`, and record acceptance date/account.

## Recommendation

- v1.0 core: exclude (per BLUEPRINT).
- Optional: OOD evaluation only, after gate acceptance, with attribution per `ATTRIBUTION.md`.
