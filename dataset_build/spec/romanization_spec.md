# Romanization Spec — Pakistani Roman-Urdu Label Conventions (`spec-v1.0`)

Status: **frozen 2026-12-20**. Applies to `romanized_transcript` (N1) for every released clip.
Companion files: `normalization_spec.md` (`norm-v1.0`), `schema.json`, `label_tiers.md`, `split_rules.md`,
`worked_examples.jsonl` (50 clips illustrating every rule below). Machine-readable rules: `schema.json`.

## 1. Scope

- The label is **what was said**, written in Pakistani Roman Urdu (Urdu in Latin letters, the way Pakistani
  speakers type it) with English islands in standard English spelling. It is a **transliteration + verbatim
  transcription**, never a translation, summary, or correction of the speaker.
- Origin of each label: tier **G** = human-origin (Azizkhan), **S** = consensus-verified model consensus
  (K=4–5 candidates, ≥3 model families, verification + calibration), **H** = human-verified test (bilingual
  listener approved the clip). Tier **P** (pseudo-labels) is never released. Definitions: `label_tiers.md`.
- `original_transcript` stays verbatim in its source script for provenance; this spec governs only the Roman
  label.

## 2. Character set and casing

- **Allowed characters in `romanized_transcript`:** lowercase ASCII `a-z`, ASCII digits `0-9`, single space,
  and ASCII apostrophe `'` (U+0027) **only** inside English contractions/possessives (`it's`, `don't`, `ma'am`,
  `pakistan's`). Nothing else: no uppercase, no non-ASCII (`é`, `’`, `–`, emoji), no Urdu/Arabic/Devanagari,
  no sentence punctuation, no double spaces, no leading/trailing space.
- Lowercase everything, including English islands and proper nouns (`mona lisa`, `kim kardashian`, `tiktok`,
  `cement`, `tarragon`, `lebanese`, `i'm`, `dr`).
- Unicode input: NFC normalize the Urdu source; unify curly quotes `’ ‘` to `'`; transliterate digits
  `۰-۹` (U+06F0–06F9) and `٠-٩` (U+0660–0669) to ASCII `0-9` before romanizing.
- Non-speech tags (`[Laughter]`, `[shrieking]`, `(music)`) are **deleted**, never transcribed as words
  (`laughter`, `shrieking` are errors → flag `non_speech_marker`).

## 3. Punctuation

- **No sentence punctuation** (`. , ? ! ; : " ' ( ) [ ] { }`). Punctuation in a raw model output is removed to
  spaces by `normalize_raw` (`normalization_spec.md` §1).
- **Hyphens become spaces:** `t-shirts` → `t shirts`, `cross-contamination` → `cross contamination`,
  `performance-wise` → `performance wise`, `co-stars` → `co stars`, `e-sports` → `e sports`, `win-win` → `win win`.
- **Decimals are spoken:** `30.9 million` → `30 point 9 million`, `1.5 trillion` → `1 point 5 trillion`
  (never `30 9 million`, never a dot in the label).
- **Symbols are spoken:** `%` → `percent` (`100%` → `100 percent`, `57%` → `57 percent`, `8%` → `8 percent`);
  `$` → `dollar`; `₹/₨/Rs` → `rupaye`; `&` → `and`; `+` → `plus`.
- **URLs/handles:** write the spoken form (`trulykomal dot com`) or drop; raw `www.trulykomal.com` is flagged
  `url_or_handle` and repaired/dropped (legacy output `www trulykomal com` is not a label).

## 4. Apostrophes and contractions

- Keep the ASCII apostrophe in English contractions and possessives. **Never delete it, never replace it with a
  space, never "expand" it to two words.**
