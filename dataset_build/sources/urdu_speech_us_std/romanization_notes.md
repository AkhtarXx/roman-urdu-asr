# US-Std Romanization Notes (WP-STD → WP-ROM / WP-VER)

Companion to `ingest_plan.md`. Numbers are from the 2026-12-20 snapshot replay (HF rev `16dd380c…`):
**29,566 accepted clips / 40.41 h / 3,250 speakers**, all with Urdu-script `source_text` and
`label_tier = "S_candidate"`. Final conventions are owned by **WP-SPEC** (`spec/romanization_spec.md` =
`spec-v1.0`, `spec/normalization_spec.md` = `norm-v1.0`, both frozen 2026-12-20); this note is aligned to those
files. If anything here drifts from `spec/`, the spec wins — the "expected Roman" strings in §7 are illustrative
conformances to `spec-v1.0` (lowercase, ASCII only, no hyphens/punctuation, digits for numerals ≥ 2, English
islands in standard spelling), not new rules.

**Licensing caveat (owned by WP-LIC, not by this package):** `licensing/notes/urdu_speech_license_conflict.md`
and `licensing/blockers.md` B-01 record that the HF README states CC-BY-4.0 while the Mozilla Data Collective
listing by the same lab states CC-BY-NC-4.0. Ingest/romanization for internal research proceeds unchanged;
public redistribution of US-Std-derived audio is blocked pending written clarification from the authors.
`source_license` in the manifest records the HF README statement (`CC-BY-4.0`); WP-LIC owns the release gate.

---

## 1. What US-Std is, and how it differs from US-CS

| Dimension | US-Std (this package) | US-CS (WP-CS) |
|---|---|---|
| Domain | Pure Urdu (`domain = "pure_urdu"`) | Urdu–English code-switched (`domain = "code_switched"`) |
| Source transcript script | Urdu script throughout; English appears only as occasional Latin tokens | Mixed: Urdu script with frequent English islands |
| English anchor density | **Very low.** 29,310 of 29,566 accepted clips (99.13 %) contain **zero** Latin tokens. 256 clips (0.87 %) contain ≥ 1 Latin token: 374 tokens, 85 distinct types. Distribution: 1 token 192 clips, 2 → 37, 3 → 15, 4 → 4, 5 → 2, 6 → 5, 7 → 1 | High by construction: English words/phrases are a core part of the content |
| What the Latin tokens are | Mostly **fillers/discourse markers**, not content English: `um` 29, `Oh` 25, `So` 23, `no` 20, `so` 17, `oh` 17, `Hi` 15, `No` 14, `s` 13, `uh` 12, `I` 10, `as` 9, `a` 8, `Um` 6, `A` 5, `am` 5. Real English islands are rare: `TV` 8, `Wi-Fi` 4, `Ma'am` 4, `Go` 4, `It's` 3, `K se` 3, `kg` 3, `UK` 2, `T20` 2, `CM` 2, `as a`, `as it is`, `I am`, `B7000`, `a4` | Content English: nouns, verbs, whole English phrases/sentences needing English-island preservation |
| Existing romanized text | **None.** All 29,566 clips need fresh candidates generated from Urdu script | `urduSpeech_roman.jsonl` (16,021 rows, 0.8B romanizer, uncleaned) exists — usable only as one weak voter, never as silver/gold |
| Script contamination in source | 66 clips contain Devanagari (65) or Devanagari+Gurmukhi (1) from LLM slips — already rejected | Must be checked separately by WP-CS |
| Register | Mostly colloquial spoken Urdu (drama, comedy, street interviews) plus formal/literary pockets (poetry 14.3 % of hours, prose, news) | Colloquial Urdu–English talk (tech, education, daily life) |
| Scale | 40.41 h accepted (short 25.65 h / long 14.76 h), 3,250 speakers, 12 categories | 67.5 h on Colab per README inventory (blueprint expects 75–82 h accepted) |

**Consequences for romanization**

1. **No code-switching crutch.** A US-CS-tuned romanizer can lean on English context to infer spans; in US-Std
   nearly every token must be transliterated from Urdu script. Prompting must be strict
   "transliterate every Urdu token, do not translate, do not summarize, do not switch to Hindi/Devanagari".
