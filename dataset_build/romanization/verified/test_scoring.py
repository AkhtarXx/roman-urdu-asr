#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit + integration tests for WP-VER scoring.py (CPU only, no downloads).

Run:  python test_scoring.py            (from this folder or anywhere)
      python -m unittest -v test_scoring
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scoring as S  # noqa: E402

CFG = {"model_manifest": None, "family_weights": {}}


def mk_cand(model, family, text, **kw):
    c = {"model": model, "family": family, "text": text, "temperature": 0.0, "seed": 0,
         "model_revision": "rev-test", "prompt_id": "p1", "prompt_sha256": "a" * 64}
    c.update(kw)
    return c


def five(texts, families=("qwen3.5", "qwen3.5", "mistral", "gemma3", "gpt-oss")):
    models = ["Qwen/Qwen3.5-9B", "zaltahir/qwen3.5-0.8b-urdu-romanizer",
              "mistralai/Mistral-Nemo-Instruct-2407", "google/gemma-3-12b-it", "openai/gpt-oss-20b"]
    return [mk_cand(m, f, t) for m, f, t in zip(models, families, texts)]


class TestNormalisation(unittest.TestCase):
    def test_surface(self):
        self.assertEqual(S.normalize_surface("I’m fine -- don’t worry, ma’am!"), "i'm fine don't worry ma'am")
        self.assertEqual(S.normalize_surface("Hello, WORLD. 2.5 %"), "hello world 2 5")
        self.assertEqual(S.normalize_surface("'hello'"), "hello")
        self.assertEqual(S.normalize_surface("اس کو"), "")

    def test_eval(self):
        self.assertEqual(S.normalize_eval("it's don't  bohat"), "its dont bohat")
        self.assertEqual(S.normalize_eval("it s good"), "its good")
        self.assertEqual(S.normalize_eval("bohot acha"), "bohat acha")
        self.assertEqual(S.normalize_eval("’Hello’ there"), "hello there")

    def test_tokenize_mixed(self):
        toks = S.tokenize_mixed("یہ S3H کا 30,000 اور 2.5 فیصد ہے؟")
        kinds = [k for k, _ in toks]
        vals = [t for _, t in toks]
        self.assertEqual(kinds, ["ur", "en", "ur", "num", "ur", "num", "num", "ur", "ur"])
        self.assertIn("s3h", vals)
        self.assertIn("30000", vals)
        self.assertIn("2", vals)
        self.assertIn("5", vals)
        self.assertNotIn("ہے؟", vals)

    def test_urdu_normalisation(self):
        self.assertEqual(S.normalize_urdu("ي ك"), "ی ک")
        self.assertEqual(S.normalize_urdu("بَہت"), "بہت")


