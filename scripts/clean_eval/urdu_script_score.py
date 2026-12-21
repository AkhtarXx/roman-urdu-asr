"""Score Urdu-script ASR hypotheses against the Urdu-script source_text (raw Urdu-script track).

Input JSONL rows need `audio`, `reference` (Roman, unused here), `hypothesis` or `urdu_hypothesis`.
The reference Urdu text is loaded from /content/clean/whisper_{val,test}.jsonl by audio path.
"""
import argparse
import json
import re
import unicodedata

import jiwer

DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED]")
PUNCT = re.compile(r"[^\w\s\u0600-\u06FF]", re.UNICODE)
ARABIC_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def norm_urdu(text):
    t = unicodedata.normalize("NFC", text or "")
    t = DIACRITICS.sub("", t)
    t = t.replace("ي", "ی").replace("ك", "ک").replace("أ", "ا").replace("إ", "ا")
    t = t.replace("ؤ", "و").replace("ئ", "ی").replace("ۓ", "ے").replace("ۂ", "ہ").replace("ۀ", "ہ").replace("ة", "ہ")
    t = t.translate(ARABIC_DIGITS)
    t = PUNCT.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--hyp-key", default="urdu_hypothesis")
    ap.add_argument("--out", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--test", default="")
    args = ap.parse_args()
    refs_by_audio = {}
    with open(args.manifest, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                refs_by_audio[r["audio"]] = r.get("source_text", "")
    rows = []
    with open(args.pred, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    refs, hyps = [], []
    for r in rows:
        ref = refs_by_audio.get(r.get("audio"), "")
        hyp = r.get(args.hyp_key) or r.get("hypothesis", "")
        refs.append(norm_urdu(ref) or "خالی")
        hyps.append(norm_urdu(hyp))
    summary = {
        "model": args.model,
        "test": args.test,
        "track": "urdu_script_raw",
        "samples": len(rows),
        "normalizer": "urdu_basic_nfc_diacritics_punct",
        "wer": round(float(jiwer.wer(refs, hyps)), 4),
        "cer": round(float(jiwer.cer(refs, hyps)), 4),
        "arabic_letter_ratio": round(
            sum(1 for h in hyps for c in h if "\u0600" <= c <= "\u06FF")
            / max(1, sum(1 for h in hyps for c in h if c.isalpha())), 4),
    }
    text = json.dumps(summary, indent=2, ensure_ascii=False)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("saved", args.out)


if __name__ == "__main__":
    main()
