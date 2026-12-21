# WP-CS — UrduSpeech US-CS romanized manifest analysis

Generated: 2026-12-20T18:25:58Z · script: `analyze_us_cs.py` · input: `data_backup/urduSpeech_roman.jsonl` (20,132,662 bytes, sha256 `1c90c9496e4570a7…`) · benchmark: `data_backup/benchmark_urduSpeech_test.jsonl` (sha256 `fa567269044d42af…`)

> Source: **UrduSpeech US-CS** (code-switched), license **CC-BY-4.0**, 16,021 rows / 67.529 h. All counts below come from the local manifest; machine-readable numbers are in `report.json`.

## TL;DR

- **Inventory:** 16,021 rows / **67.529 h**; train 15,021 rows / 63.653 h, test 1,000 rows / 3.876 h; 12 categories; 2,118 speakers (1,754 train / 364 test, **0 overlap**).
- **Duration:** min 1.00 s, median 12.52 s, p90 34.40 s, max 49.60 s. **>28 s: 2,999 rows / 28.000 h**; **>30 s: 2,661 rows / 25.258 h**. After the ≤28 s cap: 13,022 rows / 39.529 h.
- **Mixed script:** `roman_raw` has non-ASCII characters in **68 rows** (0.449 h): Arabic 35 rows, Devanagari 1, Cyrillic 9, Latin-extended 22, plus CJK/Bengali. `text_roman` has **0** non-ASCII rows because it is a lossy ASCII fold (non-`[a-z0-9]` → space), which leaves broken fragments (e.g. `memوری` → `mem`).
- **Degeneration (raw manifest):** short 1-word 24 rows; ≥200 words 11 rows; repetition loops 321 rows / 1.616 h; numeric loops 9 rows / 0.047 h; length-ratio outliers (<0.5 or >2.0) 29 rows / 0.107 h.
- **Hard text rules excluding duration (script + degeneration):** 424 rows / 2.133 h (2.65% of rows); degeneration only (short/long/repetition/numeric/ratio, no script): 358 rows / 1.699 h (2.23%).
- **Exact duplicates (`text_roman`):** 256 groups, 592 rows, 336 redundant rows (0.639 h); **73 texts are shared between train and test** (75 test rows / 118 train rows).
- **Apostrophes:** `roman_raw` contains an ASCII apostrophe in 2,048 rows (11.540 h), with 3,482 word-internal apostrophe tokens (140 forms) in 2,040 rows; `text_roman` has **0 apostrophes** and **1,969 rows with split contractions** (`it s`, `i m`, `don t`, `ma am`, …; 3,333 pairs), all recoverable from `roman_raw`.
- **Numbers:** digits in 3,028 rows (18.90%, 19.079 h), 6,418 digit tokens; English number words in 1,196 rows; Urdu number words in 5,221 rows (dominated by `ek` 7,479 and `do` 945).
- **Benchmark overlap:** `benchmark_urduSpeech_test.jsonl` is **exactly the manifest test split** (1,000/1,000 audio match, text == `text_roman` for 1,000/1,000). It is not independent of train: **237 benchmark rows share a 13-gram with train** and 310 train rows share a 13-gram with the benchmark.
- **Cleaning simulation (`clean_us_cs.py` default: ≤28 s, script, degeneration, exact dedup, 13-gram cross-split):** 3,308 rows dropped by hard filters → 12,713 rows / 38.468 h pass; final **train 11,493 rows / 35.405 h**, **test 781 rows / 2.045 h**, total **12,274 rows / 37.450 h**, 0 exact/13-gram train↔test overlap, 0 speaker overlap.

## 1. Rows and hours

### 1.1 By split

| split | rows | % rows | hours | % hours | speakers | max clips/speaker | median s | p90 s | max s | >28 s rows | >28 s hours | >30 s rows | >30 s hours |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 15,021 | 93.760 | 63.653 | 94.260 | 1,754 | 185 | 12.800 | 34.400 | 49.600 | 2,814 | 26.250 | 2,486 | 23.589 |
| test | 1,000 | 6.240 | 3.876 | 5.740 | 364 | 35 | 10.180 | 34.500 | 47.000 | 185 | 1.750 | 175 | 1.669 |
| total | 16,021 | 100.000 | 67.529 | 100.000 | 2,118 | 185 | 12.520 | 34.400 | 49.600 | 2,999 | 28.000 | 2,661 | 25.258 |

### 1.2 By category

| category | rows | % rows | hours | % hours | speakers | min s | median s | mean s | p90 s | max s | >28 s rows | >28 s hours | ≤28 s rows | ≤28 s hours |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| INTERVIEW | 3,212 | 20.050 | 18.438 | 27.300 | 153 | 10.020 | 18.200 | 20.666 | 34.460 | 49.600 | 756 | 6.999 | 2,456 | 11.439 |
| COMEDY_SHOW | 4,062 | 25.350 | 10.276 | 15.220 | 260 | 1.050 | 6.200 | 9.107 | 20.300 | 42.000 | 207 | 1.880 | 3,855 | 8.396 |
| PODCAST | 1,564 | 9.760 | 9.864 | 14.610 | 38 | 10.020 | 21.065 | 22.704 | 34.680 | 47.000 | 538 | 5.010 | 1,026 | 4.854 |
| NEWS | 825 | 5.150 | 5.635 | 8.340 | 184 | 10.020 | 25.000 | 24.589 | 34.690 | 47.000 | 362 | 3.398 | 463 | 2.237 |
| ROADSIDE_INTERVIEW | 832 | 5.190 | 4.830 | 7.150 | 137 | 10.020 | 18.300 | 20.901 | 34.594 | 43.000 | 215 | 2.004 | 617 | 2.826 |
| FOOD | 939 | 5.860 | 4.406 | 6.520 | 90 | 1.200 | 12.020 | 16.892 | 34.600 | 41.000 | 286 | 2.719 | 653 | 1.687 |
| DRAMA | 2,186 | 13.640 | 4.184 | 6.200 | 725 | 1.000 | 4.800 | 6.890 | 14.000 | 47.000 | 69 | 0.641 | 2,117 | 3.542 |
| YOUTUBE_REVIEW | 487 | 3.040 | 3.839 | 5.690 | 53 | 10.100 | 34.000 | 28.379 | 34.910 | 42.200 | 320 | 3.046 | 167 | 0.793 |
| VLOGS | 536 | 3.350 | 3.196 | 4.730 | 92 | 10.100 | 18.755 | 21.465 | 34.620 | 43.000 | 168 | 1.572 | 368 | 1.624 |
| FILM | 1,257 | 7.850 | 2.010 | 2.980 | 341 | 1.100 | 4.100 | 5.758 | 11.340 | 35.000 | 16 | 0.146 | 1,241 | 1.864 |
| PROSES | 49 | 0.310 | 0.429 | 0.630 | 17 | 10.610 | 34.500 | 31.501 | 35.000 | 35.100 | 41 | 0.391 | 8 | 0.037 |
| POETRY | 72 | 0.450 | 0.422 | 0.620 | 28 | 10.100 | 17.500 | 21.101 | 34.691 | 35.000 | 21 | 0.193 | 51 | 0.229 |

### 1.3 Split × category (rows / hours)

