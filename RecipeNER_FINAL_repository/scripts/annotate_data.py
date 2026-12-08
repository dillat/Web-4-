import argparse,json,random
from pathlib import Path
from collections import Counter
from nlp.lexicons import Lexicon
from nlp.annotation import annotate

def read(path):
    with open(path,encoding='utf-8') as f:
        for line in f: yield json.loads(line)
def run(splits,output):
    splits=Path(splits); output=Path(output); output.mkdir(parents=True,exist_ok=True)
    lex=Lexicon(i['name'] for r in read(splits/'train.jsonl') for i in r['ingredients'])
    stats={}
    for part in ('train','dev'):
        counts=Counter(); entities=Counter(); n=0
        with (output/f'{part}_weak.jsonl').open('w',encoding='utf-8') as f:
            for r in read(splits/f'{part}.jsonl'):
                items=[('instructions',r['recipe_text'])] if r['recipe_text'] else []
                items += [('ingredient_list','\n'.join(i['name']+(' '+str(i['raw']) if i['raw'] else '') for i in r['ingredients']))]
                for kind,text in items:
                    result=annotate(text,lex); counts.update(result['tags']); entities.update(e['type'] for e in result['entities']); n+=1
                    f.write(json.dumps(dict(recipe_id=r['id'],kind=kind,label_source='weak',**result),ensure_ascii=False)+'\n')
        stats[part]=dict(examples=n,tags=counts,entities=entities)
    # Blind annotation packets: no predicted labels, no structured ingredient hints for instructions.
    for part in ('dev','test'):
        rows=list(read(splits/f'{part}.jsonl')); random.Random(42).shuffle(rows)
        with (output/f'{part}_gold_pending.jsonl').open('w',encoding='utf-8') as f:
            for r in rows[:100]:
                for kind,text in [('instructions',r['recipe_text']),('ingredient_list','\n'.join(i['name']+(' '+str(i['raw']) if i['raw'] else '') for i in r['ingredients']))]:
                    if text: f.write(json.dumps(dict(recipe_id=r['id'],kind=kind,text=text,entities=[],status='pending'),ensure_ascii=False)+'\n')
    (output/'summary.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('splits'); p.add_argument('--output',default='data/annotated'); a=p.parse_args(); run(a.splits,a.output)
