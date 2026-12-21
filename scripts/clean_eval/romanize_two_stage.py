"""Two-stage baseline stage 2: romanize Urdu-script ASR hypotheses with a Qwen3.5 romanizer.

Run under /content/roman_env/bin/python (transformers 5.24.1). Reads the stage-1 JSONL
with `urdu_hypothesis` and writes the same rows with `hypothesis` added.
"""
import argparse
import json
import re

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

PROMPT = (
    "Write this Urdu text in Roman Urdu (Urdu in Latin letters, the way Pakistanis type it). "
    "Reply with the Roman Urdu only.\n\n{}"
)


def normalize(text):
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def build_prompt(tokenizer, source):
    messages = [{"role": "user", "content": PROMPT.format(source)}]
    try:
        return tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
    except TypeError:
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="/content/romanizer-lora-merged")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--max-length", type=int, default=768)
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.bfloat16, device_map="auto"
    ).eval()
    print("romanizer loaded", args.model, flush=True)

    rows = []
    with open(args.input, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    print("rows", len(rows), flush=True)

    with open(args.output, "w", encoding="utf-8") as out:
        for start in range(0, len(rows), args.batch_size):
            batch = rows[start : start + args.batch_size]
            prompts = [build_prompt(tokenizer, row.get("urdu_hypothesis", "")) for row in batch]
            inputs = tokenizer(
                prompts,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=args.max_length,
            ).to(model.device)
            with torch.inference_mode():
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=args.max_new_tokens,
                    do_sample=False,
                    no_repeat_ngram_size=4,
                )
            new_tokens = outputs[:, inputs.input_ids.shape[1] :]
            hyps = tokenizer.batch_decode(new_tokens, skip_special_tokens=True)
            for row, hyp in zip(batch, hyps):
                row["hypothesis"] = normalize(hyp)
                row["roman_raw"] = hyp.strip()
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            if (start // args.batch_size) % 10 == 0:
                print(start, "/", len(rows), flush=True)
    print("done", len(rows), flush=True)


if __name__ == "__main__":
    main()
