import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace
from scripts.final_evaluation import (summarize, error_rows, review_sample, latency, confusion_csv, evaluate_model, run)
from nlp.validation import validate

TEXT='100 г муки и соли'
def entity(a,b,k):
    return dict(start=a,end=b,type=k,text=TEXT[a:b])
def row(entities):
    return validate(dict(recipe_id=123,kind='ingredient_list',text=TEXT,entities=entities))

class FinalEvaluation(unittest.TestCase):
    def test_strict_and_kind(self):
        gold=row([entity(0,3,'QUANTITY'),entity(4,5,'UNIT'),entity(6,10,'INGREDIENT')])
        pred=row([entity(0,3,'QUANTITY'),entity(4,5,'INGREDIENT'),entity(13,17,'INGREDIENT')])
        m,e=summarize([gold],[pred]); self.assertEqual((m['micro']['tp'],m['micro']['fp'],m['micro']['fn']),(1,2,2))
        self.assertEqual(m['by_kind']['ingredient_list']['micro'],m['micro'])
        self.assertEqual(m['error_events'],{'wrong_type':1,'missing':1,'spurious':1})
        with TemporaryDirectory() as d:
            path=Path(d)/'confusion.csv'; confusion_csv(path,m); self.assertIn('B-QUANTITY',path.read_text(encoding='utf-8-sig'))
    def test_boundary(self):
        g=row([entity(6,17,'INGREDIENT')]); p=row([entity(6,10,'INGREDIENT')]); self.assertEqual(list(error_rows([g],[p]))[0]['category'],'boundary')
    def test_sampling(self):
        e=[{'category':k,'i':i} for k in ('boundary','wrong_type','missing','spurious') for i in range(30)]
        sample=review_sample(e); self.assertEqual(len(sample),24); self.assertEqual(sample,review_sample(e)); self.assertEqual(len({(r['category'],r['i']) for r in sample}),24)
    def test_latency(self):
        self.assertEqual(latency([1,2,3,4])['median_ms'],2.5); self.assertEqual(latency([1,2,3,4])['p95_ms'],4)
    def test_layers(self):
        g=row([entity(0,3,'QUANTITY'),entity(4,5,'UNIT'),entity(6,10,'INGREDIENT')])
        def fake(text,model):
            return dict(entities=[dict(entity(6,10,'INGREDIENT'),score=None)],enhanced_entities=[dict(e,score=None,source='postprocessing') for e in g['entities']],ingredients=[],steps=[],recipe_items=[],metadata=dict(model=model,processing_time_ms=1,entity_count=1))
        raw,enhanced,core,times=evaluate_model([g],'baseline_enhanced',fake)
        self.assertEqual(summarize([g],raw)[0]['micro']['tp'],1); self.assertEqual(summarize([g],enhanced)[0]['micro']['f1'],1)
        self.assertEqual(core,[1]); self.assertEqual(len(times),1)
    def test_existing_output_rejected_before_reference(self):
        with TemporaryDirectory() as d, patch('scripts.final_evaluation.load_reference') as loader:
            with self.assertRaises(FileExistsError): run(SimpleNamespace(output=Path(d)))
            loader.assert_not_called()

if __name__=='__main__': unittest.main()
