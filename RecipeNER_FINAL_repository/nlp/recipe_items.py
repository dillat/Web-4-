"""Application-only parsing. Frozen NER spans and legacy relations stay intact.
Explicit lists license unknown ingredient names; running prose requires a model
ingredient anchor. Uncertain constructions are not silently shortened.
"""
import re
from functools import lru_cache
from fractions import Fraction
from .normalization import normalize_amount, WORDS, FRACTIONS, THOUSAND, PAIR, QUAL, UNICODE_FRACTIONS, DENOMINATORS, GROUPED
from .units import UNITS, resolve_unit, match_unit, countable, key, UNIT_PATTERN, AMBIGUOUS, UNIT_BY_KEY

H=r'[ \t\u00a0\u202f]'
WORDSET=set(WORDS)|set(FRACTIONS)|THOUSAND|PAIR|set(DENOMINATORS)|{'четвертых','третьих','с','половиной','целая','целых','целую'}
WORD='(?:'+'|'.join(re.escape(x).replace('е','[её]') for x in sorted(WORDSET,key=lambda x:(-len(x),x)))+')'
VULGAR=''.join(UNICODE_FRACTIONS)
NUM=rf'(?:{GROUPED}|\d+{H}+\d+{H}*[/⁄]{H}*\d+|\d+{H}*[/⁄]{H}*\d+|\d+{H}*[{VULGAR}]|[{VULGAR}]|\d+(?:[.,]\d+)?)'
ATOM=rf'(?:{NUM}|{WORD}(?:{H}+{WORD}){{0,8}})'
Q=rf'(?:(?:около|примерно|приблизительно|порядка){H}+|[≈~]{H}*)?(?:от{H}+{ATOM}{H}+до{H}+{ATOM}|{ATOM}(?:{H}*(?:[-–—‑−]|{H}+до{H}+){H}*{ATOM})?)'
QUAL_RE='|'.join(re.escape(x).replace('е','[её]').replace(r'\ ',H+'+') for x in sorted(QUAL-{'щепотка'},key=lambda x:(-len(x),x)))
Q_RE=re.compile(rf'(?:{Q}|{QUAL_RE})(?![\d/⁄]|[.,]\d)(?:(?!\w)|(?<=\d)(?={UNIT_PATTERN}(?!\w)))',re.I)
SIZE_PREFIX=re.compile(r'^(?:небольшой|небольшая|небольшое|небольшие|небольших|маленький|маленькая|маленькое|маленькие|маленьких|большой|большая|большое|большие|больших|крупный|крупная|крупное|крупные|крупных|мелкий|мелкая|мелкое|мелкие|мелких|средний|средняя|среднее|средние|средних)'+H+'+',re.I)
MOD=re.compile(r'^(?:с\s+(?:небольшой\s+|большой\s+)?горкой|без\s+горки|с\s+верхом|без\s+верха|вровень|полный|полная|полное|неполный|неполная|неполное)(?!\w)',re.I)
INTRO=re.compile(r'\b(?:вам[ \t]+)?(?:понадобятся|понадобится|потребуются|потребуется)[ \t]*[:—–-]?[ \t]*',re.I)
HEADER=re.compile(r'(?im)^[ \t]*(?:ингредиенты|состав|продукты)[ \t]*:[ \t]*')
STOP=re.compile(r'(?im)^[ \t]*(?:приготовление|способ приготовления|инструкция|шаг\s*\d+)[ \t]*[:.]?|\b(?:сначала|затем|после этого)\b')
VERB=re.compile(r'\b(?:добавьте|смешайте|нарежьте|варите|выпекайте|поставьте|готовьте|перемешайте|влейте|затем|сначала|получилось|получится)\b',re.I)
# Only singular nominative/accusative measures license implicit 1; plural
# «горсти», bare abbreviations and metric units do not. Include canonical key.
SINGULAR_ACC=set('щепоткой горстью горсткой каплей ложкой зубчиком долькой щепотку горстку жменю пригоршню каплю дольку головку веточку ветку горошину банку бутылку пачку упаковку коробку коробочку плитку чашку кружку рюмку стопку ложку порцию пластинку полоску'.split())|{'столовую ложку','чайную ложку','десертную ложку','мерную ложку'}

def implicit_one(unit,raw):
    return unit.implicit_one and (key(raw)==key(unit.key) and key(raw) in {key(x) for x in unit.forms} or key(raw) in SINGULAR_ACC or key(raw) in {key(x) for x in unit.forms[:1]})

