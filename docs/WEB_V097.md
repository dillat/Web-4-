# «Каша из топора» / RecipeNER v0.9.7

Update over v0.9.6. No new model training, no new mandatory dependencies, no changes to frozen NER scripts or weights. `pymorphy3` remains the morphology dependency already used by enhanced rules; a conservative known-word fallback is provided for environments without it.

## NLP-056: nested count and metric weight

`один небольшой кочан белокочанной капусты весом около одного килограмма` is represented as a primary approximate weight of 1 kg, with the original 1 head and 1 kg recorded in `components` and the original wording in `evidence`. `components` may now express different dimensions: never add count and mass. A single piece's weight is also its total weight. For multiple pieces, multiply only when an explicit per-piece marker (`по`, `каждый`) is present. `общим весом` gives a total. An unqualified weight for multiple pieces remains a note and does not become an assumed total. Ranges multiply endpoint-wise using exact Fraction arithmetic. Unsupported contradictory units are not guessed. Standalone/list-entry weighted constructions are supported; universal resolution in free prose is not implemented.

## NLP-057 / WEB-011: display name and amount

`RecipeChoice.display_name` is an additive field. `name`, `evidence`, `entities` and raw NER comparison remain intact. `nlp/ingredient_names.py` inflects a noun head and its agreeing adjectives/participles to nominative, preserves governed complements (e.g. `из свинины и говядины`), and handles alternative choices independently. Known mass-food noun forms guide disambiguation. If morphology cannot be resolved safely, the original phrase remains. Full pymorphy3 behavior needs local validation; the fallback has limited vocabulary and does not claim universal Russian parsing.

The table and shopping list use `display_name` and a shared numeric formatter. For exact/approximate quantities and ranges the visible quantity is numeric (e.g. `≈1`, `2`, `25–30`); the separate numeric column contains 1, 2, 25–30. Qualitative quantities remain textual. Zero is a number, not a missing value. Decimal values use a comma, not exponential notation. The original quantity text remains in JSON and is sent for the initial scaling of untouched shopping rows. Subsequent scaling retains the previous approximate/decimal behavior (10 significant digits); exact rational state for indefinite repeated scaling is not implemented. Alternatives are switched as full records, including amount and unit. The site design is unchanged. Cache-busting URLs and version are updated. Reanalyze old history entries to obtain new fields.

## NLP-058: list-entry capitalization and qualitative ambiguity

An isolated list entry may contain a capitalized product after a dotted unit abbreviation, e.g. `2 ст. л. Масло растительное`. Sentence-boundary checks remain in free-prose recovery. `по вкусу` and other complete qualitative modifiers are not followed by a forced unit parse, preserving food names like `Лист лавровый`. A small explicit set of standalone food names overlapping the unit catalogue is not assigned a fabricated count.

## NLP-059: partial duration range

Repair a valid complete textual duration overlapping an existing model DURATION (e.g. `сорока-сорока пяти минут` instead of `пяти минут`). Use the same repaired entities for step relations. This is not a new action detector and cannot recover arbitrary missing durations or actions. Frozen raw NER predictions are unchanged.

## Checks and installation

Extract the archive into the project root, replacing the corresponding files, with server stopped. Run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_regression_v097.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m scripts.audit_quantity_v097 data/splits/train.jsonl --output reports/quantity_audit_v097.json
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Then Ctrl+F5 and submit a fresh analysis. Optional dependency-free frontend helper/DOM-double checks: `node tests/test_display_v097.cjs` (Node is not required to run the website).

Validation in the authoring environment: 16/16 new Python tests; 907 unambiguous unit-form parser checks within the test; previous 62-case diagnostic fixture; 133 successful Python tests in full discovery, with two old class initialization errors (missing pymorphy3, 16 old tests could not run); Node frontend helper/table checks (DOM double) pass; real Chromium navigation blocked by environment policy, so no browser E2E claim. 33 API replays of 11 saved recipe exports, all raw NER outputs unchanged, offsets and non-overlap validated. This uses test predictors returning saved entities, not actual model inference. Corpus audit is against prepared Train fields, not an independent annotation or a whole-text NER score. Test Gold was not accessed. The mixed multi-recipe input still requires separate analysis.
