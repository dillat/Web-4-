import argparse,csv,json,random
from pathlib import Path

def split(source,groups,output,seed=42):
    with open(groups,encoding='utf-8-sig') as f: mapping={str(r['id']):r['group_id'] for r in csv.DictReader(f)}
    with open(source,encoding='utf-8') as f: rows=[json.loads(l) for l in f]
    ids=[str(r['id']) for r in rows]
    if len(set(ids))!=len(ids) or set(ids)!=set(mapping): raise ValueError('IDs and groups must match exactly')
    keys=sorted(set(mapping.values())); random.Random(seed).shuffle(keys)
    n=len(keys); a=int(n*.8); b=int(n*.9)
    assignment={k:('train' if i<a else 'dev' if i<b else 'test') for i,k in enumerate(keys)}
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    for part in ('train','dev','test'):
        with (output/f'{part}.jsonl').open('w',encoding='utf-8') as f:
            for r in rows:
                if assignment[mapping[str(r['id'])]]==part: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    (output/'manifest.json').write_text(json.dumps(dict(seed=seed,groups=assignment),ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('source'); p.add_argument('groups'); p.add_argument('--output',default='data/splits'); p.add_argument('--seed',type=int,default=42); a=p.parse_args(); split(a.source,a.groups,a.output,a.seed)
