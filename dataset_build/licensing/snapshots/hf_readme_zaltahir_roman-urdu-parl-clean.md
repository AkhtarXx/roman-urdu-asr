---
license: apache-2.0
language:
- ur
task_categories:
- translation
tags:
- transliteration
- roman-urdu
- urdu
size_categories:
- 1M<n<10M
configs:
- config_name: default
  data_files:
  - split: train
    path: train.jsonl
  - split: validation
    path: validation.jsonl
---

# Roman-Urdu-Parl, cleaned

1,620,201 Urdu ↔ Roman Urdu sentence pairs (plus 1,000 for validation), filtered from
[Roman-Urdu-Parl](https://huggingface.co/datasets/Mavkif/Roman-Urdu-Parl-split) (6.3M rows). Roman Urdu is Urdu
typed in Latin letters, the way most Pakistanis write on their phones.

| Urdu | Roman Urdu |
| --- | --- |
| اس کوتاہی کا نتیجہ یہ ہوتا تھا کہ سخت سردی میں ان کا زندہ رہنا مشکل ہوجاتا تھا | is kotahi ka nateeja yee hota tha ke sakht sardi mein un ka zindah rehna mushkil hojata tha |
| جی بالکل ٹھیک کہا آپ نے اغلاط ہی اغلاط | jee bilkul theek kaha aap ne aghlat he aghlat |
| شمشاد بھیا میں نے بھی چائے پینی ہے | Shamshad bhiya mein ne bhi chaye penny hai |
| ہیں بھاگتے کہ گویا تعاقب میں ہے اجل | hain bhagtay ke goya taqub mein hai ajal |
| اچھا چلیں آپ نام لکھ دیں | acha chalein aap naam likh den |
| اب موت بھی ڈرتی ہے اس دیس کے لوگوں سے | ab mout bhi darti hai is dais ke logon se |

## Why a cleaned version

Roman-Urdu-Parl was enlarged by machine-substituting word variants, and that broke a large share of rows. For many
common words the *wrong* romanization is the majority: یہ (yeh) appears as "ki" in 70% of its rows, ہاتھ (haath) as
"ke" in 85%, کہوں (kahoon) as "kaisay" in 95%, رانا (Rana) as "pakistani" in 63%. Frequency-based filtering cannot
fix errors that are the majority, so this version checks *sound* instead.

## How it was cleaned

1. Exact duplicates removed; text normalized (Urdu letter variants, invisible characters, whitespace).
2. Both sides in their own script, the same number of words (so words line up one-to-one), and no ALL-CAPS words
   (in this corpus they mark machine-inserted variants: "KA", "HAI").
3. **Every word pair must sound alike**:
   - its consonants match closely (vowels, h, و/ی ignored, since Roman Urdu spells those freely; ش "sh" kept apart
     from س "s"): یہ/"yeh" passes; رانا/"pakistani", دنیا/"ne", سکتے/"satke", خوشی/"khusi" fail;
   - its first sound matches: ہی/"hi" passes, ہی/"yee" fails; جاتے/"jatay" passes, جاتے/"atay" fails;
   - a و inside the Urdu word appears as o/u/w/v: کوئی/"koi" passes, کوئی/"ki" fails;
   - no machine artifacts such as "kkh" or "fh" (خدا/"kkhuda", محفل/"mehfhil");
   - ملک is "mulk" (country) or the name "Malik"; lowercase "malik", the corpus's substitution in 84% of its rows,
     is rejected.

   These rules were found by auditing the 300 most frequent words: before them, the *wrong* form was the majority
   for دنیا, سکتے, جاتے, ملک, خوشی and خدا; after them, the correct form is (duniya 100%, khushi 96%, mulk 79%).
4. Sentences from the [Dakshina](https://github.com/google-research-datasets/dakshina) Urdu dev/test sets were
   removed, so Dakshina stays a clean test set for models trained on this data.

About 45% of the unique pairs pass. The code is in `scripts/prepare.py` (run with `--train-size 0`).

## Quality

Common Urdu words are now romanized correctly (see the audit above). A spot check of 40 random rows found the
remaining flaws in about 1 row in 5, almost all of one kind: **English loanwords and foreign names spelled letter by
letter** (کینٹکی "kintki" for Kentucky, ایڈیٹوریل "ayditoril" for editorial, ممبروں "mmbron" for members), plus a few
odd short-word spellings (یہ as "yy"). Spelling also varies by writer ("hamaray" / "hmary"), which is normal for
Roman Urdu. Text comes from the original corpus: news, Wikipedia, poetry, blog and forum comments.

## Use

```python
from datasets import load_dataset
ds = load_dataset("zaltahir/roman-urdu-parl-clean")
```

Rows are in random order. Used to train
[qwen3.5-0.8b-urdu-romanizer](https://huggingface.co/zaltahir/qwen3.5-0.8b-urdu-romanizer) on the first rows of `train`.

## Source and license

Derived from Roman-Urdu-Parl via the
[Mavkif/Roman-Urdu-Parl-split](https://huggingface.co/datasets/Mavkif/Roman-Urdu-Parl-split) re-split
(Apache-2.0), whose train/validation separation is kept. Please cite the original corpus:

> Mehreen Alam and Sibt ul Hussain. 2022. Roman-Urdu-Parl: Roman-Urdu and Urdu Parallel Corpus for Urdu Language Understanding. ACM Transactions on Asian and Low-Resource Language Information Processing 21(1).
