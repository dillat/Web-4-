"""Frozen, full held-out evaluation. Run from repository root; never trains."""
import argparse
import csv
import json
import platform
import random
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version, PackageNotFoundError
from pathlib import Path

from api import config
from api.model_info import MODEL_INFO
from api.model_registry import registry
from nlp.reference import digest, load_reference, HASHES
from nlp.validation import validate
from nlp.metrics import evaluate

ROOT = config.ROOT
MODELS = ('baseline', 'crf', 'rubert', 'baseline_enhanced', 'crf_enhanced', 'rubert_enhanced')
TRAIN_HASH = '77a230b4102a26d4887563bd0e3d765f710248b55bf38476ce59c7bdb4545b4f'
PACKAGES = ('pymorphy3','pymorphy3-dicts-ru','joblib','scikit-learn','sklearn-crfsuite','python-crfsuite','torch','transformers','tokenizers','fastapi','pydantic','numpy')


def now():
    return datetime.now(timezone.utc).isoformat()


def read_rows(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def write_json(path, obj):
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def source_hashes():
    files = []
    for directory in ('api','nlp','frontend'):
        files += [p for p in (ROOT/directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix in {'.py','.js','.html','.css','.json','.svg'}]
    files.append(Path(__file__).resolve())
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(files)}


def resources(models):
    paths = {'train': config.TRAIN}
    for name, path in [('crf', config.CRF), ('crf_enhanced', config.CRF_ENHANCED), ('rubert', config.RUBERT), ('rubert_enhanced', config.RUBERT_ENHANCED)]:
        if name not in models:
            continue
        if path.is_dir():
            # Hash model, tokenizer, configuration, and every other local artifact.
            paths.update({name+'/'+p.relative_to(path).as_posix():p for p in sorted(path.rglob('*')) if p.is_file()})
        else:
            paths[name] = path
    return {k:{'path':str(p.resolve()),'sha256':digest(p),'bytes':p.stat().st_size} for k,p in paths.items()}


def environment():
    versions={}
    for p in PACKAGES:
        try: versions[p]=version(p)
        except PackageNotFoundError: versions[p]=None
    return {'python':platform.python_version(),'platform':platform.platform(),'packages':versions}


def check_ids(train, dev, test=None):
    train_ids={r['id'] for r in train}
    dev_ids={r['recipe_id'] for r in dev}
    if len(train_ids)!=4640 or len(train)!=4640 or len(dev_ids)!=100 or train_ids & dev_ids:
        raise ValueError('Unexpected train/dev sizes or recipe ID leakage')
    if test is not None:
        test_ids={r['recipe_id'] for r in test}
        if len(test_ids)!=100 or test_ids & (train_ids|dev_ids):
            raise ValueError('Unexpected test size or recipe ID leakage')
        if Counter(r['kind'] for r in test)!=Counter({'ingredient_list':100,'instructions':99}):
            raise ValueError('Unexpected test kind distribution')


def freeze(args):
    models=MODELS[3:] if args.enhanced_only else MODELS
    if args.manifest.exists(): raise FileExistsError(args.manifest)
    if digest(config.TRAIN)!=TRAIN_HASH: raise ValueError('Train SHA256 differs from frozen dataset')
    dev=load_reference(args.dev,'dev')
    check_ids(read_rows(config.TRAIN),dev)
    missing=[m for m in models if not registry.status().get(m)]
    if missing: raise ValueError('Unavailable resources: '+', '.join(missing))
    res=resources(models)
    if res['crf_enhanced']['sha256']!='05bdf3bdd8aef2d99ebfcc796dcc5b92325f03814561f02c4c9c042b5e110148':
        raise ValueError('Enhanced CRF artifact differs from EXP-008')
    from api.main import app
    if app.version!='0.9.8': raise ValueError('Expected API v0.9.8')
    # Test is NOT opened by freeze. Loading each local predictor catches missing dependencies/weights before evaluation.
    for m in models:
        registry.get(m)('Добавьте 100 г муки.')
        registry.cache.clear()
    manifest={'schema':1,'frozen_at_utc':now(),'service_version':app.version,'models':list(models),
              'dev':{'path':str(args.dev.resolve()),'sha256':HASHES['dev']},'expected_test_sha256':HASHES['test'],
              'test_examples':199,'test_recipes':100,'metric':'strict entity-level micro-F1',
              'resources':res,'source_sha256':source_hashes(),'environment':environment(),
              'protocol':{'raw':list(models),'enhanced':list(MODELS[3:]),'seed_training':42,'test_retraining':False}}
    args.manifest.parent.mkdir(parents=True,exist_ok=True)
    write_json(args.manifest,manifest)
    print('Frozen:',args.manifest)


def spans(row):
    return {(e['start'],e['end'],e['type']) for e in row['entities']}


def error_rows(gold,pred):
    by_key={(r['recipe_id'],r['kind']):r for r in pred}
    for g in gold:
        p=by_key[g['recipe_id'],g['kind']]
        gs,ps=spans(g),spans(p)
        missing,extra=sorted(gs-ps),sorted(ps-gs)
        def entity(s):
            a,b,k=s
            return {'start':a,'end':b,'type':k,'text':g['text'][a:b]}
        for s in missing:
            a,b,k=s
            overlap=[t for t in extra if a<t[1] and t[0]<b]
            category='boundary' if any(t[2]==k for t in overlap) else 'wrong_type' if overlap else 'missing'
            yield dict(recipe_id=g['recipe_id'],kind=g['kind'],category=category,gold=entity(s),predicted=[entity(t) for t in overlap],text=g['text'])
        for s in extra:
            if not any(s[0]<t[1] and t[0]<s[1] for t in missing):
                yield dict(recipe_id=g['recipe_id'],kind=g['kind'],category='spurious',gold=None,predicted=[entity(s)],text=g['text'])


def summarize(gold,pred):
    m=evaluate(gold,pred)
    m['by_kind']={kind:evaluate([r for r in gold if r['kind']==kind],[r for r in pred if r['kind']==kind]) for kind in sorted({r['kind'] for r in gold})}
    errors=list(error_rows(gold,pred))
    m['error_events']=dict(Counter(e['category'] for e in errors))
    return m,errors


def jsonl(path, rows):
    with path.open('x',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n')


def latency(values):
    v=sorted(values)
    return {'n':len(v),'mean_ms':statistics.mean(v),'median_ms':statistics.median(v),'p95_ms':v[(95*len(v)+99)//100-1],'total_seconds':sum(v)/1000}


def review_sample(errors, limit=24):
    """Deterministic round-robin across error categories, not a random prevalence estimate."""
    rng=random.Random(42)
    groups={k:[e for e in errors if e['category']==k] for k in ('boundary','wrong_type','missing','spurious')}
    for rows in groups.values(): rng.shuffle(rows)
    sample=[]
    while len(sample)<limit and any(groups.values()):
        for rows in groups.values():
            if rows and len(sample)<limit: sample.append(rows.pop())
    return sample


def confusion_csv(path, metrics):
    from nlp.validation import TYPES
    labels=['O']+[f'{prefix}-{typ}' for typ in TYPES for prefix in ('B','I')]
    counts={(r['gold'],r['pred']):r['count'] for r in metrics['confusion']}
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['gold\\pred',*labels])
        w.writerows([[g,*[counts.get((g,p),0) for p in labels]] for g in labels])


def evaluate_model(gold, model, run_model):
    from api.schemas import Result
    raw=[]; enhanced=[]; times=[]; core_times=[]
    for g in gold:
        start=time.perf_counter()
        r=Result.model_validate(run_model(g['text'],model)).model_dump()
        times.append((time.perf_counter()-start)*1000)
        core_times.append(r['metadata']['processing_time_ms'])
        base={k:g[k] for k in ('recipe_id','kind','text')}
        raw.append(validate(dict(base,entities=r['entities'])))
        if model in MODELS[3:]: enhanced.append(validate(dict(base,entities=r['enhanced_entities'])))
    return raw,enhanced,core_times,times


def run(args):
    if args.output.exists(): raise FileExistsError(args.output)
    manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
    models=tuple(manifest['models'])
    if models not in (MODELS,MODELS[3:]) or manifest['service_version']!='0.9.8' or manifest['expected_test_sha256']!=HASHES['test']:
        raise ValueError('Invalid frozen protocol')
    if source_hashes()!=manifest['source_sha256'] or resources(models)!=manifest['resources'] or environment()!=manifest['environment']:
        raise ValueError('Code, model/data artifacts or environment changed after freeze')
    dev=load_reference(manifest['dev']['path'],'dev')
    from api.main import app, run_model
    if app.version!=manifest['service_version']: raise ValueError('API version mismatch')
    missing=[m for m in models if not registry.status().get(m)]
    if missing: raise ValueError('Unavailable resources: '+', '.join(missing))
    # Only here is the test reference read, after all frozen inputs are verified.
    gold=load_reference(args.test,'test')
    check_ids(read_rows(config.TRAIN),dev,gold)
    if sum(len(r['entities']) for r in gold)!=7366: raise ValueError('Unexpected entity count')
    args.output.mkdir(parents=True,exist_ok=False)
    write_json(args.output/'freeze.json',manifest)
    write_json(args.output/'STARTED.json',{'started_at_utc':now(),'test_sha256':HASHES['test']})
    summary=[]
    for model in models:
        start=time.perf_counter(); registry.get(model); load=time.perf_counter()-start
        raw,enhanced,core_times,times=evaluate_model(gold,model,run_model)
        for layer,pred in [('raw',raw),('enhanced',enhanced)]:
            if not pred: continue
            d=args.output/model/layer; d.mkdir(parents=True)
            metrics,errors=summarize(gold,pred)
            metrics.update(model=model,layer=layer,split='test',partial=False,experiment=MODEL_INFO[model],gold_sha256=HASHES['test'],load_seconds=load,core_latency=latency(core_times),full_pipeline_latency=latency(times))
            write_json(d/'metrics.json',metrics)
            jsonl(d/'predictions.jsonl',pred)
            jsonl(d/'errors.jsonl',errors)
            jsonl(d/'review_sample.jsonl',review_sample(errors))
            confusion_csv(d/'confusion.csv',metrics)
            summary.append({'model':model,'layer':layer,**metrics['micro'],'macro_f1':metrics['macro_f1'],'token_accuracy':metrics['token_accuracy'],'median_core_ms':metrics['core_latency']['median_ms'],'median_pipeline_ms':metrics['full_pipeline_latency']['median_ms']})
        registry.cache.clear()
        print('Completed:',model,flush=True)
    with (args.output/'comparison.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0])); w.writeheader(); w.writerows(summary)
    write_json(args.output/'summary.json',summary)
    write_json(args.output/'COMPLETE.json',{'finished_at_utc':now(),'examples':len(gold),'models':list(models),'rows':len(summary)})
    print('Complete:',args.output)


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    f=sub.add_parser('freeze'); f.add_argument('--dev',type=Path,required=True); f.add_argument('--manifest',type=Path,required=True); f.add_argument('--enhanced-only',action='store_true'); f.set_defaults(fn=freeze)
    r=sub.add_parser('run'); r.add_argument('--test',type=Path,required=True); r.add_argument('--manifest',type=Path,required=True); r.add_argument('--output',type=Path,required=True); r.set_defaults(fn=run)
    a=p.parse_args(); a.fn(a)

if __name__=='__main__': main()
