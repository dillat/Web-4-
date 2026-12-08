from collections import defaultdict
from functools import lru_cache
from ..tokenizer import tokenize
from ..lexicons import key

# Explicit head aliases, not arbitrary noun extraction. Only activate if observed in train.
HEADS = {'мука','яйцо','сироп','разрыхлитель','масло','сыр','лук','перец','сок','соус','уксус','дрожжи','молоко','сливки','шоколад','крахмал','крупа','рис','мясо','рыба','филе','фарш','грибы','сахар'}
GENERIC = {'начинка','тесто','соль','перец','масло'}
POS = {'NOUN','ADJF','PRTF'}

class MorphLexicon:
    def __init__(self, names, *, analyzer=None):
        if analyzer is None:
            import pymorphy3
            analyzer = pymorphy3.MorphAnalyzer()
        self.morph = analyzer
        self.parse = lru_cache(maxsize=50000)(self._parse)
        self.index = defaultdict(set)
        self.exact = defaultdict(set)
        self.aliases = set()
        self.reordered = set()
        self.skipped = []
        for name in sorted(set(names) | GENERIC):
            words = [key(t['text']) for t in tokenize(name)]
            if not words or not all(w.isalpha() for w in words):
                self.skipped.append(name)
                continue
            self.exact[words[0]].add(tuple(words))
            parses = [self.parse(w) for w in words]
            # Dictionary names have priority over corpus ambiguity. Keep one nominal parse per word.
            if any(not p for p in parses):
                continue
            chosen = [p[0] for p in parses]
            pattern = tuple((key(p.normal_form),p.tag.POS) for p in chosen)
            self.index[pattern[0]].add(pattern)
            if len(pattern)==2 and {p[1] for p in pattern}=={'NOUN','ADJF'} and any(self._agree(a,b) for a in parses[0] for b in parses[1] if a.normal_form==chosen[0].normal_form and b.normal_form==chosen[1].normal_form):
                rev = pattern[::-1]
                self.index[rev[0]].add(rev)
                self.reordered.add(rev)
            # Head is first noun or noun preceded only by agreeing adjective.
            if len(pattern)>1:
                head = next((i for i,p in enumerate(pattern) if p[1]=='NOUN'),None)
                if head is not None and pattern[head][0] in HEADS and (head==0 or (head==1 and pattern[0][1]=='ADJF' and self._agree(chosen[0],chosen[1]))):
                    # Avoid dropping a noun modifier except specifically approved name.
                    if all(p[1]=='ADJF' for i,p in enumerate(pattern) if i!=head) or tuple(words)==('разрыхлитель','теста'):
                        alias = pattern[head]
                        self.index[alias].add((alias,))
                        self.aliases.add(alias[0])

    def _parse(self, word):
        return tuple(p for p in self.morph.parse(word) if p.tag.POS in POS)

    @staticmethod
    def _agree(a,b):
        if a.tag.POS=='NOUN': a,b=b,a
        if a.tag.POS!='ADJF' or b.tag.POS!='NOUN': return False
        return all(not getattr(a.tag,k,None) or not getattr(b.tag,k,None) or getattr(a.tag,k)==getattr(b.tag,k) for k in ('case','number','gender'))

    def matches(self,tokens):
        words=[key(t['text']) for t in tokens]
        analyses=[self.parse(w) if w.isalpha() else () for w in words]
        for i,w in enumerate(words):
            # Exact spelling path protects names whose morphology is unknown.
            for pattern in self.exact.get(w,()):
                if tuple(words[i:i+len(pattern)])==pattern:
                    yield tokens[i]['start'],tokens[i+len(pattern)-1]['end']
            options={(key(p.normal_form),p.tag.POS) for p in analyses[i]}
            for pattern in set().union(*(self.index.get(k,set()) for k in options)):
                n=len(pattern)
                if i+n>len(words): continue
                # Never join across ingredient-list line breaks (offset gaps checked by annotate wrapper below).
                matched=[tuple(p for p in ps if (key(p.normal_form),p.tag.POS)==k) for ps,k in zip(analyses[i:i+n],pattern)]
                if not all(matched): continue
                if n==2 and {k[1] for k in pattern}=={'NOUN','ADJF'} and not any(self._agree(a,b) for a in matched[0] for b in matched[1]): continue
                yield tokens[i]['start'],tokens[i+n-1]['end']