@lru_cache(maxsize=1)
def morph():
    try:
        import pymorphy3
        return pymorphy3.MorphAnalyzer()
    except ImportError: return None

@lru_cache(maxsize=8192)
def canonical(s):
    m=morph(); words=re.findall(r'[^\W\d_]+|[^\s]',s.lower().replace('ё','е'))
    if m is None:return ' '.join(words)
    return ' '.join(m.parse(w)[0].normal_form.replace('ё','е') if w.isalpha() else w for w in words)

def unit_display(raw):
    u=resolve_unit(raw)
    return u.key if u else raw

def item(name,q,u,source,excerpt,*,unit_source=None,quantity_source=None,modifier=None,components=None,package_size=None):
    name=name.strip(); n=normalize_amount(q) if q else None
    package_total=None
    if package_size and n and n['kind']=='exact' and not n.get('approximate') and not package_size['normalized_amount'].get('approximate'):
        a,b=_amount_fraction(q),_amount_fraction(package_size['amount'])
        if a is not None and b is not None and 0<=a*b<=10**12:
            total=_decimal(a*b);package_total=dict(amount=total,unit=package_size['unit'],normalized_amount=normalize_amount(total))
    definition=(UNIT_BY_KEY.get(u) if source=='postprocessing' else None) or resolve_unit(u)
    if not u and n and n['kind'] in ('exact','range') and countable(name):
        u='шт.';definition=resolve_unit(u);unit_source='inferred'
    elif u:unit_source=unit_source or 'explicit'
    return dict(name=name,amount=q,unit=unit_display(u),normalized_amount=n,source=source,evidence=excerpt,
                alternatives=re.split(r'\s+или\s+',name,flags=re.I) if re.search(r'\s+или\s+',name,re.I) else [],
                unit_category=definition.category if definition else None,unit_source=unit_source,
                quantity_source=quantity_source or ('explicit' if q else None),modifier=modifier,
                components=components or [],package_size=package_size,package_total=package_total)

def _decimal(f):
    # Metric sums use exact fractions. Nonterminating sums are kept as fractions.
    if f.denominator==1:return str(f.numerator)
    d=f.denominator
    while d%2==0:d//=2
    while d%5==0:d//=5
    if d!=1:return f'{f.numerator}/{f.denominator}'
    from decimal import Decimal,localcontext
    with localcontext() as c:
        c.prec=80
        return format(Decimal(f.numerator)/Decimal(f.denominator),'f')

def _amount_fraction(raw):
    # Use original exact numeric grammar when possible; word fractions recognized
    # by atom; float fallback never used for metric compound calculations.
    from .normalization import atom
    s=' '.join(raw.lower().replace('ё','е').split())
    for glyph,frac in UNICODE_FRACTIONS.items():
        s=re.sub(r'(?<=\d)'+glyph,' '+frac,s).replace(glyph,frac)
    try:return atom(s.replace('⁄','/'))
    except (ValueError,ZeroDivisionError,OverflowError):return None

