# EXP-007A — ingredient morphology

Install into the existing project root. No existing files are replaced.
Run `python -m unittest discover -s tests -p test_enhanced_ingredients.py -v`, then
`python -m scripts.evaluate_enhanced data/splits/train.jsonl data/annotated/dev_gold.jsonl --output reports/baseline_exp007a`.
The evaluator requires the original dev checksum and rejects recipe leakage and existing output directories. It writes predictions, metrics and a lexicon audit. Test Gold is not accessed. No training or API change.

Only the ingredient candidate generator changes; the original annotator still resolves conflicts and generates numeric quantities before recognized ingredients. Exact names, nominal morphological analyses, agreeing two-word adjective/noun reversal and a manually curated head allowlist are supported. The allowlist is activated only by matching training names. Ingredient candidates cannot cross newlines. Existing generic ingredients are retained. The diagnostic pancake text informed the design and is not independent evaluation.

Limitations: dictionary disambiguation uses the first nominal parse; text matching considers alternative nominal parses, without contextual word-sense disambiguation. Exact matches bypass agreement. Punctuation-bearing names are skipped, as in v1. No arbitrary permutations or full syntactic parsing. Ingredient improvements may indirectly affect unitless quantity results and conflict resolution. Candidate provenance retains v1 rule name for compatibility. Morphological probabilities are not NER confidence. Real pymorphy3 tests must run on the user's environment; local dependency installation unavailable. Original four annotation tests passed; new tests syntax checked only.
