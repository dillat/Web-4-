import argparse,json
from nlp.validation import validate
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('input'); a=p.parse_args(); n=0
    with open(a.input,encoding='utf-8') as f:
        for line in f:
            r=json.loads(line)
            if r.get('status')!='llm_annotated': raise ValueError('Pending annotation')
            validate(r); n+=1
    print(f'Validated {n} examples')
