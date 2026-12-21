"""Smoke test for the clean-evaluation scripts (run: python scripts/clean_eval/smoke_test.py)."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from norm_v1_0 import normalize_eval, normalize_raw  # noqa: E402
from final_metrics import is_degenerate_output, score_predictions  # noqa: E402


def test_normalizer():
    assert normalize_raw("baby it s not just about me") == "baby it's not just about me"
    assert normalize_eval("baby it's not just about me") == "baby its not just about me"
    assert normalize_eval("yeh bohot acha hai") == "ye bohat acha hai"
    assert normalize_eval("pachees hazaar logon ne") == "25000 logon ne"
    assert normalize_eval("100% rely") == "100 percent rely"


def test_degeneration_detector():
    assert is_degenerate_output("chalo " * 12)
    assert is_degenerate_output("nahi nahi nahi nahi nahi nahi nahi nahi")
    assert is_degenerate_output("karo karo karo karo karo karo karo karo karo karo")
    assert not is_degenerate_output("yaar dost kal aisa hai ke matlab mujhe na tumne bohat saare kaam kiye")
    assert not is_degenerate_output("")


def test_repair_scoring_schema():
    rows = [
        {
            "audio": "a.wav", "reference": "yaar dost kal aisa hai", "speaker": "s1", "duration_s": 4.0,
            "hypothesis": "yaar dost kal aisa hai", "seconds": 0.2, "source": "US-CS", "category": "DRAMA",
        },
        {
            "audio": "b.wav", "reference": "fans ko thanks", "speaker": "s2", "duration_s": 2.0,
            "hypothesis": "oho " + "ho " * 20, "hypothesis_repaired": "oho ho ho", "repaired": True,
            "seconds": 0.2, "source": "US-CS", "category": "FILM",
        },
    ]
    s = score_predictions(rows, "smoke", "urduSpeech")
    assert s["decoding"] == "unguarded_greedy_primary"
    assert s["schema_version"] == "official-v1.1"
    assert s["degenerate_clips"] == 1
    assert "repaired" in s and s["repaired"]["decoding"] == "reference_free_repair_secondary"
    assert s["repaired"]["wer"] < s["wer"]
    assert s["repaired"]["changed_clips"] == 1


def test_paired_significance():
    tmp = tempfile.mkdtemp(prefix="smoke_sig_")
    a = os.path.join(tmp, "a.jsonl")
    b = os.path.join(tmp, "b.jsonl")
    with open(a, "w", encoding="utf-8") as fa, open(b, "w", encoding="utf-8") as fb:
        for i in range(8):
            ref = f"yaar dost ye clip number {i} hai aur sab theek hai"
            good = ref
            bad = "galat jawab " * 3
            fa.write(json.dumps({"audio": f"{i}.wav", "reference": ref, "hypothesis": good if i < 7 else bad,
                                 "speaker": f"s{i % 4}"}) + "\n")
            fb.write(json.dumps({"audio": f"{i}.wav", "reference": ref, "hypothesis": good,
                                 "speaker": f"s{i % 4}"}) + "\n")
    out = os.path.join(tmp, "sig.json")
    proc = subprocess.run(
        [sys.executable, os.path.join(HERE, "paired_significance.py"), "--a", a, "--b", b,
         "--n-boot", "500", "--n-perm", "500", "--out", out],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    r = json.load(open(out, encoding="utf-8"))
    assert r["n_clips"] == 8 and r["n_speakers"] == 4
    assert 0.0 < r["p_value_permutation_two_sided"] <= 1.0
    assert r["ci_excludes_zero"] == (r["delta_ci95_speaker_cluster"][0] > 0 or r["delta_ci95_speaker_cluster"][1] < 0)
    assert r["delta_wer_a_minus_b"] > 0


def main():
    test_normalizer()
    test_degeneration_detector()
    test_repair_scoring_schema()
    test_paired_significance()
    print("SMOKE_TEST_OK")


if __name__ == "__main__":
    main()
