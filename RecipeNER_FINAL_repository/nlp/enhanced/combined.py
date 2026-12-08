"""Combine frozen A/B/C components without changing their implementations."""
from collections import Counter
from .ingredients import MorphLexicon
from .actions import ActionLexicon
from .annotation import annotate
from ..tokenizer import tokenize

class LineSafe:
    def __init__(self, lexicon, text):
        self.lexicon, self.text = lexicon, text
    def matches(self, tokens):
        for a,b in self.lexicon.matches(tokens):
            if '\n' not in self.text[a:b] and '\r' not in self.text[a:b]:
                yield a,b

class Combined:
    def __init__(self, train):
        self.ingredients = MorphLexicon(i['name'] for r in train for i in r['ingredients'])
        self.actions = ActionLexicon()
        counts = Counter(t['text'].lower() for r in train for t in tokenize(r['recipe_text'] or '') if t['text'].isalpha())
        support = Counter()
        for word,n in sorted(counts.items()):
            for lemma in self.actions.verbal(word):
                support[lemma] += n
        self.actions.active = frozenset(support)
        self.support = dict(sorted(support.items()))
    def predict(self, text):
        return annotate(text, LineSafe(self.ingredients,text), self.actions, quantities=True)
    def audit(self):
        return dict(aliases=sorted(self.ingredients.aliases), reordered_patterns=len(self.ingredients.reordered), skipped=self.ingredients.skipped, train_form_support=self.support)
