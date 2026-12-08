from .tokenizer import tokenize
from .validation import TYPES
LABELS=['O']+[p+'-'+k for k in TYPES for p in ('B','I')]

def _counts(words, tokenizer):
    ids=tokenizer(words,is_split_into_words=True,add_special_tokens=False, truncation=False)
    counts=[0]*len(words)
    for i in ids.word_ids():
        if i is not None: counts[i]+=1
    return counts

def _prepare(words, tokenizer, max_length):
    budget=max_length-tokenizer.num_special_tokens_to_add(pair=False)
    if budget<1: raise ValueError('Invalid max_length')
    words=list(words)
    counts=_counts(words,tokenizer)
    bad=[i for i,n in enumerate(counts) if not n or n>budget]
    if bad:
        if tokenizer.unk_token is None: raise ValueError('Tokenizer has no UNK token')
        for i in bad: words[i]=tokenizer.unk_token
        counts=_counts(words,tokenizer)
    for i,n in enumerate(counts):
        if not n or n>budget: raise ValueError(f'Unsupported token at {i} after UNK fallback')
    return words,counts,budget

def _ranges(counts,budget):
    start=0; size=0
    for i,n in enumerate(counts):
        if size+n>budget:
            yield start,i; start=i; size=0
        size+=n
    if start<len(counts): yield start,len(counts)

def chunks(words, tokenizer, max_length=256):
    _,counts,budget=_prepare(words,tokenizer,max_length)
    yield from _ranges(counts,budget)

def encode(words, tokenizer, tags=None, max_length=256):
    words,counts,budget=_prepare(words,tokenizer,max_length)
    for a,b in _ranges(counts,budget):
        enc=tokenizer(words[a:b],is_split_into_words=True, truncation=False)
        mapping=[]; labels=[]; prev=None
        for i in enc.word_ids():
            first=i is not None and i!=prev
            mapping.append(a+i if first else None)
            labels.append(LABELS.index(tags[a+i]) if first and tags is not None else -100)
            prev=i
        if [j for j in mapping if j is not None]!=list(range(a,b)):
            raise ValueError('Word alignment mismatch')
        if len(enc['input_ids'])>max_length: raise ValueError('Chunk overflow')
        yield dict(enc),mapping,labels

def decode(text,tokens,tags):
    if len(tokens)!=len(tags): raise ValueError('Length mismatch')
    entities=[]; active=None
    for t,tag in zip(tokens,tags):
        if tag=='O': active=None; continue
        p,k=tag.split('-',1)
        if p=='I' and active and active['type']==k:
            active['end']=t['end']; active['text']=text[active['start']:active['end']]
        else:
            active=dict(start=t['start'],end=t['end'],text=t['text'],type=k); entities.append(active)
    return entities

def predict(model,tokenizer,text,max_length=256,*,with_scores=False):
    import torch
    tokens=tokenize(text)
    if not tokens: return []
    tags=['O']*len(tokens); model.eval(); device=next(model.parameters()).device
    probabilities=[None]*len(tokens)
    with torch.inference_mode():
        for enc,mapping,_ in encode([t['text'] for t in tokens],tokenizer,max_length=max_length):
            logits=model(**{k:torch.tensor([v],device=device) for k,v in enc.items()}).logits[0]
            probs=logits.softmax(dim=-1) if with_scores else None
            for i,j in enumerate(mapping):
                if j is not None:
                    label=int(logits[i].argmax())
                    tags[j]=model.config.id2label[label]
                    if with_scores: probabilities[j]=float(probs[i,label])
    entities=decode(text,tokens,tags)
    if with_scores:
        from .confidence import attach_scores
        attach_scores(entities,tokens,probabilities)
    return entities
