"""Build a cleaned, deduplicated, <=28s Roman-Urdu dataset from Azizkhan + UrduSpeech US-CS."""
import json
import os
import re
from collections import Counter, defaultdict

from datasets import load_dataset

OUT = "/content/clean"
os.makedirs(OUT, exist_ok=True)
MAX_SECONDS = 28.0

ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")

JOIN_MAP = {
    "it s": "its", "i m": "im", "don t": "dont", "ma am": "maam", "let s": "lets",
    "that s": "thats", "you re": "youre", "you ve": "youve", "they re": "theyre",
    "i ve": "ive", "you ll": "youll", "he s": "hes", "she s": "shes",
    "what s": "whats", "there s": "theres", "here s": "heres", "who s": "whos",
    "isn t": "isnt", "aren t": "arent", "wasn t": "wasnt", "weren t": "werent",
    "doesn t": "doesnt", "didn t": "didnt", "couldn t": "couldnt",
    "wouldn t": "wouldnt", "shouldn t": "shouldnt", "can t": "cant", "won t": "wont",
    "haven t": "havent", "hasn t": "hasnt", "hadn t": "hadnt", "mustn t": "mustnt",
    "needn t": "neednt", "mightn t": "mightnt", "i d": "id", "you d": "youd",
}


def clean_text(text):
    text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("'", "")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    for phrase, joined in JOIN_MAP.items():
        text = re.sub(r"\b" + re.escape(phrase) + r"\b", joined, text)
    return re.sub(r"\s+", " ", text).strip()


def norm_speaker(value):
    if "/" in value:
        category, speaker = value.split("/", 1)
    else:
        category, speaker = "", value
    category = category.replace("_", "").upper()
    speaker = re.sub(r"SPEAKER_0*(\d+)", r"SPEAKER_\1", speaker.upper())
    return f"{category}/{speaker}" if category else speaker


def degenerate_reason(text, source_text):
    words = text.split()
    if len(words) < 2:
        return "short"
    if len(words) >= 200:
        return "long_200"
    run = 1
    for i in range(1, len(words)):
        if words[i] == words[i - 1]:
            run += 1
            if run >= 8:
                return "repeat_word"
        else:
            run = 1
    for n in (2, 3):
        for i in range(0, len(words) - n * 5 + 1):
            phrase = words[i : i + n]
            count = 0
            j = i
            while j + n <= len(words) and words[j : j + n] == phrase:
                count += 1
                j += n
            if count >= 5:
                return "repeat_phrase"
    nums = [int(w) for w in words if w.isdigit()]
    consec = 1
    for i in range(1, len(nums)):
        if nums[i] == nums[i - 1] + 1:
            consec += 1
            if consec >= 8:
                return "numeric_loop"
        else:
            consec = 1
    src_words = len(source_text.split())
    if src_words > 0:
        ratio = len(words) / src_words
        if ratio < 0.4 or ratio > 1.8:
            return f"ratio_{ratio:.2f}"
    return ""


def ngrams(text, n=13):
    words = text.split()
    return set(tuple(words[i : i + n]) for i in range(max(0, len(words) - n + 1)))


def load_azizkhan():
    ds = load_dataset("Azizkhan22/roman-urdu-cs-asr")
    out = {"train": [], "validation": []}
    for split in ("train", "validation"):
        folder = "train" if split == "train" else "validation"
        for item in ds[split]:
            clip_id = item["clip_id"]
            safe = clip_id.replace("/", "_")
            audio = f"/content/azizkhan_wavs/{folder}/{safe}.wav"
            if not os.path.exists(audio):
                continue
            out[split].append(
                {
                    "audio": audio,
                    "raw_text": item["text"],
                    "source_text": item["source_text"],
                    "speaker": norm_speaker(item["speaker"]),
                    "category": item["category"],
                    "duration_s": float(item["duration_s"]),
                    "clip": clip_id,
                    "source": "azizkhan",
                }
            )
    return out


def clean_rows(rows, label, stats):
    kept = []
    for row in rows:
        if row["duration_s"] > MAX_SECONDS:
            stats[label]["drop_long"] += 1
            continue
        raw = row.get("roman_raw") or row.get("raw_text", "")
        if ARABIC.search(raw) or DEVANAGARI.search(raw):
            stats[label]["drop_mixed_script"] += 1
            continue
        text = clean_text(row.get("raw_text") or row.get("text_roman") or "")
        if ARABIC.search(text) or DEVANAGARI.search(text):
            stats[label]["drop_mixed_script"] += 1
            continue
        reason = degenerate_reason(text, row.get("source_text", ""))
        if reason:
            stats[label]["drop_" + reason.split("_")[0]] += 1
            continue
        row = dict(row)
        row["text"] = text
        row["speaker"] = norm_speaker(row["speaker"])
        kept.append(row)
    return kept


