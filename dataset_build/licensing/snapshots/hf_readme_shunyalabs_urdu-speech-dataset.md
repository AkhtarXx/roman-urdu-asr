---
dataset_info:
  features:
  - name: audio
    dtype:
      audio:
        sampling_rate: 16000
  - name: transcript
    dtype: string
  splits:
  - name: train
    num_bytes: 3810015843.918
    num_examples: 15101
  - name: validation
    num_bytes: 174084522.0
    num_examples: 267
  - name: test
    num_bytes: 187730519.0
    num_examples: 299
  download_size: 4052290862
  dataset_size: 4171830884.918
configs:
- config_name: default
  data_files:
  - split: train
    path: data/train-*
  - split: validation
    path: data/validation-*
  - split: test
    path: data/test-*
---
