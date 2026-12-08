import hashlib,json
from .validation import validate

HASHES={'dev':'08bdd2bc276d8980001534781b91690bb9596f834c30f18925b356149eb35782','test':'3647e57995117629c0ca6ff4a34ca54b6a7f64b831b4986e086fbe962617bcd1'}
def digest(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def load_reference(path,split,partial=False):
    if not partial and digest(path)!=HASHES[split]: raise ValueError('Reference SHA256 mismatch')
    with open(path,encoding='utf-8') as f: rows=[json.loads(l) for l in f if l.strip()]
    if not rows or (not partial and len(rows)!={'dev':200,'test':199}[split]): raise ValueError('Invalid reference size')
    seen=set()
    for r in rows:
        if set(r)!={'recipe_id','kind','text','entities','tokens','tags'}: raise ValueError('Invalid reference schema')
        key=(r['recipe_id'],r['kind'])
        if key in seen: raise ValueError('Duplicate reference')
        seen.add(key)
        if any(set(e)!={'start','end','text','type'} for e in r['entities']): raise ValueError('Invalid entity schema')
        if validate(r)['tokens']!=r['tokens']: raise ValueError('Token mismatch')
    return rows