2. **The English-island logic matters for < 1 % of clips** — mostly to preserve short fillers (`um`, `oh`, `so`,
   `no`, `hi`, `uh`) and a handful of brand/tech tokens (`TV`, `Wi-Fi`, `It's`, `90s`, `T20`, `UK`, `Ma'am`).
   Do not apply US-CS-style English-island heuristics broadly; there is almost no English to detect.
3. **All candidates are generated from scratch** (no romanized reference exists for US-Std). Use the full
   K = 4–5 candidates from ≥ 3 distinct model families per WP-ROM; a single model's output is a candidate, not
   a label.
4. **Source labels are LLM-generated Urdu script** (not human gold). Romanization consensus cannot repair a
   wrong source transcript; audit source-label quality separately (§6).

---

## 2. Register and category profile (accepted clips / hours)

| Category | Clips | Hours | Share | What the romanizer will see |
|---|---:|---:|---:|---|
| drama | 10,769 | 12.735 | 31.5 % | Colloquial dialogue, often **multiple speaker turns inside one clip**; emotional/vocal fillers (`آہ`, `اوہ`, `ارے`, `نہیں نہیں`); occasional Punjabi/Saraiki phrases (`گائیں گے سرائیکی میں`); highest count of Devanagari contamination (37 of 66 raw); `single_word` 206 |
| comedy_show | 5,307 | 6.323 | 15.6 % | Fast speech, audience laughter, English punchlines/fillers (`as a`, `So`, `Oh`, `Wi-Fi`, `K se`), poetry recitals inside shows; 54 `dup_text_conflict` clips; 12 of 66 contamination |
| poetry | 3,085 | 5.792 | 14.3 % | Classical/literary Urdu: izafat (`بے مہریِ اربابِ وطن`), Arabic/Persian vocabulary, pen names (`فراز`), verse line breaks (6 of 7 `newline_collapsed` clips); repeated couplets across clips; 5 of 66 contamination clips |
| film | 3,965 | 4.501 | 11.1 % | Dramatic dialogue, songs/verse, Hindi-film-style dialogue (Devanagari slip risk), non-speech tags (`[قہقہہ]`, `(چیخ و پکار)`) |
| roadside_interview | 1,998 | 2.404 | 6.0 % | Street noise, overlapping voices, slang, heavy fillers; 785 + 35 duplicate rows in source |
| interview | 412 | 1.768 | 4.4 % | Formal studio speech, some English discourse markers (`So`, `as`) |
| news | 353 | 1.764 | 4.4 % | Formal broadcast Urdu, **numbers/dates/percentages** (36 of 137 digit clips), repeated headlines across clips |
| vlogs | 1,342 | 1.288 | 3.2 % | Casual monologue, brand names, fillers (`no no no`) |
| podcast | 999 | 1.266 | 3.1 % | Conversational, occasional English phrases (`as it is`) |
| food | 812 | 1.208 | 3.0 % | Recipes, measurements/years (`80s`, `50 ڈگری`), English loanwords (`لنچ باکس`, `on کر دیتے ہیں`) |
| proses | 193 | 0.923 | 2.3 % | Formal prose/essays, literary vocabulary; 280 of 473 long clips dropped (> 28 s) |
| youtube_review | 331 | 0.437 | 1.1 % | Product reviews, model numbers/brands (`B7000`, `a4`, `T20`), rare tokens |

Drama + comedy_show + film = 58.2 % of accepted hours; poetry + proses + news = 21.0 % and carry the formal
register. Any WER estimate must be reported per category — a single pooled number hides poetry/drama failures.

---

## 3. Specific romanization issues in US-Std

1. **Devanagari/Hindi slips (rejected at ingest, do not repair).** 66 source clips had Hindi dialogue
   transcribed in Devanagari (e.g. `… کاکروچ کی जैसी चाल थी …`, `… तुम्हारा ये घर बहुत अच्छा है …`), 1 also
   Gurmukhi (`ਆਪਣੇ`). They are already rejected (`non_urdu_script_contamination`). The romanizer must never
   introduce Devanagari/Hindi output, and must not "translate" colloquial Urdu dialogue into Hindi
   (`ہے` → `hai`, never `है`).
