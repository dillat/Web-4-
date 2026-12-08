# Pre-freeze hotfix (v0.9.8)

Reported local run: 149 tests, 1 failure (`test_alternatives_all_display_names_and_amounts`). Observed `красный винного уксуса` instead of `красный винный уксус`. No `test_final_evaluation` entries appeared in the log. Apply this archive from repository root (merge directories; replace files). It includes all three original final-evaluation package files unchanged.

The display-name normalizer previously selected the first token with a possible noun interpretation. A compatible later noun can now be selected when all preceding modifiers admit an agreeing interpretation; a non-adjectival noun or preposition/conjunction stops the search. Raw NER entities, weights and Gold files remain unchanged. This is a pre-freeze correction, not a change informed by Test Gold. API version stays 0.9.8 to match the evaluation script. The freeze manifest must be created after applying the fix.

One added test simulates ambiguous analyzer outputs, including agreement and preservation of dependent complements. Expected local suite: 156 tests (149 previous + 6 evaluation + 1 hotfix). The build environment has no pymorphy3: 140 executed tests passed, with two older class setup errors blocking 16 tests. The actual installed Russian morphological dictionary must be verified by the user's local run. No test reference was opened.
