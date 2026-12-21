---
dataset_info:
  features:
  - name: audio
    dtype:
      audio:
        sampling_rate: 16000
  - name: raw_transcription
    dtype: string
  - name: transcription
    dtype: string
  splits:
  - name: validation
    num_bytes: 581656060.0
    num_examples: 471
  download_size: 496952660
  dataset_size: 581656060.0
configs:
- config_name: default
  data_files:
  - split: validation
    path: data/validation-*
---