- Canonical list (kept as-is): `it's, it'll, it'd, i'm, i've, i'll, i'd, you're, you've, you'll, you'd, we're,
  we've, we'll, we'd, they're, they've, they'll, they'd, he's, he'll, he'd, she's, she'll, she'd, who's, who've,
  who'll, who'd, that's, that'll, there's, there'll, here's, here'll, what's, what'll, what're, how's, where's,
  when's, why's, let's, don't, doesn't, didn't, can't, couldn't, won't, wouldn't, shouldn't, isn't, aren't,
  wasn't, weren't, haven't, hasn't, hadn't, mustn't, needn't, mightn't, ain't, would've, could've, should've,
  must've, might've, everyone's, everybody's, someone's, somebody's, anyone's, anybody's, nobody's, ma'am,
  y'all, o'clock`, plus possessives `pakistan's, god's, today's, father's, mother's, artist's, world's,
  people's, men's, mcdonald's`.
- Split artifacts (`it s`, `don t`, `won t`, `i m`, `ma am`, `let s`, `that s`, `you re`, `i ve`, `we re`,
  `they re`, `he s`, `she s`, `what s`, `there s`, `isn t`, `can t`, `didn t`, `doesn t`, `haven t`, `i d`,
  `you d`) are restored to the apostrophe form by `normalize_raw` (`normalization_spec.md` §1.8). They are
  **not** valid labels.
- **Deprecated legacy behaviour — do not reproduce:** `colab/build_clean_dataset.py:clean_text` deleted
  apostrophes and JOIN_MAP mapped `it's→its, don't→dont, won't→wont, can't→cant, i'll→ill, we're→were,
  he's→hes, ma'am→maam`. Those are wrong (`wont` collides with *want*, `ill` with *sick*, `were` with past
  *were*, `its` with possessive *its*). `text_roman` in `data_backup/urduSpeech_roman.jsonl` carries these
  artifacts (`it s`, `don t`); always rebuild from `roman_raw` (flag `legacy_cleaner_artifact`).
- An apostrophe inside a non-English token (`ba'as`) is deleted and the token joined (`baas`); do not keep
  transliteration apostrophes/ayns.

## 5. Numbers — digits vs number words

One rule set, derived from the dominant style of the human Azizkhan transcripts and the romanizer (Azizkhan:
`ek` 949 vs `1` 6; `2` 113 vs `do` 191 where most `do` are imperative/English; `3` 86, `4` 43, `5` 46,
`lakh` 21, `crore` 6; romanizer: `2` 996, `3` 620, `4` 411, `5` 404, `10` 352, `lakh` 182, `crore` 49).

1. **ASCII digits 0-9 only**, no thousands separators (`25000`, not `25,000`), no leading zeros, no decimal dot
   (`30 point 9`), no `%`/currency symbols.
2. **Cardinal numerals ≥ 2 → digits:** `2, 3, 4, 5, ..., 10, 12, 18, 20, 25, 30, 50, 100, 1959, 25000, 100000`.
   This applies when the source has Urdu number words too: `چار سال` → `4 saal`, `دو بہنیں` → `2 behnein`,
   `پانچ چھ سو روپے` → `500 600 rupaye` (approximate "five-six hundred"; `5 600` is wrong), `پچیس ہزار` →
   `25000`, `گیارہ` → `11` (not `12`), `دو ہزار تئیس` → `2023` (not `2000 19`).
3. **`ek` for one** (word), matching both human and model style: `ایک` → `ek`, `ek din`, `ek minute`,
   `ek do saal` → `ek 2 saal` (numeral `do` = two becomes `2`; `ek` stays `ek`). Keep digit `1` only when the
   source literally wrote `1` (`1 tablespoon`). In counting sequences write digits: `ek do teen` → `1 2 3`
   (usually rejected as `numeric_loop`/degenerate anyway).
4. **`do` stays `do` only when it is not the numeral two:** Urdu imperative/verb (`kar do`, `de do`, `chhor do`,
   `bata do`, `bana do`) and English `do` (`to do`, `do you`, `what do you`, `i do`, `don't`). The numeral two
   is always `2` (`do behnein` → `2 behnein`, `do saal` → `2 saal`). Ambiguous spans are judge-flagged.
5. **Scale words `lakh` and `crore` stay words after a number:** `3 crore 9 lakh`, `25 lakh`, `90 lakh`,
   `14 crore`, `one lakh rupees`. Do **not** fold them into digits and do not mistranslate them
   (`تین کروڑ نوے لاکھ` → `3 crore 90 lakh`, not `3 crore 9 lakh`). `sau` and `hazaar` fold into digits
   (`derh sau` and `dhaai hazaar` are lexicalized approximants and stay as written; `25 hazaar` → `25000`,
   `saarhe teen lakh` → `saarhe 3 lakh` or `saarhe teen lakh` are both accepted, do not flag).
