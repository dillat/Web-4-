from nlp.reference import load_reference, digest as reference_digest
import argparse,json,time,hashlib,random,sys,platform,math
from pathlib import Path
from nlp.crf import features,predict
from nlp.validation import validate
from nlp.metrics import evaluate
from scripts.evaluate_baseline import read

def main():
    p=argparse.ArgumentParser(); p.add_argument('train'); p.add_argument('dev'); p.add_argument('--output',required=True); p.add_argument('--iterations',type=int,default=100); p.add_argument('--c1',type=float,default=0.1); p.add_argument('--c2',type=float,default=0.1); p.add_argument('--limit',type=int); p.add_argument('--allow-partial',action='store_true'); a=p.parse_args()
    if any(not math.isfinite(v) or v < 0 for v in (a.c1,a.c2)): p.error("--c1 and --c2 must be finite and non-negative")
    import sklearn_crfsuite,joblib
    from importlib.metadata import version
    train=read(a.train); dev=load_reference(a.dev,'dev',a.allow_partial)
    if not train or not dev: raise ValueError('Empty dataset')
    if any(r.get('label_source')!='weak' for r in train): raise ValueError('Expected weak training labels')
    if not a.allow_partial and len(dev)!=200: raise ValueError('Expected 200 development examples')
    if {r['recipe_id'] for r in train}&{r['recipe_id'] for r in dev}: raise ValueError('Recipe leakage')
    if a.limit: train=random.Random(42).sample(train,min(a.limit,len(train)))
    rows=[validate(r) for r in train]; x=[features(r['tokens']) for r in rows]; y=[r['tags'] for r in rows]
    model=sklearn_crfsuite.CRF(algorithm='lbfgs',c1=a.c1,c2=a.c2,max_iterations=a.iterations,all_possible_transitions=True)
    start=time.perf_counter(); model.fit(x,y); training=time.perf_counter()-start
    start=time.perf_counter(); pred=[dict(recipe_id=r['recipe_id'],kind=r['kind'],text=r['text'],entities=predict(model,r['text'])) for r in dev]; inference=time.perf_counter()-start
    result=evaluate(dev,pred); result.update(training_seconds=training,inference_seconds=inference,train_examples=len(rows),partial=a.allow_partial or a.limit is not None,parameters=model.get_params(),python=sys.version,platform=platform.platform(),versions={k:version(k) for k in ('sklearn-crfsuite','python-crfsuite','joblib')},seed=42,train_sha256=hashlib.file_digest(open(a.train,'rb'),'sha256').hexdigest(),dev_sha256=hashlib.file_digest(open(a.dev,'rb'),'sha256').hexdigest())
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True); joblib.dump(model,out/'crf.joblib'); (out/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8'); (out/'predictions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in pred),encoding='utf-8')
if __name__=='__main__': main()
