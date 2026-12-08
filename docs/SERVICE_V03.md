# Service v0.3

Overlay files on project root; stop server first. No retraining required. Existing /extract shape unchanged. CRF and RuBERT API scores are mean predicted BIO-label probabilities (CRF marginals / first-subtoken softmax); not calibrated or comparable as accuracy. Baseline and stub remain null. Default NLP predict calls remain unchanged.

POST /compare: {"text":"Мука — 200 г", "models":["baseline","crf","rubert"]}. Two or three distinct real models, default all three. Returns results by model, pairwise agreement (intersection, union, Jaccard; null for empty union), and union of spans with supporting models. Exact matching by start/end/type. All-or-nothing on failure; no silent fallback. Offsets are Python Unicode code points. Timing excludes model loading and HTTP overhead, now includes confidence calculation.

Run python -m unittest discover -s tests -v. Restart uvicorn api.main:app --host 127.0.0.1 --port 8000. Real weights must be verified locally.