6. **Approximants stay words:** `derh` (1.5), `dhaai` (2.5), `saarhe` (and a half), `paune` (quarter to),
   `sawa`, `aadha` (`derh sau`, `dhaai hazaar`, `saarhe 3 lakh`, `paune 2 baje`).
7. **English islands keep English number style:** English number words stay words (`one of the most`,
   `ten of you guys`, `hack number two`, `sixty eight thousand five hundred`), English digit tokens stay
   (`25000 people`, `100k subscriber`, `24 hour relation`).
8. **Alphanumeric tokens stay as written (lowercased):** `t20`, `a4`, `a3`, `3d`, `80s`, `90s`, `2000s`,
   `100k`, `b7000`, `co2`, `c1`, `d3`, `f16`, `h2o`.
9. **Ordinals:** English `1st, 2nd, 3rd, 4th, 21st, 31st`; Urdu ordinals as Roman words (`pehla, doosra,
   teesra, ...`) or `<digit> wein` (`12 wein`); do not invent English `th` on Urdu ordinals.
10. **Source-attested digits are preserved** (`1959`, `18`, `20`, `25000`, `12 بجے` → `12 baje`); romanizer
    digits that correctly render Urdu number words are canonical (no repair), but **wrong values are errors**:
    `11→12`, `2023→2000 19`, `30.9→30 9`, `90 lakh→9 lakh`, `paanch chhe sau→5 600` → flag `number_rewrite`,
    repair or drop.

## 6. English islands

- **Definition:** a maximal contiguous English span in the audio (word, phrase, or sentence), including
  English-origin content words that the source wrote in Urdu script (`سیمنٹ` cement, `پیشن` passion,
  `فکس` fix, `ڈائل` dial, `سیف` safe, `اینورسری` anniversary). English function words and syntax signal an
  English island (`you know`, `i mean`, `because`, `but`, `so`, `and`, `the`, `this is`).
- **Spelling:** standard English spelling, lowercase, contractions with apostrophes, no punctuation.
  Keep English number words as words (§5.7). Keep Pakistani English idioms/grammar as spoken
  (`cousin sister`, `one take`, `out of station`, `do the needful`) — do not "correct" them.
- **Never translate** English to Urdu or Urdu to English; never transliterate English into Roman-Urdu phonetics
  (`iversary`, `tartagon`, `libanese`, `colagnes`, `keaseline`, `kardash`, `watos`, `romeu`, `sex` for *six*,
  `fact` for *fight*, `seek of` for *switch off*, `create` for *correct*, `generalization` for *journalling*,
  `fax` for *fix*, `pashan` for *passion*, `detail` for *dial*, `behaveer` for *behaviour*, `theonus` for
  *the onus*, `one tech` for *one take*, `sameent` for *cement*) → flag `english_island_misspelling` or
  `semantic_error`, repair from source/audio or drop.
- **Common English island phrases in the local data:** `you know`, `i mean`, `i think`, `i don't know`,
  `let's`, `it's`, `that's`, `what's`, `safe side`, `strategy`, `auditions`, `anniversary`, `celebration`,
  `famous pizza`, `new york style pizza pie`, `soaked in coffee syrup`, `filled with chocolate`,
  `subscribe button`, `every single month`, `one of the most demanded guest`, `a new kid on the block`,
  `a superstar in the making`, `cross contamination`, `salmonella`, `tarragon`, `lebanese`, `russian`,
  `colognes`, `vaseline`, `kim kardashian`, `tiktok`, `vibe`, `leak video`, `scandal`, `tooth brush`,
  `tooth paste`, `lunch box`, `nuclear families`, `co-working space`, `stage two`, `press the button`.
- **Glued camelCase outputs are errors:** `asfandyarOops` → `asfandyar oops`; `replyGROTH` → `rapid growth`
  (flag `semantic_error` + punctuation/casing artifact).
