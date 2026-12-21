# WP-AUDIO install notes (Colab A100 / 12 CPU cores)

`audio_dedup.py` has a **zero-extra-dependency fallback path** (Python 3.9+,
`numpy`, plus `ffmpeg` or `soundfile` to decode audio) and a **full path**
(Chromaprint `fpcalc` + SpeechBrain ECAPA embeddings). Install only what you need.

## 1. What is required vs optional

| Capability | Primary tool | Fallback if unavailable | Effect on results |
|---|---|---|---|
| Exact duplicates | SHA-256 from manifest or `hashlib` on FLAC bytes | none needed | Always runs |
| Near-duplicate fingerprint | `fpcalc` (Chromaprint, raw uint32) | `bandprint_v1` (pure numpy: log-mel frames, 256-code k-means codebook, 4-gram token index, FFT aligned frame-cosine verification) | Automatic in `--fingerprint-backend auto`; method recorded per edge and in `report.json` |
| Audio decode | `soundfile` (if installed) | `ffmpeg` pipe to raw f32le | Automatic; at least one of the two is required |
| Speaker/audio embeddings | SpeechBrain `spkrec-ecapa-voxceleb` | pyannote (gated) -> `specstat_v1` (80-d log-mel stats) | Auto chain in `--embedding-backend auto`; `specstat_v1` edges are `weak` and never auto-clustered |
| Calibration variants | `ffmpeg` with `libmp3lame`, `libopus`, `aac` encoders | Skip unavailable codec; resample/trim/noise variants still run | Codec availability recorded in `calibration.json` |
| Pairwise embedding search | `numpy` chunked matmul | none needed | CPU is sufficient (~1 min for 40k clips) |

Explicit backends do **not** silently fall back: `--fingerprint-backend chromaprint`
without `fpcalc` warns and uses `bandprint_v1`; `--embedding-backend speechbrain`
without SpeechBrain records `unavailable` and continues without embeddings.
Only `auto` walks the fallback chain.

## 2. Colab install (run in notebook cells; no token in any cell)

```bash
# System tools: fpcalc (Chromaprint) + ffmpeg
!apt-get -qq update && apt-get -qq install -y libchromaprint-tools ffmpeg
!fpcalc -version && ffmpeg -version | head -1

# Core Python deps (numpy is preinstalled on Colab; listed for completeness)
!pip -q install -r requirements/requirements-core.txt

# Optional: faster decoding (soundfile) + faster/safer embeddings (SpeechBrain)
!pip -q install soundfile
!pip -q install speechbrain huggingface_hub     # uses Colab's preinstalled torch/torchaudio
```

Verify:

```bash
!python -c "import numpy; print('numpy', numpy.__version__)"
!python audio_dedup.py --manifest manifest.jsonl --out-dir /content/dedup_out --dry-run --limit 50
```

`--dry-run` prints resolved backends, tool versions, thresholds and estimates, and
writes nothing. Use it as the install smoke test.

### If `apt-get install libchromaprint-tools` fails

* Older Ubuntu/Debian name: `apt-get install -y chromaprint-tools`.
* Fedora/RHEL: `dnf install -y chromaprint-tools` (or `chromaprint`).
* Conda: `conda install -y -c conda-forge chromaprint` (check `which fpcalc`).
* Static binary on Colab (never on the local PC): download an AcoustID
  Chromaprint release `fpcalc` Linux binary from
  <https://github.com/acoustid/chromaprint/releases> into `/content/bin/`, then
  `chmod +x /content/bin/fpcalc` and pass `--fpcalc-bin /content/bin/fpcalc`.
  Chromaprint is LGPL-2.1; keep the license notice if redistributed.
* Do **not** `pip install pyacoustid` expecting `fpcalc`; PyAcoustid is only a
  client wrapper and does not ship the binary.

### If `ffmpeg` is missing

`apt-get install -y ffmpeg`. Without `ffmpeg` you must install `soundfile`
(which bundles libsndfile and decodes FLAC/WAV/OGG, not MP3/M4A) for decoding;
calibration variants are skipped and `report.json` records `ffmpeg.available=false`.

## 3. Embedding backends

### SpeechBrain ECAPA (preferred, public model, no token)

```bash
!pip -q install speechbrain huggingface_hub
```

* Model: `speechbrain/spkrec-ecapa-voxceleb` (downloaded on first run to
  `--model-dir`, default `/content/.cache/audio_dedup_models`; ~80 MB).
* Script imports `EncoderClassifier` (new path `speechbrain.inference.speaker`,
  falling back to `speechbrain.pretrained`).
* Output: 192-d L2-normalised embeddings, cached in SQLite.
* Colab tip: do not `pip install -U torch` casually; use the preinstalled
  CUDA-matched torch/torchaudio.