def _measure(s):
    """Leading quantity + optional unit; return raw fields and consumed length.
    No arbitrary substrings or partially matched numeric expressions."""
    bound=re.match(r'^(?:не более|не менее|более|менее|до|минимум|максимум)'+H+'+',s,re.I)
    m=Q_RE.match(s,bound.end() if bound else 0); q=None;u=None;mod=None;pos=0;qs='explicit'
    # Fused half + inflected unit, e.g. полстакана, пол-литра.
    half=re.match(r'^пол[-‑]?',s,re.I)
    if half:
        unit,end=match_unit(s,half.end())
        if unit and end>half.end() and (end==len(s) or s[end].isspace()):
            return dict(q='пол',u=unit.key,pos=end,quantity_source='explicit',modifier=None)
        # пол-лимона / поллимона only for countable products
        if (not m or half.group().endswith(('-', '‑'))) and re.fullmatch(r'[^\W\d_]+',s[half.end():]) and countable(s[half.end():]):
            return dict(q='пол',u=None,pos=half.end(),quantity_source='explicit',modifier=None,fused_count=True)
    if m:
        q=s[:m.end()] if bound else m.group();n=normalize_amount(q)
        if n['kind']=='unknown' and not bound:return None
        if bound and normalize_amount(m.group())['kind'] not in ('exact','range'):return None
        if bound:mod='граница количества'
        pos=m.end(); rest=s[pos:]; ws=len(rest)-len(rest.lstrip(' \t\u00a0\u202f')); j=pos+ws
        # A qualitative scope marker such as «по вкусу» is already a complete
        # amount; the following «лист лавровый» is a food, not a measure.
        qualitative_complete=key(q) in {'по вкусу','по желанию','по необходимости','по мере необходимости','по своему вкусу','по вкусу и желанию','на глаз','сколько потребуется','сколько возьмет','без ограничения'}
        unit,end=(None,j) if qualitative_complete else match_unit(s,j)
        if unit:u=unit.key;pos=end
        else:
            # A size adjective can modify the measure, not the food: один небольшой кочан.
            size=SIZE_PREFIX.match(s[j:])
            if size and not qualitative_complete:
                candidate,stop=match_unit(s,j+size.end())
                if candidate and candidate.category in {'partitive','package','household','volume'} and stop<len(s) and s[stop].isspace():
                    unit=candidate;u=unit.key;pos=stop;mod=size.group().strip()
        if not unit and j==pos and pos<len(s) and not s[pos].isspace():return None
        elif not unit and not qualitative_complete and s[j:].split() and key(s[j:].split()[0]) in AMBIGUOUS:return None
        # bare «1г» allowed but no «1гмуки» partial word match
    else:
        # Fullness modifier before a measure: неполный стакан ...
        md=MOD.match(s)
        if md and key(md.group()).startswith(('непол','полн')):
            mod=md.group();pos=md.end();pos+=len(s[pos:])-len(s[pos:].lstrip(' \t\u00a0\u202f'))
        if not mod:
            size=SIZE_PREFIX.match(s)
            if size:
                size_unit,size_end=match_unit(s,size.end())
                if size_unit and size_unit.category in {'household','partitive','package','volume'} and implicit_one(size_unit,s[size.end():size_end]):
                    mod=size.group().strip();pos=size.end()
        unit,end=match_unit(s,pos)
        if not unit or not implicit_one(unit,s[pos:end]):return None
        q='неполный' if mod and key(mod).startswith('непол') else '1';u=unit.key;pos=end;qs='inferred'
    if u:
        rest=s[pos:]; ws=len(rest)-len(rest.lstrip(' \t\u00a0\u202f'));md=MOD.match(rest[ws:])
        if md:mod=md.group();pos+=ws+md.end()
    return dict(q=q,u=u,pos=pos,quantity_source=qs,modifier=mod)

def _tail(s,pos):
    return s[pos:].strip(' \t\u00a0\u202f')

def _name_ok(name):
    return bool(name and len(name.split())<=14 and not VERB.search(name) and not re.search(r'\d|[!?;:\r\n]|[.,](?!\w)|['+VULGAR+r']',name) and not re.match(r'^(?:по|до|от|или|и|с|без|из|на|для)\b',name,re.I) and not Q_RE.match(name))

