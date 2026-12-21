#!/usr/bin/env python3
"""audio_dedup.py -- WP-AUDIO: audio exact/near-duplicate detection for the
Pakistani Roman-Urdu ASR dataset build (target ~140 h, 16 kHz mono FLAC).

What it does
------------
1. SHA-256 exact-duplicate detection (from manifest or computed from bytes).
2. Chromaprint (fpcalc) near-duplicate candidate generation + aligned
   bit-error-rate (BER) verification.
3. Fallback near-duplicate fingerprint (bandprint_v1: k-means codebook over
   log-mel frames -> 4-gram tokens for candidate indexing + FFT aligned
   frame-cosine verification) used automatically when fpcalc is unavailable.
4. Optional speaker/audio embeddings (SpeechBrain ECAPA, pyannote, or the
   zero-dependency specstat_v1 fallback) for duplicate candidates and
   speaker-similarity links.
5. Optional threshold calibration on simulated degradations (ffmpeg) plus
   random and same-speaker negatives.
6. Candidate pairs only -- NO automatic deletion. Strong edges are grouped
   with union-find into clusters.json for WP-SPLIT; review-band and weak
   edges go to review_queue.jsonl.

Outputs (in --out-dir)
----------------------
pairs.jsonl            one JSON object per candidate pair (clip_a, clip_b, method, score, ...)
clusters.json          union-find clusters of strong edges + handoff block for WP-SPLIT
membership.jsonl       one row per selected clip: audio_cluster_id (or null)
review_queue.jsonl     review/weak edges for human spot-check (never auto-merged)
report.json            run report (counts, timings, tools, diagnostics, errors)
calibration.json       written only by --calibrate

Cache / resume
--------------
Features are cached in SQLite at --cache-dir (default <out-dir>/cache).
Re-running the same command skips clips whose sha256 + method version +
model already match the cache; outputs are rebuilt atomically from cache.
Use --force to recompute. Keep the cache on local Colab disk (/content/...)
for speed and re-runnability after Drive hiccups.

Examples
--------
  # 1. Inspect manifest/tools/thresholds without touching audio or writing files
  python audio_dedup.py --manifest manifest.jsonl --out-dir out --dry-run --limit 200

  # 2. Full run on Colab (12 CPU cores, A100)
  python audio_dedup.py --manifest manifest.jsonl --out-dir /content/dedup_out \\
      --workers 12 --device cuda

  # 3. Calibrate thresholds on simulated degradations (writes calibration.json)
  python audio_dedup.py --manifest manifest.jsonl --out-dir /content/dedup_out \\
      --calibrate --calib-clips 100

Notes
-----
* Never prints, logs, or writes Hugging Face tokens. Gated models (pyannote)
  read the token from ~/.cache/huggingface/token or HF_TOKEN_FILE silently.
* No audio is copied except short-lived calibration variants in a temp dir
  (deleted unless --calib-keep-temp).
* Pure Python 3.9+ / numpy (scipy optional, used only for resampling when
  soundfile is installed); ffmpeg and fpcalc are optional external tools with
  documented fallbacks (see requirements/README.md).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import wave
from collections import OrderedDict, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Constants / defaults
# ---------------------------------------------------------------------------

SCRIPT_VERSION = "1.0.0"
SCHEMA_PAIRS = "audio_dedup.pairs.v1"
SCHEMA_CLUSTERS = "audio_dedup.clusters.v1"
SCHEMA_MEMBERSHIP = "audio_dedup.membership.v1"
SCHEMA_REPORT = "audio_dedup.report.v1"
SCHEMA_CALIBRATION = "audio_dedup.calibration.v1"

FP_VERSION = "1"
BANDPRINT_VERSION = "1"
SPECSTAT_VERSION = "1"

SR = 16000
MAX_DECODE_SECONDS = 120.0  # fingerprint first 2 min; final clips are <= 28 s

# Fallback fingerprint parameters (bandprint_v1): log-mel frames at 50 fps,
# mel band limited to 60-3800 Hz so 8 kHz resampled copies stay comparable.
BP_N_FFT = 512
BP_HOP = 320                  # 20 ms -> 50 frames/s
BP_N_MELS = 40
BP_FMIN = 60.0
BP_FMAX = 3800.0
BP_K = 256                    # codebook size (8-bit frame codes)
BP_KMEANS_ITERS = 12
BP_KMEANS_CLIPS = 300         # clips sampled to train the codebook
BP_KMEANS_FRAMES_PER_CLIP = 120
BP_NGRAM = 4                  # 4 consecutive frame codes -> 32-bit token
BP_MIN_OVERLAP_FRAMES = 25    # 0.5 s at 50 fps
BP_MIN_ACTIVE_OVERLAP = 15    # 0.3 s of non-silent frames
BP_MIN_COVERAGE = 0.5         # matched active frames / active frames of shorter clip
BP_MIN_OVERLAP_FRAC = 0.4
BP_CODEBOOK_META_KEY = "bandprint_codebook_v1"
BP_VERSION_META_KEY = "bandprint_version_v1"

# specstat_v1 embedding fallback parameters
SPECSTAT_N_MELS = 40
SPECSTAT_N_FFT = 512
SPECSTAT_HOP = 160

DEFAULT_THRESHOLDS: Dict[str, Any] = {
    # Chromaprint
    "min_shared_chromaprint": 8,
    "min_containment_chromaprint": 0.20,
    "chromaprint_strong_ber": 0.25,
    "chromaprint_review_ber": 0.35,
    "min_overlap_items": 12,
    # Fallback bandprint_v1 (synthetic/TTS sanity check in plan.md; recalibrate on Colab)
    "min_shared_bandprint": 8,
    "min_containment_bandprint": 0.06,
    "bandprint_strong_score": 0.70,
    "bandprint_review_score": 0.55,
    "bandprint_min_coverage": BP_MIN_COVERAGE,
    # Embeddings
    "embedding_threshold": 0.80,
    "embedding_strong": 0.92,
    "embedding_max_dur_diff": 0.05,
    "embedding_topk": 20,
}

EMBED_BACKENDS: Dict[str, Dict[str, Any]] = {
    "speechbrain": {
        "method": "embedding_ecapa",
        "default_model": "speechbrain/spkrec-ecapa-voxceleb",
        "strong_capable": True,
    },
    "pyannote": {
        "method": "embedding_pyannote",
        "default_model": "pyannote/embedding",
        "strong_capable": True,
    },
    "specstat": {
        "method": "embedding_specstat",
        "default_model": "specstat_v1",
        "strong_capable": False,
    },
}

FP_METHOD_LABELS = {
    "chromaprint": "chromaprint",
    "bandprint": "bandprint_v1",
}

ESTIMATES_140H = [
    ("sha256 (computed from FLAC bytes)", "<1 min local NVMe (8-10 GB FLAC); 1-5 min if audio is on Drive"),
    ("chromaprint (fpcalc)", "5-20 min on 12 cores (single process ~150-400x realtime; 12-way parallel)"),
    ("chromaprint index + BER verify", "0.5-5 min (4M subfingerprints, <2 GB RAM; grows with #duplicate pairs)"),
    ("bandprint_v1 fallback (if no fpcalc)", "10-35 min on 12 cores (ffmpeg decode-dominated; 2-5 min if soundfile installed) + 1-5 min index/FFT verify; ~2-4 GB RAM"),
    ("embeddings ECAPA on A100", "10-30 min (decode + batched GPU forward); CPU-only 12 cores: 30-90 min"),
    ("embedding pairwise similarity", "<1 min for 40k x 192-d (chunked matmul)"),
    ("calibration (100 clips, 6 variants)", "2-6 min on 12 cores"),
]

# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------


def now_utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    print(f"[audio_dedup {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def redact(text: Any) -> str:
    """Remove anything that looks like a Hugging Face / API token."""
    s = str(text)
    s = re.sub(r"hf_[A-Za-z0-9]{10,}", "hf_***", s)
    s = re.sub(r"(?i)(token|authorization|bearer)\s*[=:]\s*\S+", r"\1=***", s)
    return s


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def atomic_write_json(path: Path, obj: Any) -> None:
    atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def atomic_write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    lines = [json.dumps(r, ensure_ascii=False, sort_keys=False) for r in rows]
    atomic_write_text(path, ("\n".join(lines) + "\n") if lines else "")


def sha256_file(path: str, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pack_u32(arr: np.ndarray) -> bytes:
    return np.asarray(arr, dtype="<u4").tobytes()


def unpack_u32(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype="<u4").astype(np.uint32, copy=True)


def pack_f32(arr: np.ndarray) -> bytes:
    return np.asarray(arr, dtype="<f4").tobytes()


def unpack_f32(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype="<f4").astype(np.float32, copy=True)


def l2_normalize(v: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32).reshape(-1)
    n = float(np.linalg.norm(v))
    if not math.isfinite(n) or n < eps:
        return np.zeros_like(v)
    return (v / n).astype(np.float32)


def quantiles(values: Sequence[float], probs: Sequence[float]) -> Dict[str, Optional[float]]:
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not vals:
        return {f"p{int(round(p * 100)):02d}": None for p in probs}
    arr = np.asarray(vals, dtype=np.float64)
    return {f"p{int(round(p * 100)):02d}": round(float(np.percentile(arr, p * 100.0)), 6) for p in probs}


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text)[:120]


class Progress:
    """Throttled progress + ETA logger."""

    def __init__(self, label: str, total: int, every: int = 200):
        self.label = label
        self.total = max(0, int(total))
        self.every = max(1, int(every))
        self.done = 0
        self.t0 = time.time()
        self.last = 0.0

    def update(self, n: int = 1, force: bool = False) -> None:
        self.done += n
        now = time.time()
        if not force and self.done % self.every != 0 and self.done != self.total:
            return
        if not force and now - self.last < 2.0 and self.done != self.total:
            return
        self.last = now
        el = max(1e-6, now - self.t0)
        rate = self.done / el
        eta = (self.total - self.done) / rate if rate > 0 else 0.0
        log(f"{self.label}: {self.done}/{self.total} ({rate:.1f}/s, ETA {eta:.0f}s)")


# ---------------------------------------------------------------------------
# Audio decoding (soundfile -> ffmpeg pipe; no librosa required)
# ---------------------------------------------------------------------------


def _resample_linear(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32, copy=False)
    try:
        from math import gcd
        from scipy.signal import resample_poly

        g = gcd(sr_in, sr_out)
        return resample_poly(x, sr_out // g, sr_in // g).astype(np.float32, copy=False)
    except Exception:
        n_out = int(round(len(x) * sr_out / sr_in))
        if n_out <= 0:
            return np.zeros(0, dtype=np.float32)
        xp = np.linspace(0.0, 1.0, num=len(x), endpoint=False)
        xq = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
        return np.interp(xq, xp, x).astype(np.float32)


def decode_audio(
    path: str,
    sr: int = SR,
    max_seconds: float = MAX_DECODE_SECONDS,
    ffmpeg_bin: str = "ffmpeg",
) -> np.ndarray:
    """Decode any ffmpeg-readable file to mono float32 at `sr` Hz.

    Tries soundfile first (fast, in-process), then an ffmpeg pipe. Raises
    RuntimeError if both fail.
    """
    errors: List[str] = []
    try:
        import soundfile as sf  # type: ignore

        data, fs = sf.read(path, dtype="float32", always_2d=True)
        x = data.mean(axis=1).astype(np.float32, copy=False) if data.size else np.zeros(0, dtype=np.float32)
        if fs != sr:
            x = _resample_linear(x, int(fs), sr)
        if max_seconds and len(x) > int(max_seconds * sr):
            x = x[: int(max_seconds * sr)]
        return np.ascontiguousarray(x, dtype=np.float32)
    except ImportError:
        pass
    except Exception as e:  # unsupported format / corrupt for libsndfile -> try ffmpeg
        errors.append(f"soundfile: {type(e).__name__}: {e}")

    ff = shutil.which(ffmpeg_bin) or ffmpeg_bin
    cmd = [
        ff, "-nostdin", "-v", "error", "-i", path, "-vn",
        "-ac", "1", "-ar", str(sr),
    ]
    if max_seconds:
        cmd += ["-t", f"{float(max_seconds):.3f}"]
    cmd += ["-f", "f32le", "-"]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=600)
    except FileNotFoundError:
        raise RuntimeError("no audio decoder available: install soundfile or ffmpeg (see requirements/README.md)")
    except subprocess.TimeoutExpired:
        raise RuntimeError("ffmpeg decode timed out")
    if p.returncode != 0 or len(p.stderr) > 0 and len(p.stdout) == 0:
        msg = p.stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise RuntimeError("ffmpeg decode failed: " + (" | ".join(errors + msg[-2:]) or f"rc={p.returncode}"))
    x = np.frombuffer(p.stdout, dtype="<f4").astype(np.float32, copy=True)
    return np.ascontiguousarray(x)


def write_wav16(path: str, x: np.ndarray, sr: int = SR) -> None:
    y = np.clip(np.asarray(x, dtype=np.float32), -1.0, 1.0)
    pcm = (y * 32767.0).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# Chromaprint (fpcalc)
# ---------------------------------------------------------------------------


def run_fpcalc(
    path: str,
    fpcalc_bin: str = "fpcalc",
    max_length: int = 120,
    timeout: int = 300,
) -> Tuple[np.ndarray, float]:
    """Return (raw uint32 fingerprint array, duration seconds)."""
    base = [fpcalc_bin, "-raw"]
    if max_length and max_length > 0:
        base += ["-length", str(int(max_length))]
    last_err = ""
    for extra in (["-json"], []):
        cmd = base + extra + [path]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        except FileNotFoundError:
            raise RuntimeError(f"fpcalc binary not found: {fpcalc_bin}")
        except subprocess.TimeoutExpired:
            raise RuntimeError("fpcalc timed out")
        if p.returncode != 0:
            last_err = p.stderr.decode("utf-8", errors="replace").strip()[-300:]
            continue
        out = p.stdout.decode("utf-8", errors="replace").strip()
        if extra == ["-json"]:
            try:
                obj = json.loads(out)
                fp = obj.get("fingerprint") or []
                dur = float(obj.get("duration") or 0.0)
                if len(fp) == 0:
                    last_err = "fpcalc returned empty fingerprint"
                    continue
                return np.asarray(fp, dtype=np.uint32), dur
            except Exception:
                # Older fpcalc without JSON support: retry plain -raw
                if "DURATION=" in out or "FINGERPRINT=" in out:
                    extra = []
                else:
                    last_err = "fpcalc JSON parse failed"
                    continue
        dur = 0.0
        fp_list: List[int] = []
        for line in out.splitlines():
            if line.startswith("DURATION="):
                try:
                    dur = float(line.split("=", 1)[1])
                except ValueError:
                    pass
            elif line.startswith("FINGERPRINT="):
                body = line.split("=", 1)[1].strip()
                fp_list = [int(v) for v in body.split(",") if v.strip()]
        if fp_list:
            return np.asarray(fp_list, dtype=np.uint32), dur
        last_err = "fpcalc produced no fingerprint"
    raise RuntimeError(f"fpcalc failed: {last_err or 'unknown error'}")


# 16-bit popcount lookup (portable across numpy versions; ~64 KB)
_POP16 = np.array([bin(i).count("1") for i in range(65536)], dtype=np.uint8)


def popcount32(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.uint32)
    return _POP16[(x & np.uint32(0xFFFF)).astype(np.uint16)].astype(np.uint8) + _POP16[
        (x >> np.uint32(16)).astype(np.uint16)
    ].astype(np.uint8)


def chromaprint_compare(
    a: np.ndarray,
    b: np.ndarray,
    top_offsets: int = 5,
    min_overlap: int = 12,
) -> Optional[Dict[str, Any]]:
    """Align two raw Chromaprint fingerprints via shared-token offset voting
    and compute the bit error rate (BER) at the best alignment.

    Returns dict with ber, score (= 1 - ber), offset, overlap_items,
    overlap_frac, shared_votes, n_a, n_b; or None if no alignment has at
    least `min_overlap` items.
    """
    n, m = int(len(a)), int(len(b))
    if n == 0 or m == 0:
        return None
    a_list = a.tolist()
    b_list = b.tolist()
    pos_b: Dict[int, List[int]] = {}
    for j, tok in enumerate(b_list):
        pos_b.setdefault(tok, []).append(j)
    votes: Dict[int, int] = {}
    for i, tok in enumerate(a_list):
        js = pos_b.get(tok)
        if not js:
            continue
        if len(js) > 16:  # cap pathological repeated tokens
            js = js[:16]
        for j in js:
            d = j - i
            votes[d] = votes.get(d, 0) + 1
    cand_offsets = [d for d, _ in sorted(votes.items(), key=lambda kv: (-kv[1], abs(kv[0])))[: max(1, top_offsets)]]
    if 0 not in cand_offsets:
        cand_offsets.append(0)
    best: Optional[Dict[str, Any]] = None
    for d in cand_offsets:
        i0 = max(0, -d)
        i1 = min(n, m - d)
        L = i1 - i0
        if L < min_overlap:
            continue
        x = a[i0:i1] ^ b[i0 + d : i1 + d]
        ber = float(popcount32(x).mean()) / 32.0
        cand = {
            "ber": ber,
            "offset": int(d),
            "overlap_items": int(L),
            "overlap_frac": round(L / float(min(n, m)), 4),
            "shared_votes": int(votes.get(d, 0)),
            "n_a": n,
            "n_b": m,
        }
        if best is None or cand["ber"] < best["ber"] or (cand["ber"] == best["ber"] and cand["shared_votes"] > best["shared_votes"]):
            best = cand
    if best is None:
        return None
    best["score"] = round(1.0 - best["ber"], 6)
    best["ber"] = round(best["ber"], 6)
    return best


# ---------------------------------------------------------------------------
# Fallback fingerprint: bandprint_v1
#   log-mel frames (40 bands, 60-3800 Hz, 20 ms hop, per-frame mean removed
#   and L2-normalised) -> k-means codebook (256 codes) -> 4-gram tokens for
#   candidate indexing. Candidate pairs are verified by FFT cross-correlation
#   of the frame sequences: score = mean frame cosine over co-active frames
#   at the best alignment offset (handles codec noise, resampling, trimming).
# ---------------------------------------------------------------------------


def stft_magnitude(x: np.ndarray, n_fft: int, hop: int) -> np.ndarray:
    """Magnitude STFT (frames x (n_fft//2+1)) using numpy only."""
    x = np.asarray(x, dtype=np.float32)
    if len(x) < n_fft:
        x = np.pad(x, (0, n_fft - len(x)))
    n_frames = 1 + (len(x) - n_fft) // hop
    if n_frames <= 0:
        return np.zeros((0, n_fft // 2 + 1), dtype=np.float32)
    win = np.hanning(n_fft).astype(np.float32)
    out = np.empty((n_frames, n_fft // 2 + 1), dtype=np.float32)
    step = 1024  # process in blocks to bound peak memory
    for s in range(0, n_frames, step):
        e = min(n_frames, s + step)
        idx = (np.arange(s, e) * hop)[:, None] + np.arange(n_fft)[None, :]
        frames = x[idx] * win[None, :]
        out[s:e] = np.abs(np.fft.rfft(frames, axis=1)).astype(np.float32)
    return out


def _hz_to_mel(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


_MEL_FB_CACHE: Dict[Tuple[int, int, int, float, float], np.ndarray] = {}


def mel_filterbank(sr: int, n_fft: int, n_mels: int, fmin: float = 60.0, fmax: Optional[float] = None) -> np.ndarray:
    if fmax is None:
        fmax = min(7600.0, sr / 2.0)
    key = (sr, n_fft, n_mels, float(fmin), float(fmax))
    fb = _MEL_FB_CACHE.get(key)
    if fb is not None:
        return fb
    mels = np.linspace(_hz_to_mel(np.array(fmin)), _hz_to_mel(np.array(fmax)), n_mels + 2)
    hz = _mel_to_hz(mels)
    bins = np.floor((n_fft + 1) * hz / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(n_mels):
        l, c, r = bins[m], bins[m + 1], bins[m + 2]
        if c == l:
            c = l + 1
        if r <= c:
            r = c + 1
        for k in range(l, min(c, fb.shape[1])):
            fb[m, k] = (k - l) / float(c - l)
        for k in range(c, min(r, fb.shape[1])):
            fb[m, k] = (r - k) / float(r - c)
    _MEL_FB_CACHE[key] = fb
    return fb


def bandprint_features(x: np.ndarray, sr: int = SR) -> Tuple[np.ndarray, np.ndarray]:
    """Frame-normalised log-mel features for bandprint_v1.

    Returns (feat (T, BP_N_MELS) float32 with zero rows on inactive frames,
    active (T,) bool). Gain invariant (RMS normalisation); band-limited to
    60-3800 Hz so 8 kHz resampled copies remain comparable.
    """
    x = np.asarray(x, dtype=np.float32)
    empty = (np.zeros((0, BP_N_MELS), dtype=np.float32), np.zeros(0, dtype=bool))
    if len(x) < BP_N_FFT:
        return empty
    rms = float(np.sqrt(np.mean(np.square(x, dtype=np.float64)) + 1e-12))
    if rms < 1e-5:
        return empty
    x = x * (0.1 / rms)
    mag = stft_magnitude(x, BP_N_FFT, BP_HOP)
    if mag.shape[0] == 0:
        return empty
    power = np.square(mag.astype(np.float32))
    energy = power.sum(axis=1, dtype=np.float64)
    active = energy > max(float(energy.max()) * 1e-4, 1e-12)
    fb = mel_filterbank(sr, BP_N_FFT, BP_N_MELS, fmin=BP_FMIN, fmax=BP_FMAX)
    logmel = np.log(power @ fb.T + 1e-6).astype(np.float32)
    logmel = logmel - logmel.mean(axis=1, keepdims=True)
    norms = np.linalg.norm(logmel, axis=1, keepdims=True)
    feat = (logmel / np.maximum(norms, 1e-6)).astype(np.float32)
    feat[~active] = 0.0
    return feat, active


def bandprint_kmeans(frames: np.ndarray, k: int = BP_K, iters: int = BP_KMEANS_ITERS, seed: int = 13) -> np.ndarray:
    """Deterministic k-means (cosine via unit-norm frames) with random init."""
    frames = np.asarray(frames, dtype=np.float32)
    n = len(frames)
    if n == 0:
        raise RuntimeError("bandprint k-means: no frames supplied")
    rng = np.random.default_rng(seed)
    k_eff = int(min(k, n))
    centroids = frames[rng.choice(n, size=k_eff, replace=False)].astype(np.float32, copy=True)
    for _ in range(max(1, iters)):
        assign = np.empty(n, dtype=np.int32)
        for s in range(0, n, 20000):
            e = min(n, s + 20000)
            assign[s:e] = np.argmax(frames[s:e] @ centroids.T, axis=1)
        new_c = np.zeros_like(centroids)
        counts = np.bincount(assign, minlength=k_eff).astype(np.float32)
        np.add.at(new_c, assign, frames)
        nonempty = counts > 0
        new_c[nonempty] /= counts[nonempty, None]
        if not nonempty.all():
            new_c[~nonempty] = frames[rng.choice(n, size=int((~nonempty).sum()), replace=False)]
        shift = float(np.linalg.norm(new_c - centroids))
        centroids = new_c
        if shift < 1e-4:
            break
    return centroids


def bandprint_codes(feat: np.ndarray, active: np.ndarray, centroids: np.ndarray) -> np.ndarray:
    if len(feat) == 0:
        return np.zeros(0, dtype=np.uint8)
    return np.argmax(feat @ centroids.T, axis=1).astype(np.uint8)


def bandprint_tokens(codes: np.ndarray) -> np.ndarray:
    """4 consecutive 8-bit frame codes packed into a uint32 token (unique)."""
    n = BP_NGRAM
    if len(codes) < n:
        return np.zeros(0, dtype=np.uint32)
    c = codes.astype(np.uint32)
    count = len(codes) - n + 1
    tok = np.zeros(count, dtype=np.uint32)
    for j in range(n):
        tok |= c[j : j + count] << np.uint32(8 * j)
    return np.unique(tok).astype(np.uint32)


def bandprint_similarity(
    feat_a: np.ndarray,
    active_a: np.ndarray,
    feat_b: np.ndarray,
    active_b: np.ndarray,
    min_overlap_frac: float = BP_MIN_OVERLAP_FRAC,
    min_overlap_frames: int = BP_MIN_OVERLAP_FRAMES,
    min_active_overlap: int = BP_MIN_ACTIVE_OVERLAP,
    min_coverage: float = BP_MIN_COVERAGE,
) -> Optional[Dict[str, Any]]:
    """FFT cross-correlation alignment of two frame-normalised feature sequences.

    Score = mean frame cosine over co-active frames at the best offset.
    Silent frames (inactive) are excluded from the mean via a mask correlation.
    """
    n, m = int(len(feat_a)), int(len(feat_b))
    if n == 0 or m == 0:
        return None
    a_act, b_act = int(active_a.sum()), int(active_b.sum())
    if a_act == 0 or b_act == 0:
        return None
    Lf = 1
    while Lf < n + m - 1:
        Lf <<= 1
    FA = np.fft.rfft(feat_a, n=Lf, axis=0)
    FB = np.fft.rfft(feat_b, n=Lf, axis=0)
    corr = np.fft.irfft((FA * np.conj(FB)).sum(axis=1), n=Lf)
    ma = active_a.astype(np.float64)
    mb = active_b.astype(np.float64)
    mc = np.fft.irfft(np.fft.rfft(ma, n=Lf) * np.conj(np.fft.rfft(mb, n=Lf)), n=Lf)
    ks = np.arange(-(m - 1), n)
    idx = np.where(ks >= 0, ks, Lf + ks)
    vals = corr[idx]
    act_ov = np.rint(mc[idx])
    overlap = np.minimum(n - np.maximum(ks, 0), m - np.maximum(-ks, 0))
    min_ov = max(int(min_overlap_frames), int(math.ceil(float(min_overlap_frac) * min(n, m))))
    min_act = max(5, min(int(min_active_overlap), min(a_act, b_act)))
    min_n = float(max(1, min(a_act, b_act)))
    coverage = act_ov / min_n
    valid = (overlap >= min_ov) & (act_ov >= min_act) & (coverage >= float(min_coverage))
    if not valid.any():
        return None
    scores = np.where(valid, vals / np.maximum(act_ov, 1.0), -2.0)
    b = int(np.argmax(scores))
    return {
        "score": round(float(scores[b]), 6),
        "offset_frames": int(ks[b]),
        "overlap_frames": int(overlap[b]),
        "active_overlap_frames": int(act_ov[b]),
        "coverage": round(float(coverage[b]), 4),
        "overlap_frac": round(float(overlap[b] / float(min(n, m))), 4),
        "active_frames_a": a_act,
        "active_frames_b": b_act,
        "n_frames_a": n,
        "n_frames_b": m,
    }


_BP_CENTROIDS: Optional[np.ndarray] = None


def _bp_init(centroids_bytes: bytes, shape: Tuple[int, int]) -> None:
    """ProcessPoolExecutor initializer: set the global codebook per worker."""
    global _BP_CENTROIDS
    _BP_CENTROIDS = np.frombuffer(centroids_bytes, dtype="<f4").reshape(shape).astype(np.float32, copy=True)


def _bandprint_worker(task: Tuple[int, str, str, float]) -> Tuple[int, Optional[bytes], int, float, Optional[str]]:
    """Top-level worker: decode -> features -> codes -> 4-gram tokens."""
    idx, path, ffmpeg_bin, max_seconds = task
    try:
        if _BP_CENTROIDS is None:
            raise RuntimeError("bandprint codebook not initialised in worker")
        x = decode_audio(path, sr=SR, max_seconds=max_seconds, ffmpeg_bin=ffmpeg_bin)
        dur = len(x) / float(SR)
        feat, active = bandprint_features(x)
        codes = bandprint_codes(feat, active, _BP_CENTROIDS)
        toks = bandprint_tokens(codes)
        return idx, pack_u32(toks), int(len(toks)), float(dur), None
    except Exception as e:  # reported, not cached as success
        return idx, None, 0, 0.0, redact(f"{type(e).__name__}: {e}")


def compute_specstat(x: np.ndarray, sr: int = SR) -> np.ndarray:
    """Weak 80-d log-mel mean/std embedding (L2-normalised). Not a speaker
    model: used only as a zero-dependency fallback that never auto-clusters."""
    dim = 2 * SPECSTAT_N_MELS
    if len(x) < SPECSTAT_N_FFT:
        return np.zeros(dim, dtype=np.float32)
    mag = stft_magnitude(x, SPECSTAT_N_FFT, SPECSTAT_HOP)
    if mag.shape[0] == 0:
        return np.zeros(dim, dtype=np.float32)
    fb = mel_filterbank(sr, SPECSTAT_N_FFT, SPECSTAT_N_MELS)
    logmel = np.log(mag @ fb.T + 1e-6)
    mean = logmel.mean(axis=0)
    std = logmel.std(axis=0)
    return l2_normalize(np.concatenate([mean, std]).astype(np.float32))


# ---------------------------------------------------------------------------
# Embedding backends (speechbrain / pyannote / specstat)
# ---------------------------------------------------------------------------


class BackendUnavailable(RuntimeError):
    pass


def _hf_token_silent() -> Optional[str]:
    """Read HF token from disk without printing it. Returns None if absent."""
    path = os.environ.get("HF_TOKEN_FILE") or os.path.expanduser("~/.cache/huggingface/token")
    try:
        p = Path(path)
        if p.is_file():
            tok = p.read_text(encoding="utf-8").strip()
            return tok or None
    except Exception:
        pass
    return None


def resolve_device(requested: str) -> str:
    if requested == "cpu":
        return "cpu"
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            return "cuda:0"
        if requested == "cuda":
            log("WARNING: --device cuda requested but CUDA is unavailable; using CPU")
    except Exception:
        if requested == "cuda":
            log("WARNING: --device cuda requested but torch is unavailable; using CPU")
    return "cpu"


class EmbeddingBackend:
    """Thin wrapper over optional embedding backends. Lazy imports only."""

    def __init__(self, name: str, model_id: str, device: str, model_dir: Path, ffmpeg_bin: str):
        self.name = name
        self.cfg = EMBED_BACKENDS[name]
        self.method = self.cfg["method"]
        self.model_id = model_id or self.cfg["default_model"]
        self.strong_capable = bool(self.cfg["strong_capable"])
        self.device = device
        self.model_dir = model_dir
        self.ffmpeg_bin = ffmpeg_bin
        self.dim: Optional[int] = None
        self._sb = None
        self._pyannote = None
        self._load()

    def _load(self) -> None:
        if self.name == "speechbrain":
            try:
                import torch  # noqa: F401
                try:
                    from speechbrain.inference.speaker import EncoderClassifier  # type: ignore
                except Exception:
                    from speechbrain.pretrained import EncoderClassifier  # type: ignore
            except Exception as e:
                raise BackendUnavailable(redact(f"speechbrain/torch not importable: {type(e).__name__}: {e}"))
            try:
                self._sb = EncoderClassifier.from_hparams(
                    source=self.model_id,
                    savedir=str(self.model_dir / safe_name(self.model_id)),
                    run_opts={"device": self.device},
                )
            except Exception as e:
                raise BackendUnavailable(redact(f"speechbrain load failed for {self.model_id}: {type(e).__name__}: {e}"))
            self.dim = None  # set on first batch
        elif self.name == "pyannote":
            try:
                import torch  # noqa: F401
                from pyannote.audio import Inference, Model  # type: ignore
            except Exception as e:
                raise BackendUnavailable(redact(f"pyannote.audio/torch not importable: {type(e).__name__}: {e}"))
            try:
                tok = _hf_token_silent()
                model = Model.from_pretrained(self.model_id, use_auth_token=(tok if tok else True))
                self._pyannote = Inference(model, window="whole", device=self.device)
            except Exception as e:
                raise BackendUnavailable(redact(f"pyannote load failed for {self.model_id}: {type(e).__name__}: {e}"))
            self.dim = None
        elif self.name == "specstat":
            self.dim = 2 * SPECSTAT_N_MELS
        else:  # pragma: no cover
            raise BackendUnavailable(f"unknown embedding backend: {self.name}")

    # -- per-backend single-waveform embedding --------------------------------
    def _embed_waveform_specstat(self, x: np.ndarray) -> np.ndarray:
        return compute_specstat(x)

    def _embed_waveforms_neural(self, wavs: List[np.ndarray], batch_size: int) -> List[np.ndarray]:
        import torch  # type: ignore

        n = len(wavs)
        out: List[Optional[np.ndarray]] = [None] * n
        order = sorted(range(n), key=lambda k: len(wavs[k]))
        for s in range(0, n, max(1, batch_size)):
            idxs = order[s : s + batch_size]
            maxlen = max(1600, max(len(wavs[k]) for k in idxs))
            batch = torch.zeros((len(idxs), maxlen), dtype=torch.float32)
            for r, k in enumerate(idxs):
                w = wavs[k]
                if len(w) == 0:
                    continue
                if len(w) < 1600:
                    w = np.pad(w, (0, 1600 - len(w)))
                batch[r, : len(w)] = torch.from_numpy(np.ascontiguousarray(w, dtype=np.float32))
            batch = batch.to(self.device)
            with torch.no_grad():
                if self.name == "speechbrain":
                    e = self._sb.encode_batch(batch)
                    # encode_batch returns (B, 1, D) or (B, D); reshape handles both
                    arr = e.detach().float().cpu().numpy().reshape(len(idxs), -1)
                else:  # pyannote: Inference accepts batched waveforms
                    try:
                        arr = np.asarray(
                            self._pyannote({"waveform": batch.unsqueeze(1), "sample_rate": SR}),
                            dtype=np.float32,
                        )
                        arr = arr.reshape(len(idxs), -1)
                    except Exception:
                        arr = np.zeros((len(idxs), 1), dtype=np.float32)
                        for r, k in enumerate(idxs):
                            w = wavs[k] if len(wavs[k]) else np.zeros(1600, dtype=np.float32)
                            t = torch.from_numpy(np.ascontiguousarray(w, dtype=np.float32)).unsqueeze(0).to(self.device)
                            e = self._pyannote({"waveform": t, "sample_rate": SR})
                            arr[r] = np.asarray(e, dtype=np.float32).reshape(-1)
            for r, k in enumerate(idxs):
                out[k] = l2_normalize(arr[r])
        if out and out[0] is not None:
            self.dim = int(len(out[0]))  # type: ignore[arg-type]
        return [o if o is not None else np.zeros(self.dim or 1, dtype=np.float32) for o in out]

    def embed_paths(self, paths: Sequence[str], batch_size: int = 16, decode_workers: int = 4) -> List[np.ndarray]:
        if self.name == "specstat":
            res: List[np.ndarray] = []
            for p in paths:
                x = decode_audio(p, sr=SR, max_seconds=MAX_DECODE_SECONDS, ffmpeg_bin=self.ffmpeg_bin)
                res.append(self._embed_waveform_specstat(x))
            return res
        # Decode in parallel threads (I/O + ffmpeg), embed in main process (GPU)
        wavs: List[Optional[np.ndarray]] = [None] * len(paths)

        def _dec(p: str) -> np.ndarray:
            return decode_audio(p, sr=SR, max_seconds=MAX_DECODE_SECONDS, ffmpeg_bin=self.ffmpeg_bin)

        if decode_workers > 1 and len(paths) > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=decode_workers) as ex:
                futs = {ex.submit(_dec, p): i for i, p in enumerate(paths)}
                for fut in concurrent.futures.as_completed(futs):
                    wavs[futs[fut]] = fut.result()
        else:
            for i, p in enumerate(paths):
                wavs[i] = _dec(p)
        return self._embed_waveforms_neural([w if w is not None else np.zeros(0, dtype=np.float32) for w in wavs], batch_size)


def load_embedding_backend_with_fallback(
    requested: str,
    model_override: Optional[str],
    device: str,
    model_dir: Path,
    ffmpeg_bin: str,
) -> Tuple[Optional[EmbeddingBackend], List[Dict[str, str]]]:
    """Return (backend or None, attempts list). Auto: speechbrain -> pyannote
    -> specstat. Explicit: no silent fallback (returns None on failure)."""
    attempts: List[Dict[str, str]] = []
    if requested == "none":
        return None, attempts
    chain = ["speechbrain", "pyannote", "specstat"] if requested == "auto" else [requested]
    for name in chain:
        model_id = model_override if (model_override and requested != "auto") else ""
        try:
            be = EmbeddingBackend(name, model_id, device, model_dir, ffmpeg_bin)
            attempts.append({"backend": name, "status": "ok", "model": be.model_id})
            if name != requested and requested == "auto":
                log(f"embedding backend: using fallback '{name}' ({be.model_id})")
            return be, attempts
        except BackendUnavailable as e:
            msg = redact(str(e))
            attempts.append({"backend": name, "status": "unavailable", "reason": msg[:400]})
            log(f"embedding backend '{name}' unavailable: {msg[:200]}")
        except Exception as e:  # pragma: no cover - defensive
            msg = redact(f"{type(e).__name__}: {e}")
            attempts.append({"backend": name, "status": "error", "reason": msg[:400]})
            log(f"embedding backend '{name}' failed: {msg[:200]}")
    return None, attempts


# ---------------------------------------------------------------------------
# Manifest + SQLite cache
# ---------------------------------------------------------------------------

DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS clips (
  clip_id TEXT PRIMARY KEY,
  sha256 TEXT,
  audio_path TEXT,
  speaker TEXT,
  source TEXT,
  duration_sec REAL,
  file_status TEXT,
  error TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS fingerprints (
  clip_id TEXT NOT NULL,
  method TEXT NOT NULL,
  version TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  n_items INTEGER NOT NULL,
  duration_sec REAL,
  data BLOB NOT NULL,
  updated_at TEXT,
  PRIMARY KEY (clip_id, method)
);
CREATE TABLE IF NOT EXISTS embeddings (
  clip_id TEXT NOT NULL,
  backend TEXT NOT NULL,
  model TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  dim INTEGER NOT NULL,
  data BLOB NOT NULL,
  updated_at TEXT,
  PRIMARY KEY (clip_id, backend)
);
"""


def open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=120.0)
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.DatabaseError:
        pass
    con.executescript(DB_SCHEMA)
    con.commit()
    return con


def db_upsert_clip(
    con: sqlite3.Connection,
    row: Dict[str, Any],
    duration: Optional[float] = None,
    file_status: Optional[str] = None,
    error: Optional[str] = None,
) -> None:
    con.execute(
        """INSERT INTO clips (clip_id, sha256, audio_path, speaker, source, duration_sec, file_status, error, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(clip_id) DO UPDATE SET
             sha256=excluded.sha256, audio_path=excluded.audio_path, speaker=excluded.speaker,
             source=excluded.source,
             duration_sec=COALESCE(excluded.duration_sec, clips.duration_sec),
             file_status=COALESCE(excluded.file_status, clips.file_status),
             error=excluded.error, updated_at=excluded.updated_at""",
        (
            row["clip_id"], row.get("sha256"), row.get("path"), row.get("speaker", "unknown"),
            row.get("source", "unknown"), duration, file_status, error, now_utc(),
        ),
    )


def db_upsert_fp(
    con: sqlite3.Connection,
    clip_id: str,
    method: str,
    version: str,
    sha256: str,
    arr: np.ndarray,
    duration: Optional[float],
) -> None:
    con.execute(
        """INSERT INTO fingerprints (clip_id, method, version, sha256, n_items, duration_sec, data, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(clip_id, method) DO UPDATE SET
             version=excluded.version, sha256=excluded.sha256, n_items=excluded.n_items,
             duration_sec=excluded.duration_sec, data=excluded.data, updated_at=excluded.updated_at""",
        (clip_id, method, version, sha256, int(len(arr)), duration, sqlite3.Binary(pack_u32(arr)), now_utc()),
    )


def db_load_fps(con: sqlite3.Connection, method: str, version: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    cur = con.execute(
        "SELECT clip_id, sha256, n_items, duration_sec, data FROM fingerprints WHERE method=? AND version=?",
        (method, version),
    )
    for clip_id, sha, n_items, dur, data in cur:
        out[clip_id] = {
            "sha256": sha,
            "n_items": int(n_items),
            "duration": float(dur) if dur is not None else None,
            "data": unpack_u32(data),
        }
    return out


def db_upsert_emb(
    con: sqlite3.Connection,
    clip_id: str,
    backend: str,
    model: str,
    sha256: str,
    vec: np.ndarray,
) -> None:
    con.execute(
        """INSERT INTO embeddings (clip_id, backend, model, sha256, dim, data, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(clip_id, backend) DO UPDATE SET
             model=excluded.model, sha256=excluded.sha256, dim=excluded.dim,
             data=excluded.data, updated_at=excluded.updated_at""",
        (clip_id, backend, model, sha256, int(len(vec)), sqlite3.Binary(pack_f32(vec)), now_utc()),
    )


def db_load_embs(con: sqlite3.Connection, backend: str, model: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    cur = con.execute(
        "SELECT clip_id, sha256, dim, data FROM embeddings WHERE backend=? AND model=?",
        (backend, model),
    )
    for clip_id, sha, dim, data in cur:
        out[clip_id] = {"sha256": sha, "dim": int(dim), "data": unpack_f32(data)}
    return out


def db_get_meta(con: sqlite3.Connection, key: str) -> Optional[str]:
    row = con.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else None


def db_set_meta(con: sqlite3.Connection, key: str, value: str) -> None:
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (key, value))


def _codebook_version(centroids: np.ndarray) -> str:
    return f"{BANDPRINT_VERSION}-{hashlib.sha256(pack_f32(centroids)).hexdigest()[:8]}"


def bandprint_codebook_load(con: sqlite3.Connection) -> Optional[Tuple[np.ndarray, str, Dict[str, Any]]]:
    raw = db_get_meta(con, BP_CODEBOOK_META_KEY)
    if not raw:
        return None
    try:
        obj = json.loads(raw)
        centroids = np.asarray(obj["centroids"], dtype=np.float32)
        version = _codebook_version(centroids)
        info = {k: v for k, v in obj.items() if k != "centroids"}
        info["version"] = version
        return centroids, version, info
    except Exception:
        return None


def ensure_bandprint_codebook(
    con: sqlite3.Connection,
    rows: List[Dict[str, Any]],
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> Tuple[np.ndarray, str, Dict[str, Any]]:
    """Load the bandprint codebook from cache, or train it deterministically
    from up to --kmeans-clips clips and persist it in SQLite meta."""
    if not args.bandprint_retrain_codebook:
        loaded = bandprint_codebook_load(con)
        if loaded is not None:
            return loaded
    t0 = time.time()
    active = [r for r in rows if r.get("file_status", "ok") == "ok" and os.path.isfile(r["path"])]
    if not active:
        raise RuntimeError("bandprint: no readable clips available to train the codebook")
    n_take = min(len(active), max(2, int(args.kmeans_clips)))
    step = max(1, len(active) // n_take)
    sample = active[::step][:n_take]

    def _feat(path: str) -> Tuple[np.ndarray, np.ndarray]:
        x = decode_audio(path, sr=SR, max_seconds=MAX_DECODE_SECONDS, ffmpeg_bin=args.ffmpeg_bin)
        return bandprint_features(x)

    feats: List[Tuple[np.ndarray, np.ndarray]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as ex:
        futs = [ex.submit(_feat, r["path"]) for r in sample]
        for fut in futs:
            try:
                feats.append(fut.result())
            except Exception as e:
                report["errors"].append(f"bandprint codebook sample decode: {redact(e)}")
    rng = np.random.default_rng(args.seed)
    chunks: List[np.ndarray] = []
    for feat, active_mask in feats:
        fa = feat[active_mask]
        if len(fa) == 0:
            continue
        if len(fa) > BP_KMEANS_FRAMES_PER_CLIP:
            sel = np.sort(rng.choice(len(fa), size=BP_KMEANS_FRAMES_PER_CLIP, replace=False))
            fa = fa[sel]
        chunks.append(fa)
    if not chunks:
        raise RuntimeError("bandprint: sampled clips yielded no active frames")
    frames = np.vstack(chunks)
    centroids = bandprint_kmeans(frames, k=BP_K, iters=BP_KMEANS_ITERS, seed=args.seed)
    version = _codebook_version(centroids)
    info = {
        "k": int(len(centroids)),
        "dim": int(centroids.shape[1]),
        "n_fft": BP_N_FFT,
        "hop": BP_HOP,
        "n_mels": BP_N_MELS,
        "fmin": BP_FMIN,
        "fmax": BP_FMAX,
        "seed": int(args.seed),
        "clips_sampled": len(sample),
        "clips_used": len(chunks),
        "frames_sampled": int(len(frames)),
        "version": version,
        "trained_at": now_utc(),
        "train_seconds": round(time.time() - t0, 2),
    }
    # New codebook invalidates old bandprint tokens: drop them from the cache.
    con.execute("DELETE FROM fingerprints WHERE method='bandprint'")
    db_set_meta(con, BP_CODEBOOK_META_KEY, json.dumps({**info, "centroids": centroids.tolist()}))
    db_set_meta(con, BP_VERSION_META_KEY, version)
    con.commit()
    report.setdefault("stages", {})["bandprint_codebook"] = dict(info)
    log(f"bandprint codebook trained: k={len(centroids)} frames={len(frames)} clips={len(chunks)} version={version} ({info['train_seconds']}s)")
    return centroids, version, info


def load_manifest(path: Path) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
    """Load JSONL (or JSON array) manifest. Returns (rows, errors, warnings)."""
    rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    warnings: List[str] = []
    text = path.read_text(encoding="utf-8-sig")
    raw_items: List[Tuple[int, Any]] = []
    stripped = text.lstrip()
    if stripped.startswith("["):
        try:
            arr = json.loads(stripped)
            raw_items = list(enumerate(arr, 1))
        except Exception as e:
            errors.append(f"manifest: JSON array parse failed: {e}")
            return rows, errors, warnings
    else:
        for ln, line in enumerate(text.splitlines(), 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            try:
                raw_items.append((ln, json.loads(s)))
            except Exception as e:
                errors.append(f"manifest line {ln}: invalid JSON ({e})")
    seen: Dict[str, int] = {}
    for ln, obj in raw_items:
        if not isinstance(obj, dict):
            errors.append(f"manifest line {ln}: not a JSON object")
            continue
        clip_id = str(obj.get("clip_id") or obj.get("id") or "").strip()
        audio = obj.get("audio") or obj.get("audio_path") or obj.get("path")
        if not clip_id or not audio:
            errors.append(f"manifest line {ln}: missing clip_id or audio path")
            continue
        if clip_id in seen:
            warnings.append(f"manifest line {ln}: duplicate clip_id '{clip_id}' (first at line {seen[clip_id]}), skipped")
            continue
        seen[clip_id] = ln
        sha = obj.get("sha256") or obj.get("audio_sha256")
        sha_s = str(sha).strip().lower() if sha else ""
        if sha_s and not re.fullmatch(r"[0-9a-f]{64}", sha_s):
            warnings.append(f"manifest line {ln}: invalid sha256 for '{clip_id}', will compute")
            sha_s = ""
        speaker = obj.get("speaker") or obj.get("speaker_id") or "unknown"
        speaker = str(speaker).strip() or "unknown"
        source = obj.get("source_dataset") or obj.get("source")
        if not source:
            source = speaker.split(":", 1)[0] if ":" in speaker else "unknown"
        rows.append(
            {
                "clip_id": clip_id,
                "audio": str(audio),
                "path": str(audio),
                "speaker": speaker,
                "sha256": sha_s or None,
                "source": str(source),
                "manifest_line": ln,
            }
        )
    return rows, errors, warnings


def resolve_audio_paths(rows: List[Dict[str, Any]], audio_root: Optional[str]) -> None:
    for r in rows:
        p = r["audio"]
        if audio_root and not os.path.isabs(p):
            p = os.path.join(audio_root, p)
        r["path"] = p


# ---------------------------------------------------------------------------
# Tool discovery
# ---------------------------------------------------------------------------


def tool_versions(fpcalc_bin: str, ffmpeg_bin: str) -> Dict[str, Any]:
    info: Dict[str, Any] = {}
    fp = shutil.which(fpcalc_bin) or (fpcalc_bin if os.path.isfile(fpcalc_bin) else None)
    info["fpcalc"] = {"available": bool(fp), "path": fp, "version": None}
    if fp:
        try:
            p = subprocess.run([fp, "-version"], capture_output=True, timeout=20)
            out = (p.stdout or p.stderr).decode("utf-8", errors="replace").strip().splitlines()
            info["fpcalc"]["version"] = out[0][:120] if out else "unknown"
        except Exception as e:
            info["fpcalc"]["version"] = f"unknown ({type(e).__name__})"
    ff = shutil.which(ffmpeg_bin) or (ffmpeg_bin if os.path.isfile(ffmpeg_bin) else None)
    info["ffmpeg"] = {"available": bool(ff), "path": ff, "version": None}
    if ff:
        try:
            p = subprocess.run([ff, "-version"], capture_output=True, timeout=20)
            out = p.stdout.decode("utf-8", errors="replace").strip().splitlines()
            info["ffmpeg"]["version"] = out[0][:160] if out else "unknown"
        except Exception:
            pass
    try:
        import torch  # type: ignore

        info["torch"] = {
            "available": True,
            "version": getattr(torch, "__version__", "unknown"),
            "cuda": bool(torch.cuda.is_available()),
            "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        }
    except Exception:
        info["torch"] = {"available": False, "version": None, "cuda": False, "device": None}
    # Avoid importing heavy optional packages just to report versions.
    import importlib.util
    from importlib import metadata as _md

    for mod, dist in (
        ("soundfile", "soundfile"),
        ("speechbrain", "speechbrain"),
        ("pyannote.audio", "pyannote.audio"),
        ("librosa", "librosa"),
        ("scipy", "scipy"),
        ("numpy", "numpy"),
    ):
        try:
            spec = importlib.util.find_spec(mod)
        except Exception:
            spec = None
        ver = None
        if spec is not None:
            try:
                ver = _md.version(dist)
            except Exception:
                ver = "unknown"
        info[mod] = {"available": spec is not None, "version": ver}
    return info


def resolve_fp_methods(requested: str, fpcalc_available: bool) -> Tuple[List[str], List[str]]:
    """Return (methods_to_run, warnings)."""
    warns: List[str] = []
    if requested == "none":
        return [], warns
    if requested == "auto":
        if fpcalc_available:
            return ["chromaprint"], warns
        warns.append("fpcalc/Chromaprint unavailable -> using bandprint_v1 fallback fingerprint")
        return ["bandprint"], warns
    if requested == "chromaprint":
        if not fpcalc_available:
            warns.append("chromaprint requested but fpcalc unavailable -> falling back to bandprint_v1")
            return ["bandprint"], warns
        return ["chromaprint"], warns
    if requested == "bandprint":
        return ["bandprint"], warns
    if requested == "both":
        if not fpcalc_available:
            warns.append("both requested but fpcalc unavailable -> running bandprint_v1 only")
            return ["bandprint"], warns
        return ["chromaprint", "bandprint"], warns
    raise SystemExit(f"unknown --fingerprint-backend: {requested}")


# ---------------------------------------------------------------------------
# Candidate indexing
# ---------------------------------------------------------------------------


def candidate_counts(
    token_arrays: Sequence[np.ndarray],
    max_df: int,
    max_pairs: int,
) -> Dict[int, int]:
    """Inverted-index pair counting over per-clip UNIQUE uint32 token sets.

    Returns dict packed_key=(i<<32)|j -> number of shared tokens (i<j).
    Tokens appearing in > max_df clips are ignored (stop-token control).
    """
    counts: Dict[int, int] = {}
    n_clips = len(token_arrays)
    if n_clips < 2:
        return counts
    lengths = np.fromiter((len(a) for a in token_arrays), dtype=np.int64, count=n_clips)
    total = int(lengths.sum())
    if total == 0:
        return counts
    all_tokens = np.concatenate([np.asarray(a, dtype=np.uint32) for a in token_arrays]).astype(np.uint32, copy=False)
    all_clips = np.repeat(np.arange(n_clips, dtype=np.int64), lengths)
    order = np.argsort(all_tokens, kind="quicksort")
    toks_sorted = all_tokens[order]
    clips_sorted = all_clips[order]
    del order, all_tokens, all_clips
    change = np.empty(total, dtype=bool)
    change[0] = True
    np.not_equal(toks_sorted[1:], toks_sorted[:-1], out=change[1:])
    starts = np.flatnonzero(change)
    del change, toks_sorted
    ends = np.empty_like(starts)
    ends[:-1] = starts[1:]
    ends[-1] = total
    sizes = ends - starts

    # Fast path: groups of exactly two postings (vectorised)
    two = np.flatnonzero(sizes == 2)
    if len(two):
        a = clips_sorted[starts[two]]
        b = clips_sorted[starts[two] + 1]
        lo = np.minimum(a, b).astype(np.uint64)
        hi = np.maximum(a, b).astype(np.uint64)
        keys = (lo << np.uint64(32)) | hi
        uk, uc = np.unique(keys, return_counts=True)
        for k, c in zip(uk.tolist(), uc.tolist()):
            counts[int(k)] = counts.get(int(k), 0) + int(c)
        if len(counts) > max_pairs:
            raise RuntimeError(f"candidate pair guard exceeded ({len(counts)} > {max_pairs}); raise --max-pairs or lower --max-df")

    # Larger groups (3..max_df postings): enumerate within group
    big = np.flatnonzero((sizes > 2) & (sizes <= max_df))
    for s in big.tolist():
        group = np.unique(clips_sorted[starts[s] : ends[s]])
        k = int(len(group))
        if k < 2:
            continue
        ai, bi = np.triu_indices(k, 1)
        lo = np.minimum(group[ai], group[bi]).astype(np.uint64)
        hi = np.maximum(group[ai], group[bi]).astype(np.uint64)
        keys = (lo << np.uint64(32)) | hi
        uk, uc = np.unique(keys, return_counts=True)
        for kk, cc in zip(uk.tolist(), uc.tolist()):
            counts[int(kk)] = counts.get(int(kk), 0) + int(cc)
        if len(counts) > max_pairs:
            raise RuntimeError(f"candidate pair guard exceeded ({len(counts)} > {max_pairs}); raise --max-pairs or lower --max-df")
    return counts


# ---------------------------------------------------------------------------
# Feature computation stages (resumable via SQLite)
# ---------------------------------------------------------------------------


def hash_missing_stage(
    con: sqlite3.Connection,
    rows: List[Dict[str, Any]],
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> None:
    t0 = time.time()
    to_hash: List[Dict[str, Any]] = []
    missing: List[str] = []
    for r in rows:
        if not os.path.isfile(r["path"]):
            r["file_status"] = "missing"
            missing.append(r["clip_id"])
            db_upsert_clip(con, r, file_status="missing", error="file not found")
            continue
        r["file_status"] = "ok"
        if (not r.get("sha256")) or args.verify_sha256:
            to_hash.append(r)
    computed = 0
    mismatches = 0
    if to_hash:
        prog = Progress("sha256", len(to_hash), every=200)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as ex:
            futs = {ex.submit(sha256_file, r["path"]): r for r in to_hash}
            for fut in concurrent.futures.as_completed(futs):
                r = futs[fut]
                try:
                    digest = fut.result()
                except Exception as e:
                    r["file_status"] = "unreadable"
                    report["errors"].append(f"sha256 {r['clip_id']}: {redact(e)}")
                    db_upsert_clip(con, r, file_status="unreadable", error=redact(e))
                    prog.update(1)
                    continue
                old = r.get("sha256")
                if old and old != digest:
                    mismatches += 1
                    report["warnings"].append(f"sha256 mismatch for {r['clip_id']} (manifest {old[:12]}... != actual {digest[:12]}...); using actual")
                r["sha256"] = digest
                computed += 1
                prog.update(1)
        con.commit()
    for r in rows:
        if r.get("file_status") == "ok":
            db_upsert_clip(con, r, file_status="ok")
    con.commit()
    report["stages"]["sha256"] = {
        "computed": computed,
        "from_manifest": sum(1 for r in rows if r.get("file_status") == "ok") - computed if not args.verify_sha256 else 0,
        "mismatches": mismatches,
        "missing_files": len(missing),
        "missing_clip_ids_sample": missing[:20],
        "seconds": round(time.time() - t0, 2),
    }
    if missing:
        report["warnings"].append(f"{len(missing)} clip(s) have missing audio files and are excluded from audio stages")
    log(f"sha256 stage done: computed={computed}, missing={len(missing)}, {time.time() - t0:.1f}s")


def _fpcalc_thread_task(task: Tuple[int, str, str, int]) -> Tuple[int, Optional[bytes], int, float, Optional[str]]:
    idx, path, fpcalc_bin, max_length = task
    try:
        arr, dur = run_fpcalc(path, fpcalc_bin=fpcalc_bin, max_length=max_length)
        return idx, pack_u32(arr), int(len(arr)), float(dur), None
    except Exception as e:
        return idx, None, 0, 0.0, redact(f"{type(e).__name__}: {e}")


def compute_fingerprints(
    con: sqlite3.Connection,
    rows: List[Dict[str, Any]],
    methods: List[str],
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> None:
    """Ensure fingerprints exist in cache for `rows` (existing files only)."""
    active = [r for r in rows if r.get("file_status", "ok") == "ok" and r.get("sha256")]
    bp_centroids: Optional[np.ndarray] = None
    bp_version = ""
    bp_initargs: Optional[Tuple[bytes, Tuple[int, int]]] = None
    for method in methods:
        t0 = time.time()
        if method == "chromaprint":
            version = FP_VERSION
        elif method == "bandprint":
            if bp_centroids is None:
                bp_centroids, bp_version, _bp_info = ensure_bandprint_codebook(con, rows, args, report)
                bp_initargs = (pack_f32(bp_centroids), (int(bp_centroids.shape[0]), int(bp_centroids.shape[1])))
            version = bp_version
        else:
            raise ValueError(f"unknown fingerprint method: {method}")
        cached = db_load_fps(con, method, version)
        todo: List[Dict[str, Any]] = []
        n_cached = 0
        for r in active:
            c = cached.get(r["clip_id"])
            if (not args.force) and c is not None and c["sha256"] == r["sha256"]:
                n_cached += 1
                if c.get("duration"):
                    r.setdefault("duration_sec", c["duration"])
            else:
                todo.append(r)
        stat = {"cached": n_cached, "computed": 0, "failed": 0, "seconds": 0.0}
        errors_here: List[Dict[str, str]] = []
        if todo:
            log(f"fingerprint[{method}]: {len(todo)} to compute ({n_cached} cached), workers={args.workers}")
            prog = Progress(f"fingerprint[{method}]", len(todo), every=max(20, min(500, len(todo) // 10 or 1)))
            if method == "chromaprint":
                tasks = [(i, r["path"], args.fpcalc_bin, args.fpcalc_length) for i, r in enumerate(todo)]
                with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
                    futs = {ex.submit(_fpcalc_thread_task, t): t[0] for t in tasks}
                    pending_commit = 0
                    for fut in concurrent.futures.as_completed(futs):
                        idx, blob, n_items, dur, err = fut.result()
                        r = todo[idx]
                        if err is not None or blob is None:
                            stat["failed"] += 1
                            errors_here.append({"clip_id": r["clip_id"], "method": method, "error": err or "empty"})
                            report["errors"].append(f"fingerprint[{method}] {r['clip_id']}: {err}")
                        else:
                            db_upsert_fp(con, r["clip_id"], method, version, r["sha256"], unpack_u32(blob), dur)
                            r["duration_sec"] = dur
                            stat["computed"] += 1
                            pending_commit += 1
                            if pending_commit >= 50:
                                con.commit()
                                pending_commit = 0
                        prog.update(1)
                    con.commit()
            else:  # bandprint via process pool (CPU-bound), serial fallback
                assert bp_initargs is not None
                tasks = [(i, r["path"], args.ffmpeg_bin, MAX_DECODE_SECONDS) for i, r in enumerate(todo)]
                workers = max(1, args.workers)
                use_proc = workers > 1 and len(todo) > 1
                batch = 2000
                if use_proc:
                    try:
                        with concurrent.futures.ProcessPoolExecutor(
                            max_workers=workers, initializer=_bp_init, initargs=bp_initargs
                        ) as ex:
                            for s in range(0, len(tasks), batch):
                                chunk = tasks[s : s + batch]
                                pending_commit = 0
                                for idx, blob, n_items, dur, err in ex.map(_bandprint_worker, chunk, chunksize=8):
                                    r = todo[idx]
                                    if err is not None or blob is None:
                                        stat["failed"] += 1
                                        errors_here.append({"clip_id": r["clip_id"], "method": method, "error": err or "empty"})
                                        report["errors"].append(f"fingerprint[{method}] {r['clip_id']}: {err}")
                                    else:
                                        db_upsert_fp(con, r["clip_id"], method, version, r["sha256"], unpack_u32(blob), dur)
                                        r["duration_sec"] = dur
                                        stat["computed"] += 1
                                        pending_commit += 1
                                        if pending_commit >= 50:
                                            con.commit()
                                            pending_commit = 0
                                    prog.update(1)
                                con.commit()
                    except Exception as e:
                        report["warnings"].append(f"bandprint process pool failed ({redact(e)}); continuing serially for remaining clips")
                        log(f"WARNING: process pool failed ({redact(e)}); falling back to serial bandprint")
                        cached_now = db_load_fps(con, method, version)
                        remaining = [(i, r) for i, r in enumerate(todo) if not (cached_now.get(r["clip_id"]) and cached_now[r["clip_id"]]["sha256"] == r["sha256"])]
                        _bp_init(*bp_initargs)
                        for idx, r in remaining:
                            _, blob, n_items, dur, err = _bandprint_worker((idx, r["path"], args.ffmpeg_bin, MAX_DECODE_SECONDS))
                            if err is not None or blob is None:
                                stat["failed"] += 1
                                errors_here.append({"clip_id": r["clip_id"], "method": method, "error": err or "empty"})
                                report["errors"].append(f"fingerprint[{method}] {r['clip_id']}: {err}")
                            else:
                                db_upsert_fp(con, r["clip_id"], method, version, r["sha256"], unpack_u32(blob), dur)
                                r["duration_sec"] = dur
                                stat["computed"] += 1
                            prog.update(1)
                        con.commit()
                else:
                    _bp_init(*bp_initargs)
                    for t in tasks:
                        idx, blob, n_items, dur, err = _bandprint_worker(t)
                        r = todo[idx]
                        if err is not None or blob is None:
                            stat["failed"] += 1
                            errors_here.append({"clip_id": r["clip_id"], "method": method, "error": err or "empty"})
                            report["errors"].append(f"fingerprint[{method}] {r['clip_id']}: {err}")
                        else:
                            db_upsert_fp(con, r["clip_id"], method, version, r["sha256"], unpack_u32(blob), dur)
                            r["duration_sec"] = dur
                            stat["computed"] += 1
                        prog.update(1)
                    con.commit()
        stat["seconds"] = round(time.time() - t0, 2)
        stat["failed_clips"] = errors_here[:50]
        if method == "bandprint":
            stat["codebook_version"] = version
        report["stages"][f"fingerprint_{method}"] = stat
        log(f"fingerprint[{method}] done: cached={n_cached}, computed={stat['computed']}, failed={stat['failed']}, {stat['seconds']}s")


def compute_embeddings(
    con: sqlite3.Connection,
    rows: List[Dict[str, Any]],
    backend: EmbeddingBackend,
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> None:
    t0 = time.time()
    active = [r for r in rows if r.get("file_status", "ok") == "ok" and r.get("sha256")]
    cached = db_load_embs(con, backend.name, backend.model_id)
    todo: List[Dict[str, Any]] = []
    n_cached = 0
    for r in active:
        c = cached.get(r["clip_id"])
        if (not args.force) and c is not None and c["sha256"] == r["sha256"] and c["dim"] == len(c["data"]):
            n_cached += 1
        else:
            todo.append(r)
    stat = {"backend": backend.name, "method": backend.method, "model": backend.model_id,
            "cached": n_cached, "computed": 0, "failed": 0, "seconds": 0.0}
    if todo:
        log(f"embedding[{backend.name}/{backend.model_id}]: {len(todo)} to compute ({n_cached} cached), device={backend.device}, batch={args.embedding_batch}")
        prog = Progress(f"embedding[{backend.name}]", len(todo), every=max(10, min(200, len(todo) // 10 or 1)))
        bs = max(1, args.embedding_batch)
        for s in range(0, len(todo), bs):
            chunk = todo[s : s + bs]
            try:
                vecs = backend.embed_paths([r["path"] for r in chunk], batch_size=bs, decode_workers=max(1, min(4, args.workers)))
            except Exception as e:
                # isolate failures one-by-one so one corrupt clip does not sink the batch
                vecs = []
                for r in chunk:
                    try:
                        vecs.append(backend.embed_paths([r["path"]], batch_size=1, decode_workers=1)[0])
                    except Exception as e2:
                        vecs.append(None)
                        stat["failed"] += 1
                        report["errors"].append(f"embedding[{backend.name}] {r['clip_id']}: {redact(e2)}")
                        continue
                if all(v is None for v in vecs):
                    report["warnings"].append(f"embedding[{backend.name}] batch failed: {redact(e)}")
            for r, v in zip(chunk, vecs):
                if v is None:
                    continue
                db_upsert_emb(con, r["clip_id"], backend.name, backend.model_id, r["sha256"], v)
                stat["computed"] += 1
                prog.update(1)
            con.commit()
        if backend.dim is None:
            probe = db_load_embs(con, backend.name, backend.model_id)
            if probe:
                backend.dim = next(iter(probe.values()))["dim"]
    stat["dim"] = backend.dim
    stat["seconds"] = round(time.time() - t0, 2)
    report["stages"]["embedding"] = stat
    log(f"embedding[{backend.name}] done: cached={n_cached}, computed={stat['computed']}, failed={stat['failed']}, {stat['seconds']}s")


# ---------------------------------------------------------------------------
# Pair generation
# ---------------------------------------------------------------------------


def make_pair_edge(
    clip_a: str,
    clip_b: str,
    method: str,
    score: float,
    tier: str,
    role: str,
    details: Dict[str, Any],
) -> Dict[str, Any]:
    a, b = (clip_a, clip_b) if clip_a <= clip_b else (clip_b, clip_a)
    return {
        "clip_a": a,
        "clip_b": b,
        "method": method,
        "score": round(float(score), 6),
        "tier": tier,
        "role": role,
        "details": details,
    }


def exact_pairs(rows: List[Dict[str, Any]], max_clique: int = 20) -> List[Dict[str, Any]]:
    groups: Dict[str, List[str]] = defaultdict(list)
    for r in rows:
        if r.get("sha256"):
            groups[r["sha256"]].append(r["clip_id"])
    edges: List[Dict[str, Any]] = []
    for digest, members in sorted(groups.items()):
        k = len(members)
        if k < 2:
            continue
        members = sorted(members)
        if k <= max_clique:
            for i in range(k):
                for j in range(i + 1, k):
                    edges.append(make_pair_edge(
                        members[i], members[j], "sha256", 1.0, "strong", "exact_duplicate",
                        {"sha256": digest, "group_size": k},
                    ))
        else:
            # star edges keep union-find connectivity without O(k^2) blow-up
            for m in members[1:]:
                edges.append(make_pair_edge(
                    members[0], m, "sha256", 1.0, "strong", "exact_duplicate",
                    {"sha256": digest, "group_size": k, "clique_truncated": True},
                ))
    return edges


def chromaprint_pairs(
    rows_by_id: Dict[str, Dict[str, Any]],
    clip_ids: List[str],
    fps: Dict[str, Dict[str, Any]],
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> List[Dict[str, Any]]:
    t0 = time.time()
    ids = [c for c in clip_ids if c in fps and len(fps[c]["data"]) > 0 and (not fps[c]["sha256"] or fps[c]["sha256"] == rows_by_id[c].get("sha256"))]
    if len(ids) < 2:
        report["stages"]["pairs_chromaprint"] = {"clips": len(ids), "seconds": round(time.time() - t0, 2)}
        return []
    arrays = [fps[c]["data"] for c in ids]
    unique_sets = [np.unique(a) for a in arrays]
    max_df = max(args.max_df, int(args.max_df_frac * len(ids)))
    log(f"chromaprint: indexing {len(ids)} clips, max_df={max_df}")
    counts = candidate_counts(unique_sets, max_df=max_df, max_pairs=args.max_pairs)
    log(f"chromaprint: {len(counts)} candidate pairs from shared subfingerprints")
    edges: List[Dict[str, Any]] = []
    prog = Progress("chromaprint verify", len(counts), every=max(100, len(counts) // 10 or 1))
    for key, shared in counts.items():
        i = int(key >> 32)
        j = int(key & 0xFFFFFFFF)
        prog.update(1)
        na, nb = len(unique_sets[i]), len(unique_sets[j])
        min_n = max(1, min(na, nb))
        containment = shared / float(min_n)
        jaccard = shared / float(max(1, na + nb - shared))
        if shared < args.min_shared_chromaprint or containment < args.min_containment_chromaprint:
            continue
        cmp_ = chromaprint_compare(arrays[i], arrays[j], top_offsets=5, min_overlap=args.min_overlap_items)
        if cmp_ is None:
            continue
        ber = cmp_["ber"]
        if ber > args.chromaprint_review_ber:
            continue
        tier = "strong" if ber <= args.chromaprint_strong_ber else "review"
        details = {
            "ber": ber,
            "offset_items": cmp_["offset"],
            "overlap_items": cmp_["overlap_items"],
            "overlap_frac": cmp_["overlap_frac"],
            "shared_votes": cmp_["shared_votes"],
            "shared_unique": int(shared),
            "containment_unique": round(containment, 4),
            "jaccard_unique": round(jaccard, 4),
            "n_items_a": cmp_["n_a"],
            "n_items_b": cmp_["n_b"],
        }
        edges.append(make_pair_edge(ids[i], ids[j], "chromaprint", cmp_["score"], tier, "near_duplicate", details))
    report["stages"]["pairs_chromaprint"] = {
        "clips": len(ids),
        "candidate_pairs": len(counts),
        "edges": len(edges),
        "strong": sum(1 for e in edges if e["tier"] == "strong"),
        "review": sum(1 for e in edges if e["tier"] == "review"),
        "seconds": round(time.time() - t0, 2),
    }
    log(f"chromaprint pairs done: {len(edges)} edges ({time.time() - t0:.1f}s)")
    return edges


def _load_bandprint_features(path: str, ffmpeg_bin: str) -> Tuple[np.ndarray, np.ndarray]:
    x = decode_audio(path, sr=SR, max_seconds=MAX_DECODE_SECONDS, ffmpeg_bin=ffmpeg_bin)
    return bandprint_features(x)


def bandprint_pairs(
    rows_by_id: Dict[str, Dict[str, Any]],
    clip_ids: List[str],
    fps: Dict[str, Dict[str, Any]],
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> List[Dict[str, Any]]:
    t0 = time.time()
    ids = [c for c in clip_ids if c in fps and len(fps[c]["data"]) > 0 and (not fps[c]["sha256"] or fps[c]["sha256"] == rows_by_id[c].get("sha256"))]
    stat: Dict[str, Any] = {
        "clips": len(ids), "candidate_pairs": 0, "prefilter_pairs": 0, "verified_pairs": 0,
        "edges": 0, "strong": 0, "review": 0, "decode_failures": 0, "seconds": 0.0,
    }
    if len(ids) < 2:
        report["stages"]["pairs_bandprint"] = stat
        return []
    sets = [np.unique(fps[c]["data"]) for c in ids]
    max_df = max(args.max_df, int(args.max_df_frac * len(ids)))
    log(f"bandprint_v1: indexing {len(ids)} clips ({sum(len(s) for s in sets)} unique 4-gram tokens), max_df={max_df}")
    counts = candidate_counts(sets, max_df=max_df, max_pairs=args.max_pairs)
    stat["candidate_pairs"] = len(counts)
    # Cheap prefilter on shared 4-gram tokens before FFT verification
    cand: List[Tuple[int, int, int, float]] = []
    for key, shared in counts.items():
        i = int(key >> 32)
        j = int(key & 0xFFFFFFFF)
        na, nb = len(sets[i]), len(sets[j])
        min_n = max(1, min(na, nb))
        containment = shared / float(min_n)
        if shared >= args.min_shared_bandprint and containment >= args.min_containment_bandprint:
            cand.append((i, j, int(shared), containment))
    stat["prefilter_pairs"] = len(cand)
    log(f"bandprint_v1: {len(counts)} token-sharing pairs, {len(cand)} pass prefilter -> FFT verification")

    cache: "OrderedDict[str, Tuple[np.ndarray, np.ndarray]]" = OrderedDict()
    max_cache = max(50, int(args.feature_cache_size))

    def get_feat(cid: str) -> Tuple[np.ndarray, np.ndarray]:
        if cid in cache:
            cache.move_to_end(cid)
            return cache[cid]
        feat, active = _load_bandprint_features(rows_by_id[cid]["path"], args.ffmpeg_bin)
        cache[cid] = (feat, active)
        if len(cache) > max_cache:
            cache.popitem(last=False)
        return feat, active

    edges: List[Dict[str, Any]] = []
    prog = Progress("bandprint verify", len(cand), every=max(50, len(cand) // 10 or 1))
    for i, j, shared, containment in cand:
        prog.update(1)
        cid_a, cid_b = ids[i], ids[j]
        try:
            fa, aa = get_feat(cid_a)
            fb, ab = get_feat(cid_b)
        except Exception as e:
            stat["decode_failures"] += 1
            report["errors"].append(f"bandprint verify {cid_a}/{cid_b}: {redact(e)}")
            continue
        stat["verified_pairs"] += 1
        sim = bandprint_similarity(
            fa, aa, fb, ab,
            min_overlap_frac=BP_MIN_OVERLAP_FRAC,
            min_overlap_frames=BP_MIN_OVERLAP_FRAMES,
            min_active_overlap=BP_MIN_ACTIVE_OVERLAP,
            min_coverage=args.bandprint_min_coverage,
        )
        if sim is None:
            continue
        score = sim["score"]
        if score < args.bandprint_review_score:
            continue
        tier = "strong" if score >= args.bandprint_strong_score else "review"
        details = {
            "score_metric": "mean_frame_cosine_active_frames",
            "offset_frames": sim["offset_frames"],
            "overlap_frames": sim["overlap_frames"],
            "active_overlap_frames": sim["active_overlap_frames"],
            "coverage": sim["coverage"],
            "overlap_frac": sim["overlap_frac"],
            "shared_tokens4": int(shared),
            "containment_tokens4": round(containment, 4),
            "n_tokens_a": int(len(sets[i])),
            "n_tokens_b": int(len(sets[j])),
            "active_frames_a": sim["active_frames_a"],
            "active_frames_b": sim["active_frames_b"],
        }
        edges.append(make_pair_edge(cid_a, cid_b, "bandprint_v1", score, tier, "near_duplicate", details))
    stat["edges"] = len(edges)
    stat["strong"] = sum(1 for e in edges if e["tier"] == "strong")
    stat["review"] = sum(1 for e in edges if e["tier"] == "review")
    stat["seconds"] = round(time.time() - t0, 2)
    report["stages"]["pairs_bandprint"] = stat
    log(f"bandprint_v1 pairs done: {len(edges)} edges ({stat['seconds']}s)")
    return edges


def embedding_pairs(
    rows_by_id: Dict[str, Dict[str, Any]],
    clip_ids: List[str],
    embs: Dict[str, Dict[str, Any]],
    backend: EmbeddingBackend,
    args: argparse.Namespace,
    report: Dict[str, Any],
) -> List[Dict[str, Any]]:
    t0 = time.time()
    ids = [c for c in clip_ids if c in embs and len(embs[c]["data"]) > 0 and (not embs[c]["sha256"] or embs[c]["sha256"] == rows_by_id[c].get("sha256"))]
    stat: Dict[str, Any] = {"backend": backend.name, "method": backend.method, "clips": len(ids), "edges": 0, "seconds": 0.0}
    if len(ids) < 2:
        report["stages"]["pairs_embedding"] = stat
        return []
    E = np.vstack([embs[c]["data"] for c in ids]).astype(np.float32)
    norms = np.linalg.norm(E, axis=1, keepdims=True)
    E = E / np.maximum(norms, 1e-8)
    durs = np.array([float(rows_by_id[c].get("duration_sec") or 0.0) for c in ids], dtype=np.float64)
    n = len(ids)
    thr = float(args.embedding_threshold)
    topk = max(1, int(args.embedding_topk))
    pair_role: Dict[Tuple[int, int], Tuple[str, float, int]] = {}  # (i,j) -> (role, sim, rank)
    chunk = 1024
    log(f"embedding pairs: {n} clips x {E.shape[1]}-d, threshold={thr}, topk={topk}, strong={args.embedding_strong}")
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        S = E[s:e] @ E.T
        for li in range(e - s):
            i = s + li
            row = S[li]
            row[i] = -2.0
            # top-k speaker links per clip (neural backends only; specstat is not a speaker model)
            if backend.strong_capable:
                k = min(topk, n - 1)
                if k > 0:
                    top_idx = np.argpartition(row, -k)[-k:]
                    for j in top_idx.tolist():
                        sim = float(row[j])
                        if sim < thr or j == i:
                            continue
                        a, b = (i, j) if i < j else (j, i)
                        prev = pair_role.get((a, b))
                        if prev is None or (prev[0] != "candidate_duplicate" and sim > prev[1]):
                            pair_role[(a, b)] = ("speaker_similarity", sim, 0)
            # all duplicate candidates (duration-matched) with j > i
            cand = np.flatnonzero(row >= thr)
            for j in cand.tolist():
                if j <= i:
                    continue
                da, db = durs[i], durs[j]
                dmax = max(da, db)
                diff = abs(da - db) / dmax if dmax > 0 else 1.0
                if diff <= args.embedding_max_dur_diff:
                    sim = float(row[j])
                    prev = pair_role.get((i, j))
                    if prev is None or prev[0] != "candidate_duplicate" or sim > prev[1]:
                        pair_role[(i, j)] = ("candidate_duplicate", sim, 0)
    edges: List[Dict[str, Any]] = []
    for (i, j), (role, sim, _rank) in pair_role.items():
        da, db = float(durs[i]), float(durs[j])
        dmax = max(da, db)
        diff = abs(da - db) / dmax if dmax > 0 else 1.0
        if backend.strong_capable and role == "candidate_duplicate" and sim >= args.embedding_strong:
            tier = "strong"
        elif backend.strong_capable:
            tier = "review"
        else:
            tier = "weak"
        details = {
            "backend": backend.name,
            "model": backend.model_id,
            "cosine": round(sim, 6),
            "duration_a": round(da, 3),
            "duration_b": round(db, 3),
            "duration_diff_rel": round(diff, 4),
            "strong_capable": backend.strong_capable,
            "tier_reason": "strong: same-duration duplicate candidate above embedding_strong"
            if tier == "strong" else ("weak: fallback embedding is not a speaker/audio model" if tier == "weak" else "review: candidate or non-duration-matched similarity"),
        }
        edges.append(make_pair_edge(ids[i], ids[j], backend.method, sim, tier, role, details))
    stat["edges"] = len(edges)
    stat["by_role"] = {
        "candidate_duplicate": sum(1 for e in edges if e["role"] == "candidate_duplicate"),
        "speaker_similarity": sum(1 for e in edges if e["role"] == "speaker_similarity"),
    }
    stat["by_tier"] = {t: sum(1 for e in edges if e["tier"] == t) for t in ("strong", "review", "weak")}
    stat["seconds"] = round(time.time() - t0, 2)
    report["stages"]["pairs_embedding"] = stat
    log(f"embedding pairs done: {len(edges)} edges ({time.time() - t0:.1f}s)")
    return edges


def dedupe_edges(edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep the best edge per (clip_a, clip_b, method, role)."""
    tier_rank = {"strong": 0, "review": 1, "weak": 2}
    best: Dict[Tuple[str, str, str, str], Dict[str, Any]] = {}
    for e in edges:
        key = (e["clip_a"], e["clip_b"], e["method"], e["role"])
        prev = best.get(key)
        if prev is None or (tier_rank.get(e["tier"], 3), -e["score"]) < (tier_rank.get(prev["tier"], 3), -prev["score"]):
            best[key] = e
    out = list(best.values())
    out.sort(key=lambda e: (e["method"], tier_rank.get(e["tier"], 3), -e["score"], e["clip_a"], e["clip_b"], e["role"]))
    return out


# ---------------------------------------------------------------------------
# Union-find clustering + handoff
# ---------------------------------------------------------------------------


class UnionFind:
    def __init__(self) -> None:
        self.parent: Dict[str, str] = {}
        self.rank: Dict[str, int] = {}

    def find(self, x: str) -> str:
        p = self.parent.setdefault(x, x)
        self.rank.setdefault(x, 0)
        if p != x:
            self.parent[x] = self.find(p)
        return self.parent[x]

    def union(self, a: str, b: str) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def edge_in_clusters(edge: Dict[str, Any], include_review: bool, with_embeddings: bool) -> bool:
    is_emb = edge["method"].startswith("embedding_")
    if edge["tier"] == "strong":
        if is_emb:
            return bool(with_embeddings and edge["role"] == "candidate_duplicate")
        return True
    if edge["tier"] == "review":
        if is_emb:
            return bool(include_review and with_embeddings and edge["role"] == "candidate_duplicate")
        return bool(include_review)
    return False  # weak edges never auto-cluster


def build_clusters(
    edges: List[Dict[str, Any]],
    rows: List[Dict[str, Any]],
    include_review: bool,
    with_embeddings: bool,
) -> Tuple[Dict[str, Any], Dict[str, str], List[Dict[str, Any]]]:
    """Returns (clusters_doc, membership clip_id->cluster_id, review_queue rows)."""
    eligible = [e for e in edges if edge_in_clusters(e, include_review, with_embeddings)]
    uf = UnionFind()
    for e in eligible:
        uf.union(e["clip_a"], e["clip_b"])
    groups: Dict[str, List[str]] = defaultdict(list)
    for cid in list(uf.parent.keys()):
        groups[uf.find(cid)].append(cid)

    rows_by_id = {r["clip_id"]: r for r in rows}
    member_to_cid: Dict[str, str] = {}
    cluster_meta: List[Dict[str, Any]] = []
    for _root, members in groups.items():
        members = sorted(members)
        if len(members) < 2:
            continue
        cid = "aud-" + sha256_text("|".join(members))[:12]
        for m in members:
            member_to_cid[m] = cid
        cluster_meta.append({"cluster_id": cid, "members": members})

    # O(E) pass: collect internal eligible / review edges per cluster
    internal_elig: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    internal_review: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for e in edges:
        ca = member_to_cid.get(e["clip_a"])
        cb = member_to_cid.get(e["clip_b"])
        if ca is None or ca != cb:
            continue
        if edge_in_clusters(e, include_review, with_embeddings):
            internal_elig[ca].append(e)
        if e["tier"] == "review":
            internal_review[ca].append(e)

    clusters: List[Dict[str, Any]] = []
    for meta in cluster_meta:
        cid = meta["cluster_id"]
        members = meta["members"]
        elig_internal = internal_elig.get(cid, [])
        review_internal = internal_review.get(cid, [])
        methods = sorted({e["method"] for e in elig_internal})
        max_score = max((e["score"] for e in elig_internal), default=0.0)
        speakers = sorted({rows_by_id.get(m, {}).get("speaker", "unknown") for m in members})
        sources = sorted({rows_by_id.get(m, {}).get("source", "unknown") for m in members})
        cluster = {
            "cluster_id": cid,
            "size": len(members),
            "members": members,
            "methods": methods,
            "max_score": round(float(max_score), 6),
            "has_review_edge": bool(review_internal),
            "speakers": speakers,
            "sources": sources,
            "edges": [
                {"clip_a": e["clip_a"], "clip_b": e["clip_b"], "method": e["method"],
                 "score": e["score"], "tier": e["tier"], "role": e["role"]}
                for e in sorted(elig_internal, key=lambda x: (-x["score"], x["method"]))
            ],
            "review_edges": [
                {"clip_a": e["clip_a"], "clip_b": e["clip_b"], "method": e["method"],
                 "score": e["score"], "tier": e["tier"], "role": e["role"]}
                for e in sorted(review_internal, key=lambda x: (-x["score"], x["method"]))
            ],
        }
        clusters.append(cluster)
    clusters.sort(key=lambda c: (-c["size"], c["cluster_id"]))

    # Review queue: review-tier edges only, annotated with whether they would
    # merge/extend strong clusters. Weak edges (fallback embedding) stay in
    # pairs.jsonl but are not worth human review time.
    review_queue: List[Dict[str, Any]] = []
    tier_rank = {"strong": 0, "review": 1, "weak": 2}
    for e in sorted(edges, key=lambda x: (tier_rank.get(x["tier"], 3), x["method"], -x["score"], x["clip_a"], x["clip_b"])):
        if e["tier"] != "review":
            continue
        ca = member_to_cid.get(e["clip_a"])
        cb = member_to_cid.get(e["clip_b"])
        row = dict(e)
        row["cluster_a"] = ca
        row["cluster_b"] = cb
        row["connects_distinct_strong_clusters"] = bool(ca and cb and ca != cb)
        row["would_extend_cluster"] = bool((ca is None) != (cb is None))
        row["suggested_action"] = "human_spot_check_before_any_merge" if row["connects_distinct_strong_clusters"] else "human_spot_check"
        review_queue.append(row)

    clips_total = len(rows)
    in_clusters = sum(c["size"] for c in clusters)
    doc = {
        "schema_version": SCHEMA_CLUSTERS,
        "generated_at": now_utc(),
        "script_version": SCRIPT_VERSION,
        "policy": {
            "unit": "audio duplicate / near-duplicate candidate clusters (no deletion)",
            "cluster_with_embeddings": bool(with_embeddings),
            "cluster_include_review": bool(include_review),
            "strong_edges_merged": "sha256 + strong fingerprint edges"
            + (" + strong same-duration embedding duplicate candidates" if with_embeddings else ""),
            "review_edges_merged": bool(include_review),
            "weak_edges_merged": False,
        },
        "counts": {
            "clips_total": clips_total,
            "clips_in_clusters": in_clusters,
            "clusters": len(clusters),
            "singletons": clips_total - in_clusters,
            "largest_cluster": max((c["size"] for c in clusters), default=0),
            "clusters_with_review_edges": sum(1 for c in clusters if c["has_review_edge"]),
            "review_queue_edges": len(review_queue),
        },
        "handoff": {
            "consumer": "WP-SPLIT",
            "edges_file": "pairs.jsonl",
            "clusters": "clusters[].members (each cluster = one content component; never split members across train/dev/test)",
            "membership_file": "membership.jsonl",
            "review_queue_file": "review_queue.jsonl",
            "content_component_hint": "WP-SPLIT should merge each cluster's members with text/speaker graph components and assign content_component_id; clips not listed are audio singletons.",
            "deletion_policy": "candidate pairs only; dedup decision (drop/keep) is made by WP-SPLIT / release QA, not by this script",
        },
        "clusters": clusters,
    }
    return doc, member_to_cid, review_queue


# ---------------------------------------------------------------------------
# Calibration mode
# ---------------------------------------------------------------------------


def _ffmpeg_has_encoder(ffmpeg_bin: str, name: str) -> bool:
    try:
        p = subprocess.run([ffmpeg_bin, "-hide_banner", "-encoders"], capture_output=True, timeout=60)
        return re.search(r"\b" + re.escape(name) + r"\b", p.stdout.decode("utf-8", errors="replace")) is not None
    except Exception:
        return False


def _run_ffmpeg(ffmpeg_bin: str, in_path: str, out_path: str, extra_in: Sequence[str] = (), extra_out: Sequence[str] = (), timeout: int = 300) -> bool:
    cmd = [ffmpeg_bin, "-y", "-nostdin", "-v", "error"] + list(extra_in) + ["-i", in_path] + list(extra_out) + [out_path]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return p.returncode == 0 and os.path.isfile(out_path) and os.path.getsize(out_path) > 0
    except Exception:
        return False


def _calibration_variants(src: str, x_orig: np.ndarray, tmpdir: str, tag: str, ffmpeg_bin: str, encoders: Dict[str, bool]) -> List[Tuple[str, str]]:
    """Create degraded copies of `src` in tmpdir. Returns [(degradation, path)]."""
    out: List[Tuple[str, str]] = []
    dur = len(x_orig) / float(SR)
    base = os.path.join(tmpdir, tag)
    if encoders.get("libmp3lame"):
        p = base + "_mp3_64k.mp3"
        if _run_ffmpeg(ffmpeg_bin, src, p, extra_out=["-ac", "1", "-ar", "16000", "-c:a", "libmp3lame", "-b:a", "64k"]):
            out.append(("mp3_64k", p))
    if encoders.get("libopus"):
        p = base + "_opus_24k.ogg"
        if _run_ffmpeg(ffmpeg_bin, src, p, extra_out=["-ac", "1", "-ar", "16000", "-c:a", "libopus", "-b:a", "24k"]):
            out.append(("opus_24k", p))
    if encoders.get("aac"):
        p = base + "_aac_48k.m4a"
        if _run_ffmpeg(ffmpeg_bin, src, p, extra_out=["-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "48k"]):
            out.append(("aac_48k", p))
    p = base + "_resample_8k.wav"
    if _run_ffmpeg(ffmpeg_bin, src, p, extra_out=["-ac", "1", "-ar", "8000", "-c:a", "pcm_s16le"]):
        out.append(("resample_8k", p))
    if dur > 4.0:
        p = base + "_trim_1s.flac"
        if _run_ffmpeg(ffmpeg_bin, src, p, extra_in=["-ss", "1.0"], extra_out=["-ac", "1", "-ar", "16000", "-c:a", "flac"]):
            out.append(("trim_1s", p))
    if dur >= 1.0 and len(x_orig) > 0:
        rms = float(np.sqrt(np.mean(np.square(x_orig, dtype=np.float64)) + 1e-12))
        sigma = rms / (10.0 ** (20.0 / 20.0))
        rng = np.random.default_rng(1234)
        noisy = x_orig + rng.normal(0.0, sigma, size=len(x_orig)).astype(np.float32)
        p = base + "_noise_20db.wav"
        try:
            write_wav16(p, noisy, SR)
            out.append(("noise_20db", p))
        except Exception:
            pass
    return out


def run_calibration(
    args: argparse.Namespace,
    rows: List[Dict[str, Any]],
    out_dir: Path,
    con: sqlite3.Connection,
    tools: Dict[str, Any],
    methods: List[str],
    report: Dict[str, Any],
) -> None:
    """Simulated-degradation threshold calibration. Writes calibration.json."""
    t0 = time.time()
    if not methods:
        raise SystemExit("--calibrate: no fingerprint backend available (need fpcalc or numpy)")
    rng = np.random.default_rng(args.seed)
    candidates = [r for r in rows if os.path.isfile(r["path"])]
    if len(candidates) < 2:
        raise SystemExit("--calibrate: need at least 2 existing audio files in manifest")
    n_take = min(len(candidates), max(2, args.calib_clips))
    step = max(1, len(candidates) // n_take)
    sample = candidates[::step][:n_take]
    log(f"calibration: {len(sample)} clips, methods={methods}, negatives={args.calib_neg_pairs} random + same-speaker")

    # 1. ensure original fingerprints cached (reuses resume cache)
    for r in sample:
        r.setdefault("file_status", "ok")
        if not r.get("sha256"):
            r["sha256"] = sha256_file(r["path"])
    compute_fingerprints(con, sample, methods, args, report)
    fps: Dict[str, Dict[str, Dict[str, Any]]] = {}
    bp_centroids: Optional[np.ndarray] = None
    if "chromaprint" in methods:
        fps["chromaprint"] = db_load_fps(con, "chromaprint", FP_VERSION)
    if "bandprint" in methods:
        loaded_cb = bandprint_codebook_load(con)
        if loaded_cb is None:
            raise SystemExit("--calibrate: bandprint codebook missing after fingerprint stage")
        bp_centroids = loaded_cb[0]
        fps["bandprint"] = db_load_fps(con, "bandprint", loaded_cb[1])

    # 2. create variants
    tmp_root = tempfile.mkdtemp(prefix="audio_dedup_calib_")
    ffmpeg_ok = bool(tools.get("ffmpeg", {}).get("available"))
    encoders = {"libmp3lame": False, "libopus": False, "aac": False}
    if ffmpeg_ok:
        for enc in encoders:
            encoders[enc] = _ffmpeg_has_encoder(args.ffmpeg_bin, enc)
    log(f"calibration: ffmpeg={ffmpeg_ok}, encoders={encoders}, tmp={tmp_root}")
    pos_scores: Dict[str, Dict[str, List[float]]] = {m: defaultdict(list) for m in methods}
    pos_ber: Dict[str, List[float]] = defaultdict(list)             # chromaprint
    pos_shared_unique: Dict[str, List[float]] = defaultdict(list)   # chromaprint prefilter diagnostic
    pos_shared4: Dict[str, List[float]] = defaultdict(list)         # bandprint prefilter diagnostic
    bp_feat: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
    bp_tokens: Dict[str, np.ndarray] = {}
    n_variants = 0
    try:
        for ci, r in enumerate(sample):
            try:
                x_orig = decode_audio(r["path"], sr=SR, max_seconds=MAX_DECODE_SECONDS, ffmpeg_bin=args.ffmpeg_bin)
            except Exception as e:
                report["errors"].append(f"calibrate decode {r['clip_id']}: {redact(e)}")
                continue
            if bp_centroids is not None:
                f_o, a_o = bandprint_features(x_orig)
                bp_feat[r["clip_id"]] = (f_o, a_o)
                bp_tokens[r["clip_id"]] = bandprint_tokens(bandprint_codes(f_o, a_o, bp_centroids))
            variants: List[Tuple[str, str]] = []
            if ffmpeg_ok:
                variants = _calibration_variants(r["path"], x_orig, tmp_root, f"c{ci:05d}", args.ffmpeg_bin, encoders)
            for deg, vpath in variants:
                n_variants += 1
                if "chromaprint" in methods:
                    orig = fps["chromaprint"].get(r["clip_id"])
                    if orig is not None and len(orig["data"]) > 0:
                        try:
                            varr, _vdur = run_fpcalc(vpath, fpcalc_bin=args.fpcalc_bin, max_length=args.fpcalc_length)
                        except Exception as e:
                            report["errors"].append(f"calibrate variant chromaprint {r['clip_id']} {deg}: {redact(e)}")
                            varr = None
                        if varr is not None and len(varr) > 0:
                            cmp_ = chromaprint_compare(orig["data"], varr, top_offsets=5, min_overlap=args.min_overlap_items)
                            if cmp_ is not None:
                                ua, ub = np.unique(orig["data"]), np.unique(varr)
                                shared_u = int(len(np.intersect1d(ua, ub, assume_unique=True)))
                                pos_scores["chromaprint"][deg].append(cmp_["score"])
                                pos_ber[deg].append(cmp_["ber"])
                                pos_shared_unique[deg].append(float(shared_u))
                if "bandprint" in methods:
                    o = bp_feat.get(r["clip_id"])
                    if o is not None and len(o[0]) > 0:
                        try:
                            xv = decode_audio(vpath, sr=SR, max_seconds=MAX_DECODE_SECONDS, ffmpeg_bin=args.ffmpeg_bin)
                            fv, av = bandprint_features(xv)
                            sim = bandprint_similarity(o[0], o[1], fv, av, min_coverage=args.bandprint_min_coverage)
                            if sim is not None:
                                tv = bandprint_tokens(bandprint_codes(fv, av, bp_centroids))
                                shared4 = int(len(np.intersect1d(bp_tokens[r["clip_id"]], tv, assume_unique=True)))
                                pos_scores["bandprint"][deg].append(sim["score"])
                                pos_shared4[deg].append(float(shared4))
                        except Exception as e:
                            report["errors"].append(f"calibrate variant bandprint {r['clip_id']} {deg}: {redact(e)}")
            if (ci + 1) % 10 == 0 or ci + 1 == len(sample):
                log(f"calibration variants: {ci + 1}/{len(sample)} clips, {n_variants} variants")

        # 3. negatives: random + same-speaker pairs, excluding known duplicates
        #    (same sha256 or pairs that already share enough fingerprint tokens)
        cp_sets: Dict[str, np.ndarray] = {}
        if "chromaprint" in methods:
            for r in sample:
                f = fps["chromaprint"].get(r["clip_id"])
                cp_sets[r["clip_id"]] = np.unique(f["data"]) if f is not None else np.zeros(0, dtype=np.uint32)

        def _is_dup_pair(ra: Dict[str, Any], rb: Dict[str, Any]) -> bool:
            if ra.get("sha256") and ra.get("sha256") == rb.get("sha256"):
                return True
            if bp_centroids is not None:
                ta, tb = bp_tokens.get(ra["clip_id"]), bp_tokens.get(rb["clip_id"])
                if ta is not None and tb is not None and len(ta) and len(tb):
                    shared = int(len(np.intersect1d(ta, tb, assume_unique=True)))
                    if shared >= args.min_shared_bandprint and shared / float(min(len(ta), len(tb))) >= args.min_containment_bandprint:
                        return True
            if "chromaprint" in methods:
                ua, ub = cp_sets.get(ra["clip_id"]), cp_sets.get(rb["clip_id"])
                if ua is not None and ub is not None and len(ua) and len(ub):
                    shared = int(len(np.intersect1d(ua, ub, assume_unique=True)))
                    if shared >= args.min_shared_chromaprint:
                        return True
            return False

        def _sample_pairs(kind: str, count: int) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
            pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
            seen = set()
            tries = 0
            pool = sample
            if kind == "same_speaker":
                by_spk: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
                for r in sample:
                    if r.get("speaker") and r["speaker"] != "unknown":
                        by_spk[r["speaker"]].append(r)
                spk_groups = [g for g in by_spk.values() if len(g) >= 2]
                if not spk_groups:
                    return []
                while len(pairs) < count and tries < count * 20:
                    tries += 1
                    g = spk_groups[int(rng.integers(0, len(spk_groups)))]
                    a, b = rng.choice(len(g), size=2, replace=False)
                    ra, rb = g[int(a)], g[int(b)]
                    if _is_dup_pair(ra, rb):
                        continue
                    key = tuple(sorted((ra["clip_id"], rb["clip_id"])))
                    if key in seen:
                        continue
                    seen.add(key)
                    pairs.append((ra, rb))
                return pairs
            while len(pairs) < count and tries < count * 20:
                tries += 1
                a, b = rng.choice(len(pool), size=2, replace=False)
                ra, rb = pool[int(a)], pool[int(b)]
                if _is_dup_pair(ra, rb):
                    continue
                key = tuple(sorted((ra["clip_id"], rb["clip_id"])))
                if key in seen:
                    continue
                seen.add(key)
                pairs.append((ra, rb))
            return pairs

        neg_random = _sample_pairs("random", args.calib_neg_pairs)
        neg_same = _sample_pairs("same_speaker", min(300, max(50, args.calib_neg_pairs // 3)))
        neg_scores: Dict[str, Dict[str, List[float]]] = {m: {"random": [], "same_speaker": []} for m in methods}
        neg_bers: Dict[str, List[float]] = defaultdict(list)        # chromaprint
        neg_shared4: Dict[str, List[float]] = defaultdict(list)     # bandprint
        for kind, pairs in (("random", neg_random), ("same_speaker", neg_same)):
            for ra, rb in pairs:
                if "chromaprint" in methods:
                    fa, fb = fps["chromaprint"].get(ra["clip_id"]), fps["chromaprint"].get(rb["clip_id"])
                    if fa and fb and len(fa["data"]) > 0 and len(fb["data"]) > 0:
                        cmp_ = chromaprint_compare(fa["data"], fb["data"], top_offsets=5, min_overlap=args.min_overlap_items)
                        if cmp_ is not None:
                            neg_scores["chromaprint"][kind].append(cmp_["score"])
                            neg_bers[kind].append(cmp_["ber"])
                if "bandprint" in methods:
                    oa, ob = bp_feat.get(ra["clip_id"]), bp_feat.get(rb["clip_id"])
                    if oa is not None and ob is not None and len(oa[0]) > 0 and len(ob[0]) > 0:
                        sim = bandprint_similarity(oa[0], oa[1], ob[0], ob[1], min_coverage=args.bandprint_min_coverage)
                        if sim is not None:
                            neg_scores["bandprint"][kind].append(sim["score"])
                            neg_shared4[kind].append(float(len(np.intersect1d(bp_tokens[ra["clip_id"]], bp_tokens[rb["clip_id"]], assume_unique=True))))

        # 4. summarize
        methods_out: Dict[str, Any] = {}
        for m in methods:
            summary: Dict[str, Any] = {"method": FP_METHOD_LABELS[m], "clips": len(sample), "variants_scored": int(sum(len(v) for v in pos_scores[m].values()))}
            deg_out: Dict[str, Any] = {}
            for deg, vals in sorted(pos_scores[m].items()):
                entry = {"n": len(vals), **quantiles(vals, (0.05, 0.25, 0.5, 0.75, 0.95))}
                if m == "chromaprint":
                    entry["ber"] = quantiles(pos_ber[deg], (0.05, 0.5, 0.95))
                    entry["shared_unique"] = quantiles(pos_shared_unique[deg], (0.05, 0.5, 0.95))
                else:
                    entry["shared_tokens4"] = quantiles(pos_shared4[deg], (0.05, 0.5, 0.95))
                    sh_vals = pos_shared4[deg]
                    if sh_vals:
                        entry["prefilter_shared_pass_rate"] = round(sum(1 for s in sh_vals if s >= args.min_shared_bandprint) / float(len(sh_vals)), 3)
                deg_out[deg] = entry
            summary["positives"] = deg_out
            neg_out: Dict[str, Any] = {}
            for kind in ("random", "same_speaker"):
                entry = {"n": len(neg_scores[m][kind]), **quantiles(neg_scores[m][kind], (0.5, 0.99, 1.0))}
                if m == "chromaprint":
                    entry["ber"] = quantiles(neg_bers[kind], (0.01, 0.5))
                else:
                    entry["shared_tokens4_max"] = max(neg_shared4[kind]) if neg_shared4[kind] else None
                neg_out[kind] = entry
            summary["negatives"] = neg_out

            if m == "chromaprint":
                deg_p90 = []
                for deg, vals in pos_ber.items():
                    if len(vals) >= 5:
                        deg_p90.append((deg, float(np.percentile(vals, 90.0))))
                neg_ber_all = neg_bers["random"] + neg_bers["same_speaker"]
                neg_p01 = float(np.percentile(neg_ber_all, 1.0)) if neg_ber_all else 0.5
                if deg_p90:
                    worst = max(deg_p90, key=lambda kv: kv[1])
                    strong = min(0.35, max(0.10, worst[1] + 0.03))
                else:
                    strong = DEFAULT_THRESHOLDS["chromaprint_strong_ber"]
                strong = min(strong, max(0.08, neg_p01 - 0.05))
                review = min(0.45, max(strong + 0.08, strong * 1.3))
                summary["suggested"] = {
                    "chromaprint_strong_ber": round(strong, 3),
                    "chromaprint_review_ber": round(review, 3),
                    "basis": f"worst-degradation p90 BER + 0.03, bounded by negative p01 BER ({neg_p01:.3f}) - 0.05; review = strong + 0.08",
                }
            else:
                deg_p10 = []
                for deg, vals in pos_scores[m].items():
                    if len(vals) >= 5:
                        deg_p10.append((deg, float(np.percentile(vals, 10.0))))
                neg_all = neg_scores[m]["random"] + neg_scores[m]["same_speaker"]
                neg_max = max(neg_all) if neg_all else 0.0
                if deg_p10:
                    worst = min(deg_p10, key=lambda kv: kv[1])
                    strong = max(neg_max + 0.10, 0.85 * worst[1])
                else:
                    strong = DEFAULT_THRESHOLDS["bandprint_strong_score"]
                strong = float(min(0.95, max(0.10, strong)))
                review = float(max(0.05, min(strong - 0.01, max(neg_max + 0.05, 0.65 * strong))))
                summary["metric"] = "mean frame cosine over co-active frames at best FFT alignment (0-1, higher = more similar)"
                summary["suggested"] = {
                    "bandprint_strong_score": round(strong, 3),
                    "bandprint_review_score": round(review, 3),
                    "basis": f"max(neg_max + 0.10, 0.85 * worst-degradation p10 score); review = max(neg_max + 0.05, 0.65 * strong); neg_max={neg_max:.3f}",
                }
            methods_out[m] = summary
    finally:
        if args.calib_keep_temp:
            log(f"calibration temp kept at {tmp_root}")
        else:
            shutil.rmtree(tmp_root, ignore_errors=True)

    doc = {
        "schema_version": SCHEMA_CALIBRATION,
        "generated_at": now_utc(),
        "script_version": SCRIPT_VERSION,
        "params": {
            "calib_clips": len(sample),
            "calib_neg_pairs": args.calib_neg_pairs,
            "seed": args.seed,
            "ffmpeg": ffmpeg_ok,
            "encoders": encoders,
            "min_overlap_items": args.min_overlap_items,
            "min_shared_chromaprint": args.min_shared_chromaprint,
            "min_shared_bandprint": args.min_shared_bandprint,
            "min_containment_bandprint": args.min_containment_bandprint,
            "bandprint_min_coverage": args.bandprint_min_coverage,
            "defaults": {k: DEFAULT_THRESHOLDS[k] for k in DEFAULT_THRESHOLDS},
        },
        "methods": methods_out,
        "note": "Simulated positives are ffmpeg-degraded copies of the same clip (mp3/opus/aac, 8 kHz resample, 1 s trim, 20 dB noise). Negatives are random and same-speaker pairs excluding known duplicates (same sha256 or pairs already sharing enough fingerprint tokens). Suggested thresholds are advisory: compare with the quantile tables and spot-check borderline pairs before changing defaults. Use --fingerprint-backend both --calibrate to calibrate chromaprint and bandprint_v1 together. Embedding thresholds are not calibrated here; report.json includes embedding cosine diagnostics on exact/fingerprint-strong pairs.",
        "seconds": round(time.time() - t0, 2),
    }
    atomic_write_json(out_dir / "calibration.json", doc)
    for m, s in methods_out.items():
        log(f"calibration[{m}] suggested: {s['suggested']}")
        for deg, entry in s["positives"].items():
            if m == "chromaprint":
                log(f"  {deg:12s} n={entry['n']:4d} BER p50={entry['ber']['p50']} p95={entry['ber']['p95']} | score p05={entry['p05']}")
            else:
                log(f"  {deg:12s} n={entry['n']:4d} score p05={entry['p05']} p50={entry['p50']} p95={entry['p95']} | shared4 p05={entry['shared_tokens4']['p05']} pass={entry.get('prefilter_shared_pass_rate')}")
        for kind, entry in s["negatives"].items():
            log(f"  negatives[{kind}] n={entry['n']} score p50={entry['p50']} p99={entry['p99']} max={entry['p100']}")
    log(f"calibration done in {doc['seconds']}s -> {out_dir / 'calibration.json'}")


# ---------------------------------------------------------------------------
# Embedding diagnostics for report
# ---------------------------------------------------------------------------


def embedding_diagnostics(
    con: sqlite3.Connection,
    backend: EmbeddingBackend,
    rows_by_id: Dict[str, Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Dict[str, Any]:
    embs = db_load_embs(con, backend.name, backend.model_id)
    if not embs:
        return {}

    def _cos(a: str, b: str) -> Optional[float]:
        ea, eb = embs.get(a), embs.get(b)
        if not ea or not eb or len(ea["data"]) != len(eb["data"]):
            return None
        va, vb = ea["data"], eb["data"]
        return float(np.dot(va, vb) / max(1e-8, float(np.linalg.norm(va) * np.linalg.norm(vb))))

    out: Dict[str, Any] = {"backend": backend.name, "model": backend.model_id, "clips_with_embeddings": len(embs)}
    sha_edges = [e for e in edges if e["method"] == "sha256"]
    sha_cos = [c for e in sha_edges if (c := _cos(e["clip_a"], e["clip_b"])) is not None]
    out["exact_duplicate_pairs"] = {"n": len(sha_cos), **quantiles(sha_cos, (0.05, 0.5, 0.95))}
    fp_strong = [e for e in edges if (not e["method"].startswith("embedding_")) and e["method"] != "sha256" and e["tier"] == "strong"]
    fp_cos = [c for e in fp_strong if (c := _cos(e["clip_a"], e["clip_b"])) is not None]
    out["fingerprint_strong_pairs"] = {"n": len(fp_cos), **quantiles(fp_cos, (0.05, 0.5, 0.95))}
    if not backend.strong_capable:
        out["note"] = "fallback embedding (not a neural speaker model): thresholds are not meaningful for speaker identity; weak edges are never auto-clustered"
    return out


# ---------------------------------------------------------------------------
# Dry run
# ---------------------------------------------------------------------------


def print_dry_run(
    args: argparse.Namespace,
    rows: List[Dict[str, Any]],
    manifest_errors: List[str],
    manifest_warnings: List[str],
    tools: Dict[str, Any],
    fp_methods: List[str],
    fp_warnings: List[str],
    out_dir: Path,
    cache_dir: Path,
    model_dir: Path,
    backend_attempts: Optional[List[Dict[str, str]]] = None,
) -> None:
    print("=" * 78)
    print("DRY RUN -- no audio decoded, no cache/output files written")
    print("=" * 78)
    print(f"manifest            : {args.manifest} ({len(rows)} rows selected, limit={args.limit})")
    print(f"manifest warnings   : {len(manifest_warnings)}; errors: {len(manifest_errors)}")
    for w in (manifest_warnings + manifest_errors)[:5]:
        print(f"  - {w}")
    n_missing = 0
    if not args.skip_file_check:
        n_missing = sum(1 for r in rows if not os.path.isfile(r["path"]))
        print(f"files found locally : {len(rows) - n_missing}/{len(rows)} (missing={n_missing})")
    else:
        print("files found locally : skipped (--skip-file-check)")
    print(f"out_dir             : {out_dir}")
    print(f"cache_dir           : {cache_dir} (SQLite; resume state)")
    print(f"model_dir           : {model_dir}")
    print(f"workers / device    : {args.workers} / {args.device}")
    print(f"fingerprint methods : {fp_methods or ['none']}")
    for w in fp_warnings:
        print(f"  ! {w}")
    print(f"embedding backend   : {args.embedding_backend} (model override: {args.embedding_model or 'default'})")
    print("tools:")
    for k in ("fpcalc", "ffmpeg", "soundfile", "torch", "speechbrain", "pyannote.audio", "librosa", "scipy", "numpy"):
        v = tools.get(k, {})
        extra = ""
        if k == "torch" and v.get("available"):
            extra = f" cuda={v.get('cuda')} device={v.get('device')}"
        print(f"  - {k:15s} available={v.get('available')} version={v.get('version')}{extra}")
    print("thresholds:")
    for k in DEFAULT_THRESHOLDS:
        print(f"  - {k:28s} = {getattr(args, k, DEFAULT_THRESHOLDS[k])}")
    print(f"clustering policy   : strong edges; embeddings={bool(args.cluster_with_embeddings)}; include_review={bool(args.cluster_include_review)}")
    print("sample rows:")
    for r in rows[:3]:
        print(f"  - clip_id={r['clip_id']} speaker={r['speaker']} sha256={(r['sha256'] or '')[:12] or '<to compute>'} path={r['path']}")
    print("runtime estimates for ~140 h (40k clips) on 12 CPU cores / A100:")
    for k, v in ESTIMATES_140H:
        print(f"  - {k:38s}: {v}")
    if args.calibrate:
        print(f"calibration mode    : {args.calib_clips} clips, {args.calib_neg_pairs} random negatives, variants via ffmpeg")
    print("outputs             : pairs.jsonl, clusters.json, membership.jsonl, review_queue.jsonl, report.json"
          + (", calibration.json" if args.calibrate else ""))
    print("=" * 78)


# ---------------------------------------------------------------------------
# Argument parsing + main
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="WP-AUDIO: exact + near-duplicate audio detection (candidate pairs, union-find clusters) for Roman-Urdu ASR dataset build.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    g = p.add_argument_group("input/output")
    g.add_argument("--manifest", required=True, help="JSONL (or JSON array) with clip_id, audio|audio_path|path, speaker, sha256 (sha256 optional)")
    g.add_argument("--out-dir", default="dedup_out", help="output directory for pairs.jsonl, clusters.json, membership.jsonl, review_queue.jsonl, report.json")
    g.add_argument("--cache-dir", default=None, help="SQLite feature cache directory (default: <out-dir>/cache)")
    g.add_argument("--audio-root", default=None, help="prefix for relative audio paths in manifest (default: paths used as-is)")
    g.add_argument("--model-dir", default=None, help="directory for downloaded embedding model weights (default: /content/.cache/audio_dedup_models if /content exists else <out-dir>/models)")
    g.add_argument("--limit", type=int, default=None, help="process only the first N manifest rows (after dedupe of clip_id)")
    g.add_argument("--dry-run", action="store_true", help="validate manifest, resolve tools/thresholds, print plan; write nothing")
    g.add_argument("--skip-file-check", action="store_true", help="dry-run only: do not stat audio files")

    g = p.add_argument_group("execution")
    g.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 1), help="CPU worker processes/threads for fingerprinting")
    g.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto", help="device for embedding models")
    g.add_argument("--force", action="store_true", help="ignore cached fingerprints/embeddings for selected clips")
    g.add_argument("--verify-sha256", action="store_true", help="recompute SHA-256 from file bytes even when manifest provides it")
    g.add_argument("--seed", type=int, default=13, help="random seed for calibration sampling")

    g = p.add_argument_group("methods / tools")
    g.add_argument("--fingerprint-backend", choices=["auto", "chromaprint", "bandprint", "both", "none"], default="auto", help="auto = chromaprint if fpcalc found else bandprint_v1 fallback")
    g.add_argument("--embedding-backend", choices=["auto", "speechbrain", "pyannote", "specstat", "none"], default="auto", help="auto = speechbrain -> pyannote -> specstat fallback")
    g.add_argument("--embedding-model", default=None, help="override HF model id for the selected embedding backend")
    g.add_argument("--fpcalc-bin", default="fpcalc", help="fpcalc executable")
    g.add_argument("--ffmpeg-bin", default="ffmpeg", help="ffmpeg executable (decode fallback, calibration variants)")
    g.add_argument("--fpcalc-length", type=int, default=120, help="max seconds passed to fpcalc -length (0 = omit)")
    g.add_argument("--embedding-batch", type=int, default=16, help="clips per embedding batch")

    g = p.add_argument_group("fingerprint indexing / thresholds")
    g.add_argument("--max-df", type=int, default=200, help="ignore tokens occurring in more than this many clips")
    g.add_argument("--max-df-frac", type=float, default=0.01, help="effective max_df = max(max_df, frac * N_clips)")
    g.add_argument("--max-pairs", type=int, default=5_000_000, help="guard on number of distinct candidate pairs in the index")
    g.add_argument("--min-shared-chromaprint", type=int, default=DEFAULT_THRESHOLDS["min_shared_chromaprint"])
    g.add_argument("--min-containment-chromaprint", type=float, default=DEFAULT_THRESHOLDS["min_containment_chromaprint"])
    g.add_argument("--chromaprint-strong-ber", type=float, default=DEFAULT_THRESHOLDS["chromaprint_strong_ber"], help="BER <= this -> strong near-duplicate")
    g.add_argument("--chromaprint-review-ber", type=float, default=DEFAULT_THRESHOLDS["chromaprint_review_ber"], help="strong < BER <= this -> review queue")
    g.add_argument("--min-overlap-items", type=int, default=DEFAULT_THRESHOLDS["min_overlap_items"], help="min aligned Chromaprint items (~8 items/s)")
    g.add_argument("--min-shared-bandprint", type=int, default=DEFAULT_THRESHOLDS["min_shared_bandprint"], help="bandprint_v1: min shared 4-gram tokens before FFT verification")
    g.add_argument("--min-containment-bandprint", type=float, default=DEFAULT_THRESHOLDS["min_containment_bandprint"], help="bandprint_v1: min token containment before FFT verification")
    g.add_argument("--bandprint-strong-score", type=float, default=DEFAULT_THRESHOLDS["bandprint_strong_score"], help="bandprint_v1 aligned frame-cosine >= this -> strong")
    g.add_argument("--bandprint-review-score", type=float, default=DEFAULT_THRESHOLDS["bandprint_review_score"], help="bandprint_v1 aligned frame-cosine >= this -> review")
    g.add_argument("--bandprint-min-coverage", type=float, default=DEFAULT_THRESHOLDS["bandprint_min_coverage"], help="bandprint_v1: min co-active coverage of the shorter clip at best offset")
    g.add_argument("--kmeans-clips", type=int, default=BP_KMEANS_CLIPS, help="bandprint_v1: clips sampled to train the 256-code codebook (cached in SQLite)")
    g.add_argument("--bandprint-retrain-codebook", action="store_true", help="bandprint_v1: retrain codebook and invalidate cached bandprint tokens")
    g.add_argument("--feature-cache-size", type=int, default=1500, help="bandprint_v1: decoded feature sequences kept in RAM during verification")

    g = p.add_argument_group("embedding thresholds / clustering")
    g.add_argument("--embedding-threshold", type=float, default=DEFAULT_THRESHOLDS["embedding_threshold"], help="cosine similarity >= this -> candidate edge")
    g.add_argument("--embedding-strong", type=float, default=DEFAULT_THRESHOLDS["embedding_strong"], help="cosine >= this + duration match -> strong duplicate candidate (neural backends only)")
    g.add_argument("--embedding-max-dur-diff", type=float, default=DEFAULT_THRESHOLDS["embedding_max_dur_diff"], help="max relative duration difference for same-recording embedding candidates")
    g.add_argument("--embedding-topk", type=int, default=DEFAULT_THRESHOLDS["embedding_topk"], help="top-k speaker-similarity neighbours kept per clip")
    g.add_argument("--cluster-with-embeddings", action="store_true", help="also union strong same-duration embedding duplicate candidates (neural backends)")
    g.add_argument("--cluster-include-review", action="store_true", help="also union review-tier fingerprint edges (and review embedding dup candidates if --cluster-with-embeddings)")

    g = p.add_argument_group("calibration")
    g.add_argument("--calibrate", action="store_true", help="run simulated-degradation threshold calibration and write calibration.json, then exit")
    g.add_argument("--calib-clips", type=int, default=100, help="number of clips sampled for calibration")
    g.add_argument("--calib-neg-pairs", type=int, default=1000, help="number of random negative pairs sampled")
    g.add_argument("--calib-keep-temp", action="store_true", help="keep temporary degraded variant files")
    return p


def default_model_dir(out_dir: Path) -> Path:
    if os.path.isdir("/content"):
        return Path("/content/.cache/audio_dedup_models")
    return out_dir / "models"


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    t_start = time.time()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        print(f"ERROR: manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir)
    cache_dir = Path(args.cache_dir) if args.cache_dir else out_dir / "cache"
    model_dir = Path(args.model_dir) if args.model_dir else default_model_dir(out_dir)

    rows, m_errors, m_warnings = load_manifest(manifest_path)
    if args.limit is not None:
        if args.limit < 0:
            print("ERROR: --limit must be >= 0", file=sys.stderr)
            return 2
        rows = rows[: args.limit]
    resolve_audio_paths(rows, args.audio_root)
    if not rows:
        print("ERROR: manifest has no usable rows", file=sys.stderr)
        for e in (m_errors + m_warnings)[:10]:
            print(f"  - {e}", file=sys.stderr)
        return 2

    tools = tool_versions(args.fpcalc_bin, args.ffmpeg_bin)
    fp_methods, fp_warnings = resolve_fp_methods(args.fingerprint_backend, bool(tools["fpcalc"]["available"]))
    if args.fingerprint_backend == "none":
        fp_warnings.append("fingerprint backend disabled: only sha256 (and embeddings if enabled) will be used")

    if args.dry_run:
        print_dry_run(args, rows, m_errors, m_warnings, tools, fp_methods, fp_warnings, out_dir, cache_dir, model_dir)
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    con = open_db(cache_dir / "state.sqlite")
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", ("script_version", SCRIPT_VERSION))
    con.commit()

    report: Dict[str, Any] = {
        "schema_version": SCHEMA_REPORT,
        "generated_at": now_utc(),
        "script_version": SCRIPT_VERSION,
        "manifest": {
            "path": str(manifest_path),
            "rows_total": len(rows),
            "limit": args.limit,
            "parse_errors": m_errors[:50],
            "parse_warnings": m_warnings[:50],
        },
        "params": {k: v for k, v in sorted(vars(args).items()) if k not in ("manifest",)},
        "tools": tools,
        "fingerprint_methods": fp_methods,
        "stages": {},
        "errors": [],
        "warnings": list(fp_warnings) + list(m_warnings[:50]) + list(m_errors[:50]),
    }
    if args.calibrate:
        for r in rows:
            r.setdefault("file_status", "ok" if os.path.isfile(r["path"]) else "missing")
            if r["file_status"] == "ok" and not r.get("sha256"):
                r["sha256"] = sha256_file(r["path"])
        try:
            run_calibration(args, rows, out_dir, con, tools, fp_methods, report)
        finally:
            con.close()
        return 0

    # ---- full pipeline -----------------------------------------------------
    log(f"manifest: {len(rows)} clips selected (limit={args.limit}); fingerprint={fp_methods}; embedding={args.embedding_backend}")
    hash_missing_stage(con, rows, args, report)

    # embedding backend resolution (before heavy work so report records it)
    device = resolve_device(args.device)
    backend, backend_attempts = load_embedding_backend_with_fallback(
        args.embedding_backend, args.embedding_model, device, model_dir, args.ffmpeg_bin
    )
    report["embedding_backend_attempts"] = backend_attempts
    if backend is None and args.embedding_backend != "none":
        report["warnings"].append("no embedding backend available; continuing with fingerprint methods only")
        log("WARNING: no embedding backend available; continuing without embeddings")

    compute_fingerprints(con, rows, fp_methods, args, report)

    # embeddings (if any)
    if backend is not None:
        compute_embeddings(con, rows, backend, args, report)

    # ---- pair generation ---------------------------------------------------
    rows_by_id = {r["clip_id"]: r for r in rows}
    selected_ids = [r["clip_id"] for r in rows]
    edges: List[Dict[str, Any]] = []
    edges.extend(exact_pairs(rows))

    for m in fp_methods:
        if m == "chromaprint":
            fps = db_load_fps(con, "chromaprint", FP_VERSION)
            edges.extend(chromaprint_pairs(rows_by_id, selected_ids, fps, args, report))
        elif m == "bandprint":
            loaded_cb = bandprint_codebook_load(con)
            if loaded_cb is None:
                report["warnings"].append("bandprint_v1 skipped: codebook missing")
            else:
                fps = db_load_fps(con, "bandprint", loaded_cb[1])
                edges.extend(bandprint_pairs(rows_by_id, selected_ids, fps, args, report))

    if backend is not None:
        embs = db_load_embs(con, backend.name, backend.model_id)
        edges.extend(embedding_pairs(rows_by_id, selected_ids, embs, backend, args, report))

    edges = dedupe_edges(edges)

    # ---- outputs -----------------------------------------------------------
    pairs_doc_rows = edges
    atomic_write_jsonl(out_dir / "pairs.jsonl", pairs_doc_rows)

    clusters_doc, member_to_cid, review_queue = build_clusters(
        edges, rows, include_review=bool(args.cluster_include_review), with_embeddings=bool(args.cluster_with_embeddings)
    )
    atomic_write_json(out_dir / "clusters.json", clusters_doc)
    membership_rows = []
    clusters_by_id = {c["cluster_id"]: c for c in clusters_doc["clusters"]}
    for r in rows:
        cid = member_to_cid.get(r["clip_id"])
        cl = clusters_by_id.get(cid) if cid else None
        membership_rows.append({
            "schema_version": SCHEMA_MEMBERSHIP,
            "clip_id": r["clip_id"],
            "audio_cluster_id": cid,
            "audio_cluster_size": cl["size"] if cl else 1,
            "has_review_edge": bool(cl["has_review_edge"]) if cl else False,
            "methods": cl["methods"] if cl else [],
            "max_score": cl["max_score"] if cl else None,
        })
    atomic_write_jsonl(out_dir / "membership.jsonl", membership_rows)
    atomic_write_jsonl(out_dir / "review_queue.jsonl", review_queue)

    # ---- report ------------------------------------------------------------
    by_method: Dict[str, Dict[str, int]] = {}
    for e in edges:
        bm = by_method.setdefault(e["method"], {"total": 0, "strong": 0, "review": 0, "weak": 0})
        bm["total"] += 1
        bm[e["tier"]] = bm.get(e["tier"], 0) + 1
    report["pairs"] = {
        "total": len(edges),
        "by_method": by_method,
        "by_tier": {t: sum(1 for e in edges if e["tier"] == t) for t in ("strong", "review", "weak")},
        "by_role": {r: sum(1 for e in edges if e["role"] == r) for r in sorted({e["role"] for e in edges})},
        "review_queue": len(review_queue),
        "review_edges_connecting_distinct_strong_clusters": sum(1 for r in review_queue if r["connects_distinct_strong_clusters"]),
    }
    report["clusters"] = dict(clusters_doc["counts"])
    report["top_clusters"] = [
        {"cluster_id": c["cluster_id"], "size": c["size"], "methods": c["methods"], "max_score": c["max_score"],
         "has_review_edge": c["has_review_edge"], "speakers": len(c["speakers"]), "sources": c["sources"]}
        for c in clusters_doc["clusters"][:15]
    ]
    if backend is not None:
        report["embedding_diagnostics"] = embedding_diagnostics(con, backend, rows_by_id, edges)
    report["outputs"] = {
        "pairs": str(out_dir / "pairs.jsonl"),
        "clusters": str(out_dir / "clusters.json"),
        "membership": str(out_dir / "membership.jsonl"),
        "review_queue": str(out_dir / "review_queue.jsonl"),
        "report": str(out_dir / "report.json"),
        "cache": str(cache_dir / "state.sqlite"),
    }
    report["errors"] = report["errors"][:200]
    report["runtime_sec"] = round(time.time() - t_start, 2)
    report["generated_at"] = now_utc()
    atomic_write_json(out_dir / "report.json", report)
    con.close()

    log("=" * 70)
    log(f"DONE in {report['runtime_sec']}s | pairs={len(edges)} ({report['pairs']['by_tier']}) | "
        f"clusters={clusters_doc['counts']['clusters']} covering {clusters_doc['counts']['clips_in_clusters']} clips | "
        f"review_queue={len(review_queue)}")
    log(f"outputs: {out_dir}")
    log("candidate pairs only -- nothing was deleted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
