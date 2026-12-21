---
license: cc-by-4.0
language:
- ur
- en
task_categories:
- automatic-speech-recognition
pretty_name: Roman-Urdu / English code-switched speech (UrduSpeech, re-transcribed)
size_categories:
- 1K<n<10K
tags:
- code-switching
- roman-urdu
- urdu
- speech
source_datasets:
- ASLP-lab/UrduSpeech
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train-*.parquet
  - split: validation
    path: data/validation-*.parquet
dataset_info:
  features:
  - name: audio
    dtype:
      audio:
        sampling_rate: 16000
  - name: clip_id
    dtype: string
  - name: text
    dtype: string
  - name: text_tagged
    dtype: string
  - name: source_text
    dtype: string
  - name: speaker
    dtype: string
  - name: category
    dtype: string
  - name: duration_s
    dtype: float32
  - name: source
    dtype: string
  - name: human_corrected
    dtype: bool
  - name: flagged
    dtype: bool
---

# Roman-Urdu / English code-switched speech

This dataset is Urdu–English code-switched speech with transcripts **written in Roman Urdu**: Urdu is written in
the Latin alphabet, the way people type it in chats, and English words keep their normal spelling. For example:

> pagal hui pari hai ke ek aur retired player jis ko ipl mein ...

The audio comes from [UrduSpeech](https://huggingface.co/datasets/ASLP-lab/UrduSpeech), which ships transcripts in Urdu
script. We re-transcribed every clip into Roman Urdu under one fixed spelling convention, and corrected the transcripts
by listening. The dataset was built for a final-year project on code-switched speech recognition for a voice-controlled
desktop agent, and it is the training data for the models listed below.

| Split | Clips | Hours | Speakers |
|---|---|---|---|
| train | 4,596 | 10.21 | 1,649 |
| validation | 130 | 0.43 | 5 |

The validation split is the same 5 English-heavy speakers in every training run, and none of them appear in train.

## What is in it

| Source (UrduSpeech subset) | Clips | Hours | Content |
|---|---|---|---|
| `benchmark/US-benchmark-CS` | 1,158 + 130 validation | 2.89 + 0.43 | code-switched, human-checked benchmark |
| `corpus` code-switched (US-CS) | 2,454 | 5.92 | code-switched |
| `corpus` standard Urdu (US-Std) | 492 | 0.85 | pure Urdu, so plain Urdu does not degrade |
| `corpus` Pakistani English (US-EngPk) | 492 | 0.56 | pure English, so plain English does not degrade |

Clips are 16 kHz mono FLAC, all shorter than 30 s (8 s on average). Categories include interviews, podcasts, vlogs,
dramas, films, comedy shows, roadside interviews, reviews, food and news.

## Fields

| Field | Meaning |
|---|---|
| `audio` | 16 kHz mono audio |
| `text` | Roman-Urdu transcript (lower case, no punctuation): the training target |
| `text_tagged` | the same transcript with English words in `[brackets]` |
| `source_text` | the original UrduSpeech transcript in Urdu script |
| `clip_id`, `speaker`, `category` | UrduSpeech identifiers. Some category labels have spelling variants, e.g. VLOG / VLOGS |
| `duration_s` | clip length in seconds |
| `source` | which UrduSpeech subset the clip came from |
| `human_corrected` | `true` if a person fixed the transcript after listening |
| `flagged` | `true` if an automatic check flagged the clip; it was then listened to and kept |

## How the transcripts were made

1. **Lexicon.** Every Urdu-script word type (3,816 in round 1) got a proposed Roman spelling from an LLM
   (Claude Sonnet). We accepted or corrected each one by hand, and wrote general spelling rules
   (e.g. `main` = I vs `mein` = in).
2. **Conversion.** We first converted each clip deterministically from the lexicon. Then the LLM resolved
   context-dependent words, a validator checked every line against the draft, and we answered the remaining questions.
3. **Automatic check.** In round 1, Whisper large-v3-turbo transcribed every clip. In round 2, our round-1 fine-tuned
   models did. Clips with a high CER against our transcript were flagged.
4. **Listening review.** We listened to the flagged clips and corrected or dropped them: 420 clips in round 1 and
   1,030 in round 2. We also spot-checked a random 100 unflagged clips. Of these, 9% needed a fix, which is 0.35% of
   their words.
5. **Look-alike pairs.** Words like is/us and in/un are spelled the same in Urdu script. Their vowel comes from the
   audio, decided by Whisper where it agreed with our transcript.

In total, 683 clips were dropped because the audio did not match the transcript, or the clip was mostly Hindi or noise.

## Known limits

- A clip that was neither flagged nor spot-checked can still have transcript errors.
- The round-2 check used our own round-1 models, so it is not an independent check.
- Roman Urdu has no standard spelling. These transcripts follow our convention, and other datasets will spell some
  words differently.

## Results with this data

These are fine-tuned on this dataset, and scored on our own held-out test set (427 recordings from 6 speakers, not
part of this dataset):

| Model | Test WER | Validation WER |
|---|---|---|
| Whisper large-v3-turbo, zero-shot (Roman-Urdu prompt) | 0.358 | — |
| Whisper large-v3-turbo, fine-tuned (LoRA, encoder + decoder) | **0.149** | 0.120 |
| Whisper small, fine-tuned (LoRA, encoder + decoder) | 0.191 | 0.125 |
| omniASR CTC-1B, fine-tuned (bottom half frozen) | 0.218 | 0.148 |

## License and credit

This dataset is licensed CC-BY-4.0, the same as UrduSpeech. The audio and the original Urdu-script transcripts belong
to the UrduSpeech authors. Please cite them:

> Haq, Zhu, Hu, He, Xie. *UrduSpeech: A 156-Hour Urdu Speech Corpus with 12-Dimension Paralinguistic Annotations.*
> arXiv:2605.17846.

The Roman-Urdu transcripts, the corrections and the selection are our work, released under the same license.
