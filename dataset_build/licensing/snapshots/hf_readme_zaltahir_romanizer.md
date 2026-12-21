---
license: apache-2.0
language:
- ur
base_model: Qwen/Qwen3.5-0.8B
pipeline_tag: text-generation
library_name: transformers
tags:
- transliteration
- roman-urdu
- urdu
- lora
datasets:
- zaltahir/roman-urdu-parl-clean
---

# Qwen3.5-0.8B Urdu → Roman Urdu romanizer

Writes Urdu (Perso-Arabic script) in Roman Urdu, the Latin-letter Urdu most Pakistanis type:

> اپنا ملک چھوڑ کر پاکستان آ گیا ہو → apna mulk chhor kar pakistan aa gaya ho

[Qwen/Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) fine-tuned with LoRA (rank 64, all linear
layers, merged into the weights) on 50,000 pairs of
[zaltahir/roman-urdu-parl-clean](https://huggingface.co/datasets/zaltahir/roman-urdu-parl-clean), 1 epoch,
learning rate 0.0002, 64 sentences per update. Trained on one RTX 5060 Ti (16 GB).

## Results

Test set: [Dakshina](https://github.com/google-research-datasets/dakshina) Urdu, 4,844 sentences
romanized by native speakers (sentences up to 80 words), never seen in training. Scores after lowercasing and
removing punctuation.

| Model | CER ↓ | WER ↓ | char-BLEU ↑ | chrF ↑ |
| --- | --- | --- | --- | --- |
| Qwen3.5-0.8B, untouched (same prompt) | 84.0% | 102.4% | 2.3 | 2.1 |
| GPT-4o mini, zero-shot \* | — | — | 75.1 | 68.0 |
| m2m100, trained on Roman-Urdu-Parl \* | — | — | 68.7 | 61.8 |
| m2m100, trained on Roman-Urdu-Parl + Dakshina data \* | — | — | 78.5 | — |
| **This model** (0.8B, 50k training pairs) | 13.5% | 40.9% | 76.2 | 69.2 |

\* Reported in [arXiv 2503.21530](https://arxiv.org/abs/2503.21530) (m2m100 rows: the paper's models without MLM
pre-training, except the last, its best Dakshina result), not re-run by us. That paper's Dakshina test split and
text normalization may differ from ours (it lists a 500-sentence test set), so treat those rows as indicative.
"—" = not reported.

Roman Urdu has no standard spelling ("nahi" / "nahin"), so no system matches a single human reference exactly:
compare systems, don't expect 0% error.

## Use

Needs `transformers` 5.x (Qwen3.5 support). Use exactly this prompt; it is the one the model was trained with.

```python
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

repo = "zaltahir/qwen3.5-0.8b-urdu-romanizer"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForCausalLM.from_pretrained(repo, dtype=torch.bfloat16, device_map="auto")

PROMPT = ("Write this Urdu text in Roman Urdu (Urdu in Latin letters, the way Pakistanis type it). "
          "Reply with the Roman Urdu only.\n\n{}")
text = tok.apply_chat_template([{"role": "user", "content": PROMPT.format("یہ ایک سوالیہ نشان بنا ہوا ہے")}],
                               tokenize=False, add_generation_prompt=True, enable_thinking=False)
ids = tok(text, return_tensors="pt").to(model.device)
out = model.generate(**ids, max_new_tokens=128, do_sample=False)
print(tok.decode(out[0][ids.input_ids.shape[1]:], skip_special_tokens=True))
```

## Limitations

- Trained on text from news, Wikipedia, poetry and forums: its spelling follows that mix, not one standard.
- Rare names and English loanwords are the most common errors: they come out spelled letter by letter
  (کالج "kalij" instead of "college", فریڈ "free" instead of "Fred").
- Urdu script usually omits short vowels, so some words are ambiguous without context (چین: Cheen/China or chain/peace).
- Built as a helper: it writes Roman Urdu training labels for an Urdu speech-recognition model.
