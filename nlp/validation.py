from .tokenizer import tokenize
TYPES=('INGREDIENT','QUANTITY','UNIT','ACTION','DURATION')
def validate(row):
    text=row['text']; tokens=tokenize(text); tags=['O']*len(tokens)
    starts={t['start']:i for i,t in enumerate(tokens)}; ends={t['end']:i+1 for i,t in enumerate(tokens)}
    for e in sorted(row['entities'],key=lambda e:e['start']):
        a,b,k=e['start'],e['end'],e['type']
        if k not in TYPES or a not in starts or b not in ends or a>=b or text[a:b]!=e['text']:
            raise ValueError(f'Invalid entity: {e}')
        i,j=starts[a],ends[b]
        if any(t!='O' for t in tags[i:j]): raise ValueError('Overlapping entities')
        tags[i:j]=['B-'+k]+['I-'+k]*(j-i-1)
    if 'tags' in row and row['tags']!=tags: raise ValueError('BIO mismatch')
    return dict(row,tokens=tokens,tags=tags)
