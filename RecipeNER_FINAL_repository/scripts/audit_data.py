"""Read-only corpus audit. Python 3.11+, standard library only."""
import argparse
import ast
import csv
import hashlib
import json
import random
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def tokens(text):
    return re.findall(r'\w+', normalize(text))


def describe(values):
    if not values:
        return {}
    s = sorted(values)
    return {'min': s[0], 'median': statistics.median(s), 'mean': round(statistics.mean(s), 2), 'p95': s[int(.95*(len(s)-1))], 'max': s[-1]}


def audit(source, output, seed=42):
    output.mkdir(parents=True, exist_ok=True)
    csv.field_size_limit(10_000_000)
    with source.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        required = {'url', 'name', 'ingredients', 'recipe_text'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f'Missing columns: {required-set(reader.fieldnames or [])}')
        rows = list(reader)
    defects = Counter(); names = Counter(); amounts = Counter(); units = Counter(); kinds = Counter()
    lengths = []; word_lengths = []; counts = []; issues = []; seen = defaultdict(dict); duplicates = []; near = []
    # Near duplicates: deterministic candidate blocking by normalized title or ingredient-name set.
    blocks = defaultdict(list); shingles = {}; compared = set()
    for i, row in enumerate(rows, 1):
        flags = set(); text = row['recipe_text'] or ''; ts = tokens(text)
        for field in required:
            if not (row[field] or '').strip(): flags.add('empty_'+field)
        lengths.append(len(text)); word_lengths.append(len(ts))
        if re.search(r'[\u200b-\u200f\ufeff\u00a0]', text): flags.add('special_whitespace_or_invisible')
        if re.search(r'<\/?[a-zA-Z][^>]*>', text): flags.add('html_like')
        sentences = [normalize(x) for x in re.split(r'(?<=[.!?])\s+|\n+', text) if len(tokens(x)) >= 5]
        if len(sentences) != len(set(sentences)): flags.add('repeated_sentence')
        grams = [tuple(ts[j:j+8]) for j in range(len(ts)-7)]
        if len(grams) != len(set(grams)): flags.add('repeated_8gram')
        try:
            ing = ast.literal_eval(row['ingredients'] or '')
            if not isinstance(ing, dict): raise ValueError('not dict')
        except (ValueError, SyntaxError, TypeError):
            flags.add('invalid_ingredients'); ing = None
        if ing is not None:
            counts.append(len(ing))
            if not ing: flags.add('empty_ingredient_dict')
            for name, value in ing.items():
                names[normalize(str(name))] += 1
                if not str(name).strip(): flags.add('empty_ingredient_name')
                if value is None or not str(value).strip():
                    kinds['missing'] += 1; flags.add('missing_amount'); continue
                a = normalize(str(value)); amounts[a] += 1
                m = re.match(r'^\s*(\d+(?:[.,]\d+)?(?:\s+\d+\s*/\s*\d+|\s*/\s*\d+)?(?:\s*[-–—]\s*\d+(?:[.,]\d+)?)?)\s*(.*)$', a)
                if m:
                    num, unit = m.groups(); units[unit or '(без единицы)'] += 1
                    kinds['range' if re.search('[-–—]',num) else 'fraction' if '/' in num else 'decimal' if re.search('[.,]',num) else 'integer'] += 1
                else: kinds['non_numeric_or_other'] += 1; flags.add('non_numeric_amount')
        for key, value in [('url', normalize(row['url'] or '')), ('text', normalize(text)), ('record', json.dumps([normalize(row[k] or '') for k in sorted(required)], ensure_ascii=False))]:
            if not value: continue
            if value in seen[key]: duplicates.append({'kind':key,'first_row':seen[key][value],'row':i})
            else: seen[key][value] = i
        if len(ts)>=10:
            sh = set(tuple(ts[j:j+5]) for j in range(len(ts)-4)); shingles[i]=sh
            keys = [('title',normalize(row['name'] or ''))]
            if ing: keys.append(('ingredients',tuple(sorted(normalize(str(k)) for k in ing))))
            for key in keys:
                if not key[1]: continue
                for prev in blocks[key]:
                    pair=(prev,i)
                    if pair in compared: continue
                    compared.add(pair); other=shingles[prev]
                    if sh==other: continue
                    score=len(sh & other)/len(sh | other)
                    if score>=.8: near.append({'first_row':prev,'row':i,'jaccard':round(score,4)})
                blocks[key].append(i)
        defects.update(flags)
        if flags: issues.append({'row':i,'url':row['url'],'flags':';'.join(sorted(flags))})
    def write_csv(name, records, fields):
        with (output/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(records)
    for name,c in [('ingredient_frequency',names),('amount_frequency',amounts),('unit_candidates',units)]:
        write_csv(name+'.csv',[{'value':k,'count':v} for k,v in c.most_common()],['value','count'])
    write_csv('issues.csv',issues,['row','url','flags']); write_csv('exact_duplicates.csv',duplicates,['kind','first_row','row']); write_csv('near_duplicates.csv',near,['first_row','row','jaccard'])
    sample=random.Random(seed).sample(range(len(rows)),min(10,len(rows)))
    write_csv('manual_review.csv',[{'row':j+1,'url':rows[j]['url'],'name':rows[j]['name'],'review_status':'pending','notes':''} for j in sample],['row','url','name','review_status','notes'])
    report={'source':source.name,'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'seed':seed,'rows':len(rows),'columns':sorted(required),'defects':dict(defects),'rows_flagged':len(issues),'ingredient_entries':sum(names.values()),'unique_normalized_names':len(names),'amount_types':dict(kinds),'text_chars':describe(lengths),'text_tokens':describe(word_lengths),'ingredients_per_recipe':describe(counts),'exact_duplicate_extra_rows':dict(Counter(x['kind'] for x in duplicates)),'near_duplicate_pairs':len(near),'near_candidate_pairs':len(compared),'near_method':'5-token shingle Jaccard >= 0.8; same normalized title or ingredient-name set; not exhaustive','manual_sample_rows':[j+1 for j in sample]}
    (output/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path); parser.add_argument('--output',type=Path,default=Path('audit')); parser.add_argument('--seed',type=int,default=42)
    args=parser.parse_args(); audit(args.source,args.output,args.seed)
