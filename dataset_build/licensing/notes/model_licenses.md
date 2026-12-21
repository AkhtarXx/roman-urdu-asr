# Note: Candidate local LLM / ASR model licenses

Checked live: 2026-12-20 UTC. Metadata: `snapshots/hf_api_metadata.json`. License texts: `licenses/`.
All revisions are Hugging Face commit SHAs recorded in `source_registry.json`.

## Summary

| Model | Revision (short) | Gated | License (live) | Verdict | Notes |
|---|---|---|---|---|---|
| Qwen/Qwen3.5-0.8B | `2fc06364…` | no | Apache-2.0 (LICENSE file verified) | allowed | pipeline_tag image-text-to-text; base `Qwen3.5-0.8B-Base` |
| Qwen/Qwen3.5-0.8B-Base | `dc7cdfe2…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-2B | `15852e8c…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-4B | `851bf6e8…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-9B | `c2022362…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-27B | `81a287ca…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-35B-A3B | `2508b243…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-122B-A10B | `dc4d3484…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3.5-397B-A17B | `84726181…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen3-1.7B | `70d244cc…` | no | Apache-2.0 (LICENSE file verified) | allowed | |
| Qwen/Qwen3-4B | `1cfa9a72…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen2.5-1.5B-Instruct | `989aa798…` | no | Apache-2.0 | allowed | |
| Qwen/Qwen2.5-7B-Instruct | `a09a3545…` | no | Apache-2.0 | allowed | |
| **Qwen/Qwen2.5-3B-Instruct** | `aa8e7253…` | no | **Qwen Research License (non-commercial)** | **conditional** | **Do not use for commercial/permissive release** |
| Qwen/Qwen3-ASR-1.7B | `7278e1e7…` | no | Apache-2.0 (README YAML; no LICENSE file in repo) | allowed | |
| Qwen/Qwen3-ASR-0.6B | `5eb14417…` | no | Apache-2.0 (README YAML) | allowed | |
| Qwen/Qwen3-ForcedAligner-0.6B | `c7cbfc20…` | no | Apache-2.0 (README YAML) | allowed | forced alignment / chunking |
| meta-llama/Llama-3.2-1B-Instruct | `92131767…` | **manual** | Llama 3.2 Community License | conditional | gate + attribution/naming/700M MAU |
| meta-llama/Llama-3.2-3B-Instruct | `0cb88a4f…` | **manual** | Llama 3.2 Community License | conditional | same |
| meta-llama/Llama-3.1-8B-Instruct | `0e9e39f2…` | **manual** | Llama 3.1 Community License | conditional | same |
| openai/whisper-large-v3 | `06f233fe…` | no | Apache-2.0 (HF card) | allowed | no LICENSE file in HF repo; GitHub code MIT |
| openai/whisper-large-v3-turbo | `41f01f3f…` | no | MIT (HF card) | allowed | |
| openai/whisper-medium | `abdf7c39…` | no | Apache-2.0 (HF card) | allowed | |
| openai/whisper-small | `973afd24…` | no | Apache-2.0 (HF card) | allowed | |

Not found: `Qwen/Qwen3.5-1.7B` (HF API returned HTTP 401 and it is absent from the Qwen3.5 model search). Qwen3.5 sizes verified: 0.8B, 0.8B-Base, 2B, 4B, 9B, 27B, 35B-A3B, 122B-A10B, 397B-A17B (+ FP8/GPTQ variants not individually vetted).

## Edge cases

### Qwen2.5-3B-Instruct — non-commercial
- YAML: `license: other`, `license_name: qwen-research`.
- LICENSE file: "Qwen RESEARCH LICENSE AGREEMENT, Release Date: September 19, 2024".
- "Non-Commercial" means "for research or evaluation purposes only"; grant is "FOR NON-COMMERCIAL PURPOSES ONLY"; "If you are commercially using the Materials, you shall request a license from us."
- Redistribution conditions: include the agreement, mark modified files, retain attribution notices ("Qwen is licensed under the Qwen Research License Agreement…").
- **Action:** remove from any candidate list; use Qwen2.5-1.5B-Instruct / Qwen2.5-7B-Instruct / Qwen3-1.7B (Apache-2.0) instead.

### Llama 3.2 / 3.1 — gated and conditional
- HF `gated: "manual"`; requires Meta approval.
- License grant is royalty-free, non-exclusive, worldwide; redistribution/derivatives require: provide a copy of the agreement; prominently display "Built with Llama"; retain attribution notice; if you use Llama materials or outputs to create/train/fine-tune/improve a distributed AI model, include "Llama" at the beginning of the model name; >700M MAU requires a separate Meta license; comply with the Acceptable Use Policy.
- Dataset use: if Llama is used only as a romanization voter to produce annotations, the dataset itself is not "Llama Materials"; but any distributed model trained/improved using Llama outputs triggers the naming clause. Decide whether Llama is worth it (see B-07).

### Model-family diversity for romanization candidates
- BLUEPRINT stage 4: K=4–5 candidates from ≥3 distinct model families.
- Qwen3.5, Qwen3, Qwen2.5 and the zaltahir model (Qwen3.5-0.8B LoRA) are all Qwen-derived → one family. Whisper is ASR, not a romanizer.
- Permissive non-Qwen LLM options were not vetted in this pass. Either accept Llama's gate/conditions or have WP-LIC verify additional permissive non-Qwen LLMs before adding them to the roster.

### Whisper labels
- Per HF cards: large-v3 Apache-2.0; large-v3-turbo MIT; medium Apache-2.0; small Apache-2.0. openai/whisper GitHub code MIT. All permissive; record the per-checkpoint license in manifests.

### Attribution when redistributing fine-tuned models
- `romanizer-lora-merged`, `qwen3-asr-1.7b-roman-clean`, any Whisper LoRA: include the base-model license text (Apache-2.0 / MIT), retain copyright/NOTICE, state changes.
- For `qwen3-asr-1.7b-roman-clean`: the base model is Apache-2.0, but if it was trained on UrduSpeech/Azizkhan audio, its use is separately constrained by the UrduSpeech MDC terms (B-01) — check before releasing weights or claiming commercial usability.
