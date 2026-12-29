# OET-RV: place/group generic-noun consistency plan

Survey date: 12-11-2026 (all `OET-RV_*.ESFM` except FRT/INT; `\rem` lines excluded; counts are occurrences after stripping word numbers and `\add` markers).

## Target style

* Proper noun first, then the generic noun in **lower case**: `Yarden river`, `Palm city`, `Galil lake`, `Yehudah tribe`.
* A Hebrew/Greek-form name may carry the traditional form in between: `Yarden \add !(Jordan)\add* river`.
* If the generic noun is supplied by the translator, it goes in `\add`: `Salamis \add town\add*` (not `\add the town of\add* Salamis`).
* Articles: rivers, seas, lakes, valleys and tribes keep *the* (`the Yarden river`, `the Yehudah tribe`); cities, towns and villages normally don't (`in Salamis \add town\add*`). This matches current majority usage (river: 96 with *the* vs 2 without; city: 9 vs 68).

The target form is already the majority in most places: `X \add city\add*` ×102, `X \add river\add*` ×68, `Yarden (Jordan) river` ×57, `X kingdom` ×562.

## What needs changing

### 1. Rivers (~70) — **done 12-11-2026** (70 lines, 22 books; `the River` for the Perat in ES2 ×3 and JDT `the river of Mitsrayim` left as is)
| Current | Count | Change to |
|---|---|---|
| `Yarden (Jordan) River` / `Yarden River` | 37 | `Yarden … river` |
| `Perat (Euphrates) River` | 18 | `Perat … river` |
| `Nile River`, `Arnon River`, `Gozan River`, `Kishon River` | 9 | lower-case `river` |
| `River Yarden` (JOS intro ×2), `River Perat` (REV 16:12) | 3 | `Yarden river`, `Perat river` |
| `the river of Gozan` (KI2) | 1 | `the Gozan river` |
| `Jordan river` (1×, untransliterated) | 1 | `Yarden \add !(Jordan)\add* river` |

`the river of Mitsrayim` and `Mitsrayim's (Egypt's) river` (the Wadi of Egypt boundary stream) are genitive, not apposition—leave, or decide on one form separately.

### 2. Seas and lakes (~80) — **done 13-11-2026** (71 lines, 20 books; temple basin ‘The Sea’ and ‘Dead Sea Scrolls’ left as is; `Sea of the Desert` → `Aravah sea`; DEU 3:17 `Aravah lake` → `Aravah sea`)
| Current | Count | Change to |
|---|---|---|
| `Red Sea` | 26 | `Red sea` (4 already) |
| `Mediterranean Sea` | 14 | `Mediterranean sea` (6 already) |
| `Dead Sea`, `Salt Sea`, `Salt (Dead) Sea` | 22 | `Dead sea`, `Salt sea` |
| `Sea of Aravah`, `Sea of the Aravah` | 3 | `Aravah sea` (or `Aravah lake`—1 already exists) |
| `Sea of the Desert` (KI2 14:25) | 1 | `Aravah sea` / `Desert sea` |
| `Adrias Sea` (ACT 27:27) | 1 | `Adrias sea` |
| `Lake Galil` / `Galil Lake` | 10 | `Galil lake` |
| `Lake Kineret` | 2 | `Kineret lake` |

**Salt sea, done 13-11-2026** (18 lines, 8 books). All Dead/Salt/Aravah sea references are now `Salt \add !(Dead)\add* sea`. Where the Hebrew has only *yam ha'aravah* (DEU 4:49, KI2 14:25), the form is `Salt \add !(Dead, Heb. Aravah)\add* sea`. Where the Hebrew gives both names (*yam ha'aravah yam hammelaḥ*: DEU 3:17, JOS 3:16, 12:3), it stays as `the Aravah sea (the Salt \add !(Dead)\add* sea)`. The `!(…)` gloss is left out within ten lines of an earlier one (EZE 47:9–11, JOS 15:5). Where the Hebrew has only "the sea" (JOS 15:5b, 2Ch 20:2), `Salt` is in `\add`. The ISA 21:8 footnote now reads `Salt \+add !(Dead)\+add* sea scrolls`. Hebrew *hayyam haqqadmoni* (EZE 47:18, JOL 2:20, ZEC 14:8) → `Salt \add !(Dead, Heb. eastern)\add* sea`; *hayyam ha'aḥaron* (DEU 11:24, 34:2, JOL 2:20, ZEC 14:8) → `Mediterranean \add !(Heb. western)\add* sea` (both glosses kept where the two seas occur together, since they're different glosses).

