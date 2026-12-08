import re
from ..tokenizer import tokenize
from ..lexicons import ACTION
from ..quantity_parser import DURATION,MEASURE,QUALITATIVE

def annotate(text,lexicon,actions=None, *, quantities=False):
    tokens=tokenize(text); candidates=[]
    def add(a,b,label,rule,priority): candidates.append((priority,a,b,label,rule))
    for m in re.finditer(DURATION,text,re.I): add(*m.span(),'DURATION','duration_regex',0)
    if actions is None:
        for m in ACTION.finditer(text): add(*m.span(),'ACTION','action_lexicon',1)
    else:
        for a,b,rule in actions.matches(text,tokens): add(a,b,'ACTION',rule,1)
    for a,b in lexicon.matches(tokens): add(a,b,'INGREDIENT','ingredient_variants',2)
    for m in MEASURE.finditer(text):
        add(*m.span('quantity'),'QUANTITY','number_unit',3); add(*m.span('unit'),'UNIT','number_unit',3)
    for m in QUALITATIVE.finditer(text): add(*m.span(),'QUANTITY','qualitative',3)
    # Unitless numbers only immediately before a recognized ingredient (optional size adjective).
    for _,a,b,label,_ in list(candidates):
        if label=='INGREDIENT':
            from ..quantity_parser import QUANTITY
            m=re.search(rf'(?<![\w/])({QUANTITY})\s+(?:(?:крупных|мелких|средних)\s+)?$',text[:a],re.I)
            if m: add(*m.span(1),'QUANTITY','before_ingredient',3)
    if quantities:
        from .quantities import candidates as quantity_candidates
        ingredients=[(a,b) for _,a,b,label,_ in candidates if label=='INGREDIENT']
        for a,b,label,rule,priority in quantity_candidates(text, ingredients): add(a,b,label,rule,priority)
    starts={t['start']:i for i,t in enumerate(tokens)}; ends={t['end']:i+1 for i,t in enumerate(tokens)}
    tags=['O']*len(tokens); spans=[]
    for _,a,b,label,rule in sorted(set(candidates),key=lambda x:(x[0],-(x[2]-x[1]),x[1],x[3],x[4])):
        if a not in starts or b not in ends: continue
        i,j=starts[a],ends[b]
        if any(t!='O' for t in tags[i:j]): continue
        tags[i:j]=['B-'+label]+['I-'+label]*(j-i-1)
        spans.append(dict(start=a,end=b,text=text[a:b],type=label,rule=rule))
    return dict(text=text,tokens=tokens,tags=tags,entities=sorted(spans,key=lambda x:x['start']))