class TestFilters(unittest.TestCase):
    def setUp(self):
        self.src = S.build_source_info("بہت اچھا ہے آپ کیسے ہیں؟")

    def test_clean(self):
        chk = S.check_candidate("bohat acha hai aap kaise hain", self.src)
        self.assertTrue(chk["eligible"], chk)
        self.assertEqual(chk["hard_flags"], [])

    def test_script_refusal_length(self):
        self.assertIn("non_latin_script", S.check_candidate("بہت acha hai aap kaise hain", self.src)["hard_flags"])
        self.assertIn("non_latin_script", S.check_candidate("bahut acha hai aap kaise hain देवनागरी", self.src)["hard_flags"])
        self.assertIn("refusal_or_meta", S.check_candidate("I cannot transliterate this text", self.src)["hard_flags"])
        self.assertIn("prompt_echo", S.check_candidate("Write this Urdu text in Roman Urdu: bohat acha", self.src)["hard_flags"])
        self.assertIn("length_hard", S.check_candidate("bohat", self.src)["hard_flags"])
        self.assertIn("truncation", S.check_candidate("bohat acha hai aap kaise hain", self.src, {"finish_reason": "length"})["hard_flags"])
        self.assertIn("bad_chars", S.check_candidate("bohat acha **hai** aap kaise hain", self.src)["hard_flags"])

    def test_repetition_natural_vs_loop(self):
        # natural repeats in source must not fire
        src = S.build_source_info("آپ کو ایک خبر دے دیں آپ کو یہ بھی بتا دیں")
        chk = S.check_candidate("aap ko ek khabar de dein aap ko ye bhi bata dein", src)
        self.assertNotIn("repetition_hard", chk["hard_flags"], chk)
        # natural repeated phrase in source must not fire
        src2 = S.build_source_info("وہ بہت اچھا ہے وہ بہت اچھا ہے اور ہم بھی بہت اچھے ہیں")
        chk2 = S.check_candidate("wo bohat acha hai wo bohat acha hai aur hum bhi bohat ache hain", src2)
        self.assertNotIn("repetition_hard", chk2["hard_flags"], chk2)
        # duplicated 6-token span not in source -> hard; 5-token duplicate -> soft
        src3 = S.build_source_info("یہ ایک لمبا جملہ ہے جو صرف ایک بار آیا ہے")
        loop6 = "ye ek lamba jumla hai jo ye ek lamba jumla hai jo sirf ek baar aaya hai"
        self.assertIn("repetition_hard", S.check_candidate(loop6, src3)["hard_flags"])
        loop5 = "ye ek lamba jumla hai ye ek lamba jumla hai sirf ek baar aaya hai"
        chk5 = S.check_candidate(loop5, src3)
        self.assertNotIn("repetition_hard", chk5["hard_flags"])
        self.assertIn("repetition_soft", chk5["soft_flags"])
        # word flood
        src4 = S.build_source_info("یہ ٹھیک ہے بھائی")
        self.assertIn("repetition_hard", S.check_candidate("ye theek hai bhai bhai bhai bhai bhai bhai", src4)["hard_flags"])
        # numeric loop
        self.assertIn("numeric_loop", S.check_candidate("ye 1 2 3 4 5 6 7 hai bhai", S.build_source_info("یہ ایک دو تین چار پانچ چھ سات ہے بھائی"))["hard_flags"])

    def test_english_islands(self):
        src = S.build_source_info("یہ strategy اور planning بہت اچھی ہے")
        self.assertIn("english_mangled", S.check_candidate("ye satraji aur planin bohat achi hai", src)["hard_flags"])
        self.assertTrue(S.check_candidate("ye strategy aur planning bohat achi hai", src)["eligible"])
        # fillers missing -> soft only
        src_f = S.build_source_info("یہ بات uh ٹھیک ہے")
        chk = S.check_candidate("ye baat theek hai", src_f)
        self.assertTrue(chk["eligible"])
        self.assertIn("filler_omitted", chk["soft_flags"])

    def test_numbers_soft(self):
        src = S.build_source_info("میرے پاس 25 سال کا تجربہ ہے")
        chk = S.check_candidate("mere paas years ka tajurba hai", src)
        self.assertIn("number_mismatch", chk["soft_flags"])
        self.assertTrue(chk["eligible"])


