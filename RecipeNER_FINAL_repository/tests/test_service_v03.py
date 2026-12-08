import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from nlp.crf import predict
from nlp.confidence import attach_scores

class FakeCRF:
    def predict_single(self,x): return ['B-INGREDIENT','I-INGREDIENT']
    def predict_marginals_single(self,x): return [{'B-INGREDIENT':.8},{'I-INGREDIENT':.6}]

class ServiceTests(unittest.TestCase):
    def test_crf_score(self):
        plain=predict(FakeCRF(),'белый сахар')
        scored=predict(FakeCRF(),'белый сахар',with_scores=True)
        self.assertAlmostEqual(scored[0].pop('score'),.7)
        self.assertEqual(plain,scored)
    def test_invalid_score(self):
        with self.assertRaises(ValueError): attach_scores([dict(start=0,end=1)],[dict(start=0,end=1)],[float('nan')])
    def test_compare(self):
        def get(name):
            return lambda text: [] if name=='crf' else [dict(text=text,start=0,end=len(text),type='INGREDIENT')]
        with patch('api.main.registry.get',side_effect=get):
            r=TestClient(app).post('/compare',json={'text':'Мука','models':['baseline','crf','rubert']})
        self.assertEqual(r.status_code,200)
        data=r.json(); self.assertEqual([a['jaccard'] for a in data['agreement']],[0,1,0])
        self.assertEqual(data['spans'][0]['models'],['baseline','rubert'])
    def test_empty_union(self):
        with patch('api.main.registry.get',return_value=lambda t:[]):
            r=TestClient(app).post('/compare',json={'text':'Мука','models':['baseline','crf']})
        self.assertIsNone(r.json()['agreement'][0]['jaccard'])
    def test_invalid_compare(self):
        for models in [['crf','crf'],['stub','crf'],['crf']]:
            self.assertEqual(TestClient(app).post('/compare',json={'text':'Мука','models':models}).status_code,400)
    def test_unicode(self):
        text='🍎 Мука'
        with patch('api.main.registry.get',return_value=lambda t:[dict(text='Мука',start=2,end=6,type='INGREDIENT')]):
            r=TestClient(app).post('/extract',json={'text':text,'model':'baseline'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['entities'][0]['text'],'Мука')