2. **Fillers, disfluencies, repetitions — per `spec-v1.0` §8.** Fillers are pervasive across accepted clips:
   `ارے` in 2,114 clips, `واہ` 825, `نہیں نہیں` 412, `آہ` 335, `ہمم` 213, plus `اوہ`, `میں میں میں`,
   `نہیں نہیں نہیں` and vocalization runs like `آ آ آ آ آ آ آ آ آ` (a low-confidence clip). Rules:
   - Discourse markers (`matlab`, `yaani`, `acha`, `dekho`, `suno`, `han`) are transcribed.
   - Hesitation sounds (`um`, `uh`, `uhh`, `hmm`, `erm`) **may be omitted** in S-tier labels when the model
     omits them (flag `filler_omitted`, non-blocking); if transcribed, write `um`/`uh`.
   - Repetitions are transcribed as spoken **up to the degeneration limits** (`norm-v1.0` §4:
     `repetition_loop` = identical-token run ≥ 4, or non-overlapping bigram/trigram run ≥ 3; `numeric_loop`
     rules). Never "clean up" grammar or dialect (Punjabi/Saraiki forms like `mainu`, `kiven`, `hunda`).
   - **Yield impact:** on source tokens, ~594 accepted clips / 1.18 h already trip `repetition_loop`
     (e.g. `واہ واہ واہ واہ`, `آ آ آ …`, `میرے مولا میرے مولا میرے مولا`, `سا رے نی سا رے نی سا رے نی`), and
     524 accepted clips are single-token (`short_lt_min_words` < 2 tokens: `آہ` ×44, `اچھا` ×15, `نہیں` ×13,
     `ہاں` ×12, `ہمراہی` ×12, `اوووو` ×12, `آ` ×11, `اوہ` ×11, `واہ` ×10, `اللہ` ×10, `ہوں` ×10). Union:
     1,119 clips / 1.49 h. These are spec-level text-QC drops in WP-VER, not parser rejects — plan yield with
     them removed (28,447 clips / 38.92 h remain before consensus).
3. **Izafat and diacritics.** Poetry/proses/news use izafat written with zer (`زیرِ`, `بے مہریِ اربابِ وطن`,
   `دلِ تمنا`, `مثلِ آئینہ`, `سرِ بازار`). **820 accepted clips (2.8 %)** contain Arabic diacritics
   (zer/zabar/pesh/tashdid). Because `spec-v1.0` §2–3 allows no hyphens (hyphens become spaces), render izafat
   as a **separate token `e`**: `zer e kinar`, `be mehri e arbab e watan`, `dil e tamanna`, `misal e aeena`,
   `sar e bazar` (recommended default; confirm against WP-VER calibration). Source diacritics are not Romanized
   as separate tokens.
4. **Arabic honorifics and religious phrases (fixed spelling table needed).** Formulaic phrases are frequent in
   accepted clips: `السلام علیکم` 171, `وعلیکم السلام` 145, `الحمدللہ` 78 (+ `الحمد للہ` 2), `اللہ حافظ` 46,
   `خدا حافظ` 16, `بسم اللہ الرحمن الرحیم` 34, `ماشاء اللہ` 15 vs `ماشا اللہ` 1, `ان شاء اللہ` 2 vs
   `انشاء اللہ` 7, `صلی اللہ علیہ وسلم` 4. Note the **source itself has spelling variants** (`ماشاء اللہ` /
   `ماشا اللہ`, `ان شاء اللہ` / `انشاء اللہ`, `الحمدللہ` / `الحمد للہ`). Normalize to one canonical lowercase
   spelling per phrase before candidate comparison: `assalamualaikum` and `waalaikum assalam` (both attested in
   `spec/worked_examples.jsonl`), `mashallah` (attested), `alhamdulillah`, `inshallah`, `bismillah ir rahman
   ir raheem`, `allah hafiz`, `sallallahu alaihi wasallam` (proposed; no hyphens, no camelCase — `spec-v1.0`
   §2 lowercases everything).