def _parse_prefix(s):
    a=_measure(s)
    if not a:return None
    pos=a['pos'];rest=_tail(s,pos);q,u=a['q'],a['u'];components=[];pack=None;mod=a.get('modifier');qs=a['quantity_source']
    if rest and pos<len(s) and not s[pos].isspace() and not a.get('fused_count'):return None
    unit=UNIT_BY_KEY.get(u) or resolve_unit(u)
    # «2 банки по 400 г томатов» — independent package count and size.
    if unit and unit.category=='package' and re.match(r'^по\s+',rest,re.I):
        inner=re.sub(r'^по\s+','',rest,flags=re.I); b=_measure(inner)
        if not b or not b['u'] or normalize_amount(b['q'])['kind']!='exact' or (UNIT_BY_KEY.get(b['u']) or resolve_unit(b['u'])).category not in {'mass','volume'}:return None
        pack=dict(amount=b['q'],unit=b['u'],normalized_amount=normalize_amount(b['q']))
        rest=_tail(inner,b['pos'])
    elif unit and unit.factor is not None:
        # «1 кг 200 г»: convert only within a single exact metric dimension.
        first=_amount_fraction(q); previous=unit.factor; total=first*unit.factor if first is not None else None
        while rest and Q_RE.match(rest):
            b=_measure(rest)
            if not b or not b['u']:return None
            v=UNIT_BY_KEY.get(b['u']) or resolve_unit(b['u']);x=_amount_fraction(b['q'])
            if total is None or x is None or v.base!=unit.base or v.factor is None or v.factor>=previous or b['modifier'] or mod:return None
            if not components:components.append(dict(amount=q,unit=u))
            components.append(dict(amount=b['q'],unit=b['u']));total+=x*v.factor;previous=v.factor;rest=_tail(rest,b['pos'])
            if len(components)>5:return None
        if components:q=_decimal(total);u=unit.base;qs='derived'
    # Trailing modifier after name («2 ложки муки с горкой»).
    trailing=re.search(r'\s+(с\s+(?:небольшой\s+|большой\s+)?горкой|без\s+горки|с\s+верхом|без\s+верха|вровень)$',rest,re.I)
    if trailing and u:
        if mod and key(mod)!=key(trailing.group(1)):return None
        mod=trailing.group(1);rest=rest[:trailing.start()].strip()
    if unit and unit.category=='package' and not pack:
        trailing_pack=re.fullmatch(r'(.+?)\s+по\s+(.+)',rest,re.I)
        if trailing_pack:
            b=_measure(trailing_pack.group(2))
            if not b or not b['u'] or _tail(trailing_pack.group(2),b['pos']) or normalize_amount(b['q'])['kind']!='exact' or (UNIT_BY_KEY.get(b['u']) or resolve_unit(b['u'])).category not in {'mass','volume'}:return None
            pack=dict(amount=b['q'],unit=b['u'],normalized_amount=normalize_amount(b['q']));rest=trailing_pack.group(1).strip()
    if _WEIGHT.search(rest) or not _name_ok(rest):return None
    if re.match(r'^по\s+',rest,re.I):return None
    # This function parses an isolated list entry. Sentence-boundary guards
    # belong to the caller scanning running prose (_local_prefix and
    # _measure_candidates), not to a complete entry like «2 ст. л. Масло».
    return item(rest,q,u,'postprocessing',s,quantity_source=qs,modifier=mod,components=components,package_size=pack)

def _parse_reverse(s):
    # Explicit separators and parenthesized amount, then plain «Мука 200 г».
    # Do not let a number at the start of a quantity be consumed as part of name.
    candidates=[]
    par=re.fullmatch(r'(.+?)\s*\(([^()]+)\)',s)
    if par:candidates.append((par.group(1),par.group(2)))
    for m in re.finditer(r'[:—–]|(?<!\S)-(?!\S)|,(?!\d)',s):
        candidates.append((s[:m.start()],s[m.end():]))
    for m in re.finditer(r'\s+',s):candidates.append((s[:m.start()],s[m.end():]))
    for name,tail in candidates:
        name=name.strip();tail=tail.strip()
        if not _name_ok(name):continue
        a=_measure(tail)
        if a and not _tail(tail,a['pos']) and not a.get('fused_count'):
            return item(name,a['q'],a['u'],'postprocessing',s,quantity_source=a['quantity_source'],modifier=a['modifier'])
    return None

# Secondary metric measure of a counted product. A single piece has the same
# mass as its total; a plural group requires explicit scope to multiply.
_WEIGHT=re.compile(r'\s+(?P<label>общим\s+весом|общей\s+массой|весом|массой)\s+(?P<tail>.+)$',re.I)
_PAREN_WEIGHT=re.compile(r'\s*\((?P<tail>[^()]+)\)$')

def _measure_values(raw):
    """Exact Fraction bounds, with approximation kept separate by caller."""
    clean=re.sub(r'^(?:около|примерно|приблизительно|порядка)\s+|^[≈~]\s*','',raw,flags=re.I)
    clean=re.sub(r'^от\s+(.+?)\s+до\s+(.+)$',r'\1–\2',clean,flags=re.I)
    clean=re.sub(r'^(.+?)\s+до\s+(.+)$',r'\1–\2',clean,flags=re.I)
    parts=re.split(r'\s*[-–—‑−]\s*',clean)
    if len(parts)>2:return None
    values=[_amount_fraction(p) for p in parts]
    if any(v is None or v<0 for v in values):return None
    return values if len(values)==2 else values*2