| category | train rows | train hours | train >28 s rows | test rows | test hours | test >28 s rows |
|---|---|---|---|---|---|---|
| INTERVIEW | 3,203 | 18.364 | 751 | 9 | 0.074 | 5 |
| COMEDY_SHOW | 4,006 | 10.121 | 205 | 56 | 0.154 | 2 |
| PODCAST | 1,564 | 9.864 | 538 | 0 | 0.000 | 0 |
| NEWS | 531 | 3.729 | 254 | 294 | 1.906 | 108 |
| ROADSIDE_INTERVIEW | 824 | 4.786 | 214 | 8 | 0.044 | 1 |
| FOOD | 912 | 4.207 | 267 | 27 | 0.199 | 19 |
| DRAMA | 1,796 | 3.418 | 59 | 390 | 0.766 | 10 |
| YOUTUBE_REVIEW | 487 | 3.839 | 320 | 0 | 0.000 | 0 |
| VLOGS | 533 | 3.182 | 168 | 3 | 0.014 | 0 |
| FILM | 1,100 | 1.698 | 8 | 157 | 0.312 | 8 |
| PROSES | 26 | 0.225 | 21 | 23 | 0.204 | 20 |
| POETRY | 39 | 0.220 | 9 | 33 | 0.203 | 12 |

## 2. Duration distribution

| scope | n | min | p1 | p5 | median | mean | p90 | p95 | p99 | max |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 16,021 | 1.000 | 1.500 | 2.050 | 12.520 | 15.174 | 34.400 | 34.620 | 35.000 | 49.600 |
| train | 15,021 | 1.000 | 1.500 | 2.080 | 12.800 | 15.255 | 34.400 | 34.620 | 35.000 | 49.600 |
| test | 1,000 | 1.000 | 1.470 | 2.000 | 10.180 | 13.952 | 34.500 | 34.610 | 35.000 | 47.000 |

- Rows exactly at 28.0 s: **103** (kept by the ≤28.0 s rule); exactly 30.0 s: **75**.
- **>28 s:** 2,999 rows / 28.000 h (18.72% of rows, 41.46% of hours) — train 2,814 rows / 26.250 h, test 185 rows / 1.750 h.
- **>30 s:** 2,661 rows / 25.258 h (16.61% of rows, 37.40% of hours) — train 2,486 rows / 23.589 h, test 175 rows / 1.669 h.
- ≤28 s: 13,022 rows / 39.529 h. Cutting >28 s alone removes 41.46% of raw audio hours.

| duration bin | rows | hours |
|---|---|---|
| [0, 2) | 612 | 0.263 |
| [2, 5) | 2,991 | 2.646 |
| [5, 10) | 2,379 | 4.525 |
| [10, 15) | 3,317 | 11.185 |
| [15, 20) | 1,897 | 8.974 |
| [20, 25) | 1,215 | 7.448 |
| [25, 28] | 611 | 4.487 |
| (28, 30] | 338 | 2.742 |
| (30, 35] | 2,562 | 24.231 |
| (35, 40] | 78 | 0.771 |
| (40, inf) | 21 | 0.256 |

## 3. Mixed script (roman_raw vs text_roman)

`roman_raw`: **68 rows** (0.449 h, 0.420% of rows) contain at least one non-ASCII character; 47 distinct non-ASCII characters, 175 character occurrences. Split: train 61 rows / 0.405 h, test 7 rows / 0.044 h.

| script (roman_raw) | distinct chars | char occurrences | rows | hours | train rows | test rows | characters |
|---|---|---|---|---|---|---|---|
| Arabic | 26 | 114 | 35 | 0.232 | 30 | 5 | ن×15 ی×14 ر×11 و×10 ا×8 د×7 ب×5 ش×5 س×5 ل×5 گ×4 ف×3 |
| Cyrillic | 12 | 33 | 9 | 0.070 | 9 | 0 | а×9 т×4 н×4 е×3 р×3 и×3 б×2 п×1 й×1 я×1 д×1 о×1 |
| Latin (extended) | 5 | 24 | 22 | 0.135 | 20 | 2 | é×19 ü×2 í×1 č×1 è×1 |
| CJK | 2 | 2 | 1 | 0.003 | 1 | 0 | 格×1 里×1 |
| Bengali | 1 | 1 | 1 | 0.009 | 1 | 0 | ে×1 |
| Devanagari | 1 | 1 | 1 | 0.002 | 1 | 0 | े×1 |

`text_roman`: **0 rows** with non-ASCII characters, 0 distinct characters. This is structural: the fold rule `' '.join(re.sub(r'[^a-z0-9]', ' ', roman_raw.lower()).split())` matches **all 16,021/16,021 rows** (mismatches: 0). Non-ASCII letters are replaced by spaces, so Arabic/Cyrillic words are deleted and leave fragments (e.g. `memوری` → `mem`, `aqlamندی` → `aqlam`, `mериyan` → `m yan`, `bандon` → `b on`, `fiancée` → `fianc e`). Cleaning must therefore inspect `roman_raw` and use it as the text base; checking only `text_roman` would miss all 68 rows. The non-ASCII rule drops all 68 rows (0.449 h) including the 22 Latin-extended rows (0.135 h, mostly French loanwords such as `sauté`, `clichéd`, `fiancée`); folding those diacritics to ASCII would be a safe alternative if WP-SPEC prefers to keep them.

Examples (roman_raw → text_roman):

| clip | split | dur s | script | chars | roman_raw excerpt | text_roman excerpt |
|---|---|---|---|---|---|---|
| SPEAKER_0020_NEWS_000226.wav | train | 32.700 | Arabic | درک | n ja sakte hain sobon ke darmiyan behtar kaarکردgi ka muqabla hona chahiye ke pi hukoomat pehle apni government the | n ja sakte hain sobon ke darmiyan behtar kaar gi ka muqabla hona chahiye ke pi hukoomat pehle apni government theek |
| SPEAKER_0022_POETRY_000715.wav | test | 34.610 | Arabic | اسطلن | arhein ye allied bank ka naara hai aa saadia سلطان wahla saal 2022 aap humari mehmaan hain the jannat washing machi | arhein ye allied bank ka naara hai aa saadia wahla saal 2022 aap humari mehmaan hain the jannat washing machine ban |
| SPEAKER_0195_COMEDY_SHOW_005999.wav | train | 8.440 | Arabic,Devanagari | تشे | a laiba imaan dono se sawaal karunga rishte oشتे to khair aate hi rehte honge aane bhi chahiye meri mere liye nahi  | a laiba imaan dono se sawaal karunga rishte o to khair aate hi rehte honge aane bhi chahiye meri mere liye nahi aay |
| SPEAKER_0064_FOOD_001439.wav | train | 34.000 | Bengali | ে |  agon mainu pui car pohanchi tay bas ji ae agে bachiyan ne imtaam karta si beti ne mere waseete ae surprise gift le |  agon mainu pui car pohanchi tay bas ji ae ag bachiyan ne imtaam karta si beti ne mere waseete ae surprise gift le  |
| SPEAKER_0041_PODCAST_003433.wav | train | 12.350 | CJK | 格里 | grant grant is cati格里 mein aa jaayega to ye jo humara general business investment atmosph | grant grant is cati mein aa jaayega to ye jo humara general business investment atmospher |
| SPEAKER_0018_ROADSIDE_INTERVIEW_000583.wav | train | 22.180 | Cyrillic | е | n se jo hai na main pata hai tumhe kya karaanе wala hoon kya bhai tumne jo hai na chicken karahi mutton karahi koyl | n se jo hai na main pata hai tumhe kya karaan wala hoon kya bhai tumne jo hai na chicken karahi mutton karahi koyla |
| SPEAKER_0048_VLOGS_000955.wav | train | 13.560 | Cyrillic | адн |  theek hai ye hai ke hum log ek team hain 2 bандon ki team hai aur ek bande ne bataana hai ke bomb kaise dispose ho |  theek hai ye hai ke hum log ek team hain 2 b on ki team hai aur ek bande ne bataana hai ke bomb kaise dispose hota |
| SPEAKER_0002_PODCAST_000368.wav | train | 34.920 | Latin (extended) | é | o koi bhi nahi de sakta and this is not clichéd you know it's not this i genuinely mean | o koi bhi nahi de sakta and this is not clich d you know it s not this i genuinely mean |
| SPEAKER_0032_FOOD_000729.wav | train | 1.520 | Latin (extended) | é | thora sa sauté karenge | thora sa saut karenge |