### 3. Cities, towns, villages (~100) — **done 13-11-2026** (93 lines, 26 books). Left as is: adjective- or possessive-modified forms (`the capital city of Shushan` ×9, `the Pelishti city of Gat`, `the famous city of Bavel`, `his town of Ramah`, `David's town of Beyt-Lehem`, …), people-group genitives, `this city of Yerushalem` (KI2 23:27), OBA 9 (vocative `you the city of Teyman`) and MAT 10:5 (`the city of Shomron` = ‘a Samaritan town’) for translator review. 15 separately numbered articles (`the¦N`) before the generic were dropped.
| Current | Count | Change to |
|---|---|---|
| `the city of X` (numbered *city*) — Shushan ×17, Yerushalem ×5, Nineveh ×4, Tsor ×5, Bavel ×3, Shekem, Haran, Gat, Gibton, Ur, … | ~70 | `X city` |
| `\add the city of\add* X` / `\add city of\add*` | 17 | `X \add city\add*` |
| `\add the town of\add* X` (Salamis, Nazaret, Beyt-Lehem, Kafarnaoum, …) | ~20 | `X \add town\add*` |
| `the village of X` (Emmaous, Beyt-Ania) | 3 | `X village` |
| `Palm City`, `Eylot City`, `Yerushalem City`, `Yeriho City` | 7 | lower-case `city` |
| `the city of David` ×18, `‘City of David’` ×23 (mostly CH2/KI1), `David's City` ×1 | ~42 | `David's city` (3 already; also 3× `David's town` to decide) |

Leave plurals and people-group genitives (`the cities of Yehudah`, `the city of the Yevusim`, `city of the Spartans`).

### 4. Tribes (~130) — **done 13-11-2026** (116 lines, 24 books; singular `tribe of X` and `half-tribe of X` only, no word numbers lost). Plural name lists done the same day (33 lines in 7 books: `the Re'uven, Gad, and Zevulun tribes`; `the Re'uven and Gad tribes, and the Menasheh half-tribe`). Left as is: genitive `tribes of Yisrael/Ya'akov`, interrupted lists in 2Ch 34:6 & 34:9 and the REV 7:5–8 list, ES1 5:66 & 9:5 (`the tribe of Yehudah and Benyamin`), TOB 1:4, NUM 34:14 (`half-tribe of Yosef's son Menasheh`).
`the tribe of X` → `the X tribe` (19× Yehudah, 16× Benyamin, 20× Menasheh, 9× Re'uven, 7× Levi, 7× Gad, 6× each Shim'on, Naftali, Dan, …). `the X tribe` already occurs 52×. Includes `\add the tribe of\add*` ×14.

### 5. Valleys, plains, wilderness, islands, provinces (~70) — **done 13-11-2026** (93 lines, 30 books; also ports/harbours, `Gihon spring`, `Yabok stream`, `Dragon well`, `Sinay peninsula`, `Second district`). Left as is: `King's Valley`, ‘Slaughter Valley’, `Valley of Vision/Tears`, `Levanon Forest Hall/House`, people-group regions (`the region of the Amorim`), `a province of Rome/Makedonia`, `the Roman province of Makedonia`, GEN 13:10 (`the plain of the Yarden \add river valley\add*`), GEN 26:1 (`Gerar, the region of Avimelek, the Pelishtim king`), 1Ma 5:68 (`the plains of Edom, Azotos, and Yavneh`), `hill/mountain of God`, `the hill of Yerushalem`. **Kingdoms done 13-11-2026** (27 lines, 11 books): nations → `the Yisrael kingdom`, `the northern Yisrael kingdom`, `the Paras kingdom`; people → `Og's kingdom`, `David's kingdom`, `Ahashverosh's kingdom`. Left as is: JOS 12:5, 13:27, 13:30 (`the kingdom of Sihon/Og (the king of …)`), `the kingdom of the Hellains (Greeks)` (1Ma).
* Capitalised `X Valley` ×27 (Hinom, Akor, Salt, Sidim, Sukot, Berakah, Refaim, …) → `X valley`; `Valley of Ben-Hinom` / `Valley of Yeriho` → `Ben-Hinom valley`, `Yeriho valley`. Keep figurative names separate (see decisions).
* `Sharon Plain`, `Plain of Sharon`, `Great Plain` (1Ma), `plain of X` ×10 → `X plain`.
* `wilderness of Tsin/Tekoa/Kadesh` → `X wilderness` (43 already in that form).
* `Patmos Island`, `island of Kupros/Melitai/Kaftor` → `X island`.
* `province of X` ×25 (Asia Minor ×7, Bavel ×7, Akaia, Makedonia, …) → `X province`; `region of X` ×18 → `X region` (170 already); `kingdom of Yisrael/Yehudah/…` ×44 → `X kingdom` (562 already).

