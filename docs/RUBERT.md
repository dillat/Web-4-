# RuBERT-tiny2
Install requirements-rubert.txt in a GPU Colab runtime or locally. Run from repository root.

Smoke: `python -m scripts.train_rubert data/annotated/train_weak.jsonl data/annotated/dev_gold_partial.jsonl --output reports/rubert_smoke --limit 100 --epochs 1 --allow-partial`

Full: `python -m scripts.train_rubert data/annotated/train_weak.jsonl data/annotated/dev_gold.jsonl --output reports/rubert_full`

Test (only after freezing model and completing reference): `python -m scripts.evaluate_rubert reports/rubert_full/model data/annotated/test_gold.jsonl --output reports/rubert_test`

First subtoken receives BIO label; other subtokens and special tokens receive -100. Nonoverlapping word-aligned chunks avoid truncation but lose cross-chunk context. Original character offsets are recovered from project tokenizer. Use same max-length for training and evaluation. Gold filenames denote LLM-unverified reference, not human annotation. No model weights or dataset included. Actual training and Hugging Face integration not tested in authoring environment (transformers absent). Tests use mock tokenizer. Do not publish corpus or derived weights until rights verified. Test script checks count/status but not manifest membership; verify against frozen split before evaluation.