- **Loanwords** (`school, college, office, phone, video, doctor, sister, artist, painter, ...`, list in
  `normalization_spec.md` §6) are written in their standard English spelling in Roman-Urdu context
  (`painter`, `sister`, `phone`, `college`) and are **not** counted as English islands for `english_ratio`.

## 7. Spelling variants (Roman Urdu)

- **Canonical preference** (use → avoid): `hai` → `hey/haye` (copula); `nahi` → `nhi/nahin`; `bohat` →
  `bohot/bhut/boht`; `acha` → `achha/accha` (`ache/achhe` is the plural/oblique form — keep); `ye` → `yeh`;
  `wo` → `woh`; `aur` → `or/our` (when Urdu "and"); `theek` → `thik/thek`; `kuch` → `kch`; `abhi` → `abhee`;
  `bhi` → `bhee`; `mujhe` → `muje/mujhy`; `aap` → `ap`; `kyun` → `kyon/q`; `phir` → `fir`; `saath` → `sath`;
  `humare` → `hamare`; `mera` → `maira`; `karo` → `kro/karoo`; `raha` → `rha`; `gaya` → `gya`; `paise` →
  `paisay/paisey`; `video` → `vedio/vidio`; `phone` → `fone`; `school` → `skool`; `family` → `famly`;
  `problem` → `problm`; `because` → `bcz/bcoz/cuz/coz`; `please` → `plz/pls`; `thanks` → `thanx/thnx`;
  `okay` → `ok/oki`; `sorry` → `sory`; `really` → `realy/rly`; `what` → `wat`; `when` → `wen`;
  `which` → `wich`; `about` → `abt`; `know` → `kno/knw`; `something` → `somthing`; `people` → `ppl/peple`;
  `think` → `thnk`; `just` → `jsut/jst`; `where` → `wher`; `there` → `ther`; `their` → `thier`.
- **Distinct words — never "fix":** `main` (I/me) vs `mein` (in); `hai` vs `hain`; `ka/ke/ki`; `tha/the/thi/thy`
  (masculine/feminine/plural past) vs English `the/they`; `kaam` (work) vs `kam` (less); `log` vs `logon`;
  `paisa` vs `paise`; `acha` vs `ache`; `or` (English) vs `aur` (Urdu and); `hey` (English) vs `hai`;
  `say` (English) vs `se`; `to/too/two`; `of/off`; `than/then`; `were/where`; `do` (verb) vs `2`.
- **Policy:** S-tier repairs use the canonical variant when the source/audio is clear; G-tier human rows keep
  their spelling (never rewritten); N2 evaluation maps variants to canonical keys so WER is spelling-invariant
  (`normalization_spec.md` §2.1). The variant map is versioned; changes follow `normalization_spec.md` §2.1.

## 8. Fillers, disfluencies, repetitions

- **Discourse markers** are transcribed: `matlab`, `yaani`, `acha`, `dekho`, `suno`, `han`, `you know`, `i mean`.
- **Hesitation sounds** (`um`, `uh`, `uhh`, `hmm`, `erm`) may be omitted in S-tier labels when the model omits
  them (flag `filler_omitted`, non-blocking); if transcribed, write `um`/`uh`. H-tier reviewers follow the
  review kit (transcribe as heard or omit consistently).
- **Repetitions** are transcribed as spoken up to the degeneration limits; degenerate loops are rejected
  (`normalization_spec.md` §4): identical token run ≥ 4, bigram/trigram run ≥ 3, numeric loops.
- Never "clean up" grammar, dialect (Punjabi/Saraiki forms such as `mainu`, `kiven`, `hunda`, `tusi`, `ai`),
  or pronunciation spellings; never add words the speaker did not say; never drop content words.

## 9. Label tiers (summary; full definitions in `label_tiers.md`)

