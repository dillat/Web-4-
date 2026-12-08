"""Conservative recipe preparation; Python 3.11+, standard library only."""
import argparse, ast, csv, json, re, unicodedata, hashlib
from pathlib import Path
from collections import Counter
from fractions import Fraction

UNITS = {alias: canonical for canonical, aliases in {
 'г':['г','гр','грамм','граммов'], 'кг':['кг','килограмм'], 'мл':['мл'], 'л':['л'],
 'шт.':['шт','шт.','штука','штук'], 'ст. л.':['ст. л.','ст.л.'], 'ч. л.':['ч. л.','ч.л.'],
 'стакан':['стак.','стакан'], 'зубчик':['зуб.','зубчик'], 'пучок':['пуч.','пучок'],
 'пакет':['пакет.','пакет'], 'банка':['бан.','банка'], 'щепотка':['щепот.','щепотка'],
 'пачка':['пач.','пачка'], 'горсть':['горст.','горсть'], 'ломтик':['ломт.','ломтик'],
 'упаковка':['упак.','упаковка'], 'веточка':['веточ.','веточка'], 'вилок':['вилок'],
 'долька':['дол.','долька'], 'бутылка':['бут.','бутылка']}.items() for alias in aliases}
NUM = r'(?:\d+\s+\d+\s*/\s*\d+|\d+\s*/\s*\d+|\d+(?:[.,]\d+)?)'
AMOUNT = re.compile(rf'^({NUM})(?:\s*[-–—]\s*({NUM}))?\s*(.*?)$')

def normalize(text):
    text = unicodedata.normalize('NFC', text or '')
    text = re.sub(r'[\u200b\ufeff]', '', text)
    return '\n'.join(' '.join(line.split()) for line in text.splitlines()).strip()

def number(s):
    parts = re.sub(r'\s*/\s*','/',s).replace(',','.').split()
    return sum((Fraction(p) for p in parts), Fraction(0))

def parse_amount(raw):
    result = dict(raw=raw, kind='missing', amount=None, amount_max=None, unit=None, unit_raw=None, exact=None, exact_max=None)
    if raw is None or not str(raw).strip(): return result
    s = normalize(str(raw)).casefold()
    if s in {'по вкусу','по необходимости','по желанию'}:
        return dict(result,kind='qualitative')
    m = AMOUNT.fullmatch(s)
    if not m: return dict(result,kind='unparsed')
    a,b,u = m.groups(); unit = UNITS.get(u) if u else None
    if u and unit is None: return dict(result,kind='unparsed',unit_raw=u)
    try:
        x,y = number(a), number(b) if b else None
        if y is not None and y < x: return dict(result,kind='unparsed')
        return dict(result,kind='range' if b else 'numeric',amount=float(x),amount_max=float(y) if y is not None else None,unit=unit,unit_raw=u or None,exact=str(x),exact_max=str(y) if y is not None else None)
    except (ValueError,ZeroDivisionError,OverflowError): return dict(result,kind='unparsed')

