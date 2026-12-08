from .tokenizer import tokenize

def features(tokens):
    words=[t['text'] for t in tokens]
    result=[]
    for i,w in enumerate(words):
        low=w.lower().replace('ё','е')
        f={'bias':1.,'word':low,'digit':w.isdigit(),'upper':w.isupper(),'title':w.istitle(),'has_digit':any(c.isdigit() for c in w),'punct':not any(c.isalnum() for c in w)}
        for n in (1,2,3,4):
            f[f'prefix{n}']=low[:n]; f[f'suffix{n}']=low[-n:]
        for d in (-2,-1,1,2):
            j=i+d
            f[f'context{d}']=words[j].lower().replace('ё','е') if 0<=j<len(words) else '<BOUNDARY>'
        result.append(f)
    return result

def predict(model,text,*,with_scores=False):
    tokens=tokenize(text)
    if not tokens: return []
    xs=features(tokens)
    tags=model.predict_single(xs); entities=[]; active=None
    if len(tags)!=len(tokens): raise ValueError("Length mismatch")
    probabilities=model.predict_marginals_single(xs) if with_scores else None
    for t,tag in zip(tokens,tags):
        if tag=='O': active=None; continue
        prefix,kind=tag.split('-',1)
        if prefix=='I' and active is not None and active['type']==kind:
            active['end']=t['end']; active['text']=text[active['start']:active['end']]
        else:
            active={'start':t['start'],'end':t['end'],'type':kind,'text':t['text']}; entities.append(active)
    if with_scores:
        from .confidence import attach_scores
        attach_scores(entities,tokens,[float(row[tag]) for row,tag in zip(probabilities,tags)])
    return entities