def _parse_weighted(s):
    m=_WEIGHT.search(s) or _PAREN_WEIGHT.search(s)
    if not m:return None
    left=s[:m.start()].strip(); tail=m['tail']; label=m.groupdict().get('label') or ''
    tail=re.sub(r'^(?:весом|массой)\s+','',tail,flags=re.I)
    per=re.match(r'^по\s+',tail,re.I)
    if per:tail=tail[per.end():]
    each=re.search(r'\s+(?:каждый|каждая|каждое|каждые)$',tail,re.I)
    if each:tail=tail[:each.start()]
    weight=_measure(tail)
    if not weight or _tail(tail,weight['pos']) or not weight['u']:return None
    definition=UNIT_BY_KEY.get(weight['u'])
    wn=normalize_amount(weight['q'])
    if not definition or definition.category!='mass' or wn['kind'] not in {'exact','range'}:return None
    base=_parse_prefix(left)
    if not base:
        if _name_ok(left) and countable(left) and not Q_RE.match(left) and label:
            return item(left,weight['q'],weight['u'],'postprocessing',s)
        return None
    if not base['amount'] or not base['unit']:return None
    bn=base['normalized_amount']; u=UNIT_BY_KEY.get(base['unit'])
    if not u or u.category not in {'partitive','count','package'} or bn['kind'] not in {'exact','range'}:return None
    components=[dict(amount=base['amount'],unit=base['unit']),dict(amount=weight['q'],unit=weight['u'])]
    # No arbitrary inference of the scope of an unqualified weight for >1 pieces.
    if key(label).startswith('общ') and (per or each):return None
    if (bn['kind']=='exact' and bn['value']==1 and not bn.get('approximate')) or key(label).startswith('общ'):
        return item(base['name'],weight['q'],weight['u'],'postprocessing',s,components=components)
    if per or each:
        c,w=_measure_values(base['amount']),_measure_values(weight['q'])
        if c and w and 0<=c[0]*w[0]<=c[1]*w[1]<=10**12:
            lo,hi=c[0]*w[0],c[1]*w[1]
            q=('примерно ' if wn.get('approximate') or bn.get('approximate') else '')+_decimal(lo)
            if hi!=lo:q+='–'+_decimal(hi)
            return item(base['name'],q,weight['u'],'postprocessing',s,quantity_source='derived',components=components)
    # Keep the explicit count and the original weight note; do not pretend it
    # is a total or a per-piece weight. Both written measures remain highlightable.
    return dict(base,evidence=s,components=components,modifier='; '.join(filter(None,[base.get('modifier'),m.group().strip()])))


def _parse_single(s,allow_plain=True):
    s=s.strip(' \t\r\n,;•')
    if not s or VERB.search(s):return None
    # List bullets (not minus signs before numeric amounts).
    s=re.sub(r'^(?:[-–—•*]\s+)', '', s)
    # Certain conventional ingredient names overlap with the unit dictionary.
    # A bare name in a list must not be turned into an invented implicit count.
    if allow_plain and key(s) in {'лист лавровый','лист виноградный','листья салата','кубик бульонный','ягода','лепестки','чипсы'}:
        return item(s,None,None,'postprocessing',s)
    # Attributes, purpose and additional unmeasured portions are not the food name.
    # Strip only explicit, bounded suffix patterns; never treat fat percentage as mass.
    notes=[]; core=s
    suffixes=(
        r'\s+(плюс\s+(?:ещ[её]\s+)?немного(?:\s+для\s+обвалки)?)$',
        r'\s+(жирностью\s+\d+(?:[.,]\d+)?(?:\s*[-–—]\s*\d+(?:[.,]\d+)?)?\s*(?:%|процент(?:а|ов)?))$',
        r'\s+(для\s+(?:смазывания(?:\s+[а-яё-]+){0,5}|жарки|подачи|обвалки|теста|начинки|соуса|крема|маринада|глазури|заправки)|в\s+тесто)$',
        r'\s+(по\s+желанию)$',
    )
    for pattern in suffixes:
        match=re.search(pattern,core,re.I)
        if match:
            notes.insert(0,match.group(1));core=core[:match.start()].strip()
    if notes and core:
        r=_parse_weighted(core) or _parse_prefix(core) or _parse_reverse(core)
        if not r and allow_plain and _name_ok(core) and not Q_RE.match(core) and not re.match(rf'^{UNIT_PATTERN}(?!\w)',core,re.I):
            r=item(core,None,None,'postprocessing',core)
        if r and (r['amount'] or allow_plain):
            r['modifier']='; '.join(filter(None,[r.get('modifier'),*notes]));r['evidence']=s;r['span_core']=core
            return r
    r=_parse_weighted(s) or _parse_prefix(s) or _parse_reverse(s)
    if r:return r
    # Do not silently interpret unsupported numeric/measure constructions as names.
    if allow_plain and not _WEIGHT.search(s) and _name_ok(s) and not re.match(rf'^{UNIT_PATTERN}(?!\w)',s,re.I):return item(s,None,None,'postprocessing',s)
    return None

