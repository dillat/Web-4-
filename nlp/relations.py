"""Conservative local relation rules; no inferred quantities."""
import re

def structure(text, entities):
    es=sorted(entities,key=lambda e:e['start'])
    def gap(a,b): return text[a['end']:b['start']]
    def close(a,b): return bool(re.fullmatch(r'[ \t:—–-]*',gap(a,b)))
    ingredients=[]; steps=[]; used=set()
    for i,e in enumerate(es):
        if e['type']=='INGREDIENT':
            candidates=[]
            for direction in (-1,1):
                j=i+direction; unit=None
                if 0<=j<len(es) and es[j]['type']=='UNIT' and direction==-1 and close(es[j],e):
                    unit=es[j]; j-=1
                if not 0<=j<len(es) or es[j]['type']!='QUANTITY' or j in used: continue
                q=es[j]; a,b=(q,unit or e) if direction==-1 else (e,q)
                if not close(a,b) and not (direction==-1 and unit is None and re.fullmatch(r'[ \t]+(?:крупных|мелких|средних|крупные|мелкие|средние)[ \t]+',gap(a,b),re.I)): continue
                if direction==1 and j+1<len(es) and es[j+1]['type']=='UNIT' and close(q,es[j+1]): unit=es[j+1]
                # A quantity immediately preceding another ingredient belongs to that ingredient.
                k=j+1+(unit is not None and direction==1)
                if direction==1 and k<len(es) and es[k]['type']=='INGREDIENT' and close(es[k-1],es[k]) and not re.search(r'[:—–-]',gap(e,q)): continue
                candidates.append((j,q,unit))
            q=u=None
            # Explicit separators (e.g. «мука — 200 г») take priority over mere adjacency.
            explicit=[c for c in candidates if c[0]>i and re.search(r'[:—–-]',gap(e,c[1]))]
            if len(explicit)==1: candidates=explicit
            if len(candidates)==1:
                j,q,u=candidates[0]; used.add(j)
            ingredients.append(dict(name=e['text'],amount=q['text'] if q else None,unit=u['text'] if u else None))
        elif e['type']=='ACTION':
            steps.append(dict(action=e['text'],duration=None))
    actions=[e for e in es if e['type']=='ACTION']
    for d in (e for e in es if e['type']=='DURATION'):
        candidates=[]
        for i,a in enumerate(actions):
            left,right=sorted((a,d),key=lambda e:e['start']); between=gap(left,right)
            if len(between)>80 or re.search(r'[.!?;\r\n]',between) or any(left['end']<=x['start']<right['start'] for x in actions): continue
            if a['start']<d['start'] or re.fullmatch(r'\s*',between): candidates.append(i)
        if len(candidates)==1 and steps[candidates[0]]['duration'] is None: steps[candidates[0]]['duration']=d['text']
    return ingredients,steps