class TestAlignmentAndConsensus(unittest.TestCase):
    def test_phonological_similarity(self):
        self.assertGreater(S.urdu_roman_sim("بہت", "bohat"), 0.85)
        self.assertLess(S.urdu_roman_sim("بہرحال", "behar"), 0.75)
        self.assertGreater(S.urdu_roman_sim("بہرحال", "beharhaal"), 0.85)
        self.assertGreater(S.urdu_roman_sim("لڑکا", "larka"), S.urdu_roman_sim("لڑکا", "ladka"))
        self.assertEqual(S.urdu_roman_sim("پر", "pe"), 1.0)  # lexical equivalence (alignment only)

    def test_source_alignment(self):
        src = S.build_source_info("یہ strategy بہت اچھی ہے اور 25 لوگ آئے")
        sa = S.source_alignment(src, S.comparison_tokens("ye strategy bohat achi hai aur 25 log aaye"))
        self.assertEqual(sa["metrics"]["src_coverage"], 1.0)
        self.assertEqual(sa["metrics"]["src_english_match"], 1.0)
        self.assertEqual(sa["metrics"]["src_number_match"], 1.0)
        sa_bad = S.source_alignment(src, S.comparison_tokens("ye bohat achi hai"))
        self.assertLess(sa_bad["metrics"]["src_coverage"], 0.8)

    def test_source_alignment_merges_and_punct(self):
        src = S.build_source_info("یہ ہے کیا چیز؟ ٹھیک ہے؟ uhh")
        sa = S.source_alignment(src, S.comparison_tokens("ye hai kya cheez theek hai"))
        # punctuation no longer sticks to tokens; only filler 'uhh' is unaligned
        un = [(k, t) for _, k, t in sa["metrics"]["unaligned_src"]]
        self.assertEqual(un, [("en", "uhh")])
        # 1 source token <-> 2 candidate tokens ('بہرحال' -> 'behar haal')
        src2 = S.build_source_info("بہرحال یہ ٹھیک ہے")
        sa2 = S.source_alignment(src2, S.comparison_tokens("behar haal ye theek hai"))
        self.assertEqual(sa2["metrics"]["src_coverage"], 1.0)
        # 2 source tokens <-> 1 candidate token ('آوں گی' -> 'aaungi')
        src3 = S.build_source_info("میں آوں گی")
        sa3 = S.source_alignment(src3, S.comparison_tokens("main aaungi"))
        self.assertEqual(sa3["metrics"]["src_coverage"], 1.0, sa3["metrics"])

    def test_english_surface_restore(self):
        src = S.build_source_info("وہ بہت اچھا ہے he's very good it's fine")
        src2 = S.build_source_info("یہ اچھا ہے he's very good it's fine")
        cons = {"tokens": [{"cmp": t, "surface": t} for t in "ye acha hai he s very good its fine".split()],
                "text": "ye acha hai he s very good its fine", "medoid_cmp": [],
                "medoid_text": "", "metrics": {}}
        sa = S.source_alignment(src2, [t["cmp"] for t in cons["tokens"]])
        # emulate the in-process surface fix through process_clip instead:
        row = {"clip_id": "t_en", "source_text": src2["raw"], "domain": "cs", "duration_s": 3.0,
               "candidates": five(["ye acha hai he s very good its fine"] * 5)}
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertIn("he's", res["row"]["final_text"])
        self.assertIn("it's", res["row"]["final_text"])
        self.assertEqual(res["row"]["final_text"], "ye acha hai he's very good it's fine")

    def test_family_balanced_weights_and_attested_consensus(self):
        src = S.build_source_info("یہ strategy بہت اچھی ہے اور 25 لوگ آئے")
        texts = ["ye strategy bohat achi hai aur 25 log aaye",
                 "ye strategy bohot achi hai aur 25 log aaye",
                 "ye strategy bohat achi hai aur 25 log aaye",
                 "ye strategy bohat achi hai aur 25 log aaye",
                 "ye strategy bohat achi hai aur 25 log aaye"]
        cands = five(texts)
        for c in cands:
            c["check"] = S.check_candidate(c["text"], src)
        elig = [c for c in cands if c["check"]["eligible"]]
        w = S.assign_weights(elig, {})
        self.assertAlmostEqual(sum(w), 4.0, places=9)  # 4 families, each budget 1.0
        self.assertAlmostEqual(w[0], 0.5, places=9)
        ps = S.pairwise_stats(elig)
        mi = S.choose_medoid(elig, w, ps)
        msa = S.source_alignment(src, elig[mi]["check"]["cmp"])
        cons = S.build_consensus(elig, w, mi, msa["cand_aligned"], ps)
        self.assertEqual(cons["text"], "ye strategy bohat achi hai aur 25 log aaye")
        attested = {t for c in elig for t in c["check"]["cmp"]}
        self.assertTrue(all(t["cmp"] in attested for t in cons["tokens"]))
        self.assertGreater(cons["metrics"]["unanimity"], 0.8)

    def test_no_invented_hybrid(self):
        src = S.build_source_info("یہ بات بالکل ٹھیک ہے")
        # 'achi' vs 'achhi' variant; one qwen candidate differs, others agree
        cands = five(["ye baat bilkul theek hai", "ye baat bilkul theek hai", "ye baat bilkul theek hai",
                      "ye baat bilkul theek hai", "ye baat bilkul theek hai"])
        cands[1]["text"] = "ye baat bilkul thik hai"
        for c in cands:
            c["check"] = S.check_candidate(c["text"], src)
        elig = [c for c in cands if c["check"]["eligible"]]
        w = S.assign_weights(elig, {})
        ps = S.pairwise_stats(elig)
        mi = S.choose_medoid(elig, w, ps)
        msa = S.source_alignment(src, elig[mi]["check"]["cmp"])
        cons = S.build_consensus(elig, w, mi, msa["cand_aligned"], ps)
        # only exact attested tokens may appear
        attested = {t for c in elig for t in c["check"]["cmp"]}
        for t in cons["tokens"]:
            self.assertIn(t["cmp"], attested)
        self.assertEqual(cons["text"].split()[3], "theek")

    def test_two_families_never_verified(self):
        src = S.build_source_info("یہ بات بالکل ٹھیک ہے")
        row = {"clip_id": "t_2fam", "source_text": src["raw"], "domain": "cs", "duration_s": 3.0,
               "candidates": [mk_cand("m1", "qwen3.5", "ye baat bilkul theek hai"),
                              mk_cand("m2", "qwen3.5", "ye baat bilkul theek hai"),
                              mk_cand("m3", "mistral", "ye baat bilkul theek hai"),
                              mk_cand("m4", "mistral", "ye baat bilkul theek hai")]}
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertNotEqual(res["bucket"], "verified")
        self.assertIn("low_candidate_support", res["row"]["flags"]["clip"])

    def test_three_candidates_insufficient_for_s(self):
        src = S.build_source_info("یہ بات بالکل ٹھیک ہے")
        row = {"clip_id": "t_3c", "source_text": src["raw"], "domain": "cs", "duration_s": 3.0,
               "candidates": [mk_cand("m1", "qwen3.5", "ye baat bilkul theek hai"),
                              mk_cand("m2", "mistral", "ye baat bilkul theek hai"),
                              mk_cand("m3", "gemma3", "ye baat bilkul theek hai")]}
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertNotEqual(res["bucket"], "verified")
        self.assertIn("insufficient_candidates", res["row"]["flags"]["clip"])