def parse_segment(s,allow_plain=True):
    """Each alternative has its own measure; common leading measures may be shared.
    Keep legacy string alternatives alongside structured alternatives.
    """
    s=s.strip(' \t\r\n,;•')
    parts=re.split(r'\s+или\s+',s,flags=re.I)
    if len(parts)==1:return _parse_single(s,allow_plain)
    if len(parts)>8:return None
    first=_parse_single(parts[0],allow_plain)
    if first is None:return None
    choices=[first]
    for part in parts[1:]:
        other=_parse_single(part,True)
        if other is None:return None
        # A bare alternative inherits an explicit shared measure, never the
        # quantity of an independently measured alternative or a guessed unit.
        if other['amount'] is None and first['amount'] is not None:
            if first['unit_source']=='explicit' and first['quantity_source']!='derived' and not first['package_size']:
                other=item(other['name'],first['amount'],first['unit'],'postprocessing',part,quantity_source='derived',modifier='; '.join(dict.fromkeys(filter(None,[first['modifier'],other['modifier']]))) or None)
            elif first['unit_source']=='inferred' and countable(other['name']):
                other=item(other['name'],first['amount'],None,'postprocessing',part,quantity_source='derived')
            elif first['normalized_amount']['kind']=='qualitative':
                other=item(other['name'],first['amount'],None,'postprocessing',part,quantity_source='derived')
        choices.append(other)
    # Elliptical coordination with a common right-hand noun. Reconstruct the
    # display name only, keeping the literal first fragment for source offsets.
    shared_heads={
        'масла': {'растительного','оливкового','топленого','сливочного','подсолнечного','кукурузного','льняного','кунжутного','кокосового','рапсового'},
        'огурцов': {'соленых','маринованных','свежих','малосольных'},
    }
    last_words=choices[-1]['name'].split()
    if len(last_words)==2 and key(last_words[-1]) in shared_heads and key(last_words[0]) in shared_heads[key(last_words[-1])]:
        head=last_words[-1]; allowed=shared_heads[key(head)]
        for i,choice in enumerate(choices[:-1]):
            if key(choice['name']) in allowed:
                choices[i]=dict(choice,span_name=choice['name'],name=choice['name']+' '+head,modifier=choice['modifier'] or choices[-1]['modifier'])
        first=choices[0]
    return dict(first,evidence=s,alternatives=[x['name'] for x in choices],alternative_items=choices)

def _sentence_head(s):
    # Abbreviation dots stay inside a candidate; a period before a capitalised
    # word is treated conservatively as a sentence break. Decimal dots survive.
    for m in re.finditer(r'[.!?]',s):
        i=m.start()
        if s[i]=='.':
            if i and i+1<len(s) and s[i-1].isdigit() and s[i+1].isdigit():continue
            # Find a recognized abbreviation containing this dot, not just any dot.
            if any(start<=i<end for start,end in _abbreviation_spans(s)):
                if re.match(r'\s+[А-ЯЁA-Z]',s[i+1:]) and not re.match(r'\s+[лЛ]\.',s[i+1:]):return s[:i]
                continue
        return s[:i]
    return s

@lru_cache(maxsize=128)
def _abbreviation_spans(s):
    from .units import UNIT_RE
    return tuple((m.start(),m.end()) for m in UNIT_RE.finditer(s) if '.' in m.group() and (m.start()==0 or not s[m.start()-1].isalpha()))

# A component heading is not a food. Keep the source text intact: the
# separators are consumed only when making list segments, not in text offsets.
SECTION = re.compile(r'(?:(?:^|(?<=[,;\n]))\s*(?:а\s+)?|(?<=\s)а\s+)(?:для\s+(?:теста|начинки|соуса|крема|маринада|глазури|заправки|основы|посыпки|подачи)|(?:тесто|начинка|соус|крем|маринад|глазурь|заправка|основа))\s*(?:[:—–]|-(?=\s))\s*',re.I)

# An ingredient may itself be a mixture. A coordinated complement of «из»
# does not introduce another independently purchased ingredient.
COMPOSITION = re.compile(r'\bфарш\w*\s+из\s+',re.I)
MEAT_COMPONENT = re.compile(r'(?:[а-яё-]+\s+){0,2}(?:свинины|говядины|телятины|баранины|курицы|индейки|утки|крольчатины|конины|оленины|мяса|филе|грудки|бедра|бёдра)',re.I)

