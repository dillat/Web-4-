"""Frozen experiment identifiers; metadata does not imply successful model loading."""
MODEL_INFO = {name: dict(experiment=exp,label_version=version) for name,exp,version in (
    ('stub',None,None),('baseline','EXP-001','v1'),('crf','EXP-002','v1'),
    ('rubert','EXP-006','v1'),('baseline_enhanced','EXP-007E','v2'),
    ('crf_enhanced','EXP-008','v2'),('rubert_enhanced','EXP-009','v2'))}