Side note — `source_text` is Urdu-script by design, but it also contains source-side script noise: Devanagari in 113 rows (0.584 h), Gurmukhi in 6 rows, plus a few Bengali/Gujarati/Telugu/Hebrew characters. This is a property of the upstream UrduSpeech transcript, not of the romanizer; WP-VER should keep it in mind when back-transliterating.

## 4. Degeneration flags

Definitions: *word run* = identical consecutive tokens; *n-gram run* = number of consecutive non-overlapping repeats (e.g. `j h j h j h` = bigram run 3; `ishq lara ishq lara ishq lara` = bigram/trigram run 3). Length ratio = `words(text_roman) / source_words(source_text)` with `[..]`/`(..)` annotations removed from source.

### 4.1 Short and long

| flag | rows | hours | % rows | train rows | test rows |
|---|---|---|---|---|---|
| 1 word (short hard) | 24 | 0.014 | 0.150 | 23 | 1 |
| ≤2 words | 104 | 0.055 | 0.650 |  |  |
| ≤3 words | 293 | 0.159 | 1.830 | 262 | 31 |
| ≥150 words | 353 | 3.302 | 2.200 |  |  |
| ≥200 words (long hard) | 11 | 0.062 | 0.070 | 11 | 0 |
| ≥250 words | 7 | 0.032 | 0.040 |  |  |

Word-count distribution: min 1, p1 3, median 45, mean 54.7, p90 119, p99 159, max 256. 1-word examples: `that` (SPEAKER_0048_COMEDY_SHOW_001461.wav, 2.0 s), `karenge` (SPEAKER_0179_COMEDY_SHOW_005304.wav, 1.65 s), `matlab` (SPEAKER_0220_COMEDY_SHOW_006732.wav, 1.51 s), `khaamosh` (SPEAKER_0255_COMEDY_SHOW_008062.wav, 2.16 s), `acha` (SPEAKER_0278_COMEDY_SHOW_008941.wav, 1.57 s), `marilyn` (SPEAKER_0281_COMEDY_SHOW_009153.wav, 1.25 s), `buri` (SPEAKER_0249_COMEDY_SHOW_007642.wav, 2.02 s), `ready` (SPEAKER_0024_DRAMA_000199.wav, 1.63 s), `50000` (SPEAKER_0143_DRAMA_001113.wav, 1.81 s), `laughter` (SPEAKER_0195_DRAMA_001748.wav, 3.2 s).

### 4.2 Repetition

| flag | rows | hours |
|---|---|---|
| word run ≥3 (soft when exactly 3) | 619 | 3.128 |
| word run ≥4 (hard) | 200 | 0.961 |
| word run ≥5 | 71 | 0.339 |
| bigram run ≥3 (hard) | 125 | 0.669 |
| bigram run ≥4 | 28 | 0.148 |
| trigram run ≥3 (hard) | 44 | 0.218 |
| trigram run ≥4 | 12 | 0.052 |
| **hard union** (word≥4 OR bigram≥3 OR trigram≥3) | 321 | 1.616 |
| word run ==3 only (soft, kept) | 411 | 2.126 |

Hard-union split: train 303 rows / 1.527 h, test 18 rows / 0.089 h. Longest word run in the corpus: 254 tokens. For context, non-consecutive repeats are much broader and mostly natural (`you know`, `i think`): any 2-gram ≥3× in 3,520 rows, 3-gram ≥3× in 857, 4-gram ≥3× in 233 — not used as a hard rule.

Top repetition examples:

| clip | split | dur s | words | word run | bigram run | trigram run | text excerpt |
|---|---|---|---|---|---|---|---|
| SPEAKER_0178_COMEDY_SHOW_005374.wav | train | 5.100 | 255 | 254×'wah' | 127×[wah wah] | 84×[wah wah wah] | bhai wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wa… |
| SPEAKER_0184_COMEDY_SHOW_005515.wav | train | 7.040 | 252 | 247×'tik' | 123×[tik tik] | 82×[tik tik tik] | okay awaaz aane lag gayi tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik ti… |
| SPEAKER_0055_INTERVIEW_003337.wav | train | 27.200 | 251 | 243×'scrub' | 121×[scrub scrub] | 81×[scrub scrub scrub] | khirdari khirdari si aur itne ache fruit base scrub scrub scrub scrub scrub scrub scrub scrub scrub scrub scrub scrub s… |
| SPEAKER_0058_FILM_000607.wav | train | 5.900 | 253 | 241×'b' | 120×[b b] | 80×[b b b] | o s waaste ke teri film di heroine koi hr a h b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b… |
| SPEAKER_0048_VLOGS_001034.wav | train | 22.300 | 255 | 239×'okay' | 119×[okay okay] | 79×[okay okay okay] | okay i did i did i did ab four aaya hai press the button labelled four okay okay okay okay okay okay okay okay okay oka… |
| SPEAKER_0192_INTERVIEW_011920.wav | train | 14.000 | 241 | 203×'ha' | 101×[ha ha] | 67×[ha ha ha] | wo agar suddenly koi aap se kahe ke aap hans ke dikhaein to hansna ek art hota hai aur jis tarah hum raag pe sa rega ma… |
| SPEAKER_0019_ROADSIDE_INTERVIEW_000562.wav | train | 11.200 | 128 | 127×'lobo' | 63×[lobo lobo] | 42×[lobo lobo lobo] | kya lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo … |
| SPEAKER_0019_INTERVIEW_000826.wav | train | 10.150 | 138 | 102×'9' | 51×[9 9] | 34×[9 9 9] | so good achi baat ye aur ek aur bohat important cheez jo maine observe ki ke ye gen z s jo hain na un ko branded wo jo … |
| SPEAKER_0001_ROADSIDE_INTERVIEW_000163.wav | train | 35.000 | 141 | 65×'nahi' | 32×[nahi nahi] | 21×[nahi nahi nahi] | chai is good chai is very very good paani matlab patti bohat tez hai patti ke hisaab se bohat fit hai lekin doodh bohat… |
| SPEAKER_0041_PODCAST_003351.wav | train | 14.500 | 36 | 14×'tun' | 7×[tun tun] | 4×[tun tun tun] | tun tun tun tun tun tun tun tun tun tun tun tun tun tun hello shark mera naam shehzad ghayas hai bachpan se hi mujhe ka… |
| SPEAKER_0474_FILM_005536.wav | test | 8.100 | 14 | 8×'bhaag' | 4×[bhaag bhaag] | 2×[bhaag bhaag bhaag] | abe bhaag cut cut cut cut bhaag bhaag bhaag bhaag bhaag bhaag bhaag bhaag |
| SPEAKER_0178_COMEDY_SHOW_005390.wav | train | 11.100 | 48 | 7×'pit' | 3×[pit pit] | 2×[pit pit pit] | neeche wali cheez ko tight kar lo aap to aap teerte rehte ho pit pit pit pit pit pit pit patti ye wo to kuch aur hi sce… |

