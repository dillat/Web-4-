# Каша из топора — RecipeNER v0.9.4

Patch for v0.9.3. Copy into the project root; no weights or corpora are included, and no additional dependencies are required. Stop the server before replacing files, back up the source directories, restart, refresh the browser.

## API and scientific evaluation

- `entities`, `ingredients`, `steps`, raw `metadata.entity_count`, `/compare` agreement/spans keep their original interpretation. Existing NER models and evaluation scripts are unchanged. No Test Gold was used.
- `enhanced_entities` is the user-facing, sorted, nonoverlapping, token-aligned view. It includes raw spans and validated literal spans from the explicit ingredient list and local ingredient-anchored measure recovery. Exact raw spans retain their scores; new spans have `score: null`. Provenance (`source`) remains machine-readable only, not visually marked. No synthetic `1` or `шт.` is inserted into the original text. Application ingredient spans may include modifiers not included in research annotation, so do not score this field as raw NER without a separately defined evaluation.
- `recipe_items` retains all v0.9.3 measure fields. A group with alternatives now has its first choice as the top-level default and `alternative_items` contains the complete ordered choices, including the first. The legacy `alternatives` string array is retained. A common explicit quantity may be shared, while independently stated quantities are parsed separately. A final qualitative expression can be applied to adjacent unmeasured ingredients joined by `и`, not across comma boundaries or onto an explicitly quantified ingredient.
- The website shows unified marks and a four-column ingredient table with a `⇄` button. Its active choice is transferred to the shopping list. Switching updates name, quantity and unit together; the shopping-list scale operation updates all alternatives, including inactive ones. TXT/copy include only the selected row. JSON export remains the original full API result with all alternatives; it does not represent a user's subsequent shopping-list edits. Previous history records may need to be reanalyzed to get the new schema.
- Additional ingredient quantities in instructions may be highlighted but are not automatically summed with declared shopping quantities. Names retain their source wording. No general action recovery or full coreference resolution is implemented.

## Checks

- `python -m unittest discover -s tests -p test_presentation_v094.py -v` (10 tests).
- `python -m unittest discover -s tests -v`: 102 executed successfully in the build environment; two legacy test classes could not initialize because pymorphy3 was absent (16 tests not executed). Expected 118 tests when all existing dependencies are installed.
- `node --check frontend/app.js` passed.
- Saved Greek salad predictions replayed for all three models: raw spans and agreement unchanged, display spans validated, 11 shopping groups, oil 25–30 ml, independent lemon/vinegar options, salt/pepper qualitative quantities.
- Chromium DOM interaction tested using in-memory page HTML/CSS/JS and mocked fetch responses: unified marks, alternative cycle, transfer, scaling inactive options, TXT export, story toggle. Real localhost navigation was blocked in the build environment. Actual server and model weights must still be checked on the user's machine.

## Local verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_presentation_v094.py" -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

No automatic conversion of household measures to grams, no automatically summed repeated ingredient mentions, no model retraining. The original experimental results remain separate from application postprocessing.
