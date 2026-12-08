import unittest
from nlp.crf import features,predict
from nlp.tokenizer import tokenize
class Tests(unittest.TestCase):
    def test_features(self):
        f=features(tokenize('200 г муки')); self.assertEqual(len(f),3); self.assertTrue(f[0]['digit']); self.assertEqual(f[1]['context-1'],'200')
    def test_decode(self):
        class Fake:
            def predict_single(self,x): return ['B-INGREDIENT','I-INGREDIENT','O']
        self.assertEqual(predict(Fake(),'Красный лук.')[0]['text'],'Красный лук')
    def test_empty(self): self.assertEqual(predict(None,''),[])
if __name__=='__main__': unittest.main()
