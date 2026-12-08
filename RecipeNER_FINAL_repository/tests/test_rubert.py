import unittest
from nlp.rubert import encode,decode,LABELS
from nlp.tokenizer import tokenize
class Encoding(dict):
    def __init__(self,ids): super().__init__(input_ids=list(range(len(ids)))); self.ids=ids
    def word_ids(self): return self.ids
class FakeTokenizer:
    def num_special_tokens_to_add(self,pair=False): return 2
    def __call__(self,words,add_special_tokens=True,**kw):
        ids=[i for i,w in enumerate(words) for _ in range(2 if len(w)>4 else 1)]
        return Encoding([None]+ids+[None] if add_special_tokens else ids)
class TestRubert(unittest.TestCase):
    def test_alignment_and_chunks(self):
        rows=list(encode(['мука','сахар','200','г'],FakeTokenizer(),['B-INGREDIENT','B-INGREDIENT','B-QUANTITY','B-UNIT'],5))
        self.assertEqual(len(rows),2)
        self.assertEqual([i for _,m,_ in rows for i in m if i is not None],[0,1,2,3])
        self.assertEqual(rows[0][2],[-100,LABELS.index('B-INGREDIENT'),LABELS.index('B-INGREDIENT'),-100,-100])
    def test_decode(self):
        text='пшеничная мука'; self.assertEqual(decode(text,tokenize(text),['I-INGREDIENT','I-INGREDIENT'])[0]['text'],text)
    def test_empty(self): self.assertEqual(list(encode([],FakeTokenizer())),[])
