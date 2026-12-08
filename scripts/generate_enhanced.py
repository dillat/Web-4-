"""Generate a new weak dataset, preserving every original example and token."""
import argparse,json,tempfile,time
from pathlib import Path
from collections import Counter
from importlib.metadata import version
from nlp.enhanced.refined import Refined
from nlp.validation import validate
from nlp.reference import digest

def read(p):
    with open(p,encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]

def index(rows):
    out={}
    for r in rows:
        k=(r['recipe_id'],r['kind'])
        if k in out: raise ValueError('Duplicate example')
        out[k]=r
    return out

def generate(train,old,model,output):
    expected=[]
    for r in train:
        if r['recipe_text']: expected.append(dict(recipe_id=r['id'],kind='instructions',text=r['recipe_text']))
        expected.append(dict(recipe_id=r['id'],kind='ingredient_list',text='\n'.join(i['name']+(' '+str(i['raw']) if i['raw'] else '') for i in r['ingredients'])))
    idx=index(expected); original=index(old)
    if idx.keys()!=original.keys() or not idx: raise ValueError('Training example sets differ')
    stats={k:Counter() for k in ('old_entities','new_entities','added','removed','old_tags','new_tags','transitions','rules')}
    changed=total=changed_rows=0
    with output.open('x',encoding='utf-8') as f:
        for r in old:
            k=(r['recipe_id'],r['kind']); text=r['text']
            if text!=idx[k]['text'] or r.get('label_source')!='weak': raise ValueError(f'Text or provenance mismatch: {k}')
            before=validate(r)
            if before['tokens']!=r['tokens']: raise ValueError(f'Old token mismatch: {k}')
            after=validate(model.predict(text))
            if after['text']!=text or after['tokens']!=before['tokens']: raise ValueError(f'New text/token mismatch: {k}')
            def spans(x): return {(e['start'],e['end'],e['type']) for e in x['entities']}
            x,y=spans(before),spans(after)
            for name,s in [('old_entities',x),('new_entities',y),('added',y-x),('removed',x-y)]: stats[name].update(t for _,_,t in s)
            stats['old_tags'].update(before['tags']); stats['new_tags'].update(after['tags']); stats['rules'].update(e['rule'] for e in after['entities'])
            n=sum(a!=b for a,b in zip(before['tags'],after['tags'])); changed+=n; total+=len(before['tags']); changed_rows+=bool(n)
            stats['transitions'].update(f'{a} -> {b}' for a,b in zip(before['tags'],after['tags']) if a!=b)
            f.write(json.dumps(dict(recipe_id=k[0],kind=k[1],label_source='weak',**after),ensure_ascii=False)+'\n')
    return dict(examples=len(old),recipes=len(train),tokens=total,changed_tokens=changed,changed_token_fraction=changed/total if total else 0,changed_examples=changed_rows,**{k:dict(v) for k,v in stats.items()})

def main():
    p=argparse.ArgumentParser(); p.add_argument('train'); p.add_argument('old'); p.add_argument('--output',required=True); a=p.parse_args()
    out=Path(a.output)
    if out.exists(): p.error('Output must not exist')
    train,old=read(a.train),read(a.old)
    if len(train)!=4640 or len(old)!=9237: raise ValueError('Unexpected full training size')
    start=time.perf_counter(); model=Refined(train)
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/'result'; stage.mkdir(); target=stage/'train_weak_v2.jsonl'
        stats=generate(train,old,model,target)
        stats.update(experiment='EXP-007E',seconds=time.perf_counter()-start,train_sha256=digest(a.train),old_sha256=digest(a.old),new_sha256=digest(target),versions={k:version(k) for k in ('pymorphy3','pymorphy3-dicts-ru')})
        (stage/'dataset_audit.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
        (stage/'lexicon_audit.json').write_text(json.dumps(model.audit(),ensure_ascii=False,indent=2),encoding='utf-8')
        if out.exists(): raise FileExistsError(out)
        stage.rename(out)
    print(json.dumps(stats,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
