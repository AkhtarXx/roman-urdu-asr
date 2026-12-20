"""Fine-tune Whisper large-v3-turbo for Roman Urdu ASR with LoRA.

Example:
    python src/train.py \
        --output-dir runs/whisper-turbo-roman-urdu \
        --epochs 2 \
        --batch-size 4 \
        --grad-accum 4
"""

import argparse
import re

import jiwer
import torch
from datasets import Audio, load_dataset
from peft import LoraConfig, get_peft_model
from transformers import (
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    WhisperForConditionalGeneration,
    WhisperProcessor,
)

MODEL_ID = "openai/whisper-large-v3-turbo"
DATASET_ID = "Azizkhan22/roman-urdu-cs-asr"


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class DataCollatorSpeechSeq2SeqWithPadding:
    """Pad audio features and labels, and cast features to the model dtype."""

    def __init__(self, processor, dtype):
        self.processor = processor
        self.dtype = dtype

    def __call__(self, features):
        input_features = [{"input_features": f["input_features"]} for f in features]
        batch = self.processor.feature_extractor.pad(
            input_features, return_tensors="pt"
        )
        batch["input_features"] = batch["input_features"].to(self.dtype)

        label_features = [{"input_ids": f["labels"]} for f in features]
        labels_batch = self.processor.tokenizer.pad(
            label_features, return_tensors="pt"
        )
        labels = labels_batch["input_ids"].masked_fill(
            labels_batch.attention_mask.ne(1), -100
        )
        if (labels[:, 0] == self.processor.tokenizer.bos_token_id).all().cpu().item():
            labels = labels[:, 1:]
        batch["labels"] = labels
        return batch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL_ID)
    parser.add_argument("--dataset", default=DATASET_ID)
    parser.add_argument("--language", default="ur")
    parser.add_argument("--task", default="transcribe")
    parser.add_argument("--output-dir", default="runs/whisper-turbo-roman-urdu")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--eval-batch-size", type=int, default=4)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--warmup-steps", type=int, default=200)
    parser.add_argument("--lora-r", type=int, default=32)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--eval-steps", type=int, default=100)
    parser.add_argument("--save-steps", type=int, default=100)
    parser.add_argument("--logging-steps", type=int, default=25)
    parser.add_argument("--gradient-checkpointing", action="store_true")
    parser.add_argument("--max-steps", type=int, default=-1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume-from-checkpoint", default=None)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    bf16 = device == "cuda" and torch.cuda.is_bf16_supported()
    fp16 = device == "cuda" and not bf16
    dtype = torch.bfloat16 if bf16 else (torch.float16 if fp16 else torch.float32)
    print(f"device={device} bf16={bf16} fp16={fp16} dtype={dtype}")

    processor = WhisperProcessor.from_pretrained(
        args.model, language=args.language, task=args.task
    )
    processor.tokenizer.set_prefix_tokens(language=args.language, task=args.task)

    model = WhisperForConditionalGeneration.from_pretrained(
        args.model, torch_dtype=dtype
    )
    model.config.use_cache = False
    model.generation_config.language = args.language
    model.generation_config.task = args.task
    try:
        model.generation_config.forced_decoder_ids = processor.get_decoder_prompt_ids(
            language=args.language, task=args.task
        )
    except Exception as exc:
        print(f"warning: could not set forced_decoder_ids: {exc}")

    if args.gradient_checkpointing:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()

    model = get_peft_model(
        model,
        LoraConfig(
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            target_modules=["q_proj", "v_proj"],
            lora_dropout=args.lora_dropout,
            bias="none",
        ),
    )
    model.print_trainable_parameters()

    print(f"loading {args.dataset}")
    ds = load_dataset(args.dataset)
    ds = ds.cast_column("audio", Audio(sampling_rate=16000))

    def prepare(batch):
        audio = batch["audio"]
        batch["input_features"] = processor.feature_extractor(
            audio["array"], sampling_rate=audio["sampling_rate"]
        ).input_features[0]
        batch["labels"] = processor.tokenizer(batch["text"]).input_ids
        return batch

    ds = ds.map(
        prepare,
        remove_columns=ds["train"].column_names,
        writer_batch_size=100,
        desc="Extracting log-mel features",
    )
    print(ds)

    def compute_metrics(pred):
        pred_ids = pred.predictions
        if isinstance(pred_ids, tuple):
            pred_ids = pred_ids[0]
        label_ids = pred.label_ids.copy()
        label_ids[label_ids == -100] = processor.tokenizer.pad_token_id
        pred_str = processor.tokenizer.batch_decode(pred_ids, skip_special_tokens=True)
        label_str = processor.tokenizer.batch_decode(label_ids, skip_special_tokens=True)
        refs = [normalize(x) for x in label_str]
        hyps = [normalize(x) for x in pred_str]
        latin = sum(sum(c.isascii() and c.isalpha() for c in x) for x in pred_str)
        total = sum(sum(c.isalnum() for c in x) for x in pred_str)
        return {
            "wer": jiwer.wer(refs, hyps),
            "cer": jiwer.cer(refs, hyps),
            "latin_ratio": latin / max(1, total),
        }

    training_args = Seq2SeqTrainingArguments(
        output_dir=args.output_dir,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.eval_batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.learning_rate,
        warmup_steps=args.warmup_steps,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        gradient_checkpointing=args.gradient_checkpointing,
        fp16=fp16,
        bf16=bf16,
        eval_strategy="steps",
        eval_steps=args.eval_steps,
        save_steps=args.save_steps,
        save_total_limit=2,
        predict_with_generate=True,
        generation_max_length=225,
        logging_steps=args.logging_steps,
        report_to="none",
        load_best_model_at_end=True,
        metric_for_best_model="wer",
        greater_is_better=False,
        remove_unused_columns=False,
        dataloader_num_workers=0,
        seed=args.seed,
    )

    trainer_kwargs = dict(
        model=model,
        args=training_args,
        train_dataset=ds["train"],
        eval_dataset=ds["validation"],
        data_collator=DataCollatorSpeechSeq2SeqWithPadding(processor, dtype),
        compute_metrics=compute_metrics,
    )
    try:
        trainer = Seq2SeqTrainer(processing_class=processor, **trainer_kwargs)
    except TypeError:
        trainer = Seq2SeqTrainer(tokenizer=processor, **trainer_kwargs)

    trainer.train(resume_from_checkpoint=args.resume_from_checkpoint)
    trainer.save_model(args.output_dir)
    processor.save_pretrained(args.output_dir)
    print(f"saved adapter + processor to {args.output_dir}")


if __name__ == "__main__":
    main()