5. **Numbers — per `spec-v1.0` §5 (137 accepted clips carry digits; 4 carry Urdu-Indic digits).** Examples:
   `50 ڈگری`, `25 کروڑوں`, `14 کروڑ`, `96 میں`, `87 میں`, `52 کے بنتے ہیں`, `73 کا آئین`, `90%`, `80s`, `90s`,
   `۷۲ چاند تارے`, `۳۱ کا چاند`, `۹۴ سے جی وہی ہو گیا 90s کا دور ہو گیا 90s`, `۲۰۱۲ میں تھا نا`. Rules:
   - Urdu-Indic digits (`۰-۹`, `٠-٩`) → ASCII digits (`۷۲` → `72`, `۳۱` → `31`, `۹۴` → `94`, `۲۰۱۲` → `2012`).
   - **Cardinal numerals ≥ 2 → digits even when the source wrote number words**: `چار سال` → `4 saal`,
     `دو بہنیں` → `2 behnein`, `چوبیس گھنٹے` → `24 ghante`, `پچیس ہزار` → `25000`. `ایک` stays `ek`;
     `دو` = numeral two becomes `2` (`do saal` → `2 saal`) but imperative/verb `do` stays `do` (`kar do`).
   - `lakh`/`crore` stay words after digits (`25 crore`, `14 crore`); approximants (`derh`, `dhaai`,
     `saarhe`, `paune`, `sawa`, `aadha`) stay words.
   - `%` → `percent` (`90%` → `90 percent`); no `%`, `$`, `&` symbols in the label (spec §3).
   - Alphanumeric tokens stay as written, lowercased: `80s`, `90s`, `t20`, `a4`, `b7000`, `kg`.
   - Source-attested digits are preserved (`96`, `87`, `73`, `1959`); wrong values (`11` → `12`,
     `2023` → `2000 19`, `90 lakh` → `9 lakh`) are `number_rewrite` errors → repair or drop.
6. **Existing Latin tokens (256 clips).** Keep them in the output, lowercased (`um`, `oh`, `so`, `no`, `hi`,
   `uh`, `tv`, `it's`, `ma'am`, `uk`, `t20`, `kg`, `as a`, `as it is`, `i am`); hyphens become spaces
   (`Wi-Fi` → `wi fi`); ASCII apostrophes stay in English contractions/possessives (`it's`, `ma'am`).
   `latin_token_count` in the manifest is the preservation check. Hesitation `um`/`uh` follows rule 2 above.
7. **Non-speech tags.** `spec-v1.0` §2: delete `[...]`, `(...)`, `{...}` spans before romanization
   (`[قہقہہ]` → drop; `(چیخ و پکار)` → drop); a tag present in raw model output is flagged `non_speech_marker`
   and removed in N1. 23 bracket-only clips are already rejected at ingest; 5 accepted clips carry inline tags
   (`inline_nonlexical_tags`).
8. **Poetry line breaks.** 7 accepted clips had newlines (6 poetry, 1 drama); the parser already collapsed them
   to spaces. Keep the joined form; do not insert punctuation or verse separators.
9. **Truncation-ish sources.** 79 accepted clips contain `...`/`…` (pauses or trailing truncation) and 37
   accepted clips end on a Latin letter (`… It's`, `… oh`, `… um`). Candidates must not silently drop the final
   content words; flag a clip when the Roman output is shorter than expected (§5).
10. **Multi-speaker dialogue clips (drama).** The transcript may contain two speakers' turns in one clip
    (e.g. `Hi مریم کیسی ہو؟ السلام علیکم۔ وعلیکم السلام۔ میں ٹھیک ہوں…`). Romanize the full text as one label;
    do not split by speaker, and do not add speaker tags.
11. **English-origin words and loanwords written in Urdu script** (`spec-v1.0` §6): write them in standard
    English spelling, lowercase — `لنچ باکس` → `lunch box`, `ٹائم` → `time`, `فون` → `phone`, `ویڈیو` →
    `video`, `سیمنٹ` → `cement`, `پیشن` → `passion`, `فکس` → `fix`, `ڈائل` → `dial`, `سیف` → `safe`; never
    phonetic pseudo-English (`lanch baks`, `iversary`, `fax` for *fix*). Urdu words stay Roman-Urdu
    (`گاڑی` → `gaari`; `بائیک` → `bike` if treated as loanword per `normalization_spec.md` §6 whitelist).
12. **Dup-conflict clips (697 accepted, 0.76 h).** Two LLM passes gave different Urdu text for the same audio.
    The parser kept the higher-confidence / longer text and flagged `dup_text_conflict`. Romanization will
    inherit the conflict; keep the flag through to the audit and consider excluding them from test sampling.