def _split_coordination(segment):
    if re.match(r'^\s*по\s+',segment,re.I):return [segment]
    parts=re.split(r'(\s+и\s+)(?!желанию\b)',segment,flags=re.I)
    out=[]
    for i in range(0,len(parts),2):
        part=parts[i]
        if out and COMPOSITION.search(out[-1]) and not _measure(part.strip()) and not _parse_reverse(part.strip()) and MEAT_COMPONENT.fullmatch(part.strip()):
            # Keep exact spaces/conjunctions: reconstructed strings would
            # break the evidence lookup. The split point is located below.
            out[-1]+=parts[i-1]+part
        else:out.append(part)
    return out

def split_list(s):
    # Protect decimal commas. A comma before a postfix amount is retained only
    # if the left side is a plain name and right side is a complete measure.
    raw=[part for section in SECTION.split(s) for part in re.split(r'(?<!\d),|,(?!\d)|[;\n]',section,flags=re.I)]
    raw=[piece for segment in raw for piece in _split_coordination(segment)]
    out=[];i=0
    while i<len(raw):
        part=raw[i].strip();i+=1
        if not part:continue
        if i<len(raw) and _name_ok(part) and not _parse_prefix(part) and not _parse_reverse(part):
            tail=raw[i].strip();a=_measure(tail)
            if a and not _tail(tail,a['pos']) and a['u']:
                part+=', '+tail;i+=1
        out.append(part)
    return out

def explicit_region(text):
    if len(list(INTRO.finditer(text)))>1:return None
    h=HEADER.search(text);m=INTRO.search(text)
    if h:
        start=h.end();tail=text[start:];stop=STOP.search(tail);tail=tail[:stop.start()] if stop else tail
    elif m:
        start=m.end();tail=_sentence_head(text[start:])
    else:return None
    if len(tail)>1800:return None
    return start,start+len(tail)

def explicit_list(text):
    region=explicit_region(text)
    if region is None:return None
    tail=text[slice(*region)];segments=split_list(tail);rows=[]
    for s in segments:
        if re.match(r'^по\s+',s,re.I):
            parts=re.split(r'\s+и\s+',re.sub(r'^по\s+','',s,flags=re.I),flags=re.I)
            first=parse_segment(parts[0],False)
            if not first or not first['amount'] or first['unit_source']!='explicit' or first['normalized_amount']['kind'] not in ('exact','range') or any(not _name_ok(p) or parse_segment(p,False) for p in parts[1:]):return None
            first['evidence']=s;first['modifier']='по каждому';rows.append(first)
            for name in parts[1:]:rows.append(item(name,first['amount'],first['unit'],'postprocessing',s,unit_source=first['unit_source'],modifier='по каждому'))
            continue
        r=parse_segment(s)
        if r is None:return None
        rows.append(r)
    if not rows or not any(r['amount'] for r in rows):return None
    # A final qualitative quantity can apply to coordinated unmeasured foods.
    # Only an uninterrupted conjunction licenses sharing, never a comma.
    located=[];cursor=0
    for row in rows:
        pos=tail.find(row['evidence'],cursor)
        located.append((pos,pos+len(row['evidence'])) if pos>=0 else None)
        if pos>=0:cursor=pos+len(row['evidence'])
    for i in range(len(rows)-1,0,-1):
        r=rows[i];prev=rows[i-1];a,b=located[i-1],located[i]
        if (a and b and not prev['amount'] and not prev['alternatives'] and not r['alternatives'] and r['normalized_amount'] and r['normalized_amount']['kind']=='qualitative' and re.fullmatch(r'\s+и\s+',tail[a[1]:b[0]],re.I)):
            rows[i-1]=item(prev['name'],r['amount'],None,'postprocessing',prev['evidence'],quantity_source='derived')
    return rows

