# RecipeNER / Каша из топора — v0.9.5

Patch over v0.9.4. No dependencies or changes to model weights, raw NER, training or Gold. API model IDs retain `_enhanced`; visible names no longer carry Enhanced. Story note now has explicit dark text color. Cache versions bumped.

Application parser: handle fat-content suffixes without treating percentages as ingredient measures; preserve limited purpose/optional/additional flour phrases as modifiers; recognize size adjective before a singular household/partitive/package/volume measure. Reconstruct shared noun for a constrained set of oil and cucumber alternatives; highlight only literal text fragments. Do not use a single declared list for multiple recognized recipe introductions. UI warns of possible multiple recipes. Mixed recipe extraction remains unsupported as separate shopping lists.

Diagnostics: replay seven uploaded JSONs (21 saved model outputs). Six single-recipe inputs share identical compact rows after patch. Seventh contains both syrniki and borscht plus chat fragments, not an independent single recipe. Separate borscht checked using explicit list parser only. No new model inference. Duration boundaries and attachment, morphology and additional quantities beyond the declared list remain unresolved. No automatic conversion of piece/pinch/bunch measures to grams; optional garnishes outside declared list are not added automatically.

Tests: `python -m unittest discover -s tests -p "test_regression_v095.py" -v` (7). Full discovery: 109 successful tests, 2 old class initialization errors (missing pymorphy3 here, 16 cases not run). Expected 125 tests locally if all dependencies installed. Python/JS syntax checked. Raw NER unchanged. Held-out test untouched.
