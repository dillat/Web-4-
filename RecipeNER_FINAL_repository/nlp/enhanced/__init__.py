"""Experimental ingredient-only baseline (EXP-007A)."""
from .ingredients import MorphLexicon
from ..annotation import annotate as original_annotate

def annotate(text, lexicon):
    class LineSafe:
        def matches(self, tokens):
            for a,b in lexicon.matches(tokens):
                if '\n' not in text[a:b] and '\r' not in text[a:b]:
                    yield a,b
    return original_annotate(text, LineSafe())