13. **Punctuation and rare characters in `source_text`.** 12,982 accepted clips (43.9 %) still carry Urdu
    punctuation (`۔ ، ؟ ؛`) and some carry ASCII punctuation (`!`, `,`, `.`, `-`, `%`); strip it at
    romanization-prep per `spec-v1.0` §2–3 (`%` becomes spoken `percent`, decimals are spoken `point`). Three
    accepted clips contain ZWNJ (U+200C) and one contains the Saraiki retroflex letter `ݨ` (U+0768, in
    `گائیں گے سرائیکی میں …`) — the only non-ASCII, non-Urdu-block character in the accepted set; transliterate
    `ݨ` as `n` and drop ZWNJ.

---

## 4. Prompting guidance for WP-ROM (US-Std-specific)

- Task framing: **transliteration only** — "write the same Urdu sentence in Roman Urdu (Latin script), word for
  word; do not translate to English/Hindi, do not add or remove content words, keep repetitions as spoken".
- Give 3–5 few-shot examples (from `spec/worked_examples.jsonl` where possible) covering: a plain sentence, a
  filler-heavy sentence, a number sentence (`چار سال` → `4 saal`; `lakh`/`crore` stay words), an izafat/poetry
  sentence (`zer e kinar`), and a sentence with an existing Latin token (`um`, `it's`) — so the model sees
  lowercase output, digits for numerals ≥ 2, no hyphens, and Latin-token preservation.
- Forbid output wrappers: no "Roman Urdu:", no notes, no explanations, no brackets, no sentence punctuation, no
  hyphens, no uppercase, no symbols (`%`, `$`, `&`) — `spec-v1.0` §2–3, §10.
- Temperature 0 (or greedy), fixed max tokens, same prompt template across all US-Std clips; record prompt id,
  model id, revision, and decoding params in `romanization/candidates/model_manifest.json` (WP-ROM owns it).
- Pre-normalize `source_text` before prompting per `spec-v1.0` §2–3: delete inline `[...]`/`(...)`/`{...}` tags,
  convert Urdu-Indic digits (`۰-۹`, `٠-٩`) to ASCII, drop `۔،؟؛` punctuation, unify curly quotes to `'`. Keep
  `clip_id` as the join key. Do not feed `urduSpeech_roman.jsonl` (US-CS 0.8B output) as a reference for
  US-Std; it does not cover US-Std.

---

## 5. QA thresholds to use for US-Std

Starting thresholds for WP-VER's `scoring.py` / calibration; calibrate on 100–200 human-checked US-Std clips
(stratified, see §6) and record final values in the calibration report. Because US-Std is pure Urdu and has
almost no English islands, windows are **tighter than for US-CS**.

### 5.1 Hard gates (any failure → candidate rejected / clip repaired or dropped)

Spec-level flags (`norm-v1.0` §4, `spec-v1.0` §2–5, §10) are marked **[spec]**; US-Std-specific calibration
proposals are marked **[US-Std calibration]** and must be validated on human-checked US-Std clips.