### pyannote (alternative, gated model)

```bash
!pip -q install pyannote.audio huggingface_hub
```

* Model default: `pyannote/embedding` (or pass `--embedding-model
  pyannote/wespeaker-voxceleb-resnet34-LM`).
* Gated on Hugging Face: the account must accept the model conditions on the
  model page first. The script reads the token silently from
  `~/.cache/huggingface/token` (override path with `HF_TOKEN_FILE`); it never
  prints, logs, or writes the token. Do not paste the token into notebook cells
  or shell commands.
* If loading fails (401/403/gated/network), `auto` falls back to `specstat_v1`
  and the reason (redacted) is stored in `report.json` under
  `embedding_backend_attempts`.

### specstat_v1 (zero-dependency fallback)

* 80-d log-mel mean/std vector from numpy, L2-normalised.
* **Not** a speaker or audio-identity model. Its edges are always `tier=weak`,
  `role=candidate_duplicate` (duration-matched pairs only), and are **never**
  merged into clusters or added to `review_queue.jsonl` (not even with
  `--cluster-with-embeddings` / `--cluster-include-review`); they remain in
  `pairs.jsonl` for debugging only.
* Use it only to smoke-test the pipeline or to get a coarse list of very
  similar clips when no neural backend can be installed.

### librosa

Listed for completeness and optional QC/analysis; `audio_dedup.py` does **not**
import it. The fallback fingerprint (`bandprint_v1`) uses numpy STFT, a 256-code
k-means codebook, and FFT cross-correlation directly. Install with
`pip install librosa` only if other WP scripts need it.

## 4. Fallback behavior summary

| Situation | What the script does |
|---|---|
| `fpcalc` missing, `--fingerprint-backend auto` | Uses `bandprint_v1`; warning in `report.json`; edges carry `method="bandprint_v1"` |
| `fpcalc` fails on one file | Clip skipped for chromaprint, error recorded in `report.json`; other clips unaffected; clip retried on resume |
| `soundfile` missing | Decodes through `ffmpeg` pipe (all ffmpeg-readable formats) |
| `torch` missing | `speechbrain`/`pyannote` unavailable -> `specstat_v1` in `auto` mode |
| No embedding backend at all (`--embedding-backend none`) | Pipeline runs sha256 + fingerprints only; clusters/pairs still produced |
| `scipy` missing | `bandprint_v1` uses only numpy FFT/STFT/k-means, so it still works (scipy is not imported on this path) |
| `ffmpeg` missing during `--calibrate` | Variants skipped; `calibration.json` records `ffmpeg=false` (noise variant needs decode too) |
| Process pool unavailable (restricted sandbox) | `bandprint_v1` falls back to serial processing |

## 5. Disk / memory expectations (140 h, ~40k clips)

| Item | Size |
|---|---|
| SQLite cache (chromaprint ~4M uint32 + bandprint ~25M uint32 4-gram tokens + 40k x 192-d embeddings + codebook) | ~0.2-0.6 GB |
| Outputs (`pairs.jsonl`, `clusters.json`, `membership.jsonl`, `review_queue.jsonl`, `report.json`) | ~1-50 MB typical; grows with candidate pairs |
| Model weights (ECAPA) | ~80 MB |
| Peak RAM (chromaprint path) | ~1-2 GB |
| Peak RAM (bandprint_v1 fallback indexing) | ~2-4 GB |
| Calibration temp files (100 clips x ~6 variants) | ~0.3-1 GB, auto-deleted |

Keep `--cache-dir` on local Colab disk (`/content/...`), not on Drive: SQLite
WAL over Drive is slow and can lock. Point `--out-dir` at Drive if you want
outputs persisted across sessions, or copy `out_dir` after the run.

## 6. Licenses / attribution (tools, not shipped data)

| Component | License | Notes |
|---|---|---|
| Chromaprint / `fpcalc` | LGPL-2.1 | External tool, not redistributed; cite AcoustID/Chromaprint |
| FFmpeg | LGPL/GPL depending on build | External tool, not redistributed |
| NumPy / SciPy | BSD-3-Clause | Python deps |
| librosa | ISC | Optional, not imported |
| SpeechBrain | Apache-2.0 | Code; model `speechbrain/spkrec-ecapa-voxceleb` card license on HF (Apache-2.0 at time of writing; verify before any redistribution) |
| pyannote.audio | MIT | Code; `pyannote/embedding` is gated (accept conditions on HF; check model card) |

Fingerprints, embeddings, and candidate pairs are internal dedup artifacts and
are **not** part of the released dataset; the release ships only derived
cluster/component IDs and split assignments.