### 4.3 Numeric loops

| flag | rows | hours |
|---|---|---|
| ≥20-digit token | 3 | 0.019 |
| same number repeated ≥4× consecutively | 3 | 0.017 |
| constant-step numeric run ≥12 tokens | 2 | 0.001 |
| ≥50% digit tokens (≥8 tokens) | 4 | 0.014 |
| **hard union** | 9 | 0.047 |
| soft: 8–19-digit token | 2 | 0.017 |
| soft: same number ×3 | 3 | 0.014 |
| soft: arithmetic run 5–11 | 3 | 0.022 |

Hard-union split: train 8 rows / 0.046 h, test 1 rows / 0.001 h. All hard-union rows:

| clip | split | dur s | words | digit toks | max len | same run | arith run | excerpt |
|---|---|---|---|---|---|---|---|---|
| SPEAKER_0010_FOOD_000232.wav | train | 2.100 | 54 | 50 | 4 | 1×1500 | 50 (step 100) | ye price aap ko 1500 1600 1700 1800 1900 2000 2100 2200 2300 2400 2500 2600 2700 2800 2900 3000 3100 3200 3300 3400 3500 3600 370… |
| SPEAKER_0019_INTERVIEW_000826.wav | train | 10.150 | 138 | 108 | 1 | 102×9 |  | so good achi baat ye aur ek aur bohat important cheez jo maine observe ki ke ye gen z s jo hain na un ko branded wo jo mehnge meh… |
| SPEAKER_0020_COMEDY_SHOW_000546.wav | train | 31.000 | 93 | 3 | 96 | 1×5 |  | abhi aap zikr bhi kar rahe thy ke wo nayi naare baazi waghaira ye wo kashmir mein main mushaira parh raha tha aise hi jese aap ta… |
| SPEAKER_0040_INTERVIEW_001783.wav | train | 35.000 | 87 | 83 | 2 | 1×20 |  | ans bas iks iks 20 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30 25 30… |
| SPEAKER_0056_FOOD_001224.wav | train | 17.200 | 34 | 6 | 203 | 2×15 |  | okay ho gaya ji okay ye aap ke saamne hai youtube premium se aaye hain 15 dollar 15 15 dollar aur watch page adds se aaye hain ji… |
| SPEAKER_0098_ROADSIDE_INTERVIEW_001992.wav | train | 29.930 | 137 | 14 | 5 | 4×12 |  | haan i think masla wohi hai na ke jab wo ek aap jaisa superstar instagram artist aata hai aur aa ke kahahta hai main ek series ba… |
| SPEAKER_0135_VLOGS_002870.wav | train | 21.320 | 78 | 5 | 2 | 5×24 |  | aa makeup artist hona bhi na asaan nahi hai theek hai but amma keh rahi hain to definitely i would love to do that theek hai ab h… |
| SPEAKER_0191_VLOGS_003597.wav | train | 20.180 | 40 | 1 | 195 | 1×500000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000 |  | basically ek myth ye hai ke agar aap gaari ke upar bohat zyada tape lagaate hain aur is tape se aap crane se gaari ko uthaane ki … |
| SPEAKER_0692_DRAMA_007270.wav | test | 2.560 | 52 | 51 | 4 | 1×1300 | 50 (step 1) | thirteen 1300 1301 1302 1303 1304 1305 1306 1307 1308 1309 1310 1311 1312 1313 1314 1315 1316 1317 1318 1319 1320 1321 1322 1323 … |

The soft cases are kept: `10000000` (crore) and `03366110002` (a phone number) are legitimate long numbers, and 5–11-token counts (e.g. `2 3 4 5 6 7 8 9 10 11 12 din baad`) are natural speech.

### 4.4 Length-ratio outliers

Ratio distribution (n=16,021): min 0.227, p1 0.818, p5 0.909, median 1.0, mean 0.99, p95 1.029, p99 1.125, max 51.5.

| threshold | rows | hours |
|---|---|---|
| < 0.4 | 7 | 0.014 |
| < 0.5 (hard) | 11 | 0.036 |
| [0.5, 0.6) (soft) | 18 | 0.037 |
| > 1.5 (soft) | 30 | 0.132 |
| > 2.0 (hard) | 18 | 0.071 |
| > 2.5 | 16 | 0.054 |
| > 3.0 | 13 | 0.035 |
| **hard union** (<0.5 or >2.0) | 29 | 0.107 |

Hard union: 29 rows / 0.107 h — low (<0.5): 11 rows / 0.036 h; high (>2.0): 18 rows / 0.071 h. Split: train 24 rows, test 5 rows. Most high-ratio rows are already repetition/numeric loops; low-ratio rows are mostly 1-word clips whose source contains fillers (`Um`, `Oh`, `[laughter]`), plus a few genuinely truncated/mismatched transcripts.

All length-ratio hard-union rows (clip, ratio, other hard flags, text excerpt):