def _local_prefix(text,start,end,boundary):
    # Retain punctuation until a complete measure is parsed. Search word/numeric
    # boundaries only, never restart inside decimals, fractions or ranges.
    prefix=text[boundary:start];name=text[start:end]
    if '\n' in prefix or '\r' in prefix:
        boundary+=max(prefix.rfind('\n'),prefix.rfind('\r'))+1;prefix=text[boundary:start]
    for m in re.finditer(r'(?<![\w.,/⁄−+–—-])(?=\S)',prefix):
        offset=m.start();candidate=prefix[offset:]+name
        # Reject suffixes of invalid/unsupported compound quantities or modifiers.
        before=prefix[:offset].rstrip()
        if before and (re.search(r'\d\s*[/.,–—−-]?\s*$',before) or re.search(r'\b(?:от|до|около|примерно|приблизительно|порядка|не более|не менее|по|минус)\s*$',before,re.I) or (re.search(rf'(?<!\w)(?:{WORD})$',before,re.I) and not (re.search(r'(?<!\w)с$',before,re.I) and re.match(rf'(?:{QUAL_RE})(?!\w)',candidate,re.I))) or re.search(rf'(?<!\w)(?:{NUM}|{WORD}){H}*(?:{UNIT_PATTERN})$',before,re.I)):
            continue
        r=parse_segment(candidate,False)
        if not r or key(r['name'])!=key(name) or not r['amount']:continue
        # «200 г. Мука» might be two sentences. Do not link it automatically.
        if name[:1].isupper() and prefix.rstrip().endswith('.'):continue
        if key(r['amount']) in {'три','трем'} and not r['unit']:continue
        return r
    return None

def _local_suffix(text,start,end,limit):
    tail=text[end:min(end+160,limit)];name=text[start:end]
    # Only explicit separators/parentheses in running prose. A plain postfix
    # amount is allowed when it occupies the rest of a line or whole input.
    tail=tail.split('\n',1)[0].split('\r',1)[0]
    if not tail.strip():return None
    if re.match(r'^\s*\(',tail):
        m=re.match(r'^\s*\([^()]+\)',tail)
        candidates=[m.group()] if m else []
    elif re.match(r'^\s*[:—–-]',tail):
        candidates=[tail[:i].rstrip() for i in range(len(tail),0,-1) if i==len(tail) or (tail[i:i+1] in ',;.!?' and not (i>0 and i+1<len(tail) and tail[i-1].isdigit() and tail[i+1].isdigit()) and not any(a<=i<b for a,b in _abbreviation_spans(tail)))]
    else:
        candidates=[tail.strip()] if limit==len(text) or '\n' in text[end:limit] else []
    for t in candidates:
        r=_parse_reverse(name+' '+t.strip())
        if r and key(r['name'])==key(name) and r['amount'] and r['unit']:return r
    return None

def build_recipe_items(text,entities,ingredients):
    declared=explicit_list(text)
    if declared is not None:return declared
    mentions=[e for e in sorted(entities,key=lambda e:e['start']) if e['type']=='INGREDIENT']
    result=[];located=[];last_end=0
    for e,old in zip(mentions,ingredients):
        name=e['text'];q=old['amount'];u=old['unit'];start=e['start'];end=e['end']
        # Recover full textual measure even when model has a partial amount.
        boundary=max([last_end,start-160,0]+[x['end'] for x in entities if x['end']<=start and x['type'] in {'ACTION','DURATION'}])
        recovered=_local_prefix(text,start,end,boundary)
        if not recovered and not q:
            limit=min([len(text)]+[x['start'] for x in entities if x['start']>=end and x['type'] in {'ACTION','INGREDIENT','DURATION'}])
            recovered=_local_suffix(text,start,end,limit)
        if recovered and (not q or key(q)!=key(recovered['amount']) or unit_display(u)!=recovered['unit'] or recovered['modifier']):
            result.append(recovered)
        else:
            result.append(item(name,q,u,'model',name))
        raw=recovered['evidence'] if recovered else name
        p=text.find(raw,boundary,min(len(text),end+160))
        located.append((p,p+len(raw)) if p>=0 and p<=start<end<=p+len(raw) else (start,end))
        last_end=end
    # In running prose, only group adjacent anchored ingredient mentions when
    # their exact evidence is connected by «или» and the complete group parses.
    grouped=[];i=0
    while i<len(result):
        j=i+1
        while j<len(result) and j-i<8 and re.fullmatch(r'\s+или\s+',text[located[j-1][1]:located[j][0]],re.I):
            j+=1
        if j>i+1:
            candidate=parse_segment(text[located[i][0]:located[j-1][1]],True)
            choices=candidate.get('alternative_items',[]) if candidate else []
            if len(choices)==j-i and all(key(a['name'])==key(b['name']) and (not b['amount'] or key(a['amount'] or '')==key(b['amount'])) for a,b in zip(choices,result[i:j])):
                grouped.append(candidate);i=j;continue
        grouped.append(result[i]);i+=1
    result=grouped
    quantified={canonical(r['name']) for r in result if r['amount'] is not None}
    seen=set();compact=[]
    for r in result:
        k=canonical(r['name'])
        if r['amount'] is None:
            if k in quantified or k in seen:continue
            seen.add(k)
        compact.append(r)
    return compact