## Decisions needed before editing

1. ~~**`Mt. X` (183 occurrences, 22 books).**~~ **Decided 12-11-2026: keep `Mt. X`** (natural modern English); no change.
2. **Gates, towers, pools (~65).** **Decided: lower-case** (`Fish gate`, `Sheep gate`, `Hananel tower`, `Siloam pool`, `Valley gate`). **Done 13-11-2026** (48 lines, 11 books; also `the Shekem tower`, `David's tower`, `the Levanon tower`, `the Bat Rabbim gate`, `the Ovens tower`, `the upper Benyamin gate`, `the Asphar pool`).
3. **`Red Sea` / `Dead Sea` / `Mediterranean Sea`.** **Decided: lower-case** (`Red sea`, `Dead sea`, `Salt sea`, `Mediterranean sea`).
4. **`the land of X` (~150) and `the country of X` (~43).** **Done 13-11-2026** (128 lines, 27 books; `all the land of X` → `all of X`; `the hill country of X` → `the X hill country`; 106 *land/country* word numbers dropped with the word. Left as is: `the beautiful land of Yisrael` (DAN ×3), `the land of Bashan's King Og` (DEU 3:8), `the land of Ham` (PSA ×3), `the land of Toviyah` (1Ma 5:13), `Land of Zevulun and land of Naftali` (MAT 4:15 quotation), and all people-group genitives such as `the land of the Kasdim/Pelishtim/Amorim`, which are not appositions.) **Decided: shorten to just `X`** (`out of Mitsrayim`, `into Kena'an`). The *land*/*country* word number is dropped. Where X is a people group (`the land of the Kasdim/Pelishtim/Amorim`), plain `X` doesn't work, so these are done by hand (e.g. `the Kasdim's land`, or the region name) and listed for review.
5. **Figurative or building names**: `Valley of Vision` (ISA 22), `Valley of Tears` (PSA 84:6), `Levanon Forest Hall`, `Field of Daggers` (2Sa 2:16), `King's Valley`. Default: leave these.
6. **Bethlehem.** **Decided: keep `David's town`** (LUK 2); Jerusalem's citadel becomes `David's city`.

## Exclusions

* `\rem` (and `\zalt_…`) lines: never edited.
* Footnotes that explain a traditional name (e.g. JHN 6:1 ‘Lake Tiberias’ rather than ‘Lake Galilee’) stay as they are. Other footnote hits are optional.
* `\x` cross-references: no change.
* Sentence-initial *The* + generic (`The Sea`, `The River`) used alone: no change.

## Method

1. Commit or stash the current uncommitted RV changes so this sweep is a separate, reviewable diff.
2. Write `scripts/reorder_RV_place_generics.py` (dry-run by default) that works on each ESFM line **with word numbers intact**, so numbers move with their words:
   * `the¦43270 tribe¦43270 of¦43270 Yehudah¦43271 \add !(Judah¦43271)\add*` → `the¦43270 Yehudah¦43271 \add !(Judah¦43271)\add* tribe¦43270` (the *of* token is dropped; *tribe* and *of* often share a number, so nothing is lost).
   * `\add the town of\add* Salamis¦91881` → `Salamis¦91881 \add town\add*`.
   * `the¦212408 Palm¦212410 City¦212408` → `the¦212408 Palm¦212410 city¦212408` (case change only).
   * Names may include hyphens, apostrophes, `\add !(…)\add*` glosses and an `\nd`/`\wj` wrapper—the match must keep `\wj` spans balanced.
3. Run in phases by category (1→5, then any decisions you approve), printing a before/after diff for each phase for you to review.
4. Handle residual cases by hand: lines where the name is followed by a parenthetical clause (`the river of Gozan (where they still are…)`), titles and `\io`/`\ior` intro lines, and `\s1` headings.
5. Bump the last number of the `\id` version in every changed file.
6. Re-run the survey script (to be saved as `scripts/survey_RV_place_generics.py`) to confirm no remaining hits outside exclusions, then regenerate exports.

## Estimated size

About 450–500 edits for categories 1–5, plus up to ~260 more depending on decisions 2–4.