| Check | Rule | Notes |
|---|---|---|
| Script purity **[spec]** | Output 100 % ASCII; only lowercase `a-z`, digits `0-9`, single spaces, ASCII apostrophe `'` inside English contractions/possessives (`it's`, `ma'am`). No hyphens, no sentence punctuation, no brackets, no `%`/`$`/`&`, no uppercase, no non-ASCII (`non_ascii_script`) | `Wi-Fi` → `wi fi`; `90%` → `90 percent`; `4.5` → `4 point 5`; zero Arabic/Devanagari/Gurmukhi/CJK |
| Meta / refusal **[spec]** | Output non-empty; no `here is`, `roman urdu:`, `translation`, `as an ai`, `i cannot`, `note:`, explanations, quotes, URLs/handles (`refusal_or_explanation`, `url_or_handle`) | Zero tolerance |
| Untransliterated Urdu **[US-Std calibration]** | No Arabic-script characters; back-transliteration coverage ≥ 98 % of source content tokens | Content tokens = source tokens after tag/punctuation removal |
| Length ratio — words **[spec]** + calibration | Spec flag `length_ratio_outlier` when `roman_tokens / source_words < 0.5` or `> 2.0` (source words exclude `[...]`, `(...)`, `{...}`). US-Std calibration: accept [0.85, 1.20]; flag outside [0.90, 1.12] for judge review | Tighter than US-CS because there are no English islands to shift the ratio |
| Length ratio — chars **[US-Std calibration]** | `n_roman_chars / n_source_chars` (spaces excluded, Arabic diacritics stripped from source): accept [0.85, 1.60]; flag outside [0.95, 1.45]; reject outside [0.55, 2.00] | Izafat as separate `e`, loanwords in English spelling, and digits (`2` vs `do`) push the ratio slightly |
| Back-transliteration **[US-Std calibration]** | Normalized CER(back-translit(candidate), source): accept ≤ 0.08; flag/repair 0.08–0.20; reject > 0.20 | Uses WP-VER back-transliterator + `norm-v1.0`; Arabic loanwords, izafat and numerals need tolerant matching |
| Repetition / numeric loops **[spec]** | `repetition_loop`: identical-token run ≥ 4, or non-overlapping bigram/trigram run ≥ 3 (on `normalize_eval` tokens); `numeric_loop`: digit token ≥ 20 digits, same digit token run ≥ 4, constant-step digit run ≥ 12 tokens, or ≥ 50 % digit tokens with ≥ 8 tokens | On source tokens this already flags ~594 US-Std clips / 1.18 h (`واہ واہ واہ واہ`, `آ آ آ …`, `میرے مولا میرے مولا میرے مولا`) → expect them dropped by WP-VER |
| Minimum words **[spec]** | `short_lt_min_words`: `< 2` tokens → flag/drop | 524 accepted US-Std clips are single-token (0.31 h) — low-value for ASR, consistent with dropping |
| Truncation **[US-Std calibration]** | Candidate drops source content words at the end (final content token missing in back-transliteration) or Roman char length < 60 % of expected | Special attention to the 79 ellipsis clips and 37 clips ending in Latin |
| Numbers / digits **[spec]** | Urdu-Indic digits → ASCII; cardinal numerals ≥ 2 → digits even from number words; `ek` stays `ek`; numeral `do` → `2`, verb `do` stays `do`; `lakh`/`crore` stay words after digits; alphanumeric tokens lowercased (`80s`, `90s`, `t20`, `a4`, `b7000`); source-attested digits preserved; wrong values = `number_rewrite` → repair or drop; `%`/currency symbols spoken | Applies to 137 digit clips + every Urdu number word; e.g. `چوبیس گھنٹے` → `24 ghante`, `90%` → `90 percent` |
| Latin-token preservation **[US-Std calibration]** | After spec normalization (lowercase, hyphens → spaces, apostrophes kept in contractions), every source Latin token appears in candidate; `latin_token_count` consistent; hesitation `um`/`uh` may be omitted with `filler_omitted` | 256 clips; fillers `um/oh/so/no/hi/uh` + `tv`, `wi fi`, `it's`, `ma'am`, `uk`, `t20`, `kg`, `as a`, `as it is`, `i am` |
| Bracket/tag leakage **[spec]** | `non_speech_marker`: no `[...]`, `(...)`, `{...}` or tag translations (`laughter`, `music`) in raw output | 5 inline-tag clips; tags deleted pre-prompt |

### 5.2 Multi-candidate consensus gates (per WP-ROM/WP-VER design)

| Check | Accept | Flag / repair | Reject / drop |
|---|---|---|---|
| Candidates | K = 4–5 candidates from ≥ 3 distinct model families; temperature 0; prompt + params recorded | — | Single-model output can never be silver/gold |
| Pairwise normalized WER (medoid vs others) | ≤ 0.06 | 0.06–0.15 | > 0.15 |
| Token-level agreement | ≥ 90 % tokens agree across families after WP-SPEC normalization | 80–90 % | < 80 % |
| Medoid back-transliteration CER vs source | ≤ 0.08 | 0.08–0.20 | > 0.20 |
| English-island agreement (256 clips) | All candidates keep the Latin tokens identically after normalization | case/filler variants → normalize via spec table | any candidate drops a Latin token → repair |

### 5.3 Expected pass rates and budget