| clip | split | dur s | words | source words | ratio | other hard flags | text excerpt |
|---|---|---|---|---|---|---|---|
| SPEAKER_0098_ROADSIDE_INTERVIEW_002127.wav | train | 25.000 | 25 | 110 | 0.227 | - | ion is pe hume jo hai wo an important thing in the world we re very grateful for that we re very grateful for… |
| SPEAKER_0001_ROADSIDE_INTERVIEW_000118.wav | train | 16.500 | 16 | 63 | 0.254 | - | 150 chalein gaye 350 left thank you ji thank you allah hafiz allah hafiz allah allah |
| SPEAKER_0179_COMEDY_SHOW_005304.wav | train | 1.650 | 1 | 3 | 0.333 | short_lt_min_words | karenge |
| SPEAKER_0281_COMEDY_SHOW_009153.wav | train | 1.250 | 1 | 3 | 0.333 | short_lt_min_words | marilyn |
| SPEAKER_0143_DRAMA_001113.wav | train | 1.810 | 1 | 3 | 0.333 | short_lt_min_words | 50000 |
| SPEAKER_0311_DRAMA_003507.wav | train | 1.530 | 1 | 3 | 0.333 | short_lt_min_words | 50000 |
| SPEAKER_0197_FILM_002093.wav | test | 3.040 | 1 | 3 | 0.333 | short_lt_min_words | chalein |
| SPEAKER_0064_VLOGS_001522.wav | train | 34.600 | 58 | 142 | 0.408 | - | luminous lageingi yahan pe aap dekh sakte ho ke maine lashes ko curl kar liya is ke baad yahan pe main settin… |
| SPEAKER_0275_COMEDY_SHOW_008537.wav | train | 7.100 | 5 | 12 | 0.417 | - | is ka matlab samajhe diya |
| SPEAKER_0191_VLOGS_003597.wav | train | 20.180 | 40 | 85 | 0.471 | numeric_loop | basically ek myth ye hai ke agar aap gaari ke upar bohat zyada tape lagaate hain aur is tape se aap crane se … |
| SPEAKER_0165_NEWS_001202.wav | test | 18.000 | 33 | 69 | 0.478 | - | aur t20 world cup mein shirkat ke liye english team ko sri lanka mein white baal series khelni hai dono chara… |
| SPEAKER_0033_FOOD_000768.wav | train | 28.000 | 235 | 113 | 2.080 | long_ge_max_words,repetition_loop | chalein ab hum tawa kabab ki sauce ready karte hain to is ke liye humne jo cheezein chahiye masalon mein humn… |
| SPEAKER_0091_INTERVIEW_005501.wav | train | 34.600 | 216 | 95 | 2.274 | long_ge_max_words | moisturizer awnighter mein logon ko aiki hota hai aur ye jo cream hai ye water base hai is se aap jitna bhi l… |
| SPEAKER_0064_FOOD_001421.wav | train | 35.000 | 256 | 101 | 2.535 | long_ge_max_words,repetition_loop | aa when i do i j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j h j … |
| SPEAKER_0055_INTERVIEW_003337.wav | train | 27.200 | 251 | 98 | 2.561 | long_ge_max_words,repetition_loop | khirdari khirdari si aur itne ache fruit base scrub scrub scrub scrub scrub scrub scrub scrub scrub scrub scr… |
| SPEAKER_0462_FILM_005465.wav | train | 4.000 | 3 | 1 | 3.000 | - | hanging action hanging |
| SPEAKER_0048_VLOGS_001034.wav | train | 22.300 | 255 | 82 | 3.110 | long_ge_max_words,repetition_loop | okay i did i did i did ab four aaya hai press the button labelled four okay okay okay okay okay okay okay oka… |
| SPEAKER_0019_INTERVIEW_000826.wav | train | 10.150 | 138 | 41 | 3.366 | repetition_loop,numeric_loop | so good achi baat ye aur ek aur bohat important cheez jo maine observe ki ke ye gen z s jo hain na un ko bran… |
| SPEAKER_0003_FILM_000018.wav | test | 19.100 | 132 | 39 | 3.385 | repetition_loop | ho dil mein zara space barha voice mein thora base barha phir ishq lara ishq lara ishq lara phir ishq lara is… |
| SPEAKER_0208_FILM_002564.wav | train | 11.000 | 256 | 74 | 3.459 | long_ge_max_words,repetition_loop | sa sa ni sa sa ni sa ni sa sa ni sa sa ni sa sa ni sa sa ni sa sa ni sa sa ni sa sa ni sa sa ni sa sa ni sa s… |
| SPEAKER_0003_FILM_000012.wav | test | 15.000 | 131 | 37 | 3.541 | repetition_loop | ye hota hai larka rapper banda kitni attitude dikha phir ishq lara ishq lara ishq lara phir ishq lara ishq la… |
| SPEAKER_0192_INTERVIEW_011920.wav | train | 14.000 | 241 | 48 | 5.021 | long_ge_max_words,repetition_loop | wo agar suddenly koi aap se kahe ke aap hans ke dikhaein to hansna ek art hota hai aur jis tarah hum raag pe … |
| SPEAKER_0019_ROADSIDE_INTERVIEW_000562.wav | train | 11.200 | 128 | 18 | 7.111 | repetition_loop | kya lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo lobo … |
| SPEAKER_0010_FOOD_000232.wav | train | 2.100 | 54 | 6 | 9.000 | numeric_loop | ye price aap ko 1500 1600 1700 1800 1900 2000 2100 2200 2300 2400 2500 2600 2700 2800 2900 3000 3100 3200 330… |
| SPEAKER_0692_DRAMA_007270.wav | test | 2.560 | 52 | 5 | 10.400 | numeric_loop | thirteen 1300 1301 1302 1303 1304 1305 1306 1307 1308 1309 1310 1311 1312 1313 1314 1315 1316 1317 1318 1319 … |
| SPEAKER_0184_COMEDY_SHOW_005515.wav | train | 7.040 | 252 | 20 | 12.600 | long_ge_max_words,repetition_loop | okay awaaz aane lag gayi tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik tik … |
| SPEAKER_0178_COMEDY_SHOW_005374.wav | train | 5.100 | 255 | 19 | 13.421 | long_ge_max_words,repetition_loop | bhai wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah wah … |
| SPEAKER_0058_FILM_000607.wav | train | 5.900 | 253 | 16 | 15.812 | long_ge_max_words,repetition_loop | o s waaste ke teri film di heroine koi hr a h b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b b… |
| SPEAKER_1455_DRAMA_013801.wav | train | 2.000 | 103 | 2 | 51.500 | repetition_loop | waalaikum assalam waalaikum assalam waalaikum assalam waalaikum assalam waalaikum assalam waalaikum assalam w… |

### 4.5 Hard-rule unions (independent flags; rows can violate several)

- Non-duration rules union (script, short, long, repetition, numeric, ratio): **424 rows / 2.133 h** (2.65% of rows) — train 396 rows / 1.994 h, test 28 rows / 0.139 h.
- Degeneration only (short, long, repetition, numeric, ratio — excluding script and duration): **358 rows / 1.699 h** (2.23% of rows) — train 337 rows / 1.603 h, test 21 rows / 0.095 h.
- Including duration >28 s (all hard rules): **3,308 rows / 29.060 h** (20.65% of rows).
- Rows with ≥2 hard text flags: 28; with ≥2 hard flags including duration: 138.

Pairwise overlap matrix (row counts):

| rule | duration_over_cap | non_ascii_script | short_lt_min_words | long_ge_max_words | repetition_loop | numeric_loop | length_ratio_outlier |
|---|---|---|---|---|---|---|---|
| duration_over_cap | 2,999 | 36 | 0 | 3 | 76 | 3 | 3 |
| non_ascii_script | 36 | 68 | 0 | 0 | 2 | 0 | 0 |
| short_lt_min_words | 0 | 0 | 24 | 0 | 0 | 0 | 5 |
| long_ge_max_words | 3 | 0 | 0 | 11 | 9 | 0 | 10 |
| repetition_loop | 76 | 2 | 0 | 9 | 321 | 4 | 14 |
| numeric_loop | 3 | 0 | 0 | 0 | 4 | 9 | 4 |
| length_ratio_outlier | 3 | 0 | 5 | 10 | 14 | 4 | 29 |

## 5. Exact duplicate texts

| key | unique texts | dup groups | rows in dup groups | redundant rows | redundant hours | max group | train dup groups (redundant) | test dup groups (redundant) |
|---|---|---|---|---|---|---|---|---|
| text_roman | 15,685 | 256 | 592 | 336 | 0.639 | 9 | 200 (247) | 16 (16) |
| roman_raw | 15,686 | 255 | 590 | 335 | 0.632 | 9 | 199 (246) | 16 (16) |

Cross-split exact overlap (`text_roman`): **73 distinct texts** appear in both train and test, covering **75 test rows (0.161 h)** and **118 train rows (0.220 h)**. These are different speakers saying the same line (drama dialogues such as `bye allah hafiz`), so they are content leakage even though speaker IDs are disjoint.

Top duplicate groups (`text_roman`):

