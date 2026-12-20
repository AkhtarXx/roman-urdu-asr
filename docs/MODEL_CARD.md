# Model Card — Roman Urdu Whisper Large-v3-Turbo (LoRA)

## Model details

| Field | Value |
|---|---|
| Base model | [`openai/whisper-large-v3-turbo`](https://huggingface.co/openai/whisper-large-v3-turbo) (809M) |
| Adapter | LoRA, rank 32, alpha 32, dropout 0.05 |
| Target modules | `q_proj`, `v_proj` (encoder + decoder) |
| Trainable parameters | 6,553,600 (0.80%) |
| Languages | Urdu (Romanized), Urdu–English code-switching |
| Adapter license | Apache-2.0 |
| Base-model license | Apache-2.0 |
| Training data | [`Azizkhan22/roman-urdu-cs-asr`](https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr) (CC-BY-4.0) |
| Training hardware | Google Colab, NVIDIA T4 16 GB |
| Training recipe | 1 epoch, 288 optimizer steps, batch 4 × grad-accum 4, LR 1e-3, fp16 |

## Intended use

Transcribe spoken Pakistani Urdu into **Roman Urdu (Latin script)**, the way people type
on WhatsApp and social media. It handles Urdu–English code-switching and keeps English
words in Latin letters.

**Not intended for:** translation, Urdu-script output, medical/legal decisions, or
surveillance.

## Training data

`Azizkhan22/roman-urdu-cs-asr` contains 10.21 h of Pakistani Urdu–English code-switched
speech (4,596 clips, 1,649 speakers) with human-checked Roman-Urdu transcripts. The audio
comes from UrduSpeech (156 h, CC-BY-4.0); the Roman transcripts and corrections are the
dataset author's work.

## Evaluation

Held-out validation split: 130 clips from 5 unseen English-heavy speakers.
WER is spelling-normalized (lower-case, punctuation removed).

| Checkpoint | Validation WER | CER | Latin-script ratio |
|---|---:|---:|---:|
| Step 100 | 14.90% | — | 99.85% |
| **Step 200 (best)** | **12.20%** | **6.69%** | **99.84%** |
| Step 288 | 16.14% | — | 99.85% |

The released adapter is the **step-200 checkpoint** (lowest validation WER). The step-288
checkpoint was worse, which is why checkpoint selection matters.

Dataset authors' reference: 14.9% test WER / 12.0% validation WER with Whisper
large-v3-turbo LoRA.

## Usage

```python
import torch
from peft import PeftModel
from transformers import WhisperForConditionalGeneration, WhisperProcessor

base = "openai/whisper-large-v3-turbo"
processor = WhisperProcessor.from_pretrained(base, language="ur", task="transcribe")
processor.tokenizer.set_prefix_tokens(language="ur", task="transcribe")

model = WhisperForConditionalGeneration.from_pretrained(base, torch_dtype=torch.float16)
model = PeftModel.from_pretrained(model, "path/to/adapter")
model.eval()
```

See [`src/transcribe.py`](../src/transcribe.py) for a complete CLI with long-audio
chunking.

## Limitations

- Roman Urdu has no standard spelling; `hai`, `he`, `hy` are all valid.
- English loanwords and names are the weakest area.
- The training data is mostly broadcast/read speech; fast, noisy, or phone-call speech
  is harder.
- The model was trained on clips ≤30 s; use VAD-based chunking for long audio.
- Not a translator: it transcribes Urdu speech, it does not translate to English.

## Ethical considerations

- Do not use the model to transcribe people without consent.
- Evaluation on accented, conversational, and low-resource speech is limited.
- The base model and dataset carry their own licenses and provenance; review them before
  commercial deployment.

## Citation

```bibtex
@article{haq2026urduSpeech,
  title   = {UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations},
  author  = {Haq, I. and Zhu, Y. and Hu, K. and He, L. and Xie, L.},
  journal = {arXiv preprint arXiv:2605.17846},
  year    = {2026}
}
```

## License

Adapter weights: Apache-2.0. Base model: Apache-2.0. Training data: CC-BY-4.0.
