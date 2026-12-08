"""Check application quantity grammar against prepared TRAIN ingredient fields.
Not Gold NER evaluation: constructed list entries, preprocessed reference fields.
Usage: python -m scripts.audit_quantity_v097 data/splits/train.jsonl --output reports/quantity_audit_v097.json
"""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
from nlp.recipe_items import parse_segment
from nlp.units import resolve_unit,key


def audit(path):
    counts=collections.Counter();bad=collections.Counter();examples=[]
    def record(mode,reason,i,r):
        counts[mode+'_'+reason]+=1;bad[(mode,reason,i['name'])]+=1
        if len(examples)<25:examples.append(dict(mode=mode,reason=reason,raw=i.get('raw'),name=i['name'],parsed=(dict(name=r['name'],amount=r['amount'],unit=r['unit']) if r else None)))
    def close(a,b):return a is not None and b is not None and math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-10)
    for line in path.open(encoding='utf8'):
        if not line.strip():continue
        for i in json.loads(line)['ingredients']:
            counts['all_ingredient_records']+=1
            raw=i.get('raw');kind=i['kind'];name=i['name'];counts['source_'+kind]+=1
            if kind=='qualitative' and raw:
                r=parse_segment(raw+' '+name,False);counts['qualitative_tested']+=1
                if r and key(r['name'])==key(name) and (r.get('normalized_amount') or {}).get('kind')=='qualitative':counts['qualitative_matches']+=1
                else:record('qualitative','nonmatch',i,r)
                continue
            if kind=='missing':
                r=parse_segment(name,True);counts['missing_tested']+=1
                if r and key(r['name'])==key(name) and r['amount'] is None:counts['missing_matches']+=1
                else:record('missing','nonmatch',i,r)
                continue
            if not raw or kind not in {'numeric','range'}:continue
            counts['tested']+=1
            for mode,food in [('isolated_measure','соли'),('actual_name',name)]:
                r=parse_segment(raw+' '+food,False);reason=None
                if not r or key(r['name'])!=key(food):reason='no_parse_or_name_diff'
                else:
                    n=r.get('normalized_amount') or {};a=i.get('amount');b=i.get('amount_max');unit=resolve_unit(i['unit'])
                    if kind=='numeric' and (n.get('kind')!='exact' or not close(n.get('value'),a)):reason='amount_diff'
                    elif kind=='range' and (n.get('kind')!='range' or not close(n.get('min'),a) or not close(n.get('max'),b)):reason='amount_diff'
                    elif unit and r['unit']!=unit.key:reason='unit_diff'
                if reason:record(mode,reason,i,r)
                else:counts[mode+'_matches']+=1
    return dict(version='0.9.7',train_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),counts=dict(counts),interpretation='Agreement with prepared Train fields, not Gold accuracy or whole-text NER. Synthetic prefix raw+name is used for actual_name and raw+соли for isolated_measure. Unparsed source records have no numeric reference and are not included.',top_mismatches=[dict(mode=m,reason=r,name=n,count=c) for (m,r,n),c in bad.most_common(25)],examples=examples)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('train',type=Path);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    report=audit(args.train);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report['counts'],ensure_ascii=False,indent=2))

if __name__=='__main__':main()
