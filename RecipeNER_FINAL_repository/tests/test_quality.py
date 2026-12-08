import unittest, tempfile, json, csv, sys, random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from prepare_data import remove_repeats, parse_amount
from deduplicate import run, shingles
class Quality(unittest.TestCase):
 def test_short_triple(self):
  self.assertEqual(remove_repeats('Хорошо перемешать. Хорошо перемешать. Хорошо перемешать.')[0],'Хорошо перемешать.')
 def test_double(self):
  self.assertEqual(remove_repeats('Хорошо перемешать. Хорошо перемешать.')[1],[])
 def test_quantity(self):
  self.assertEqual(parse_amount('1/2 ч. л.')['exact'],'1/2')
  self.assertEqual(parse_amount('1/0 г')['kind'],'unparsed')
 def test_dedup_bruteforce(self):
  rng=random.Random(42); base=' '.join('слово'+str(i) for i in range(40)); texts=[base,base,base+' добавка', '', 'другое']
  for _ in range(30):
   t=base.split(); t[rng.randrange(len(t))]='замена'; texts.append(' '.join(t))
  with tempfile.TemporaryDirectory() as d:
   p=Path(d); src=p/'in.jsonl'; src.write_text('\n'.join(json.dumps({'id':i,'recipe_text':t}) for i,t in enumerate(texts)),encoding='utf8')
   for threshold in (.6,.8,1):
    run(src,p,threshold); ss=list(map(shingles,texts)); expected={(i,j) for j,b in enumerate(ss) for i,a in enumerate(ss[:j]) if a and b and len(a&b)/len(a|b)>=threshold}
    with (p/'pairs.csv').open(encoding='utf-8-sig') as f: actual={(int(r['id_a']),int(r['id_b'])) for r in csv.DictReader(f)}
    self.assertEqual(actual,expected)
if __name__=='__main__': unittest.main()
