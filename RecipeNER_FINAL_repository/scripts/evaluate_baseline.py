from nlp.reference import load_reference, digest as reference_digest
import argparse,json,time
from pathlib import Path
from nlp.annotation import annotate
from nlp.lexicons import Lexicon
from nlp.metrics import evaluate

def read(p):
    with open(p,encoding='utf-8') as f: return [json.loads(l) for l in f if l.strip()]
def main():
    p=argparse.ArgumentParser(); p.add_argument('train'); p.add_argument('gold'); p.add_argument('--output',required=True); p.add_argument('--allow-partial',action='store_true'); p.add_argument('--split',choices=['dev','test'],default='dev'); a=p.parse_args()
    gold=load_reference(a.gold,a.split,a.allow_partial)
    train=read(a.train)
    if {r['id'] for r in train}&{r['recipe_id'] for r in gold}: raise ValueError('Recipe leakage')
    lex=Lexicon(i['name'] for r in train for i in r['ingredients']); pred=[]; start=time.perf_counter()
    for r in gold: pred.append(dict(recipe_id=r['recipe_id'],kind=r['kind'],**annotate(r['text'],lex)))
    elapsed=time.perf_counter()-start; result=evaluate(gold,pred); result.update(seconds=elapsed,partial=a.allow_partial,split=a.split,gold_sha256=reference_digest(a.gold),train_sha256=reference_digest(a.train))
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True); (out/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with (out/'predictions.jsonl').open('w',encoding='utf-8') as f:
        for r in pred: f.write(json.dumps(r,ensure_ascii=False)+'\n')
if __name__=='__main__': main()
