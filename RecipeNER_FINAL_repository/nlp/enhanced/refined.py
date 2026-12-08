"""EXP-007E: isolated, conservative repairs over frozen EXP-007D."""
import re
from .combined import Combined
from ..lexicons import key
from ..validation import validate
from ..tokenizer import tokenize

DASHES = '-‑–'
HYPHEN = re.compile(r'[А-Яа-яЁё]+(?:[-‑–][А-Яа-яЁё]+)+')
GRATER = re.compile(r'\b(?:на\s+(?:(?:мелкой|крупной|средней)\s+)?терке|на\s+терке)\s*$', re.I)
CUT = re.compile(r'\b(?:нарез\w*|реж\w*|порез\w*|шинк\w*)\s+(?:[а-я]+\s+){0,3}$', re.I)

class Refined(Combined):
    def __init__(self, train):
        train = list(train)
        super().__init__(train)
        self.hyphen_names = frozenset(key(i['name']).replace('‑','-').replace('–','-') for r in train for i in r['ingredients'] if HYPHEN.fullmatch(i['name']))

    def predict(self, text):
        return repair(super().predict(text), self.hyphen_names)

    def audit(self):
        return dict(super().audit(), exact_hyphen_names=sorted(self.hyphen_names))


def repair(row, names):
    text = row['text']; entities = [dict(e) for e in row['entities']]
    def entity(a,b,k,rule):
        return dict(start=a,end=b,text=text[a:b],type=k,rule=rule)
    for m in HYPHEN.finditer(text):
        if key(m.group()).replace('‑','-').replace('–','-') not in names: continue
        a,b=m.span()
        overlap=[e for e in entities if e['start']<b and a<e['end']]
        if any(e['type']!='INGREDIENT' or e['start']<a or e['end']>b for e in overlap): continue
        entities=[e for e in entities if e not in overlap]+[entity(a,b,'INGREDIENT','hyphen_exact')]
    for t in tokenize(text):
        a,b=t['start'],t['end']; w=key(t['text']); prefix=key(text[max(0,a-100):a])
        if w=='трем' and GRATER.search(prefix):
            overlap=[e for e in entities if e['start']<b and a<e['end']]
            if all(e['start']==a and e['end']==b and e['type'] in {'QUANTITY','ACTION'} for e in overlap):
                entities=[e for e in entities if e not in overlap]+[entity(a,b,'ACTION','grater_context')]
        if w=='соломкой' and CUT.search(prefix):
            entities=[e for e in entities if not (e['start']==a and e['end']==b and e['type']=='INGREDIENT')]
    result=dict(row,entities=sorted(entities,key=lambda e:e['start']))
    result.pop('tags',None)
    return validate(result)
