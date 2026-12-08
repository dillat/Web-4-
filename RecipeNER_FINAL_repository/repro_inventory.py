"""REPRO-001: read-only inventory; no data contents, secrets, or remote URLs exported."""
import argparse
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import subprocess
import sys

SKIP = {'.git', '.venv', '.venv_api', 'venv', 'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', '.ipynb_checkpoints'}
RESTRICTED_DIRS = {'reports', 'quality', 'audit', 'audit_after', 'archive', 'archives', 'models', 'weights', 'checkpoints', 'prepared'}
PRIVATE_SUFFIX = {'.jsonl', '.csv', '.tsv', '.parquet', '.joblib', '.pkl', '.pt', '.pth', '.bin', '.safetensors', '.onnx', '.zip', '.7z', '.rar', '.log', '.pem', '.key', '.ipynb'}
EXPECTED = {'train': 'data/splits/train.jsonl', 'crf': 'reports/crf_exp002/crf.joblib', 'crf_enhanced': 'reports/crf_exp008/crf.joblib'}
WEAK_SHA = '8cbffdf93d445ba63f39a32e778b9a37302014edc3bf104c9123a18d9014ecfc'

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()

def check(root, rel, expected):
    p = root / rel
    # Do not follow symlinked files outside project.
    if not p.is_file() or not p.resolve().is_relative_to(root):
        return {'path': rel, 'status': 'missing_or_external'}
    actual = digest(p)
    return {'path': rel, 'bytes': p.stat().st_size, 'sha256': actual, 'status': 'match' if actual == expected else 'different'}

def git(root, *args):
    try:
        r = subprocess.run(['git','-C',str(root),*args], capture_output=True, check=False, timeout=20)
        return r.stdout.decode('utf-8', errors='replace') if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired): return None

def risk(path):
    p = Path(path); parts = [x.lower() for x in p.parts]; name = p.name.lower()
    if any(x in SKIP or x in RESTRICTED_DIRS for x in parts): return True
    if parts and parts[0] == 'data' and name not in {'readme.md', '.gitkeep', 'sha256sums.txt'}: return True
    return p.suffix.lower() in PRIVATE_SUFFIX or (name.startswith('.env') and name != '.env.example') or any(k in name for k in ('credential', 'secret', 'private_key', 'api_key'))

def inventory(root):
    root = root.resolve(); manifest_path = root/'reports/final_v098_freeze.json'
    m = json.loads(manifest_path.read_text(encoding='utf-8-sig')) if manifest_path.is_file() else {}
    code = {n: check(root,n,h) for n,h in m.get('source_sha256',{}).items() if not Path(n).is_absolute() and '..' not in Path(n).parts}
    resources = {}
    for k,v in m.get('resources',{}).items():
        rel = EXPECTED.get(k)
        for prefix, folder in [('rubert/', 'reports/rubert_exp006/model/'), ('rubert_enhanced/', 'reports/rubert_exp009/model/')]:
            if k.startswith(prefix): rel = folder+k[len(prefix):]
        if rel and '..' not in Path(rel).parts: resources[k] = check(root,rel,v['sha256'])
    gold = []
    for p in sorted((root/'data/annotated').glob('*gold*.jsonl')):
        if p.is_file() and p.resolve().is_relative_to(root):
            h=digest(p); gold.append({'path':p.relative_to(root).as_posix(),'sha256':h,'bytes':p.stat().st_size,'matches_dev':h==m.get('dev',{}).get('sha256'),'matches_test':h==m.get('expected_test_sha256')})
    weak=[]
    for p in root.glob('data/**/train_weak_v2.jsonl'):
        if p.is_file() and p.resolve().is_relative_to(root): weak.append(check(root,p.relative_to(root).as_posix(),WEAK_SHA))
    files=[]; groups={}
    for folder,dirs,names in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if d not in SKIP and not (Path(folder)/d).is_symlink())
        for name in sorted(names):
            p=Path(folder)/name
            if p.is_symlink(): continue
            rel=p.relative_to(root); key=rel.parts[0] if len(rel.parts)>1 else '(root)'
            g=groups.setdefault(key,{'files':0,'bytes':0});g['files']+=1;g['bytes']+=p.stat().st_size
            if len(rel.parts)==1 or key in {'api','nlp','frontend','scripts','tests','docs','resources','examples','notebooks'}:
                files.append({'path':rel.as_posix(),'bytes':p.stat().st_size,'review_before_commit':risk(rel.as_posix())})
    top=git(root,'rev-parse','--show-toplevel')
    own_git=bool(top and Path(top.strip()).resolve()==root)
    tracked=git(root,'ls-files','-z') if own_git else None
    tracked_paths=tracked.rstrip('\0').split('\0') if tracked else []
    status=git(root,'status','--porcelain','-uno') if own_git else None
    branch=git(root,'branch','--show-current') if own_git else None
    count=git(root,'rev-list','--count','HEAD') if own_git else None
    versions={}
    for package,expected in m.get('environment',{}).get('packages',{}).items():
        try: actual=md.version(package)
        except md.PackageNotFoundError: actual=None
        versions[package]={'installed':actual,'expected':expected,'match':actual==expected}
    req=[{'path':p.name,'sha256':digest(p)} for p in sorted(root.glob('requirements*.txt')) if p.is_file() and p.resolve().is_relative_to(root)]
    return {'schema':1,'manifest_present':bool(m),'frozen_source':code,'frozen_resources':resources,'gold_hashes':gold,'weak_v2':weak,'python':sys.version.split()[0],'packages':versions,'requirements':req,'override_names_set':[k for k in sorted(os.environ) if k.startswith('RECIPENER_')],'root_entries':sorted(p.name for p in root.iterdir() if p.name not in SKIP),'groups':groups,'code_and_docs_files':files,'git':{'available':tracked is not None,'branch':branch.strip() if branch else None,'commit_count':int(count.strip()) if count and count.strip().isdigit() else None,'tracked_count':len(tracked_paths),'tracked_review_candidates':[p for p in tracked_paths if risk(p)],'tracked_change_count':len(status.splitlines()) if status is not None else None},'limits':'Filename-based screening only; no secret-content scan, historical Git inspection, inference, or training.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.root.is_dir(): p.error('Project root does not exist')
    if a.output.exists(): p.error('Output already exists; choose a new name')
    result=inventory(a.root)
    with a.output.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    for key in ('frozen_source','frozen_resources'):
        vals=result[key].values(); print(key, sum(v['status']=='match' for v in vals), '/', len(result[key]))
    print('Saved:',a.output)
if __name__=='__main__': main()
