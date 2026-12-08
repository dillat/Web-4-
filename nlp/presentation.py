"""User-facing spans backed by text, without changing frozen NER predictions.
Only parsed list entries and quantities anchored to model ingredient mentions
can contribute spans. Inferred numbers/units have no character span.
"""
import re
from .recipe_items import explicit_region, explicit_list, _local_prefix, _local_suffix, key, SECTION, Q_RE, parse_segment, morph, WORD, NUM, INTRO, normalize_amount
from .units import UNIT_RE, UNIT_PATTERN, match_unit
from .tokenizer import tokenize


def _literal(s, value):
    if not value:
        return []
    return [(m.start(), m.end()) for m in re.finditer(r'(?<!\w)' + re.escape(value) + r'(?!\w)', s, re.I)]


def _row_spans(text, row, start, end):
    evidence = text[start:end]
    core=row.get('span_core')
    if core and evidence.startswith(core):evidence=core
    names = _literal(evidence, row.get('span_name',row['name']))
    if len(names) != 1:
        return []
    a,b = names[0]
    spans = [(a,b,'INGREDIENT')]
    measure_regions = [(0,a),(b,len(evidence))]
    quantities = []
    units = set()
    if row.get('quantity_source')=='explicit':
        quantities.append(row.get('amount'))
    if row.get('unit_source')=='explicit':
        units.add(row.get('unit'))
    for component in row.get('components', []):
        quantities.append(component['amount']);units.add(component['unit'])
    if row.get('package_size'):
        p=row['package_size'];quantities.append(p['amount']);units.add(p['unit'])
    # Derived shared quantities live in the first branch only. Fused half
    # constructions are one written quantity, not two fabricated tokens.
    for lo,hi in measure_regions:
        fragment=evidence[lo:hi]
        for q in set(quantities):
            matches=_literal(fragment,q)
            if q and q[-1].isdigit():
                # No space between a number and a recognized unit (200г).
                for m in re.finditer(r'(?<!\w)'+re.escape(q),fragment,re.I):
                    unit,stop=match_unit(fragment,m.end())
                    if unit and unit.key in units:matches.append((m.start(),m.end()))
            for i,j in matches:spans.append((lo+i,lo+j,'QUANTITY'))
        for m in UNIT_RE.finditer(fragment):
            i,j=lo+m.start(),lo+m.end()
            if i and evidence[i-1].isalpha():continue
            u,stop=match_unit(evidence,i)
            if u and stop==j and u.key in units:
                # Only measure-bearing regions, never a name or modifier.
                spans.append((i,j,'UNIT'))
        if 'пол' in quantities:
            for m in re.finditer(r'(?<!\w)пол[-‑]?',fragment,re.I):
                u,j=match_unit(fragment,m.end())
                if u and u.key in units:
                    spans.append((lo+m.start(),lo+j,'QUANTITY'))
    return [(start+i,start+j,k) for i,j,k in spans]


def _declared_spans(text, rows, region):
    """Locate exact source excerpts in order, never search outside the list."""
    cursor=region[0];end=region[1];out=[];previous=None
    for row in rows:
        evidence=row['evidence'];start=text.find(evidence,cursor,end)
        # Distributed measures may reuse the identical excerpt. Use it only
        # when the previous excerpt is the same (not an unrelated occurrence).
        if start<0 and previous and previous[0]==evidence:
            start=previous[1]
        if start<0:continue
        stop=start+len(evidence);cursor=max(cursor,stop);previous=(evidence,start)
        choices=row.get('alternative_items') or [row]
        sub=start
        for choice in choices:
            raw=choice['evidence'];p=text.find(raw,sub,stop)
            if p<0:continue
            out.extend(_row_spans(text,choice,p,p+len(raw)));sub=p+len(raw)
    return out


def _local_spans(text, entities, excluded):
    out=[];last_end=0
    for e in entities:
        if e['type']!='INGREDIENT':continue
        a,b=e['start'],e['end']
        if excluded and excluded[0]<=a<excluded[1]:
            last_end=b;continue
        left=max([last_end,a-160,excluded[1] if excluded and a>=excluded[1] else 0]+[x['end'] for x in entities if x['end']<=a and x['type'] in {'ACTION','DURATION'}])
        right=min([len(text)]+[x['start'] for x in entities if x['start']>=b and x['type'] in {'INGREDIENT','ACTION','DURATION'}])
        r=_local_prefix(text,a,b,left)
        if not r:r=_local_suffix(text,a,b,right)
        if r:
            raw=r['evidence'];p=text.find(raw,left,min(right,b+160))
            if p>=0 and p<=a<b<=p+len(raw) and text[p:p+len(raw)]==raw:
                # Don't manufacture an additional ingredient span outside the
                # declared list: the anchor is the original ingredient.
                out.extend(x for x in _row_spans(text,r,p,p+len(raw)) if x[2]!='INGREDIENT')
        last_end=b
    return out