def main():
    stats = defaultdict(Counter)
    az = load_azizkhan()
    us = []
    with open("/content/urduSpeech_roman.jsonl", encoding="utf-8") as handle:
        for line in handle:
            us.append(json.loads(line))

    us_train = [r for r in us if r["split"] == "train"]
    us_test = [r for r in us if r["split"] == "test"]
    print("raw: az train", len(az["train"]), "az val", len(az["validation"]), "us train", len(us_train), "us test", len(us_test))

    az_train = clean_rows(az["train"], "az_train", stats)
    az_val = clean_rows(az["validation"], "az_val", stats)
    us_train_c = clean_rows(us_train, "us_train", stats)
    us_test_c = clean_rows(us_test, "us_test", stats)
    for name in ("az_train", "az_val", "us_train", "us_test"):
        print(name, "kept", {"az_train": len(az_train), "az_val": len(az_val), "us_train": len(us_train_c), "us_test": len(us_test_c)}[name], "drops", dict(stats[name]))

    az_train_speakers = set(r["speaker"] for r in az_train)
    az_val_speakers = set(r["speaker"] for r in az_val)
    train_texts = set(r["text"] for r in az_train) | set(r["text"] for r in us_train_c)
    print("train unique texts", len(train_texts))

    grams = set()
    for text in train_texts:
        grams |= ngrams(text)
    print("train 13-grams", len(grams))

    def overlap(text):
        words = text.split()
        for i in range(max(0, len(words) - 12)):
            if tuple(words[i : i + 13]) in grams:
                return True
        return False

    # US-CS test: speaker-disjoint (normalized), exact-text and 13-gram clean.
    test_clean = []
    test_stats = Counter()
    for row in us_test_c:
        if row["speaker"] in az_train_speakers or row["speaker"] in az_val_speakers:
            test_stats["drop_speaker"] += 1
            continue
        if row["text"] in train_texts:
            test_stats["drop_exact_text"] += 1
            continue
        if overlap(row["text"]):
            test_stats["drop_13gram"] += 1
            continue
        test_clean.append(row)
    print("clean US test", len(test_clean), "hours", round(sum(r["duration_s"] for r in test_clean) / 3600, 2), "speakers", len(set(r["speaker"] for r in test_clean)), "drops", dict(test_stats))

    # Azizkhan validation: report overlap stats with US train; keep full cleaned val as validation.
    val_overlap = sum(1 for r in az_val if overlap(r["text"]))
    val_exact = sum(1 for r in az_val if r["text"] in train_texts)
    val_clean = [r for r in az_val if r["text"] not in train_texts and not overlap(r["text"])]
    print("az val", len(az_val), "overlap13", val_overlap, "exact", val_exact, "clean subset", len(val_clean))

    # Training: Azizkhan 2x + clean US train.
    train_rows = []
    for r in az_train:
        train_rows.append({**r, "split": "train"})
        train_rows.append({**r, "split": "train"})
    for r in us_train_c:
        train_rows.append({**r, "split": "train"})
    print("final train rows", len(train_rows), "hours", round(sum(r["duration_s"] for r in train_rows) / 3600, 2))

    def write_jsonl(path, rows):
        with open(path, "w", encoding="utf-8") as out:
            for r in rows:
                out.write(json.dumps(r, ensure_ascii=False) + "\n")

    write_jsonl(f"{OUT}/train.jsonl", train_rows)
    write_jsonl(f"{OUT}/val_azizkhan.jsonl", [{**r, "split": "val"} for r in az_val])
    write_jsonl(f"{OUT}/val_azizkhan_clean.jsonl", [{**r, "split": "val"} for r in val_clean])
    write_jsonl(f"{OUT}/test_urduSpeech.jsonl", [{**r, "split": "test"} for r in test_clean])

    # Qwen / Whisper variants.
    with open(f"{OUT}/qwen_train.jsonl", "w", encoding="utf-8") as out:
        for r in train_rows:
            out.write(json.dumps({"audio": r["audio"], "text": "language Roman urdu<asr_text>" + r["text"]}, ensure_ascii=False) + "\n")
    with open(f"{OUT}/qwen_val.jsonl", "w", encoding="utf-8") as out:
        for r in az_val:
            out.write(json.dumps({"audio": r["audio"], "text": "language Roman urdu<asr_text>" + r["text"]}, ensure_ascii=False) + "\n")
    write_jsonl(f"{OUT}/whisper_train.jsonl", train_rows)
    write_jsonl(f"{OUT}/whisper_val.jsonl", [{**r, "split": "val"} for r in az_val])
    write_jsonl(f"{OUT}/whisper_test.jsonl", [{**r, "split": "test"} for r in test_clean])

    summary = {
        "train_rows": len(train_rows),
        "train_hours": round(sum(r["duration_s"] for r in train_rows) / 3600, 2),
        "train_azizkhan_rows": 2 * len(az_train),
        "train_us_rows": len(us_train_c),
        "val_rows": len(az_val),
        "val_clean_rows": len(val_clean),
        "test_rows": len(test_clean),
        "test_hours": round(sum(r["duration_s"] for r in test_clean) / 3600, 2),
        "test_speakers": len(set(r["speaker"] for r in test_clean)),
        "test_words": sum(len(r["text"].split()) for r in test_clean),
        "test_drops": dict(test_stats),
        "val_overlap13": val_overlap,
        "val_exact": val_exact,
        "clean_stats": {k: dict(v) for k, v in stats.items()},
    }
    with open(f"{OUT}/stats.json", "w", encoding="utf-8") as out:
        json.dump(summary, out, indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
