from .validation import TYPES,validate
from collections import Counter

def scores(tp,fp,fn):
    p=tp/(tp+fp) if tp+fp else 0.; r=tp/(tp+fn) if tp+fn else 0.
    return dict(tp=tp,fp=fp,fn=fn,precision=p,recall=r,f1=2*p*r/(p+r) if p+r else 0.)
def evaluate(gold,pred):
    def index(rows):
        out={}
        for r in rows:
            key=(r['recipe_id'],r['kind'])
            if key in out: raise ValueError('Duplicate example')
            out[key]=validate(r)
        return out
    g,p=index(gold),index(pred)
    if not g or g.keys()!=p.keys(): raise ValueError('Example sets differ or empty')
    counts={k:Counter() for k in TYPES}; matrix=Counter(); total=correct=0
    for key,a in g.items():
        b=p[key]
        if a['text']!=b['text']: raise ValueError('Text mismatch')
        def spans(r): return {(e['start'],e['end'],e['type']) for e in r['entities']}
        x,y=spans(a),spans(b)
        for name,items in [('tp',x&y),('fp',y-x),('fn',x-y)]:
            for _,_,k in items: counts[k][name]+=1
        for u,v in zip(a['tags'],b['tags']):
            matrix[u,v]+=1; total+=1; correct+=u==v
    per={k:scores(c['tp'],c['fp'],c['fn']) for k,c in counts.items()}
    c=sum(counts.values(),Counter())
    return dict(examples=len(g),micro=scores(c['tp'],c['fp'],c['fn']),macro_f1=sum(s['f1'] for s in per.values())/len(TYPES),per_type=per,token_accuracy=correct/total if total else 0,confusion=[dict(gold=u,pred=v,count=n) for (u,v),n in sorted(matrix.items())])
