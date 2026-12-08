import argparse,json,time
from pathlib import Path
from collections import Counter
from importlib.metadata import version
from nlp.enhanced.actions import ActionLexicon,LEMMA_GROUPS
from nlp.enhanced.annotation import annotate
from nlp.lexicons import Lexicon
from nlp.tokenizer import tokenize
from nlp.reference import load_reference,digest
from nlp.metrics import evaluate
from nlp.validation import validate

def main():
    p=argparse.ArgumentParser(); p.add_argument('train'); p.add_argument('gold'); p.add_argument('--output',required=True); a=p.parse_args()
    out=Path(a.output)
    if out.exists(): p.error('Output must not exist')
    with open(a.train,encoding='utf-8') as f: train=[json.loads(l) for l in f if l.strip()]
    start=time.perf_counter()
    lex=Lexicon(i['name'] for r in train for i in r['ingredients'])
    actions=ActionLexicon(); counts=Counter(t['text'].lower() for r in train for t in tokenize(r['recipe_text'] or '') if t['text'].isalpha())
    support=Counter()
    for word,n in sorted(counts.items()):
        for lemma in actions.verbal(word): support[lemma]+=n
    actions.active=frozenset(support)
    build=time.perf_counter()-start
    gold=load_reference(a.gold,'dev')
    if {r['id'] for r in train}&{r['recipe_id'] for r in gold}: raise ValueError('Recipe leakage')
    start=time.perf_counter()
    pred=[validate(dict(recipe_id=r['recipe_id'],kind=r['kind'],**annotate(r['text'],lex,actions))) for r in gold]
    elapsed=time.perf_counter()-start
    result=evaluate(gold,pred)
    result['by_kind']={kind:evaluate([r for r in gold if r['kind']==kind],[r for r in pred if r['kind']==kind]) for kind in sorted({r['kind'] for r in gold})}
    result.update(experiment='EXP-007B',split='dev',partial=False,seconds=elapsed,build_seconds=build,train_sha256=digest(a.train),gold_sha256=digest(a.gold),versions={k:version(k) for k in ('pymorphy3','pymorphy3-dicts-ru')},active_lemmas=len(support))
    out.mkdir(parents=True,exist_ok=False)
    (out/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'predictions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in pred),encoding='utf-8')
    (out/'action_audit.json').write_text(json.dumps(dict(groups=LEMMA_GROUPS,train_form_support=dict(sorted(support.items())),unique_train_words=len(counts)),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'confusion','by_kind'}},ensure_ascii=False,indent=2))
if __name__=='__main__': main()
