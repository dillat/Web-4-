"""Local REPRO-002/003 driver. Never stages, pushes, modifies the source repo or reads Test Gold."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, venv
from pathlib import Path

MODELS = ['baseline','crf','rubert','baseline_enhanced','crf_enhanced','rubert_enhanced']
REVISION = 'e8ed3b0c8bbf4fb6984c3de043bf7d2f4e5969ae'

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def require(ok,message):
    if not ok: raise RuntimeError(message)
def run(cmd,root,env=None,log=None):
    print('RUN:', ' '.join(map(str,cmd)),flush=True)
    if log is None: subprocess.run(list(map(str,cmd)),cwd=root,env=env,check=True)
    else:
        log.parent.mkdir(parents=True,exist_ok=True)
        with log.open('w',encoding='utf-8') as f:
            p=subprocess.run(list(map(str,cmd)),cwd=root,env=env,stdout=f,stderr=subprocess.STDOUT)
        print('Log:',log,flush=True); p.check_returncode()
def python(root): return root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
def environment(offline=False):
    e=os.environ.copy()
    for k in list(e):
        if k.startswith('RECIPENER_') or k in ('PYTHONPATH','PYTHONHOME'): e.pop(k,None)
    e['PYTHONUTF8']='1'; e['PYTHONIOENCODING']='utf-8'
    if offline: e.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    return e
def safe_path(root,rel):
    p=(root/rel).resolve(); require(p.is_relative_to(root.resolve()),f'Unsafe manifest path: {rel}'); return p
def checked_copy(source,target,rel,sha):
    src=safe_path(source,rel); dst=safe_path(target,rel)
    require(src.is_file() and digest(src)==sha,'Source missing/hash mismatch: '+rel)
    if dst.exists(): require(dst.is_file() and digest(dst)==sha,'Destination already exists with different bytes: '+rel)
    else:
        dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dst)
    require(digest(dst)==sha,'Copy mismatch: '+rel)
def manifest(root): return load(root/'results/final_test_v098/freeze_public.json')
def verify_code(root,m):
    require(len(m['source_sha256'])==37,'Unexpected manifest')
    for rel,sha in m['source_sha256'].items():
        p=safe_path(root,rel); require(p.is_file() and digest(p)==sha,'Frozen source mismatch: '+rel)
def verify_resources(root,m):
    require(len(m['resources'])==17,'Unexpected resource count')
    for r in m['resources'].values():
        p=safe_path(root,r['path']); require(p.is_file() and digest(p)==r['sha256'],'Resource mismatch: '+r['path'])
def prepare(repo,source,root,branch):
    require(not root.exists(),'Clean target already exists; choose another directory (nothing overwritten)')
    require(not root.is_relative_to(repo) and not root.is_relative_to(source) and not repo.is_relative_to(root) and not source.is_relative_to(root),'Directories must be separate')
    run(['git','clone','--no-local','--single-branch','--branch',branch,str(repo),str(root)],repo)
    m=manifest(root); verify_code(root,m)
    require(len(m['resources'])==17,'Unexpected resource count')
    for r in m['resources'].values(): checked_copy(source,root,r['path'],r['sha256'])
    verify_resources(root,m)
    # Do not accidentally push from the local clean clone.
    run(['git','remote','remove','origin'],root)
    print('PREPARE OK: 37 source files, 17 resources. No Test Gold copied.')
def install(root):
    require(sys.version_info[:2]==(3,12),'Use the original Python 3.12 interpreter to create the new venv')
    verify_code(root,manifest(root)); verify_resources(root,manifest(root))
    py=python(root)
    if not py.exists(): venv.EnvBuilder(with_pip=True).create(root/'.venv')
    run([py,'-m','pip','install','--index-url','https://download.pytorch.org/whl/cpu','torch==2.15.0+cpu'],root,environment())
    run([py,'-m','pip','install','-r','requirements-lock-py312-win-cpu.txt'],root,environment())
    run([py,'-m','pip','check'],root,environment())
def package_versions(root):
    from importlib.metadata import version,PackageNotFoundError
    wanted={}
    for line in (root/'requirements-lock-py312-win-cpu.txt').read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.startswith('#'):
            k,v=line.split('==',1); wanted[k]=v
    actual={}
    for k in wanted:
        try: actual[k]=version(k)
        except PackageNotFoundError: actual[k]=None
    return {k:{'expected':v,'actual':actual[k]} for k,v in wanted.items() if actual[k]!=v}
def probe(root):
    sys.path.insert(0,str(root)); os.chdir(root)
    from fastapi.testclient import TestClient
    from api.main import app
    text=(root/'examples/demo_recipe.txt').read_text(encoding='utf-8').strip()
    report={'python':sys.version.split()[0],'lock_differences':package_versions(root),'models':{},'browser_test':'not performed'}
    with TestClient(app) as c:
        require(c.get('/health').json()=={'status':'ok'},'Health failed')
        require(c.get('/').status_code==200,'Static frontend failed')
        r=c.get('/models'); r.raise_for_status(); status={x['name']:x['resources_present'] for x in r.json()['models']}
        for name in MODELS:
            require(status.get(name),'Model missing: '+name)
            t=time.perf_counter(); r=c.post('/extract',json={'text':text,'model':name}); r.raise_for_status(); d=r.json()
            require(d['metadata']['model']==name and d['entities'] and d['recipe_items'],'Empty/mismatched real result: '+name)
            for field in ('entities','enhanced_entities'):
                prev=0
                for e in sorted(d[field],key=lambda e:e['start']):
                    require(prev<=e['start']<e['end']<=len(text) and text[e['start']:e['end']]==e['text'],'Invalid span: '+name); prev=e['end']
            report['models'][name]={'raw_entities':len(d['entities']),'enhanced_entities':len(d['enhanced_entities']),'recipe_items':len(d['recipe_items']),'request_ms':(time.perf_counter()-t)*1000}
        r=c.post('/compare',json={'text':text,'models':MODELS[3:]}); r.raise_for_status(); require(set(r.json()['results'])==set(MODELS[3:]),'Compare failed')
        r=c.post('/normalize',json={'amounts':['половина','две','25–30','по вкусу']}); r.raise_for_status(); a=r.json(); require(a[0]['value']==.5 and a[1]['value']==2 and a[2]['kind']=='range' and a[3]['kind']=='qualitative','Normalize failed')
        for text in ('','hello','а'*5001): require(c.post('/extract',json={'text':text,'model':'stub'}).status_code==400,'Invalid input accepted')
    report['api']='PASS'; save(root/'reports/repro002_api.json',report); print('API PASS: six real models, compare, normalize, invalid input. Browser not tested.')
def verify(root):
    m=manifest(root); verify_code(root,m); verify_resources(root,m)
    env=environment(offline=True); py=python(root)
    run([py,'-m','pip','check'],root,env)
    log=root/'reports/repro002_unittest.log'
    run([py,'-m','unittest','discover','-s','tests','-v'],root,env,log)
    found=re.search(r'Ran (\d+) tests?',log.read_text(encoding='utf-8',errors='replace'))
    require(found and int(found.group(1))>=156,'Expected at least 156 regression tests; inspect log')
    run([py,Path(__file__).resolve(),'probe','--clean',root],root,env)
    verify_code(root,m); verify_resources(root,m)
    print('REPRO-002 automated checks passed. Read reports/repro002_api.json for lock differences; real browser and independent reviewer still required.')
def train(root,source,method):
    m=manifest(root); verify_code(root,m); verify_resources(root,m)
    py=python(root); require(py.exists(),'Install clean environment first')
    evidence=load(root/'reports/repro002_api.json')
    require(evidence.get('api')=='PASS' and evidence.get('python')=='3.12.10' and not evidence.get('lock_differences'),'Exact clean environment not confirmed; resolve REPRO-002 first')
    trainrel='data/annotated/enhanced_v2/train_weak_v2.jsonl'; devrel=m['dev']['path']
    trainhash='8cbffdf93d445ba63f39a32e778b9a37302014edc3bf104c9123a18d9014ecfc'
    checked_copy(source,root,trainrel,trainhash); checked_copy(source,root,devrel,m['dev']['sha256'])
    exp='EXP-008' if method=='crf' else 'EXP-009'; hist=load(root/f'results/dev_history/{exp}.json')
    out=root/'reports'/('repro003_'+method+'_'+time.strftime('%Y%m%d_%H%M%S')); require(not out.exists(),'Output already exists')
    # Prespecified practical threshold for this replication only, not original project criterion.
    tolerance=.01
    cmd=[py,'-m','scripts.train_'+method,trainrel,devrel,'--output',str(out)]
    if method=='crf': cmd += ['--iterations','100','--c1','0.1','--c2','0.1']
    else: cmd += ['--epochs','3','--batch-size','16','--max-length','256']
    save(out/'replication_plan.json',{'method':method,'historical_experiment':exp,'historical_f1':hist['micro']['f1'],'tolerance_absolute_f1':tolerance,'train_sha256':trainhash,'dev_sha256':m['dev']['sha256'],'expected_base_revision':REVISION if method=='rubert' else None,'test_used':False,'criterion':'absolute Dev Micro-F1 difference <= 0.01; replication only'})
    # Existing frozen trainer loads by name, not revision. Check the default revision before the long run and verify again afterwards.
    if method=='rubert':
        check="from transformers import AutoConfig; c=AutoConfig.from_pretrained('cointegrated/rubert-tiny2'); print(c._commit_hash); assert c._commit_hash=="+repr(REVISION)
        run([py,'-c',check],root,environment(),out/'revision_preflight.log')
    run(cmd,root,environment(),out/'training.log')
    now=load(out/'metrics.json'); require(now['train_sha256']==trainhash and now['dev_sha256']==m['dev']['sha256'] and now['examples']==200 and now['train_examples']==9237 and not now['partial'],'Training protocol mismatch')
    delta=now['micro']['f1']-hist['micro']['f1']; revision_ok=method=='crf' or now.get('revision')==REVISION
    save(out/'replication_summary.json',{'experiment':exp,'historical_dev_f1':hist['micro']['f1'],'replicated_dev_f1':now['micro']['f1'],'delta_percentage_points':delta*100,'within_predeclared_tolerance':abs(delta)<=tolerance,'base_revision_matches':revision_ok,'observed_revision':now.get('revision'),'training_seconds':now['training_seconds'],'test_used':False,'status':'comparable by stated criterion' if abs(delta)<=tolerance and revision_ok else 'review required'})
    verify_code(root,m); verify_resources(root,m); print('Saved:',out/'replication_summary.json')
def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['prepare','install','verify','probe','train']); p.add_argument('--clean',type=Path,required=True); p.add_argument('--repo',type=Path); p.add_argument('--source',type=Path); p.add_argument('--branch',default='docs/final-documentation'); p.add_argument('--method',choices=['crf','rubert'],default='crf'); a=p.parse_args(); root=a.clean.resolve()
    if a.action=='prepare': require(a.repo and a.source,'--repo and --source required'); prepare(a.repo.resolve(),a.source.resolve(),root,a.branch)
    elif a.action=='install': install(root)
    elif a.action=='verify': verify(root)
    elif a.action=='probe': probe(root)
    else: require(a.source,'--source required'); train(root,a.source.resolve(),a.method)
if __name__=='__main__': main()
