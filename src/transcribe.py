"""Transcribe an audio file with a fine-tuned Roman Urdu Whisper adapter.

Example:
    python src/transcribe.py \
        --adapter runs/whisper-turbo-roman-urdu \
        --audio voice-note.wav
"""

import argparse

import librosa
import numpy as np
import torch
from peft import PeftModel
from transformers import WhisperForConditionalGeneration, WhisperProcessor

MODEL_ID = "openai/whisper-large-v3-turbo"


def chunk_audio(audio: np.ndarray, sample_rate: int, max_seconds: int = 30):
    if len(audio) <= max_seconds * sample_rate:
        return [audio]
    step = max_seconds * sample_rate
    return [audio[i : i + step] for i in range(0, len(audio), step)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL_ID)
    parser.add_argument("--adapter", required=True)
    parser.add_argument("--audio", required=True)
    parser.add_argument("--language", default="ur")
    parser.add_argument("--task", default="transcribe")
    parser.add_argument("--max-seconds", type=int, default=30)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    bf16 = device == "cuda" and torch.cuda.is_bf16_supported()
    dtype = torch.bfloat16 if bf16 else (torch.float16 if device == "cuda" else torch.float32)

    processor = WhisperProcessor.from_pretrained(
        args.model, language=args.language, task=args.task
    )
    processor.tokenizer.set_prefix_tokens(language=args.language, task=args.task)

    base = WhisperForConditionalGeneration.from_pretrained(
        args.model, torch_dtype=dtype
    ).to(device)
    model = PeftModel.from_pretrained(base, args.adapter).to(device)
    model.eval()

    audio, sample_rate = librosa.load(args.audio, sr=16000, mono=True)
    pieces = []
    for chunk in chunk_audio(audio, sample_rate, args.max_seconds):
        features = processor.feature_extractor(
            chunk, sampling_rate=sample_rate, return_tensors="pt"
        ).input_features.to(device, dtype=dtype)
        with torch.no_grad():
            generated = model.generate(
                features,
                language=args.language,
                task=args.task,
                max_new_tokens=225,
            )
        pieces.append(
            processor.tokenizer.batch_decode(generated, skip_special_tokens=True)[0].strip()
        )

    text = " ".join(piece for piece in pieces if piece)
    print(text)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")


if __name__ == "__main__":
    main()
