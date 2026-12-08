import unittest
from nlp.normalization import normalize_amount
from nlp.recipe_items import explicit_list,build_recipe_items
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app

class RecipeItemsTests(unittest.TestCase):
    def test_hundreds(self):
        for s,v in [('двести',200),('двести пятьдесят',250),('одна тысяча двести',1200),('три четверти',.75),('двое',2)]:
            self.assertEqual(normalize_amount(s)['value'],v)
    def test_approximate(self):
        for s,v in [('около двухсот',200),('пару',2)]:
            self.assertEqual(normalize_amount(s),dict(kind='exact',value=v,approximate=True))
    def test_invalid(self):
        for s in ['двести триста','тысяча тысяча','1/0','сто пятьдесят двадцать','-200']:
            self.assertEqual(normalize_amount(s)['kind'],'unknown')
    def test_explicit(self):
        rows=explicit_list('Вам понадобятся двести граммов муки, два яйца и соль. Затем смешайте.')
        self.assertEqual([r['amount'] for r in rows],['двести','два',None])
        self.assertEqual(rows[0]['unit'],'г')
    def test_alternatives(self):
        rows=explicit_list('Понадобятся 100 г гуанчале или бекона, пара зубчиков чеснока.')
        self.assertEqual(rows[0]['alternatives'],['гуанчале','бекона'])
        self.assertEqual(rows[1]['normalized_amount']['value'],2)
    def test_header(self):
        rows=explicit_list('Ингредиенты:\nМука — 200 г\nМолоко — 0,5 л\nПриготовление:\nСмешайте.')
        self.assertEqual([r['normalized_amount']['value'] for r in rows],[200,.5])
    def test_no_list(self):
        self.assertIsNone(explicit_list('Добавьте 200 г муки.'))
        self.assertIsNone(explicit_list('Вам понадобится терпение.'))
    def test_local_recovery(self):
        text='Добавьте двести граммов муки.'; start=text.index('муки'); es=[dict(type='INGREDIENT',text='муки',start=start,end=start+4)]
        rows=build_recipe_items(text,es,[dict(name='муки',amount=None,unit=None)])
        self.assertEqual(rows[0]['normalized_amount']['value'],200)
    def test_no_cross_clause(self):
        text='200 г. Мука'; es=[dict(type='INGREDIENT',text='Мука',start=7,end=11)]
        self.assertIsNone(build_recipe_items(text,es,[dict(name='Мука',amount=None,unit=None)])[0]['amount'])
    def test_repeat(self):
        text='мука, мука'; es=[dict(type='INGREDIENT',text='мука',start=i,end=i+4) for i in [0,6]]
        self.assertEqual(len(build_recipe_items(text,es,[dict(name='мука',amount=None,unit=None)]*2)),1)
    def test_api(self):
        with patch('api.main.registry.get',return_value=lambda t:[]):
            r=TestClient(app).post('/extract',json={'text':'Понадобятся двести граммов муки и соль.','model':'crf_enhanced'})
        self.assertEqual(r.status_code,200); data=r.json(); self.assertEqual(data['entities'],[]); self.assertEqual(data['ingredients'],[]); self.assertEqual(data['recipe_items'][0]['normalized_amount']['value'],200)
