# Roman Urdu Speech-to-Text

**Fine-tune Whisper large-v3-turbo to transcribe Pakistani Urdu speech into Roman Urdu (Latin script).**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/AkhtarXx/roman-urdu-asr/blob/main/notebooks/Roman_Urdu_ASR_Finetune.ipynb)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Dataset: CC BY 4.0](https://img.shields.io/badge/Dataset-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

---

## Why this project

Most speech-to-text systems return one of these when you speak Urdu:

| System | Output | Problem |
|---|---|---|
| Whisper, auto-detect | `मैं ठीक हूँ` | Hindi / Devanagari — not what Pakistanis type |
| Whisper, `language="ur"` | `میں ٹھیک ہوں` | Urdu script — correct, but not Roman |
| Translation mode | `I am fine` | Translates instead of transcribing |

Pakistanis type Roman Urdu: **`main theek hoon`**. This project fine-tunes Whisper to
produce exactly that — including **Urdu–English code-switching**, the way people actually
speak:

> *"Mera laptop kal update ho gaya tha, lekin WhatsApp par notification nahi aa rahi."*

---

## Demo

| Spoken input | Model output |
|---|---|
| `مجھے کل دفتر جانا ہے اور پھر بازار سے کچھ خریدنا ہے` | `mujhe kal daftar jana hai aur phir bazaar se kuch kharidna hai` |
| `میرا لیپ ٹاپ کل اپ ڈیٹ ہو گیا تھا، لیکن ابھی بھی واٹس ایپ پر نوٹیفکیشن نہیں آ رہی` | `mera laptop kal update ho gaya tha lekin abhi bhi whatsapp par notification nahi aa rahi` |

---

## Results

Reference numbers from the dataset authors, on a held-out test set of 427 recordings
from 6 unseen speakers:

| Model | Test WER | Validation WER |
|---|---:|---:|
| Whisper large-v3-turbo, zero-shot (Roman prompt) | 35.8% | — |
| **Whisper large-v3-turbo, LoRA (encoder + decoder)** | **14.9%** | 12.0% |
| Whisper small, LoRA | 19.1% | 12.5% |
| omniASR CTC-1B, fine-tuned | 21.8% | 14.8% |

This repository reproduces the **turbo + LoRA** recipe in a single Colab notebook.

### This repository's run

Measured on the 130-clip held-out validation split (spelling-normalized WER):

| Checkpoint | Validation WER | CER | Latin-script ratio |
|---|---:|---:|---:|
| Step 100 | 14.90% | — | 99.85% |
| **Step 200 (best)** | **12.20%** | **6.69%** | **99.84%** |
| Step 288 | 16.14% | — | 99.85% |

> **Status:** released. The best adapter (step 200) scores **12.20% WER / 6.69% CER /
> 99.84% Latin** on the 130-clip held-out validation split. Download it from the
> [v0.1.0 release](https://github.com/AkhtarXx/roman-urdu-asr/releases/tag/v0.1.0).

---

## Quickstart

### Option A — Google Colab (recommended)

1. Open [`notebooks/Roman_Urdu_ASR_Finetune.ipynb`](notebooks/Roman_Urdu_ASR_Finetune.ipynb)
   in Colab.
2. `Runtime → Change runtime type → T4 GPU`.
3. `Runtime → Run all`.

Training takes roughly **1.5–2 hours for 2 epochs** on a free T4. The notebook covers
data loading, preprocessing, LoRA training, evaluation, inference, and CPU export.

### Option B — Local GPU

```bash
git clone https://github.com/AkhtarXx/roman-urdu-asr.git
cd roman-urdu-asr
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/train.py \
  --output-dir runs/whisper-turbo-roman-urdu \
  --epochs 2 \
  --batch-size 4 \
  --grad-accum 4
```

### Option C — Transcribe with a trained adapter

```bash
python src/transcribe.py \
  --adapter runs/whisper-turbo-roman-urdu \
  --audio path/to/voice-note.wav
```

---

## Dataset

**[`Azizkhan22/roman-urdu-cs-asr`](https://huggingface.co/datasets/Azizkhan22/roman-urdu-cs-asr)**

| Property | Value |
|---|---|
| Audio | 10.21 h train + 0.43 h validation |
| Clips | 4,596 train / 130 validation |
| Speakers | 1,649 train / 5 held-out validation speakers |
| Domain | Pakistani Urdu–English code-switched speech |
| Transcripts | **Roman Urdu**, lower-case, human-checked |
| License | CC-BY-4.0 |
| Size | 727 MB |

The audio comes from **UrduSpeech** (156 h, CC-BY-4.0); this dataset re-transcribes a
subset into Roman Urdu and corrects it by listening. Categories include interviews,
podcasts, dramas, films, comedy shows, food, news, and roadside interviews.

### Why train on Roman labels directly?

Urdu script omits short vowels, so `ممکن ہے` can only be mechanically romanized as
`mmkn hy` — never `mumkin hai`. Training directly on Roman transcripts avoids that
information loss. If you need more data, romanize UrduSpeech's 89.4 h code-switched split
with a neural romanizer such as
[`zaltahir/qwen3.5-0.8b-urdu-romanizer`](https://huggingface.co/zaltahir/qwen3.5-0.8b-urdu-romanizer).

---

## Training recipe

| Item | Value |
|---|---|
| Base model | `openai/whisper-large-v3-turbo` (809M) |
| Adapter | LoRA, `r=32`, `alpha=32`, dropout 0.05 |
| Target modules | `q_proj`, `v_proj` (encoder + decoder) |
| Trainable params | ~6.55M (**0.8%**) |
| Effective batch | 16 (4 × grad-accum 4) |
| Learning rate | 1e-3, warm-up 200 |
| Epochs | 2 |
| Precision | fp16 on T4; bf16 on A100/L4 |
| Eval / save | every 100 steps |
| Output | adapter (~26 MB) + merged model (~1.6 GB) |

---

## Evaluation

We report three metrics:

| Metric | Why |
|---|---|
| **WER** | Word error rate after lower-casing and punctuation removal |
| **CER** | Character error rate — more stable for Roman-Urdu spelling variants |
| **Latin ratio** | Share of output characters that are Latin letters; should be ~1.0 |

A model with 20% WER but 40% Latin output is broken. Always check the script metric.

---

## Export for CPU

The notebook includes a one-command export:

```bash
ct2-transformers-converter \
  --model runs/whisper-turbo-roman-urdu-merged \
  --output_dir runs/whisper-turbo-roman-urdu-ct2 \
  --quantization int8_float16 \
  --copy_files tokenizer.json preprocessor_config.json
```

Then run it with `faster-whisper`:

```python
from faster_whisper import WhisperModel

model = WhisperModel("runs/whisper-turbo-roman-urdu-ct2", device="cpu", compute_type="int8")
segments, info = model.transcribe("voice-note.wav", language="ur", beam_size=5)
print(" ".join(s.text.strip() for s in segments))
```

---

## Repository structure

```
roman-urdu-asr/
├── notebooks/
│   └── Roman_Urdu_ASR_Finetune.ipynb   # main Colab notebook
├── src/
│   ├── train.py                        # CLI training script
│   ├── evaluate.py                     # WER/CER/script-fidelity evaluation
│   └── transcribe.py                   # adapter inference
├── requirements.txt
├── LICENSE
└── README.md
```

---

## Limitations

- **Roman Urdu has no standard spelling.** `hai`, `he`, `hy` are all valid; normalize
  spelling before scoring.
- **English loanwords and names** are the weakest area (`laptop`, `WhatsApp`,
  `notification`, brand names).
- **Read speech vs. conversation.** The training data is mostly broadcast/read speech.
  Fast, noisy, overlapping, or phone-call speech will be harder.
- **Long audio.** The model was trained on ≤30 s clips; use VAD-based chunking for
  meetings, lectures, or long voice notes.
- **Not a translator.** The model transcribes; it does not translate Urdu to English.
- **License.** Code: Apache-2.0. Dataset: CC-BY-4.0. Base model: MIT (Whisper large-v3-turbo). Check the
  dataset and base-model licenses before commercial deployment.

---

## Citation

If you use this repository, please cite the dataset and the models:

```bibtex
@article{haq2026urduSpeech,
  title   = {UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations},
  author  = {Haq, I. and Zhu, Y. and Hu, K. and He, L. and Xie, L.},
  journal = {arXiv preprint arXiv:2605.17846},
  year    = {2026}
}
```

```bibtex
@inproceedings{radford2022whisper,
  title     = {Robust Speech Recognition via Large-Scale Weak Supervision},
  author    = {Radford, Alec and Kim, Jong Wook and Xu, Tao and Brockman, Greg and McLeavey, Christine and Sutskever, Ilya},
  booktitle = {International Conference on Machine Learning},
  year      = {2022}
}
```

```bibtex
@inproceedings{hu2021lora,
  title     = {LoRA: Low-Rank Adaptation of Large Language Models},
  author    = {Hu, Edward J. and Shen, Yelong and Wallis, Phillip and Allen-Zhu, Zeyuan and Li, Yuanzhi and Wang, Shean and Wang, Lu and Chen, Weizhu},
  booktitle = {International Conference on Learning Representations},
  year      = {2022}
}
```

---

## License

| Component | License |
|---|---|
| This repository's code | [Apache-2.0](LICENSE) |
| `Azizkhan22/roman-urdu-cs-asr` | CC-BY-4.0 |
| `openai/whisper-large-v3-turbo` | MIT |

---

## Contributing

Issues and pull requests are welcome. If you train on a new dataset, please include:

- dataset name, hours, and license;
- WER, CER, and Latin-script ratio;
- GPU, batch size, and epochs;
- a few qualitative examples (reference vs. hypothesis).

**Built with ❤️ for the Pakistani developer community.**