- Start from the parser's **40.41 h / 29,566 clips**. Applying the frozen `norm-v1.0` §4 text-QC to source
  tokens removes ~1,119 clips / 1.49 h (`repetition_loop` ~594 clips / 1.18 h + single-token `short_lt_min_words`
  524 clips / 0.31 h, overlapping), leaving **28,447 clips / 38.92 h** before romanization consensus. (Output-side
  flags are computed on Roman tokens, so the exact set will differ slightly.)
- US-Std is easier than US-CS on English-island handling but harder on register (poetry/proses) and source noise
  (drama/comedy). Plan for **85–95 % acceptance** of the post-text-QC pool → **33–37 h of tier-S labels**.
- If a category falls below 80 % acceptance (most likely poetry or comedy_show), inspect whether the cause is
  source-label noise (drama dialogue, comedy fillers) or romanizer instability (poetry vocabulary) before
  dropping hours; report per-category acceptance in the verification report.

---

## 6. Human audit and calibration plan (US-Std strata)

- **Source-label audit first (Urdu script vs audio):** ~100–150 clips across categories, checked by a
  Urdu-literate reviewer against audio. The source is LLM-generated; consensus cannot fix source errors.
  Report source WER separately (do not present it as Roman-Urdu WER).
- **Silver audit (Roman Urdu vs audio + source):** allocate **~35–40 % of the 300–500-clip audit** to US-Std
  (it is the largest pure-Urdu source). Strata:
  1. Category: drama, comedy_show, poetry, film, news/interview, others (proportional to hours, with
     oversampling of poetry and news).
  2. Length: ≤ 5 s, 5–15 s, 15–28 s (accepted p50 = 3.17 s, p95 = 15.07 s; long clips are 36.5 % of hours).
  3. Flags: clean (`qc_flags == []`) vs `dup_text_conflict` vs `latin_tokens` / `has_digits` /
     `inline_nonlexical_tags` vs `low_confidence`.
  4. Split: `short` vs `long`.
- **Targets:** normalized WER ≤ 5 % overall and per major category; hard gate > 8 % WER or > 2–3 % semantic
  error → tighten thresholds / repair / drop source (Blueprint stage 7).
- **Test-set slice:** US-Std contributes the pure-Urdu quota of the 360-clip human-verified test (blueprint:
  30 % ≈ 108 clips), drawn from whole speaker/content components, ≤ 5 clips per speaker, ≥ 120 speakers across
  the test overall. Keep FLEURS `ur_pk` official test locked as the external benchmark.

---

## 7. Illustrative Urdu → Roman pairs (real US-Std transcripts, conformed to `spec-v1.0`)

