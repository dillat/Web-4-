import re
from .tokenizer import tokenize

def key(s): return s.casefold().replace('ё','е')
# Conservative suffix variants, not a morphological analyzer.
def forms(word):
    word=key(word)
    result={word}
    for ending in ('ый','ий','ая','ое','ые','ого','ой','ую','ых','ыми','а','я','о','е','ь','ы','и'):
        if word.endswith(ending) and len(word)-len(ending)>=3:
            stem=word[:-len(ending)]
            endings=('ый','ий','ая','ое','ые','ого','ой','ую','ых','ыми','ом','ым','ей','ему','ему','ую','ее','их','ими') if ending in ('ый','ий','ая','ое','ые','ого','ой','ую','ых','ыми') else ('','а','я','у','ю','е','ы','и','ом','ем','ов','ей','ам','ами','ах','ь')
            result.update(stem+x for x in endings)
    if len(word)>=3: result.update(word+x for x in ('а','у','ом','ы','и','ов','е'))
    return result
ACTION=re.compile(r'\b(?:добав(?:ить|ьте|ляем|ляю|ляем|ив|ляйте)|смеш(?:ать|айте|иваем|иваю)|перемеш(?:ать|айте|иваем|иваю|ав)|нарез(?:ать|аем|аю|айте|ав)|взб(?:ить|ейте|иваем|иваю|ивайте)|выпек(?:ать|аем|айте)|запек(?:ать|аем|айте)|жар(?:ить|им|ьте)|обжар(?:ить|им|ьте|иваем)|вар(?:ить|им|ите)|отвар(?:ить|им|ите)|туш(?:ить|им|ите)|полож(?:ить|ите|им)|вылож(?:ить|ите|им)|нал(?:ить|ейте|иваем)|зал(?:ить|ейте|иваем)|очист(?:ить|ите|им)|натереть|натираем|разогреть|разогреваем|довести|доводим|остав(?:ить|ьте|ляем)|охлад(?:ить|ите|им)|посол(?:ить|ите|им)|поперч(?:ить|ите|им)|подавать|подаем|подаём|украсить|украшаем|просеять|просеиваем|замесить|замешиваем|раскатать|раскатываем|разрезать|разрезаем|промыть|промываем|снять|снимаем|поставить|ставим|убрать|убираем)\b',re.I)
class Lexicon:
    def __init__(self,names):
        self.index={}
        for name in set(names)|{'начинка','тесто','соль','перец','масло'}:
            words=[t['text'] for t in tokenize(name)]
            if not words or not all(w.isalpha() for w in words): continue
            pattern=tuple(frozenset(forms(w)) for w in words)
            for first in pattern[0]: self.index.setdefault(first,set()).add(pattern)
    def matches(self,tokens):
        words=[key(t['text']) for t in tokens]
        for i,w in enumerate(words):
            for p in self.index.get(w,()):
                if i+len(p)<=len(words) and all(x in variants for x,variants in zip(words[i:],p)):
                    yield tokens[i]['start'],tokens[i+len(p)-1]['end']
