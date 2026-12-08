"""Exhaustive candidate generation for exact Jaccard >= threshold using prefix filtering."""
import argparse,json,re,unicodedata,csv,math
from collections import Counter,defaultdict
from pathlib import Path

def shingles(text):
    t=re.findall(r'\w+',unicodedata.normalize('NFKC',text).casefold().replace('ё','е'))
    return set(zip(*(t[i:] for i in range(5)))) if len(t)>=5 else set()

def run(source,out,threshold=.8):
    out.mkdir(parents=True,exist_ok=True)
    with source.open(encoding='utf8') as f:
        rows=[json.loads(l) for l in f]
    sets=[shingles(r['recipe_text']) for r in rows]
    freq=Counter(s for ss in sets for s in ss); index=defaultdict(list); parent=list(range(len(rows))); pairs=[]; checked=0
    def root(i):
        while parent[i]!=i: parent[i]=parent[parent[i]]; i=parent[i]
        return i
    for i,ss in enumerate(sets):
        if not ss: continue
        ordered=sorted(ss,key=lambda s:(freq[s],s)); prefix=ordered[:len(ss)-math.ceil(threshold*len(ss))+1]
        candidates={j for s in prefix for j in index[s]}
        for j in sorted(candidates):
            tt=sets[j]
            if min(len(ss),len(tt))<threshold*max(len(ss),len(tt)): continue
            checked+=1; score=len(ss&tt)/len(ss|tt)
            if score>=threshold:
                pairs.append((rows[j]['id'],rows[i]['id'],score)); parent[root(i)]=root(j)
        for s in prefix:index[s].append(i)
    groups=defaultdict(list)
    for i,r in enumerate(rows):groups[root(i)].append(r['id'])
    with (out/'groups.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id','group_id']);w.writerows((i,min(g)) for g in groups.values() for i in g)
    with (out/'pairs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['id_a','id_b','jaccard']);w.writerows(pairs)
    summary=dict(rows=len(rows),threshold=threshold,eligible=sum(bool(s) for s in sets),checked=checked,pairs=len(pairs),groups=len(groups),multi_groups=sum(len(g)>1 for g in groups.values()),grouped_rows=sum(len(g) for g in groups.values() if len(g)>1),removed=0)
    (out/'dedup_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8');print(summary)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('--output',type=Path,default=Path('quality'));p.add_argument('--threshold',type=float,default=.8);a=p.parse_args();assert 0<a.threshold<=1;run(a.source,a.output,a.threshold)