def remove_repeats(text, min_tokens=12, max_tokens=2000):
    # Exact adjacent blocks of whitespace-delimited tokens, including punctuation.
    # Preserve the first copy and all non-repeated text; record each deletion.
    matches=list(re.finditer(r'\S+',text)); words=[m.group() for m in matches]
    positions={}; removed=[]; keep=[]; i=0
    for j,w in enumerate(words): positions.setdefault(w,[]).append(j)
    while i<len(words):
        candidates=[j-i for j in positions[words[i]] if i+2<=j<=min(i+max_tokens,(len(words)+i)//2)]
        size=next((k for k in candidates if words[i:i+k]==words[i+k:i+2*k] and (k>=min_tokens or (i+3*k<=len(words) and words[i:i+k]==words[i+2*k:i+3*k] and words[i+k-1].endswith((".","!","?"))))),0)
        if not size: keep.append(i); i+=1; continue
        keep.extend(range(i,i+size)); j=i+size
        while words[j:j+size]==words[i:i+size]:
            removed.append({'start':matches[j].start(),'end':matches[j+size-1].end(),'tokens':size,'rule':'long_adjacent' if size>=min_tokens else 'short_triple_sentence_end','text':text[matches[j].start():matches[j+size-1].end()]}); j+=size
        i=j
    if not removed: return text,removed
    # Remove spans backwards, retaining the original separators elsewhere.
    for event in reversed(removed):
        a,b=event['start'],event['end']; text=text[:a]+text[b:]
    return normalize(text),removed

def prepare(source, output, min_tokens=12):
    output.mkdir(parents=True,exist_ok=True); csv.field_size_limit(10_000_000)
    counts=Counter(); kinds=Counter(); seen={}; changes=[]; rejected=[]
    with source.open(encoding='utf-8-sig',newline='') as f, (output/'recipes.jsonl').open('w',encoding='utf-8') as out, (output/'recipes.csv').open('w',encoding='utf-8-sig',newline='') as cf:
        reader=csv.DictReader(f); required={'url','name','ingredients','recipe_text'}
        if not required.issubset(reader.fieldnames or []): raise ValueError('Missing required columns')
        writer=csv.DictWriter(cf,fieldnames=['url','name','ingredients','recipe_text']); writer.writeheader()
        for i,row in enumerate(reader,1):
            counts['input_rows']+=1
            try:
                ing=ast.literal_eval(row['ingredients']); assert isinstance(ing,dict) and ing and all(isinstance(k,str) and k.strip() for k in ing)
            except (ValueError,SyntaxError,TypeError,AssertionError):
                rejected.append({'row':i,'reason':'invalid_ingredients'}); continue
            raw=row['recipe_text'] or ''; norm=normalize(raw); clean,events=remove_repeats(norm,min_tokens)
            items=[dict(name=normalize(k),name_raw=k,**parse_amount(v)) for k,v in ing.items()]
            key=json.dumps([normalize(row['name']).casefold(), sorted((normalize(k).casefold(),normalize(str(v)).casefold()) for k,v in ing.items()),clean.casefold()],ensure_ascii=False)
            if key in seen:
                rejected.append({'row':i,'reason':'exact_duplicate','first_row':seen[key]}); continue
            seen[key]=i
            counts['output_rows']+=1; counts['raw_chars']+=len(raw); counts['clean_chars']+=len(clean)
            counts['normalized_rows']+=int(raw!=norm); counts['repeat_rows']+=bool(events); counts['removed_blocks']+=len(events); counts['removed_tokens']+=sum(e['tokens'] for e in events); counts['empty_instructions']+=not bool(clean)
            kinds.update(x['kind'] for x in items)
            record=dict(id=i,url=row['url'],name=normalize(row['name']),recipe_text_raw=raw,recipe_text=clean,ingredients=items,has_instructions=bool(clean))
            out.write(json.dumps(record,ensure_ascii=False)+'\n')
            writer.writerow(dict(url=row['url'],name=record['name'],ingredients=repr(ing),recipe_text=clean))
            if raw!=clean: changes.append(dict(row=i,raw_chars=len(raw),clean_chars=len(clean),normalized=raw!=norm,repeat_events=events))
    for name,records in [('changes',changes),('rejected',rejected)]:
        with (output/(name+'.jsonl')).open('w',encoding='utf-8') as f:
            for record in records: f.write(json.dumps(record,ensure_ascii=False)+'\n')
    report=dict(counts, rejected_rows=len(rejected),amount_kinds=dict(kinds),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),min_repeat_tokens=min_tokens,max_repeat_tokens=2000,repeat_offsets='normalized text, before deletions',near_duplicates='not removed; requires separate review',version='2.0',short_repeat_rule='2+ tokens, three adjacent copies, sentence-final punctuation')
    (output/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source',type=Path); p.add_argument('--output',type=Path,default=Path('data/processed')); p.add_argument('--min-repeat-tokens',type=int,default=12); a=p.parse_args()
    if a.min_repeat_tokens<2: p.error('minimum must be >= 2')
    prepare(a.source,a.output,a.min_repeat_tokens)
