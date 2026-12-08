import argparse,json,time
from pathlib import Path
from collections import Counter
from importlib.metadata import version
from nlp.enhanced.combined import Combined
from nlp.reference import load_reference,digest
from nlp.metrics import evaluate
from nlp.validation import validate

def main():
    p=argparse.ArgumentParser(); p.add_argument('train'); p.add_argument('gold'); p.add_argument('--output',required=True); a=p.parse_args()
    out=Path(a.output)
    if out.exists(): p.error('Output must not exist')
    gold=load_reference(a.gold,'dev')
    with open(a.train,encoding='utf-8') as f: train=[json.loads(l) for l in f if l.strip()]
    if {r['id'] for r in train}&{r['recipe_id'] for r in gold}: raise ValueError('Recipe leakage')
    start=time.perf_counter(); model=Combined(train); build=time.perf_counter()-start
    start=time.perf_counter(); pred=[validate(dict(recipe_id=r['recipe_id'],kind=r['kind'],**model.predict(r['text']))) for r in gold]; elapsed=time.perf_counter()-start
    result=evaluate(gold,pred)
    result['by_kind']={k:evaluate([r for r in gold if r['kind']==k],[r for r in pred if r['kind']==k]) for k in sorted({r['kind'] for r in gold})}
    result.update(experiment='EXP-007D',split='dev',partial=False,seconds=elapsed,build_seconds=build,train_sha256=digest(a.train),gold_sha256=digest(a.gold),versions={k:version(k) for k in ('pymorphy3','pymorphy3-dicts-ru')})
    audit=model.audit(); audit['rule_counts']=dict(Counter(e['rule'] for r in pred for e in r['entities']))
    out.mkdir(parents=True,exist_ok=False)
    for name,obj in [('metrics.json',result),('combined_audit.json',audit)]: (out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'predictions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in pred),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'confusion','by_kind'}},ensure_ascii=False,indent=2))
if __name__=='__main__': main()
