"""Nominative display names, without changing NER spans, raw names or evidence.

Inflect the head and its agreeing modifiers as a phrase. Governed complements
(e.g. «из свинины и говядины», «высшего сорта») remain in their original cases.
A small explicit fallback covers common heads when pymorphy3 is not installed;
unknown or syntactically ambiguous phrases are left unchanged.
"""
import re
from functools import lru_cache
from .recipe_items import morph
from .units import key

TOKEN = re.compile(r'[А-Яа-яЁё]+(?:[-‑][А-Яа-яЁё]+)*')
ADJ = {'ADJF', 'PRTF'}
# A conservative fallback, not a replacement for morphological analysis.
# Only these explicit, unambiguous noun forms are inflected without pymorphy3.
_FALLBACK = {}
for nominative, gender, forms in [
    ('фарш','masc','фарша фаршем фаршу фарше'), ('рис','masc','риса рисом рису рисе'),
    ('капуста','femn','капусты капусту капустой капусте'), ('мука','femn','муки муку мукой муке'),
    ('сметана','femn','сметаны сметану сметаной сметане'), ('вода','femn','воды воду водой воде'),
    ('бульон','masc','бульона бульоном бульону бульоне'), ('масло','neut','масла маслом маслу масле'),
    ('паста','femn','пасты пасту пастой пасте'), ('соль','femn','соли солью'),
    ('перец','masc','перца перцем перцу перце'), ('сахар','masc','сахара сахаром сахару'),
    ('морковь','femn','моркови морковью'), ('лук','masc','лука луком луку'),
    ('луковица','femn','луковицу луковицей'), ('лимон','masc','лимона лимоном лимону'),
    ('уксус','masc','уксуса уксусом уксусу'), ('молоко','neut','молока молоком молоку'),
    ('сыр','masc','сыра сыром сыру'), ('творог','masc','творога творогом творогу'),
    ('чеснок','masc','чеснока чесноком чесноку'), ('укроп','masc','укропа укропом укропу'),
    ('яйцо','neut','яйца яйцом яйцу'), ('желток','masc','желтка желтком желтку'),
    ('белок','masc','белка белком белку'), ('бекон','masc','бекона беконом бекону'),
    ('зелень','femn','зелени зеленью'), ('мёд','masc','меда медом меду'),
    ('горошек','masc','горошка горошком'), ('говядина','femn','говядины говядину говядиной'),
    ('свинина','femn','свинины свинину свининой'), ('вырезка','femn','вырезки вырезку вырезкой'),
    ('яблоко','neut','яблока яблоком яблоку'), ('помидор','masc','помидора помидором'),
    ('огурец','masc','огурца огурцом'), ('маслины','plur','маслин маслинами'),
    ('огурцы','plur','огурцов огурцами'), ('помидоры','plur','помидоров помидорами'),
    ('яблоки','plur','яблок яблоками'), ('яйца','plur','яиц яйцами'),
    ('желтки','plur','желтков желтками'), ('белки','plur','белков белками'),
    ('бёдра','plur','бедер бедрами'), ('луковицы','plur','луковиц луковицами'),
    ('орехи','plur','орехов орехами'), ('сливки','plur','сливок сливками'),
    ('спагетти','plur','спагетти'), ('изюм','masc','изюма изюмом'),
    ('филе','neut','филе'), ('мука','femn','мука'),
]:
    for f in forms.split()+[nominative]:_FALLBACK.setdefault(key(f),(nominative,gender))
_PLURAL = {'яйцо':'яйца','желток':'желтки','белок':'белки','луковица':'луковицы','яблоко':'яблоки','огурец':'огурцы','помидор':'помидоры','лимон':'лимоны'}
# Known adjective stems are included only in the fallback. The full analyzer
# supports much more vocabulary and inflection, including participles.
_STEMS = set('мясн кругл белокочанн растительн сливочн томатн пшеничн репчат средн свеж молот черн красн винн ледян холодн тепл густ сух мелкозернист курин яичн сладк болгарск оливков смешанн крупн мелк солен маринованн консервированн зелен тверд небольш больш топлен цельнозернов сушен свежемолот варен нарезанн'.split())
_SOFT={'средн'}

def _many(row):
    n=row.get('normalized_amount') or {}
    if row.get('unit')!='шт.':return False
    return (n.get('value') or 0)>1 if n.get('kind')=='exact' else (n.get('min') or 0)>=2


def _fallback_adj(word, gender):
    w=key(word)
    for suffix in ('ыми','ими','ого','его','ому','ему','ая','яя','ое','ее','ую','юю','ые','ие','ых','их','ой','ей','ым','им','ом','ем','ый','ий'):
        if not w.endswith(suffix):continue
        stem=w[:-len(suffix)]
        if stem not in _STEMS:continue
        # Preserve hard/soft adjective class; spelling rule after г/к/х/ж/ч/ш/щ.
        soft=stem in _SOFT
        spelling=stem[-1] in 'гкхжчшщ'
        endings={'masc':('ий' if soft or spelling else 'ый'),'femn':('яя' if soft else 'ая'),'neut':('ее' if soft else 'ое'),'plur':('ие' if soft or spelling else 'ые')}
        if stem in {'мясн','густ','сух','больш','небольш'} and gender=='masc':return stem+'ой'
        if stem=='свеж' and gender=='neut':return 'свежее'
        if stem in {'больш','небольш'} and gender=='neut':return stem+'ое'
        return stem+endings[gender]
    return None