| Tier | Origin | `human_verified` | Allowed claim |
|---|---|---|---|
| G | Azizkhan human-origin Roman transcripts (audited sample, not double-annotated) | false | "human-origin Roman-Urdu labels (audited sample)" |
| S | ≥3 model families, K=4–5 candidates, consensus + back-transliteration + ASR cross-check + targeted repair + calibrated confidence | false | "consensus-verified silver labels" (never gold/human) |
| H | Bilingual human listened and approved the clip (test set only) | true | "human-verified test labels" |
| P | Model pseudo-labels without consensus/human verification | false | none — excluded from v1.0 |

A single 0.8B romanizer output is a **candidate**, never silver or gold.

## 10. Don'ts

- Do not translate, summarize, explain, answer, or refuse — output only the transcript.
- Do not emit Urdu/Arabic/Devanagari/Cyrillic/CJK characters, diacritics, emoji, or uppercase.
- Do not emit sentence punctuation, hyphens, quotes, brackets, URLs, or symbols (`%`, `$`, `&`).
- Do not strip, space out, or expand English contractions (`it's` stays `it's`; never `its`, `it s`, `it is`).
- Do not transliterate English islands (`iversary`, `tartagon`, `sex` for *six*); do not translate them.
- Do not convert `lakh`/`crore` into digits, do not mis-convert numbers (`11→12`, `2023→2000 19`),
  do not drop decimals (`30.9→30 9`), do not write `5 600` for "five-six hundred".
- Do not rewrite human G labels for style; do not use `text_roman` or legacy `clean_text` output as labels.
- Do not include non-speech markers as words (`laughter`, `shrieking`).
- Do not invent content, censor profanity (`what the f` is transcribed as spoken), or anonymize names.
- Do not label model output as human-verified; do not put tier P in a release.

## 11. Worked examples (see `worked_examples.jsonl`)

| WE | Clip | Rule illustrated |
|---|---|---|
| WE-01 | `SPEAKER_0001_COMEDY_SHOW_000012.wav` | `it's` kept; legacy `it s`; English island + Roman Urdu |
| WE-02 | `SPEAKER_0031_COMEDY_SHOW_000859.wav` | `don't`, `won't` kept; legacy `dont/wont` collision |
| WE-06 | Azizkhan `…SPEAKER_0038_COMEDY_SHOW_000988.wav` | `ma'am` kept; legacy JOIN_MAP `ma am→maam` collision |
| WE-07 | `SPEAKER_0056_COMEDY_SHOW_002007.wav` | `4 saal`, `25000 logon`, `25000 people` |
| WE-08 | `SPEAKER_0033_COMEDY_SHOW_000890.wav` | `ek do saal` → `ek 2 saal`; `fax`→`fix`; `pashan`→`passion` |
| WE-09 | `SPEAKER_0056_FOOD_001214.wav` | `1 point 8 million` ok; `solah dollar` → `16 dollar` |
| WE-10 | `SPEAKER_0031_COMEDY_SHOW_000855.wav` | `30.9 million` → `30 point 9 million`; `9 lakh` → `90 lakh` |
| WE-11 | `SPEAKER_0137_NEWS_000890.wav` | `11` → `12 ke andar` error; `t20` kept |
| WE-12 | `SPEAKER_0243_NEWS_001684.wav` | `2023` → `2000 19` error |
| WE-13 | `SPEAKER_0046_INTERVIEW_002588.wav` | `100%` → `100 percent` (legacy dropped `%`) |
| WE-14 | `SPEAKER_0104_NEWS_000753.wav` | `1 point 5 trillion`; `57%` → `57 percent` |
| WE-18 | `SPEAKER_0114_VLOGS_002410.wav` | `colagnes` → `colognes`; English `ten` kept |
| WE-19 | `SPEAKER_0052_COMEDY_SHOW_001603.wav` | `kardash` → `kardashian` |
| WE-23 | `SPEAKER_0033_COMEDY_SHOW_000864.wav` | Arabic `فوت` in raw → reject span / repair `faut` |
| WE-39 | `SPEAKER_0001_COMEDY_SHOW_000015.wav` | `sameent` → `cement`; `aazwae` judge span |
| WE-43 | `SPEAKER_0161_INTERVIEW_009997.wav` | `sex`→`six`, `fact`→`fight`, `seek of`→`switch off`, `behaveer`→`behaviour`, `create`→`correct`, `generalization`→`journalling` |