| count | splits | categories | speakers | text | clips |
|---|---|---|---|---|---|
| 9 | test:1,train:8 | DRAMA,FOOD | 9 | bye allah hafiz | SPEAKER_1237_DRAMA_011751.wav, SPEAKER_0003_FOOD_000137.wav, SPEAKER_0017_FOOD_000425.wav, SPEAKER_0029_FOOD_000677.wav |
| 4 | train:4 | DRAMA | 4 | aap ki wajah se bohat hurt hue hain | SPEAKER_0731_DRAMA_007590.wav, SPEAKER_0756_DRAMA_007880.wav, SPEAKER_0785_DRAMA_008117.wav, SPEAKER_1156_DRAMA_011200.wav |
| 4 | train:4 | DRAMA | 4 | ary hello aap kaise | SPEAKER_0446_DRAMA_004999.wav, SPEAKER_0455_DRAMA_005265.wav, SPEAKER_0474_DRAMA_005502.wav, SPEAKER_1456_DRAMA_013840.wav |
| 4 | train:4 | DRAMA | 4 | aur waise bhi abhi engagement ki rasm start nahi hui hai to tumhe abhi se ghar jaane ki p… | SPEAKER_0446_DRAMA_005026.wav, SPEAKER_0455_DRAMA_005291.wav, SPEAKER_1197_DRAMA_011406.wav, SPEAKER_1201_DRAMA_011433.wav |
| 4 | test:1,train:3 | DRAMA | 4 | haan haan theek hai tum pareshan nahi ho main tumhe khud call kar lungi aur apna bohat kh… | SPEAKER_1121_DRAMA_010986.wav, SPEAKER_0770_DRAMA_008050.wav, SPEAKER_0799_DRAMA_008285.wav, SPEAKER_0728_DRAMA_007801.wav |
| 4 | train:4 | DRAMA | 1 | hello viewers drama serial ke aaghaaz ek kahaani jo gaon ke saada magar hunrimand larki z… | SPEAKER_0898_DRAMA_009095.wav, SPEAKER_0898_DRAMA_009125.wav, SPEAKER_0898_DRAMA_009155.wav, SPEAKER_0898_DRAMA_009165.wav |
| 4 | test:1,train:3 | DRAMA | 4 | ice cream mein khaoungi ya tum khaoge | SPEAKER_0737_DRAMA_007661.wav, SPEAKER_0790_DRAMA_008182.wav, SPEAKER_1026_DRAMA_010327.wav, SPEAKER_0761_DRAMA_007947.wav |
| 4 | test:1,train:3 | DRAMA | 4 | just relax theek ho jaayega | SPEAKER_0447_DRAMA_005165.wav, SPEAKER_0462_DRAMA_005422.wav, SPEAKER_0482_DRAMA_005657.wav, SPEAKER_1402_DRAMA_013441.wav |
| 4 | train:4 | DRAMA | 4 | lekin please abhi abhi mat socho un cheezon ke baare mein | SPEAKER_0010_DRAMA_000126.wav, SPEAKER_0293_DRAMA_003160.wav, SPEAKER_1174_DRAMA_011283.wav, SPEAKER_1172_DRAMA_011272.wav |
| 4 | test:1,train:3 | DRAMA | 4 | mama wo main medicines lene ja rahi thi | SPEAKER_0728_DRAMA_007777.wav, SPEAKER_0799_DRAMA_008261.wav, SPEAKER_0770_DRAMA_008026.wav, SPEAKER_1121_DRAMA_010961.wav |
| 4 | test:1,train:3 | DRAMA | 4 | mera job interview hai dua karna ke meri selection ho jaaye | SPEAKER_0113_DRAMA_000859.wav, SPEAKER_0451_DRAMA_005236.wav, SPEAKER_0472_DRAMA_005474.wav, SPEAKER_0491_DRAMA_005708.wav |
| 4 | train:4 | DRAMA | 4 | mujhe aap ki ye baat bohat achi lagti hai ke aap doosron ko respect deti hain | SPEAKER_0322_DRAMA_003706.wav, SPEAKER_0447_DRAMA_005248.wav, SPEAKER_0471_DRAMA_005486.wav, SPEAKER_0490_DRAMA_005720.wav |

13-gram content overlap on the raw manifest (train/test):

| measure | rows | hours | % of split |
|---|---|---|---|
| test rows sharing ≥1 13-gram with train | 237 | 1.112 | 23.700 |
| train rows sharing ≥1 13-gram with test | 310 | 1.311 | 2.060 |
| train rows sharing ≥1 13-gram with another train row | 1,252 | 5.277 | 8.330 |
| test rows sharing ≥1 13-gram with another test row | 118 | 0.612 | 11.800 |
| after ≤28 s only: test rows sharing with train | 176 | 0.569 |  |
| after ≤28 s only: train rows sharing with test | 242 | 0.694 |  |

## 6. Apostrophes and contractions

- `roman_raw`: **2,048 rows** (11.540 h, 12.78%) contain any ASCII apostrophe; word-internal apostrophes (`letter'letter`) occur in 2,040 rows with 3,482 tokens and 140 distinct forms. Contraction-like forms: 3,333 tokens; possessive/other (`god's`, `pakistan's`, `ma'am`, …): 149 tokens. Curly apostrophes: 0 rows. Uppercase letters in roman_raw: 89 rows (0.574 h).
- `text_roman`: **0 rows with any apostrophe**; **1,969 rows (12.29%, 11.074 h) contain split contractions** (3,333 pairs; train 1922 rows, test 47 rows). All **1969/1969** rows are recovered from `roman_raw`.
- `text_roman != lower(roman_raw)` in 2,141 rows (apostrophes/punctuation/non-ASCII); the cleaned manifest restores apostrophes in 1,308 train rows and 41 test rows.

Top split-contraction patterns in `text_roman` (rows containing the pattern; one row can contain several):

| split form | restored | rows | occurrences | hours | train rows | test rows |
|---|---|---|---|---|---|---|
| it s | it's | 584 | 794 | 3.509 | 574 | 10 |
| i m | i'm | 345 | 434 | 1.800 | 338 | 7 |
| don t | don't | 319 | 355 | 1.737 | 306 | 13 |
| let s | let's | 257 | 285 | 1.828 | 250 | 7 |
| that s | that's | 238 | 278 | 1.344 | 234 | 4 |
| you re | you're | 125 | 154 | 0.693 | 124 | 1 |
| we re | we're | 73 | 92 | 0.459 | 73 | 0 |
| there s | there's | 72 | 88 | 0.491 | 72 | 0 |
| i ve | i've | 65 | 78 | 0.401 | 64 | 1 |
| he s | he's | 65 | 88 | 0.410 | 64 | 1 |
| what s | what's | 61 | 67 | 0.301 | 58 | 3 |
| i ll | i'll | 58 | 66 | 0.309 | 58 | 0 |
| can t | can't | 57 | 72 | 0.315 | 55 | 2 |
| they re | they're | 53 | 67 | 0.334 | 53 | 0 |
| you ve | you've | 33 | 41 | 0.194 | 33 | 0 |
| we ll | we'll | 32 | 37 | 0.189 | 32 | 0 |
| she s | she's | 29 | 38 | 0.151 | 28 | 1 |
| doesn t | doesn't | 23 | 24 | 0.133 | 22 | 1 |
| you ll | you'll | 20 | 24 | 0.116 | 19 | 1 |
| we ve | we've | 20 | 26 | 0.161 | 19 | 1 |

`ma am` → `ma'am`: 10 rows, 11 occurrences (train 9, test 1). Fragment tokens left in `text_roman`: `s` 1,893, `t` 662, `m` 458, `re` 349, `ve` 166, `ll` 145, `d` 123.

Top apostrophe forms in `roman_raw`: `it's` 794, `i'm` 434, `don't` 355, `let's` 285, `that's` 278, `you're` 154, `we're` 92, `there's` 88, `he's` 88, `i've` 78, `can't` 72, `they're` 67, `what's` 67, `i'll` 66, `you've` 41, `she's` 38, `we'll` 37, `we've` 26, `you'll` 24, `doesn't` 24.

## 7. Numbers and number words

