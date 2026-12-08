# «Каша из топора» v0.9.8 — presentation-only update

Install over v0.9.7. The analysis and comparison cards now show two distinct views of each quantity: `amount` (text) and `normalized_amount` (numeric interpretation). Column headers: «Название», «Количество (текст)», «Единица», «Числовое значение». Exact numeric expressions may legitimately repeat. Approximation is shown with ≈, ranges with an en dash; qualitative quantities have a dash in the numeric column. Unknown numeric interpretations are labeled «Не распознано». Missing text is labeled «Не определено». Zero is preserved. The text column reflects the API field, not necessarily a verbatim span: computed totals and inferred counts may have generated values. Original evidence is retained in JSON.

The shopping editor and TXT export continue to use the normalized amount where available. Alternative selection changes both representations together. Scaling, display names, API schema, NER models, and corpora are unchanged. The only backend change is the API version. The HTML cache key for JS is bumped.

## Installation

Stop the server, extract the ZIP into the project root replacing files, restart the server and refresh with Ctrl+F5. No new dependencies. Optional frontend regression check (Node is not required to run the website):

```powershell
node tests/test_display_v097.cjs
```

This existing test file is deliberately updated so its assertions follow the revised display contract. With the v0.9.7 replay JSON as an optional argument it checks all 33 saved model results, including alternative cycles. Node syntax, Python syntax and DOM-double tests passed, including the 33 saved results. No real browser or new model inference was run for this UI-only update. No held-out Test Gold data was accessed.