def _measure_candidates(text, entities, excluded):
    """Full, explicit measure before an anchored ingredient. Does not depend
    on successful parsing of the entire list or the model's UNIT label.
    Allow a short agreeing-looking adjectival gap, not clauses/tools.
    """
    out=[]
    for m in Q_RE.finditer(text):
        a,b=m.span()
        if excluded and excluded[0]<=a<excluded[1]:continue
        if a and (text[a-1].isalnum() or text[a-1] in '.,/⁄−+–—-'):continue
        before=text[max(0,a-80):a].rstrip()
        if re.search(r'(?:\d|\b(?:от|до|около|примерно|приблизительно|порядка|не более|не менее|минус|по))\s*$',before,re.I):continue
        # Do not restart at a suffix of a malformed numeric expression.
        if re.search(rf'(?<!\w){WORD}\s*$',before,re.I):continue
        if re.search(rf'(?<!\w)(?:{NUM}|{WORD})\s*(?:{UNIT_PATTERN})$',before,re.I):continue
        ustart=b+len(text[b:])-len(text[b:].lstrip(' \t\u00a0\u202f'))
        unit,ustop=match_unit(text,ustart)
        if not unit or ustop>=len(text) or not text[ustop].isspace() or text[ustop] in '\r\n':continue
        for e in entities:
            if e['type']!='INGREDIENT' or e['start']<ustop or e['start']-ustop>70:continue
            gap=text[ustop:e['start']]
            if not re.fullmatch(r'[ \t\u00a0\u202f]+(?:[А-Яа-яЁё-]+[ \t\u00a0\u202f]+){0,3}',gap):break
            if text[ustop-1]=='.' and text[ustop:e['end']].lstrip()[:1].isupper():break
            words=gap.split()
            analyzer=morph()
            if words and any(not (any(p.tag.POS in {'ADJF','PRTF'} for p in analyzer.parse(w)) if analyzer else re.fullmatch(r'[а-яё-]+(?:ого|его|ой|ей|ых|их|ому|ему|ыми|ими)',w,re.I)) for w in words):break
            if any(x['start']<e['start'] and ustop<x['end'] and x['type'] in {'ACTION','DURATION','INGREDIENT'} for x in entities):break
            candidate=text[a:e['end']];row=parse_segment(candidate,False)
            name=text[ustop:e['end']].strip()
            if row and row['name']==name and row['unit']==unit.key and row['quantity_source']=='explicit' and row['unit_source']=='explicit' and row['normalized_amount']['kind'] in {'exact','range'}:
                nstart=ustop+len(gap)-len(gap.lstrip())
                out.extend([(a,b,'QUANTITY'),(ustart,ustop,'UNIT'),(nstart,e['end'],'INGREDIENT')])
            break
    return out


_TIME=re.compile(r'(?:секунд(?:а|у|ы|ой|ами|ах)?|минут(?:а|у|ы|ой|ами|ах)?|час(?:а|ов|у|ами|ах)?|сут(?:ки|ок|ками)|д(?:ень|ня|ней|нями)|недел(?:я|ю|и|ь|ями)|сек\.|мин\.|ч\.)(?!\w)',re.I)
_APPROX=re.compile(r'^(?:(?:около|примерно|приблизительно|порядка)\s+|[≈~]\s*)',re.I)

def _duration_repairs(text, entities):
    """Only repair a written time expression overlapping an existing DURATION.
    This is not a new action detector or an unanchored duration classifier."""
    anchors=[e for e in entities if e['type']=='DURATION'];out=[]
    if not anchors:return out
    for m in Q_RE.finditer(text):
        a,b=m.span()
        if a and (text[a-1].isalnum() or text[a-1] in '.,/⁄−+–—-'):continue
        if normalize_amount(m.group())['kind'] not in {'exact','range'}:continue
        # Explicit time unit; horizontal spacing only.
        j=b+len(text[b:])-len(text[b:].lstrip(' \t\u00a0\u202f'))
        tm=_TIME.match(text,j)
        if not tm:continue
        approx=_APPROX.match(m.group())
        if approx:a+=approx.end()
        stop=tm.end()
        if any(a<=e['start'] and e['end']<=stop for e in anchors):
            out.append((a,stop,'DURATION'))
    return out


def enhanced_entities(text, entities, rows):
    entities=sorted(entities,key=lambda e:e['start'])
    region=explicit_region(text)
    declared=explicit_list(text) if region else None
    candidates=_declared_spans(text,rows,region) if declared is not None else []
    candidates+=_local_spans(text,entities,region if declared is not None else None)
    if len(list(INTRO.finditer(text)))<=1:
        candidates+=_measure_candidates(text,entities,region if declared is not None else None)
    candidates+=_duration_repairs(text,entities)
    ignored=[]
    if declared is not None:
        ignored.extend((region[0]+m.start(),region[0]+m.end()) for m in SECTION.finditer(text[slice(*region)]))
        cursor=region[0]
        for row in declared:
            ev=row['evidence'];p=text.find(ev,cursor,region[1]);core=row.get('span_core')
            if p<0:continue
            cursor=p+len(ev)
            if core and ev.startswith(core):ignored.append((p+len(core),cursor))
    tokens=tokenize(text);starts={t['start'] for t in tokens};ends={t['end'] for t in tokens}
    # Preserve token alignment. Longest validated candidate wins if two
    # application patterns overlap; raw scores survive exact matches only.
    accepted=[]
    for a,b,k in sorted(set(candidates),key=lambda x:(-(x[1]-x[0]),x[0],x[2])):
        if a not in starts or b not in ends or a>=b or any(a<y and x<b for x,y,_ in accepted):continue
        accepted.append((a,b,k))
    raw={(e['start'],e['end'],e['type']):e for e in entities}
    result=[]
    for a,b,k in accepted:
        if (a,b,k) in raw:result.append(dict(raw[a,b,k],source='model'))
        else:result.append(dict(text=text[a:b],start=a,end=b,type=k,score=None,source='postprocessing'))
    for e in entities:
        if not any(e['start']<b and a<e['end'] for a,b,_ in accepted) and not (e['type']=='INGREDIENT' and any(a<=e['start']<e['end']<=b for a,b in ignored)):
            result.append(dict(e,source='model'))
    return sorted(result,key=lambda e:e['start'])