def _replace(name, tokens, edits):
    for i,new in sorted(edits.items(),reverse=True):
        t=tokens[i]; original=t.group()
        if original.isupper():new=new.upper()
        elif original[:1].isupper():new=new[:1].upper()+new[1:]
        name=name[:t.start()]+new+name[t.end():]
    return name


def _fallback(name, many):
    tokens=list(TOKEN.finditer(name));words=[key(t.group()) for t in tokens]
    # Do not inflect a governed complement if the actual head is unknown.
    for i,w in enumerate(words):
        if w in {'из','с','со','без','для','в','на','и','или'}:break
        if w not in _FALLBACK:continue
        head,gender=_FALLBACK[w]
        if many and head in _PLURAL:head,gender=_PLURAL[head],'plur'
        edits={i:head}; valid=True
        for j in range(i):
            if words[j] in {'вкрутую','всмятку','мелко','крупно'} and j<i-1:continue
            v=_fallback_adj(words[j],gender)
            if not v:valid=False;break
            edits[j]=v
        if not valid:return name
        trailing=[_fallback_adj(w,gender) for w in words[i+1:]]
        if trailing and all(trailing):edits.update({j:v for j,v in enumerate(trailing,i+1)})
        return _replace(name,tokens,edits)
    return name


def _agree(a,n):
    return (a.tag.case==n.tag.case and a.tag.number==n.tag.number and
            (n.tag.number=='plur' or a.tag.gender==n.tag.gender))

@lru_cache(maxsize=8192)
def nominative(name, many=False):
    analyzer=morph()
    if analyzer is None:return _fallback(name,many)
    tokens=list(TOKEN.finditer(name))
    if not tokens:return name
    parsed=[analyzer.parse(t.group()) for t in tokens]
    # A word can have both a noun reading (e.g. substantivized adjective
    # or surname) and an adjectival reading. Do not stop at such a word
    # if a later noun is compatible with the entire adjectival prefix.
    # A non-adjectival noun or a preposition/conjunction is a boundary:
    # never reanalyse a governed complement as the head.
    candidates=[]
    for i,ps in enumerate(parsed):
        if any(p.tag.POS in {'PREP','CONJ'} for p in ps[:1]):break
        nouns=[p for p in ps if p.tag.POS=='NOUN' and p.tag.case and p.tag.number]
        if not nouns:continue
        ranked=[]
        for n in nouns:
            pre={};score=0;valid=True
            for j in range(i):
                options=[a for a in parsed[j] if a.tag.POS in ADJ]
                compatible=[a for a in options if _agree(a,n)]
                if not compatible and many and n.tag.case=='gent':
                    compatible=[a for a in options if a.tag.case=='gent' and a.tag.number=='plur']
                if compatible:pre[j]=compatible[0];score+=2
                elif parsed[j][0].tag.POS=='ADVB':continue
                else:valid=False;break
            if valid:
                # Culinary context disambiguates familiar mass-food forms:
                # «воды» means вода rather than plural воды in a shopping list.
                expected=_FALLBACK.get(key(tokens[i].group()))
                prior=0
                if expected and not many:
                    form=n.inflect({'nomn',n.tag.number})
                    if form and key(form.word)==key(expected[0]):prior=.5
                ranked.append((score+prior+(.3 if many and n.tag.number=='plur' else 0),n.score,n,pre))
        if ranked:
            candidates.append((i,max(ranked,key=lambda x:x[:2])))
        if not any(p.tag.POS in ADJ for p in ps):break
    if not candidates:return _fallback(name,many)
    # A later candidate can only have been reached via adjectival readings
    # of the earlier noun candidates, and every prefix must agree with it.
    i,(_,_,head,adjs)=candidates[-1]
    number='plur' if many else head.tag.number
    # Singular count ambiguities are resolved by agreement and source form;
    # plural-only nouns are never forcibly converted to singular.
    inflected=head.inflect({'nomn',number})
    if not inflected:return name
    edits={i:inflected.word}
    # Postposed adjectives: only a wholly agreeing adjectival tail, never
    # a governed noun phrase such as «высшего сорта».
    if all(any(a.tag.POS in ADJ and _agree(a,head) for a in p) for p in parsed[i+1:]):
        for j in range(i+1,len(parsed)):
            adjs[j]=next(a for a in parsed[j] if a.tag.POS in ADJ and _agree(a,head))
    for j,a in adjs.items():
        grams={'nomn',number}
        if number=='sing' and inflected.tag.gender:grams.add(inflected.tag.gender)
        form=a.inflect(grams)
        if not form:return name
        edits[j]=form.word
    return _replace(name,tokens,edits)


def add_display_names(rows):
    """Keep raw name/alternatives intact for reproducibility and offsets."""
    for row in rows:
        row['display_name']=nominative(row['name'],_many(row))
        for choice in row.get('alternative_items',[]):
            choice['display_name']=nominative(choice['name'],_many(choice))
    return rows