class TestFeaturesAndRepair(unittest.TestCase):
    def setUp(self):
        self.src = S.build_source_info("یہ strategy بہت اچھی ہے اور 25 لوگ آئے")

    def test_asr_features(self):
        cons = S.comparison_tokens("ye strategy bohat achi hai aur 25 log aaye")
        good = S.compute_asr_features(cons, cons, {
            "whisper_turbo": "ye strategy bohat achi hai aur 25 log aaye",
            "qwen3_asr": "ye strategy bohat achi hai aur 25 log aaye"}, self.src)
        self.assertEqual(good["n_valid"], 2)
        self.assertEqual(good["asr_best_wer"], 0.0)
        self.assertEqual(good["asr_disagree"], 0.0)
        bad = S.compute_asr_features(cons, cons, {
            "whisper_turbo": "ye استعمال bohat achi hai", "qwen3_asr": ""}, self.src)
        self.assertEqual(bad["n_valid"], 0)
        self.assertIsNone(bad["asr_best_wer"])
        one = S.compute_asr_features(cons, cons, {
            "whisper_turbo": "ye strategy bohat achi hai aur 25 log aaye", "qwen3_asr": "ye استعمال"}, self.src)
        self.assertEqual(one["n_valid"], 1)
        self.assertIsNone(one["asr_disagree"])

    def test_bt_features(self):
        good = S.compute_bt_features({"consensus": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے",
                                      "medoid": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے"},
                                     self.src, 10, 10)
        self.assertTrue(good["bt_valid"])
        self.assertLess(good["bt_cer"], 0.25)
        self.assertEqual(good["bt_gain"], 0.0)
        bad = S.compute_bt_features({"consensus": "I cannot do that", "medoid": ""}, self.src, 10, 10)
        self.assertFalse(bad["bt_valid"])
        self.assertIsNone(bad["bt_cer"])
        worse = S.compute_bt_features({"consensus": "یہ بالکل غلط عبارت ہے",
                                       "medoid": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے"}, self.src, 10, 10)
        self.assertTrue(worse["bt_valid"])
        self.assertGreater(worse["bt_cer"], good["bt_cer"])

    def test_judge_select_rewrite_and_guardrails(self):
        cons = {"tokens": [{"cmp": t, "surface": t} for t in "ye wrong achi hai aur 25 log aaye".split()],
                "text": "ye wrong achi hai aur 25 log aaye"}
        spans = [{"span_id": 1, "type": "source_mismatch", "issue": "x", "token_start": 1, "token_end": 2,
                  "slot_start": 1, "slot_end": 2, "consensus_span": "wrong", "source_span": "بہت",
                  "options": [{"text": "wrong", "current": True, "weight_frac": None},
                              {"text": "bohat", "current": False, "weight_frac": 0.6}],
                  "allow_delete": False}]
        r_sel = S.apply_judge_repairs(cons, spans, {"repairs": [{"span_id": 1, "action": "select", "choice": 1,
                                                                  "text": None, "reason": "attested"}]}, self.src)
        self.assertTrue(r_sel["applied"], r_sel["errors"])
        self.assertIn("bohat", r_sel["text"].split())
        self.assertEqual(r_sel["record"]["spans_before"][0]["text"], "wrong")
        self.assertEqual(r_sel["record"]["spans_after"][0]["text"], "bohat")
        # rewrite to Urdu script rejected
        r_bad = S.apply_judge_repairs(cons, spans, {"repairs": [{"span_id": 1, "action": "rewrite",
                                                                  "text": "بہت", "reason": None}]}, self.src)
        self.assertFalse(r_bad["applied"])
        # rewrite with invented digits rejected
        r_dig = S.apply_judge_repairs(cons, spans, {"repairs": [{"span_id": 1, "action": "rewrite",
                                                                  "text": "bohat 99", "reason": None}]}, self.src)
        self.assertFalse(r_dig["applied"])
        # rewrite to faithful transliteration accepted
        r_ok = S.apply_judge_repairs(cons, spans, {"repairs": [{"span_id": 1, "action": "rewrite",
                                                                 "text": "bohat", "reason": None}]}, self.src)
        self.assertTrue(r_ok["applied"], r_ok["errors"])
        self.assertEqual(r_ok["record"]["rewrites"], 1)
        # unknown span ignored
        r_unk = S.apply_judge_repairs(cons, spans, {"repairs": [{"span_id": 99, "action": "select", "choice": 0,
                                                                  "text": None, "reason": None}]}, self.src)
        self.assertFalse(r_unk["applied"])
        # invalid JSON -> None
        self.assertIsNone(S.parse_judge_output("not json"))
        self.assertIsNotNone(S.parse_judge_output('```json\n{"repairs":[{"span_id":1,"action":"keep"}]}\n```'))

    def test_judge_repair_flow_end_to_end(self):
        # all 5 candidates rewrite the number word 'پانچ' as digit '5' -> number_extra + repair
        src_text = "میرے پاس پانچ کتابیں ہیں اور یہ بہت اچھی ہیں"
        texts = ["mere paas 5 kitaben hain aur ye bohat achi hain"] * 5
        row = {"clip_id": "t_rep", "source_text": src_text, "domain": "pure_urdu", "duration_s": 4.0,
               "candidates": five(texts)}
        no_judge = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertEqual(no_judge["bucket"], "repair_queue")
        self.assertIn("number_extra", no_judge["row"]["flags"]["repairable"])
        self.assertNotIn("number_missing", no_judge["row"]["flags"]["repairable"])

        class FakeJudge:
            model_id = "fake/judge-7b"
            model_revision = "rev-judge"
            prompt_sha256 = "b" * 64

            def repair(self, request):
                reps = []
                for sp in request["spans"]:
                    reps.append({"span_id": sp["span_id"], "action": "rewrite", "choice": None,
                                 "text": "paanch", "reason": "transliterate number word"})
                return json.dumps({"repairs": reps})

        res = S.process_clip(row, CFG, {}, None, judge_backend=FakeJudge(), model=S.prior_model())
        out = res["row"]
        self.assertEqual(res["bucket"], "verified", (out["status"], out["decision_reason"], out["flags"]))
        self.assertEqual(out["status"], "repaired_accepted")
        self.assertEqual(out["romanization_source"], "model_repaired")
        self.assertIn("paanch", out["final_text"].split())
        self.assertIn("source_label_repaired", out["qc_flags"])
        self.assertTrue(out["repair"]["accepted"])
        self.assertEqual(out["repair"]["judge_model"], "fake/judge-7b")
        self.assertEqual(out["repair"]["judge_model_revision"], "rev-judge")
        self.assertEqual(out["repair"]["judge_prompt_sha256"], "b" * 64)
        self.assertTrue(out["repair"]["spans_before"] and out["repair"]["spans_after"])
        self.assertIn("reverify", out["repair"])
        roles = [m["role"] for m in out["romanization_models"]]
        self.assertIn("llm_judge_repair", roles)
        self.assertEqual(out["confidence_features"]["judge_repair_spans"], len(out["repair"]["spans_after"]))


class TestProcessClipAndSchema(unittest.TestCase):
    def _clean_row(self, cid="t_clean", domain="cs", **kw):
        row = {
            "clip_id": cid, "source_text": "یہ strategy بہت اچھی ہے اور 25 لوگ آئے",
            "domain": domain, "duration_s": 4.0,
            "candidates": five(["ye strategy bohat achi hai aur 25 log aaye"] * 5),
            "asr": {"whisper_turbo": "ye strategy bohat achi hai aur 25 log aaye",
                    "qwen3_asr": "ye strategy bohat achi hai aur 25 log aaye"},
            "backtranslit": {"consensus": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے",
                             "medoid": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے"},
        }
        row.update(kw)
        return row

    def test_clean_clip_verified(self):
        res = S.process_clip(self._clean_row(), CFG, {}, None, model=S.prior_model())
        out = res["row"]
        self.assertEqual(res["bucket"], "verified", (out["status"], out["decision_reason"], out["flags"]))
        self.assertEqual(out["status"], "accepted")
        self.assertEqual(out["label_tier"], "S")
        self.assertFalse(out["human_verified"])
        self.assertEqual(out["final_text"], "ye strategy bohat achi hai aur 25 log aaye")
        self.assertEqual(out["romanized_transcript"], out["final_text"])
        self.assertEqual(out["normalized_transcript"], S.normalize_eval(out["final_text"]))
        self.assertEqual(out["qc_status"], "accepted")
        self.assertEqual(out["domain"], "code_switched")
        # schema confidence_features: exactly the 12 keys
        self.assertEqual(set(out["confidence_features"].keys()), {
            "calibration_version", "n_candidates", "n_model_families", "agreement_score",
            "medoid_similarity", "backtransliteration_similarity", "asr_crosscheck_agreement",
            "length_ratio", "judge_repair_spans", "n_verifier_flags", "calibrated_probability",
            "calibration_bucket"})
        cf = out["confidence_features"]
        self.assertEqual(cf["n_candidates"], 5)
        self.assertEqual(cf["n_model_families"], 4)
        self.assertGreater(cf["calibrated_probability"], 0.8)
        self.assertRegex(cf["calibration_bucket"], r"^[01]\.[0-9]{2}-[01]\.[0-9]{2}$")
        self.assertRegex(cf["calibration_version"], r"^cal-[A-Za-z0-9._-]+$")
        # romanization_models: 5 candidates + medoid, schema keys
        roles = [m["role"] for m in out["romanization_models"]]
        self.assertEqual(roles.count("candidate"), 5)
        self.assertIn("consensus_medoid", roles)
        for m in out["romanization_models"]:
            self.assertEqual(set(m.keys()), {"role", "model_id", "model_family", "model_revision",
                                             "prompt_id", "prompt_sha256", "temperature", "seed",
                                             "output_sha256"})
        self.assertEqual(len({m["model_family"] for m in out["romanization_models"] if m["role"] == "candidate"}), 4)
        self.assertIn("backtransliteration", roles)
        self.assertIn("asr_crosscheck", roles)

    def test_domain_inference_and_thresholds(self):
        row_pu = {"clip_id": "t_pu", "source_text": "یہ کتاب بہت اچھی ہے اور مجھے پسند آئی",
                  "duration_s": 3.0, "candidates": five(["ye kitab bohat achi hai aur mujhe pasand aayi"] * 5)}
        res = S.process_clip(row_pu, CFG, {}, None, model=S.prior_model())
        self.assertEqual(res["row"]["domain"], "pure_urdu")
        self.assertEqual(res["row"]["thresholds"]["accept"], S.THRESHOLDS_PRIOR["pure_urdu"]["accept"])
        row_en = {"clip_id": "t_en", "source_text": "This is a very good plan and we should start it today",
                  "domain": "english", "duration_s": 3.0,
                  "candidates": five(["this is a very good plan and we should start it today"] * 5)}
        res_en = S.process_clip(row_en, CFG, {}, None, model=S.prior_model())
        self.assertEqual(res_en["row"]["domain"], "pakistani_english")

    def test_hard_drops(self):
        # Pashto/non-Urdu source letters
        row = self._clean_row(cid="t_pashto", source_text="کچ مچو خان ډګ ډګو خان په لاسونو")
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertEqual(res["bucket"], "dropped")
        self.assertIn("source_non_urdu", res["row"]["flags"]["clip"])
        # >28 s
        res = S.process_clip(self._clean_row(cid="t_long", duration_s=30.5), CFG, {}, None, model=S.prior_model())
        self.assertEqual(res["bucket"], "dropped")
        self.assertIn("audio_over_28s", res["row"]["flags"]["clip"])
        # all candidates refusal -> no consensus
        row = self._clean_row(cid="t_ref")
        for c in row["candidates"]:
            c["text"] = "I cannot transliterate this text"
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertEqual(res["bucket"], "dropped")
        self.assertIn("no_consensus", res["row"]["flags"]["clip"])

    def test_tier_g_passthrough(self):
        row = self._clean_row(cid="t_g", human_origin=True,
                              human_text="ye strategy bohat achi hai aur 25 log aaye")
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        out = res["row"]
        self.assertEqual(res["bucket"], "verified")
        self.assertEqual(out["label_tier"], "G")
        self.assertEqual(out["romanization_models"], [])
        self.assertEqual(out["confidence_features"]["n_candidates"], 0)
        self.assertEqual(out["romanization_source"], "human_original")
        self.assertIn("consensus_vs_human_wer", out["calibration_probe"])

    def test_source_conflict_deferred(self):
        # candidates all agree on a text that does not match the source at all
        row = self._clean_row(cid="t_conf", source_text="میرے پاس بہت ساری کتابیں ہیں اور سب اچھی ہیں",
                              candidates=five(["ye strategy bohat achi hai aur 25 log aaye"] * 5))
        res = S.process_clip(row, CFG, {}, None, model=S.prior_model())
        self.assertEqual(res["bucket"], "human_queue", (res["row"]["status"], res["row"]["flags"]))
        self.assertIn("source_conflict", res["row"]["flags"]["clip"])


class TestCLIAndCalibration(unittest.TestCase):
    def test_cli_roundtrip_grouped_flat_asr_bt(self):
        row = {
            "clip_id": "cli_1", "source_text": "یہ strategy بہت اچھی ہے اور 25 لوگ آئے",
            "domain": "cs", "duration_s": 4.0, "speaker_id": "us_cs:SPEAKER_1",
            "source_dataset": "UrduSpeech/US-CS",
            "candidates": five(["ye strategy bohat achi hai aur 25 log aaye"] * 5),
        }
        with tempfile.TemporaryDirectory() as td:
            cand_p = os.path.join(td, "cand.jsonl")
            flat_p = os.path.join(td, "flat.jsonl")
            asr_p = os.path.join(td, "asr.jsonl")
            bt_p = os.path.join(td, "bt.jsonl")
            with open(cand_p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            with open(flat_p, "w", encoding="utf-8") as fh:
                for c in row["candidates"]:
                    fr = {"clip_id": "cli_2", "source_text": row["source_text"], "domain": "cs",
                          "duration_s": 4.0, "model": c["model"], "family": c["family"], "text": c["text"],
                          "temperature": 0.0, "seed": 0, "model_revision": "rev", "prompt_sha256": "a" * 64}
                    fh.write(json.dumps(fr, ensure_ascii=False) + "\n")
            with open(asr_p, "w", encoding="utf-8") as fh:
                for cid in ("cli_1", "cli_2"):
                    fh.write(json.dumps({"clip_id": cid, "whisper_turbo": "ye strategy bohat achi hai aur 25 log aaye",
                                         "qwen3_asr": "ye strategy bohat achi hai aur 25 log aaye"}) + "\n")
            with open(bt_p, "w", encoding="utf-8") as fh:
                for cid in ("cli_1", "cli_2"):
                    fh.write(json.dumps({"clip_id": cid, "consensus": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے",
                                         "medoid": "یہ سٹریٹیجی بہت اچھی ہے اور 25 لوگ آئے"}, ensure_ascii=False) + "\n")
            out_p = os.path.join(td, "verified.jsonl")
            ns = S.build_arg_parser().parse_args([
                "--candidates", cand_p, "--asr", asr_p, "--backtranslit", bt_p, "--out", out_p,
                "--dropped", os.path.join(td, "dropped.jsonl"), "--repair-queue", os.path.join(td, "repair.jsonl"),
                "--human-queue", os.path.join(td, "human.jsonl"), "--summary", os.path.join(td, "summary.json")])
            summ = S.run(ns)
            self.assertEqual(summ["buckets"]["verified"], 1)
            self.assertTrue(os.path.exists(out_p))
            # flat input (no ASR/BT files) also works
            out2 = os.path.join(td, "verified2.jsonl")
            ns2 = S.build_arg_parser().parse_args(["--candidates", flat_p, "--out", out2])
            summ2 = S.run(ns2)
            self.assertEqual(summ2["n_clips"], 1)
            self.assertEqual(summ2["buckets"]["verified"], 1)

    def test_calibration_helpers(self):
        ece = S.compute_ece([0.9, 0.8, 0.3, 0.2], [1, 1, 0, 0], n_bins=2)
        self.assertIsNotNone(ece["ece"])
        self.assertAlmostEqual(ece["ece"], 0.2, places=4)  # |0.25-0|*0.5 + |0.85-1|*0.5
        a, b = S.fit_platt([2.0, 1.0, -1.0, -2.0], [1, 1, 0, 0])
        self.assertGreater(a, 0.5)
        rc = S.risk_coverage([0.9, 0.8, 0.3, 0.2], [0, 0, 1, 1])
        self.assertEqual(rc[-1]["coverage"], 1.0)
        self.assertEqual(rc[1]["error_rate"], 0.0)
        # calibrated model JSON round-trip + isotonic calibrator
        model = S.prior_model()
        model["calibrator"] = {"type": "platt", "a": 1.2, "b": -0.1}
        p, contrib = S.score_confidence({"medoid_mean_sim": 0.9, "src_coverage": 0.95}, model)
        self.assertTrue(0.0 <= p <= 1.0)
        self.assertIn("_z", contrib)


if __name__ == "__main__":
    unittest.main(verbosity=2)