| # | `source_text` (real, NFC) | Expected Roman (per `spec-v1.0`; illustrative) | Why it is in the table |
|---:|---|---|---|
| 1 | ٹھیک ہے خود کو ہم بدلتے ہیں خود کو ہم بدلتے ہیں شکریہ مشورت کا چلتے ہیں | theek hai khud ko hum badalte hain khud ko hum badalte hain shukriya mashwarat ka chalte hain | Baseline clean sentence; repeated clause preserved (`us_std:SPEAKER_0001_POETRY_000002`) |
| 2 | ہم سے تو بہتر کوئی ہے ہی نہیں۔ | hum se to behtar koi hai hi nahi | Source punctuation dropped (`us_std:SPEAKER_0001_PODCAST_000110`) |
| 3 | حملے کا امکان ختم نہیں ہوا تو بہت حد تک کم ضرور ہو گیا ہے یا نہیں اج بھی حملے کا امکان اتنا ہی ہے حملہ ہونے یا نہ ہونے کا امکان جتنا اج سے چوبیس گھنٹے پہلے تھا۔ | hamle ka imkan khatam nahi hua to bohat had tak kam zaroor ho gaya hai ya nahi aj bhi hamle ka imkan itna hi hai hamla hone ya na hone ka imkan jitna aj se 24 ghante pehle tha | News register; numeral `چوبیس` → `24` (`spec-v1.0` §5.2) (`us_std:SPEAKER_0004_NEWS_000010`) |
| 4 | کو اتنا پیار اور اتنی عزت ملتی ہے ہمارے لیے وہ کافی ہے بس اور یہ چھوڑ دیں کسی کی تربیت پہ بات کرنا اور کسی کی um کیا کہتے ہیں um | ko itna pyar aur itni izzat milti hai humare liye wo kafi hai bas aur ye chhod dein kisi ki tarbiyat pe baat karna aur kisi ki um kya kehte hain um | Canonical variants `humare`, `wo`, `ye` (§7); existing Latin `um` kept (`us_std:SPEAKER_0006_VLOGS_000313`) |
| 5 | ۹۴ سے جی وہی ہو گیا 90s کا دور ہو گیا 90s | 94 se ji wohi ho gaya 90s ka daur ho gaya 90s | Urdu-Indic digit → ASCII; alphanumeric `90s` kept (§5.8) (`us_std:SPEAKER_0058_COMEDY_SHOW_001711`) |
| 6 | واہ! ۷۲ چاند تارے ہیں تیرے زیر کنار۔ (first line of a 4-line poem) | wah 72 chand tare hain tere zer e kinar | Poetry; digit conversion; izafat as separate `e` (no hyphens); `!` and `۔` dropped (`us_std:SPEAKER_0101_POETRY_002234`) |
| 7 | اب تیرا نام بھی خاکم بدہن یاد نہیں اور یہ بھی کیا کم ہے غریب الوطنی میں کہ فراز ہم کو بے مہریِ اربابِ وطن یاد | ab tera naam bhi khakam badahan yaad nahi aur ye bhi kya kam hai ghareeb ul watni mein ke faraz hum ko be mehri e arbab e watan yaad | Poetry: izafat as `e`, lowercase proper noun `faraz`, compound phrases without hyphens (`us_std:SPEAKER_0005_POETRY_000076`) |
| 8 | السلام علیکم | assalamualaikum | Phrase table (spelling attested in `spec/worked_examples.jsonl`; 171 accepted clips) |
| 9 | بسم اللہ الرحمن الرحیم | bismillah ir rahman ir raheem | Proposed phrase-table spelling (34 accepted clips) |
| 10 | دو دن بچے ہیں ٹیپو میاں، صرف دو دن۔ [قہقہہ] | 2 din bache hain tipu miyan sirf 2 din | Inline tag `[قہقہہ]` deleted; numeral `دو` → `2` (§5.2–4) (`us_std:SPEAKER_0038_FILM_000501`) |
| 11 | خالی خالی لمحوں میں بسا ایسے جیسے ہوائیں بند کمرے میں تیرے ہونے سے ہی میں تو جیتا ہوں جینے لگا ہوں پھر بچپن میں | khali khali lamhon mein basa aise jaise hawaen band kamre mein tere hone se hi main to jeeta hoon jeene laga hoon phir bachpan mein | Source had newlines (poetry); collapsed to spaces; `khali khali` is a run of 2 (under the `repetition_loop` limit) (`us_std:SPEAKER_0893_DRAMA_009066`) |
| 12 | گائیں گے سرائیکی میں آ آ آ آ آ آ آ آ آ | gaenge saraiki mein aa aa aa aa aa aa aa aa aa | Low-confidence clip (`0.85`, `reliable`) with a 9-token identical run → `repetition_loop` under `norm-v1.0` §4, expected to be dropped by WP-VER despite being in the source (`us_std:SPEAKER_0911_DRAMA_009227`) |
| 13 | ہمارے 80s کے دور میں لنچ باکس میں کچھ ہو نہ ہو، اماں کے ہاتھ کا بنا پراٹھا ضرور ہوتا تھا۔ (first sentence) | humare 80s ke daur mein lunch box mein kuch ho na ho amma ke hath ka bana paratha zaroor hota tha | English-origin `لنچ باکس` → `lunch box` (standard English spelling, §6); `humare` canonical (`us_std:SPEAKER_0071_FOOD_001510`) |

---

## 8. One-line summary for the WP-ROM/WP-VER plan

US-Std gives **40.41 h / 29,566 clips of clean, pure-Urdu, Urdu-script source text** (tier `S_candidate`) with
almost no English anchors (0.87 % of clips) and a formal-register tail (poetry/proses/news ≈ 21 % of hours);
after frozen `norm-v1.0` text-QC (~1.49 h of repetition loops and single-token clips) **38.92 h / 28,447 clips**
enter romanization. Romanize with strict transliteration prompts conformed to `spec-v1.0`, K = 4–5 candidates
from ≥ 3 model families, the US-Std QA thresholds in §5, and a category-stratified human audit (§6). Expected
tier-S yield: **33–37 h**.
