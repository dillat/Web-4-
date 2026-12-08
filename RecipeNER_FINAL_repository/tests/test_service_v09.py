import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from api.model_info import MODEL_INFO
from api.model_registry import Registry
from nlp.normalization import normalize_amount
from nlp.relations import structure
from nlp.tokenizer import tokenize

class V09Tests(unittest.TestCase):
    def test_numbers(self):
        for s,v in [('200',200),('1/2',.5),('1 1/2',1.5),('четверти',.25),('полтора',1.5),('две с половиной',2.5),('двадцать пять',25),('0,25',.25)]:
            self.assertEqual(normalize_amount(s),dict(kind='exact',value=v))
    def test_range(self):
        self.assertEqual(normalize_amount('две-три'),dict(kind='range',min=2,max=3))
    def test_unknown(self):
        for s in ['1/0','-2','три яблока','5–2','1 2','180 градусов','']:
            self.assertEqual(normalize_amount(s),dict(kind='unknown'))
        self.assertEqual(normalize_amount('по вкусу'),dict(kind='qualitative'))
    def test_normalize_endpoint(self):
        c=TestClient(app); r=c.post('/normalize',json={'amounts':['две с половиной','1/0']}); self.assertEqual(r.status_code,200); self.assertEqual(r.json()[0]['value'],2.5)
        self.assertEqual(c.post('/normalize',json={'amounts':['x'*201]}).status_code,400)
    def test_compare_six(self):
        names=[n for n in MODEL_INFO if n!='stub']
        with patch('api.main.registry.get',return_value=lambda t:[]):
            r=TestClient(app).post('/compare',json={'text':'Мука','models':names})
        self.assertEqual(r.status_code,200); self.assertEqual(len(r.json()['agreement']),15); self.assertEqual(r.json()['results']['crf_enhanced']['metadata']['experiment'],'EXP-008')
    def test_extract_normalized(self):
        text='два яйца'; entities=[dict(start=0,end=3,text='два',type='QUANTITY'),dict(start=4,end=8,text='яйца',type='INGREDIENT')]
        with patch('api.main.registry.get',return_value=lambda t:entities):
            r=TestClient(app).post('/extract',json={'text':text,'model':'crf_enhanced'})
        self.assertEqual(r.status_code,200); self.assertEqual(r.json()['ingredients'][0]['normalized_amount']['value'],2)
    def test_missing_enhanced(self):
        with patch.object(Registry,'status',return_value={'crf_enhanced':False}):
            self.assertEqual(TestClient(app).post('/extract',json={'text':'Мука','model':'crf_enhanced'}).status_code,503)
    def test_model_listing(self):
        r=TestClient(app).get('/models'); self.assertEqual(r.status_code,200); self.assertEqual({x['name'] for x in r.json()['models']},set(MODEL_INFO))
    def test_no_cross_line(self):
        text='мука\n200 г сахара'; entities=[dict(t,type=k) for t,k in zip(tokenize(text),['INGREDIENT','QUANTITY','UNIT','INGREDIENT'])]; ingredients,_=structure(text,entities); self.assertIsNone(ingredients[0]['amount']); self.assertEqual(ingredients[1]['amount'],'200')
    def test_explicit_separator(self):
        text='мука — 200 г сахар — 50 г'; ts=tokenize(text); entities=[dict(t,type=k) for t,k in zip(ts,['INGREDIENT',None,'QUANTITY','UNIT','INGREDIENT',None,'QUANTITY','UNIT']) if k]; ingredients,_=structure(text,entities); self.assertEqual([x['amount'] for x in ingredients],['200','50'])
