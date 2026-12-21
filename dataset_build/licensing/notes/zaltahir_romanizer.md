# Note: zaltahir/qwen3.5-0.8b-urdu-romanizer — Apache-2.0 tool with a third-party data chain

Checked live: 2026-12-20 UTC. Snapshots: `snapshots/hf_readme_zaltahir_romanizer.md`, `snapshots/hf_readme_zaltahir_roman-urdu-parl-clean.md`, `snapshots/hf_readme_mavkif_roman-urdu-parl-split.md`, `snapshots/hf_api_metadata.json`.
Verdict: **ALLOWED** as a romanization candidate/tool (not as training data by itself). See `blockers.md` B-08.

## Model

- Repo: `zaltahir/qwen3.5-0.8b-urdu-romanizer`, revision `dfeb24222b09d1b8b09e6c4515c3796e63e5715a` (created 2026-11-19, last modified 2026-11-23), not gated.
- License: **Apache-2.0** declared in README YAML (`license: apache-2.0`). **No LICENSE file in the repo.** Files: `.gitattributes`, `README.md`, `chat_template.jinja`, `config.json`, `generation_config.json`, `model.safetensors` (1,504,827,608 bytes), `tokenizer.json`, `tokenizer_config.json`.
- `config.json`: `architectures: ["Qwen3_5ForCausalLM"]`, bfloat16.
- Base: `Qwen/Qwen3.5-0.8B` (revision `2fc06364715b967f1860aea9cf38778875588b17`), Apache-2.0 with verified Apache License 2.0 LICENSE file.
- Training: LoRA rank 64 on all linear layers, merged; 50,000 pairs from `zaltahir/roman-urdu-parl-clean`; 1 epoch, LR 0.0002; one RTX 5060 Ti.
- Card results: Dakshina Urdu test (4,844 sentences): CER 13.5%, WER 40.9%, char-BLEU 76.2, chrF 69.2 (untouched Qwen3.5-0.8B: CER 84.0%, WER 102.4%).
- Card limitations: spelling follows a mix of news/Wikipedia/poetry/forums; English loanwords and rare names often spelled letter-by-letter (`کالج` → "kalij" instead of "college"); Urdu script omits short vowels (ambiguity); "Built as a helper: it writes Roman Urdu training labels for an Urdu speech-recognition model."

## Data chain

1. `zaltahir/roman-urdu-parl-clean` — revision `f1f7912dafdd5f9936a9f0d00777a4eb6fa82851` (2026-11-23), **Apache-2.0**, not gated. 1,620,201 train pairs + 1,000 validation; filtered from `Mavkif/Roman-Urdu-Parl-split` (6.3M rows) by sound-based rules; Dakshina Urdu dev/test removed.
2. `Mavkif/Roman-Urdu-Parl-split` — revision `b9ef670661582b5f17eff68b4e65fbe25f3cb0b9` (2024-11-10), **Apache-2.0**, not gated. A re-split of the original Roman-Urdu-Parl corpus.
3. Original **Roman-Urdu-Parl** — Mehreen Alam and Sibt ul Hussain, "Roman-Urdu-Parl: Roman-Urdu and Urdu Parallel Corpus for Urdu Language Understanding", ACM TALLIP 21(1), 2022, DOI 10.1145/3464424; 6,365,808 sentence pairs.
   - **Unverified:** the license at the original authors' distribution (the Apache-2.0 claim comes from the third-party re-split card). Not a blocker for using the model as a tool, but recorded for transparency.

## Compliance notes

- Using the model to generate Roman-Urdu annotation candidates: allowed (Apache-2.0 imposes no output restrictions).
- Redistributing the model or a merged derivative (e.g. Colab `romanizer-lora-merged`): include the Apache-2.0 license text, retain attribution to Qwen and zaltahir, and state changes made. The missing LICENSE file in the zaltahir repo is covered by the card's `license: apache-2.0` declaration; use `licenses/Apache-2.0.txt`.
- Provenance to record for `romanizer-lora-merged` (WP-ROM): base model + revision, adapter, training data. If it is derived from Qwen3.5-0.8B, release is compatible with Apache-2.0.
- Quality caveat: BLUEPRINT treats the 0.8B romanizer as one weak voter, not an authority. Its card itself reports WER 40.9% on Dakshina Urdu and English-loanword spelling errors — consistent with needing multiple candidate models + consensus + human audit.