- **Digits (`text_roman`):** 3,028 rows (18.90%, 19.079 h) contain at least one digit; 6,418 digit tokens, 356 distinct. Rows with ≥5 digit tokens: 201; ≥10: 24; ≥20: 4 (max 108 in one row). Top tokens: `2` 1011, `3` 651, `4` 429, `5` 411, `10` 354, `9` 213, `8` 213, `6` 203, `20` 199, `25` 181, `12` 159, `30` 155.
- **English number words:** 1,196 rows (7.47%, 7.658 h), 2,312 tokens, 36 distinct; top: `one` 716, `two` 238, `three` 191, `lakh` 182, `four` 110, `five` 108, `million` 106, `half` 95, `six` 72, `seven` 63, `crore` 49, `ten` 43.
- **Urdu number words:** 5,221 rows (32.59%, 31.716 h), 8,807 tokens, 18 distinct. These counts are dominated by `ek` (7,479) and `do` (945), which are ambiguous (indefinite article / English verb). Excluding `ek, do, char, sau, lakh, crore`: 108 rows, 126 tokens; top: `teen` 34, `terah` 19, `chaar` 17, `sattar` 12, `hazaar` 11, `che` 9, `paanch` 8, `chhe` 5, `solah` 5, `panch` 3.
- **Any number signal** (digit, English or Urdu number word): 7,119 rows (44.44%, 41.751 h).
- **Source mismatch:** `source_text` has ASCII digits in only 855 rows (plus 6 rows with Urdu-extended digits), while **2,173 rows (13.172 h) contain digits in `text_roman` that are not ASCII digits in `source_text`** — the romanizer converted many number words to digits (e.g. `do` → `2`, `pachas hazar` → `50000`). This is a major number-normalization drift to verify in WP-VER.
- Alphanumeric tokens (`24th`, `80s`, `9mm`, …): 98 rows (0.656 h); examples: `006789642x`, `100k`, `100x`, `10th`, `12wein`, `13th`, `13wen`, `146th`, `14th`, `15th`, `18th`, `1930s`, `1950s`, `1960s`, `1980s`.

| combination | rows | hours |
|---|---|---|
| digit_only | 1,308 | 6.784 |
| english_number_word_only | 399 | 2.020 |
| urdu_number_word_only | 3,422 | 18.818 |
| digit_and_english_word | 191 | 1.230 |
| digit_and_urdu_word | 1,193 | 8.491 |
| english_and_urdu_word | 270 | 1.833 |
| all_three | 336 | 2.574 |

## 8. Speakers

**2,118 distinct speakers** (1,754 train, 364 test, **overlap 0**). Clips per speaker overall: min 1, median 2.0, mean 7.56, p90 19.0, max 185. Buckets: {'1': 750, '2-4': 709, '5-9': 243, '10-19': 206, '20-49': 162, '50-99': 39, '100+': 9}.

**train:** 1,754 speakers, 15,021 rows, 63.653 h. Clips/speaker: min 1, median 3.0, mean 8.56, p90 22.0, p99 78.47, max 185. Speakers with >5 clips: 545 (12,587 rows / 56.405 h, 88.61% of train hours). Largest speaker share of train hours: 1.84%.

| speaker | rows | hours | % split hours | categories |
|---|---|---|---|---|
| PODCAST/SPEAKER_0040 | 185 | 1.169 | 1.840 | PODCAST |
| PODCAST/SPEAKER_0038 | 175 | 0.905 | 1.420 | PODCAST |
| COMEDY_SHOW/SPEAKER_0172 | 151 | 0.369 | 0.580 | COMEDY_SHOW |
| COMEDY_SHOW/SPEAKER_0281 | 147 | 0.227 | 0.360 | COMEDY_SHOW |
| COMEDY_SHOW/SPEAKER_0279 | 141 | 0.220 | 0.350 | COMEDY_SHOW |
| ROADSIDE_INTERVIEW/SPEAKER_0098 | 124 | 0.734 | 1.150 | ROADSIDE_INTERVIEW |
| INTERVIEW/SPEAKER_0184 | 124 | 0.719 | 1.130 | INTERVIEW |
| PODCAST/SPEAKER_0029 | 116 | 0.871 | 1.370 | PODCAST |

**test:** 364 speakers, 1,000 rows, 3.876 h. Clips/speaker: min 1, median 1.0, mean 2.75, p90 5.0, p99 19.74, max 35. Speakers with >5 clips: 32 (417 rows / 1.806 h, 46.61% of test hours). Largest speaker share of test hours: 5.93%.

| speaker | rows | hours | % split hours | categories |
|---|---|---|---|---|
| NEWS/SPEAKER_0104 | 35 | 0.230 | 5.940 | NEWS |
| COMEDY_SHOW/SPEAKER_0215 | 33 | 0.079 | 2.040 | COMEDY_SHOW |
| NEWS/SPEAKER_0004 | 28 | 0.196 | 5.060 | NEWS |
| FILM/SPEAKER_0210 | 21 | 0.034 | 0.870 | FILM |
| NEWS/SPEAKER_0280 | 19 | 0.099 | 2.560 | NEWS |
| NEWS/SPEAKER_0008 | 18 | 0.093 | 2.410 | NEWS |
| DRAMA/SPEAKER_1007 | 18 | 0.027 | 0.700 | DRAMA |
| FOOD/SPEAKER_0099 | 17 | 0.147 | 3.790 | FOOD |

Test-set constraints vs blueprint: ≥120 speakers → **364 speakers (pass)**; ≤5 clips/speaker → **fails** (32 test speakers have >5 clips); no speaker >5% of test hours → **fails** (largest speaker = 5.93% of test hours). These are upstream split properties; WP-SPLIT must resplit by speaker/content components.

## 9. Overlap with `benchmark_urduSpeech_test.jsonl`

- Benchmark: **1,000 rows / 3.876 h**, 364 speakers, source `us-cs-test`, columns `audio, text, source_text, speaker, category, duration_s, source`.
- Matching: audio found in manifest **1,000/1,000** (clip basename 1,000/1,000); all in manifest split `test` (1,000/1,000); manifest test rows present in benchmark **1,000/1,000**. Fields equal: speaker 1,000, category 1,000, duration 1,000, source_text 1,000 (all /1,000).
- Benchmark `text` == manifest `text_roman` for **1,000/1,000** rows (100.00%); it equals `roman_raw` for only 923/1,000 rows (so the benchmark ships the lossy apostrophe-split form, e.g. `it s` instead of `it's`).
- Benchmark durations: min 1.0, median 10.18, p90 34.5, max 47.0 s; **>28 s: 185 rows / 1.750 h**; **>30 s: 175 rows / 1.669 h** (the benchmark itself violates the 28 s cap for 18.5% of its rows).
- **Leakage in the raw manifest:** train rows with an exact benchmark text: **118 rows / 0.220 h** (after hard filters + within-train exact dedup, 71 of these train rows remain and are removed by `clean_us_cs.py`); benchmark rows whose exact text appears in train: **75 rows** (73 distinct texts). 13-gram: **237 benchmark rows (1.112 h, 23.7%) share a 13-gram with train**, and **310 train rows (1.311 h) share a 13-gram with the benchmark**.
- **Conclusion:** the benchmark is the manifest's own test split, not an independent external benchmark. Keep the file untouched for comparability, but report scores on it as *in-distribution test with known content overlap*, and use the cleaned test manifest (781 rows / 2.045 h, 0 exact/13-gram train overlap) or a freshly human-verified test set for release claims.

## 10. Cleaning simulation (`clean_us_cs.py` v1.0.0)

