import argparse,json,time
from pathlib import Path
from importlib.metadata import version
from collections import Counter
from nlp.enhanced import MorphLexicon,annotate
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
    counts=Counter(i['name'] for r in train for i in r['ingredients'])
    start=time.perf_counter(); lex=MorphLexicon(counts); build=time.perf_counter()-start
    start=time.perf_counter(); pred=[validate(dict(recipe_id=r['recipe_id'],kind=r['kind'],**annotate(r['text'],lex))) for r in gold]; elapsed=time.perf_counter()-start
    result=evaluate(gold,pred); result.update(experiment='EXP-007A',split='dev',partial=False,seconds=elapsed,lexicon_build_seconds=build,train_sha256=digest(a.train),gold_sha256=digest(a.gold),versions={k:version(k) for k in ('pymorphy3','pymorphy3-dicts-ru')})
    out.mkdir(parents=True,exist_ok=False)
    (out/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'predictions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in pred),encoding='utf-8')
    audit=dict(recipes=len(train),names=len(counts),occurrences=sum(counts.values()),aliases=sorted(lex.aliases),reordered_patterns=sorted(lex.reordered),skipped=lex.skipped,patterns=sum(map(len,lex.index.values())))
    (out/'lexicon_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