Rules applied in order (precedence for attribution): duration >28.0 s → non-ASCII script → short <2 words → long ≥200 words → repetition loop → numeric loop → length-ratio outlier (<0.5 or >2.0) → exact dedup (within split + cross-split train leak) → 13-gram cross-split dedup (train rows sharing a shingle with kept clean test rows).

| hard flag | independent rows | independent hours | % rows | dropped (primary) | dropped hours |
|---|---|---|---|---|---|
| duration_over_cap | 2,999 | 28.000 | 18.720 | 2,999 | 28.000 |
| numeric_loop | 9 | 0.047 | 0.060 | 4 | 0.012 |
| non_ascii_script | 68 | 0.449 | 0.420 | 32 | 0.107 |
| repetition_loop | 321 | 1.616 | 2.000 | 236 | 0.874 |
| length_ratio_outlier | 29 | 0.107 | 0.180 | 5 | 0.020 |
| long_ge_max_words | 11 | 0.062 | 0.070 | 8 | 0.034 |
| short_lt_min_words | 24 | 0.014 | 0.150 | 24 | 0.014 |
| **total dropped** |  |  |  | 3,308 | 29.060 |
| **passed hard filters** | 12,713 | 38.468 | 79.350 |  |  |

Hard-filter drops by split (primary reason):

| split | input rows | input hours | dropped rows | dropped hours | passed rows | passed hours | duration_over_cap | non_ascii_script | repetition_loop | long_ge_max_words | numeric_loop | length_ratio_outlier | short_lt_min_words |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 15,021 | 63.653 | 3,105 | 27.265 | 11,916 | 36.388 | 2,814 | 29 | 224 | 8 | 3 | 4 | 23 |
| test | 1,000 | 3.876 | 203 | 1.795 | 797 | 2.080 | 185 | 3 | 12 | 0 | 1 | 1 | 1 |

**Exact dedup:** within-train −235 rows / 0.375 h; within-test −16 rows / 0.035 h; cross-split train rows removed (text matches a kept clean test row) −71 rows / 0.138 h. Before dedup, 116 train rows and 73 test rows shared exact text across splits.

**13-gram dedup (mode `cross`, n=13):** before removal 106 test rows and 117 train rows (0.470 h) shared a 13-gram across splits; removed **117 train rows / 0.470 h**; residual after: 0 train rows, 0 test rows. Test rows still sharing a 13-gram with another test row (kept; test is never dropped for n-gram overlap): 48.

Final cleaned manifests (default run):

| split | rows | hours | speakers | speaker overlap |
|---|---|---|---|---|
| train | 11,493 | 35.405 | 1,579 | 0 |
| test | 781 | 2.045 | 323 | 0 |
| total | 12,274 | 37.450 | 1,902 | 0 |

| category | clean train rows | clean train hours | clean test rows | clean test hours |
|---|---|---|---|---|
| COMEDY_SHOW | 3,680 | 7.966 | 52 | 0.132 |
| DRAMA | 1,420 | 2.340 | 363 | 0.641 |
| FILM | 1,050 | 1.548 | 142 | 0.221 |
| FOOD | 625 | 1.623 | 7 | 0.016 |
| INTERVIEW | 2,411 | 11.213 | 3 | 0.020 |
| NEWS | 195 | 0.949 | 180 | 0.862 |
| PODCAST | 1,002 | 4.734 | 0 | 0.000 |
| POETRY | 30 | 0.139 | 21 | 0.090 |
| PROSES | 5 | 0.023 | 3 | 0.014 |
| ROADSIDE_INTERVIEW | 579 | 2.642 | 7 | 0.035 |
| VLOGS | 329 | 1.434 | 3 | 0.014 |
| YOUTUBE_REVIEW | 167 | 0.793 | 0 | 0.000 |

Retained soft QC flags in cleaned output: `long_ge_150_words` 5, `numeric_run_soft` 4, `ratio_borderline_high` 6, `ratio_borderline_low` 1, `short_le_3_words` 247, `word_run_3` 305.

Dedup scenarios (same hard filters):

| scenario | train rows | train hours | test rows | test hours | total rows | total hours | note |
|---|---|---|---|---|---|---|---|
| ngram_off | 11,610 | 35.876 | 781 | 2.045 | 12,391 | 37.921 | no 13-gram removal; 117 train rows (0.470 h) still share a 13-gram with test |
| ngram_cross | 11,493 | 35.405 | 781 | 2.045 | 12,274 | 37.450 | DEFAULT: drop train rows sharing a 13-gram with kept clean test rows (0 residual) |
| ngram_within | 11,336 | 34.850 | 781 | 2.045 | 12,117 | 36.895 | greedy 13-gram dedup within train only; cross-split leak remains |
| ngram_all | 11,237 | 34.446 | 781 | 2.045 | 12,018 | 36.491 | cross-split removal + greedy 13-gram dedup within train |
| exact_off_ngram_cross | 11,677 | 35.707 | 797 | 2.080 | 12,474 | 37.788 | exact dedup disabled; 13-gram cross-split removal still on |

Note: `ngram_cross` is the default and is what produced `cleaned_train.jsonl` / `cleaned_test.jsonl`. `ngram_within` and `ngram_all` trade additional train hours for within-train de-duplication; `ngram_off` keeps 117 train rows that leak test 13-grams. `clean_us_cs.py` writes `cleaned_train.jsonl`, `cleaned_test.jsonl`, `cleaned_dropped.jsonl`, and `clean_summary.json` in this folder.

## 11. Findings that change the plan

1. **Use `roman_raw`, not `text_roman`, as the transcript base.** `text_roman` is a lossy ASCII fold: it splits every contraction (1,969 rows) and silently deletes non-ASCII words (68 rows). `roman_raw` keeps apostrophes and exposes script problems.
2. **The 28 s cap removes 41.5% of US-CS hours** (28.000 h of 67.529 h). Chunking >28 s clips at pauses (blueprint stage 2) would recover most of that audio; dropping them leaves ~38.5 h before dedup and ~35.4 h train / 2.0 h test after dedup. Budget US-CS at ~35–38 h for v1.0 unless chunking is implemented.
3. **The official test split is not content-disjoint from train.** 73 exact texts and 237 test rows (13-grams) overlap train. WP-SPLIT must resplit by speaker/content components; until then, use `clean_us_cs.py --ngram-dedup cross` (removes 117 train rows / 0.470 h) and do not call the test score an external benchmark.
4. **Test split is category- and speaker-skewed upstream:** 364 speakers is fine, but 32 test speakers have >5 clips and the largest speaker has 5.93% of test hours (both fail blueprint test constraints). DRAMA (390 rows) and NEWS (294) make up 68.4% of test rows, while PODCAST (1,564 train rows), YOUTUBE_REVIEW (487 train rows) have **zero** test rows. Cap test clips per speaker at ≤5 and resplit stratified in WP-SPLIT.
5. **Number drift is large:** 2,173 rows contain digits in roman that have no ASCII digits in the Urdu source. WP-VER should check number tokens (and English islands) against `source_text` rather than trusting the single romanizer; the blueprint's K=4–5 multi-model consensus is needed.
6. **Duplicates are real dialogue repeats across speakers, not just noise:** 256 exact-duplicate groups (336 redundant rows) and 1,252 train rows sharing a 13-gram with another train row. Within-train dedup at 13-gram level is optional in `clean_us_cs.py` (`--ngram-dedup all`); decide with WP-SPLIT whether to drop or keep.

