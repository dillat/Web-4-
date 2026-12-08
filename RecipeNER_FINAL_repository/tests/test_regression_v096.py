import copy
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from nlp.recipe_items import explicit_list, build_recipe_items, parse_segment
from nlp.presentation import enhanced_entities
from nlp.relations import structure
from nlp.validation import validate


def mention(t,s,k='INGREDIENT',start=0):
    a=t.index(s,start);return dict(text=s,start=a,end=a+len(s),type=k,score=.8)


def analyze(t,es):
    with patch('api.main.registry.get',return_value=lambda _:es):
        r=TestClient(app).post('/extract',json={'text':t,'model':'rubert_enhanced'})
    if r.status_code!=200:raise AssertionError(r.text)
    return r.json()


class RegressionV096(unittest.TestCase):
    def test_component_sections(self):
        t='Вам понадобится 500 г муки, 200 миллилитров ледяной воды и две столовые ложки растительного масла для теста, а для начинки — 500 г смешанного фарша из свинины и говядины, 50 миллилитров холодной воды, соль и перец по вкусу.'
        es=[mention(t,'две','QUANTITY'),mention(t,'столовые','UNIT'),mention(t,'ложки'),mention(t,'растительного масла'),mention(t,'теста'),mention(t,'начинки'),mention(t,'фарша'),mention(t,'свинины'),mention(t,'говядины')]
        old=copy.deepcopy(es);d=analyze(t,es);self.assertEqual(es,old);self.assertEqual(d['entities'],es)
        rows=d['recipe_items'];self.assertEqual([(r['name'],r['amount'],r['unit']) for r in rows],[('муки','500','г'),('ледяной воды','200','мл'),('растительного масла','две','ст. л.'),('смешанного фарша из свинины и говядины','500','г'),('холодной воды','50','мл'),('соль','по вкусу',None),('перец','по вкусу',None)])
        got=[(e['text'],e['type']) for e in d['enhanced_entities']];self.assertEqual(got.count(('миллилитров','UNIT')),2);self.assertIn(('столовые ложки','UNIT'),got);self.assertNotIn(('ложки','INGREDIENT'),got);self.assertNotIn(('начинки','INGREDIENT'),got);self.assertNotIn(('теста','INGREDIENT'),got)
        validate(dict(text=t,entities=d['enhanced_entities']))
    def test_multiline_sections(self):
        rows=explicit_list('Ингредиенты:\nДля теста:\n200 г муки\nДля крема:\n100 мл молока\nПриготовление:\nСмешайте.')
        self.assertEqual([(x['name'],x['amount']) for x in rows],[('муки','200'),('молока','100')])
    def test_composition_not_general_coordination(self):
        rows=explicit_list('Понадобятся 500 г фарша из свинины и говядины и соль.')
        self.assertEqual([r['name'] for r in rows],['фарша из свинины и говядины','соль'])
        rows=explicit_list('Понадобятся 500 г фарша из свинины и 200 г говядины.')
        self.assertEqual([r['amount'] for r in rows],['500','200'])
    def test_section_not_food_suffix(self):
        rows=explicit_list('Ингредиенты:\nМука для теста — 200 г\n2 яйца')
        self.assertEqual(rows[0]['amount'],'200');self.assertTrue(rows[0]['name'].startswith('Мука'))
    def test_fallback_measure_without_list(self):
        t='Добавьте 200 миллилитров ледяной воды и две столовые ложки растительного масла.'
        es=[mention(t,'воды'),mention(t,'две','QUANTITY'),mention(t,'столовые','UNIT'),mention(t,'ложки'),mention(t,'растительного масла')]
        d=analyze(t,es);rows=d['recipe_items'];self.assertEqual([(r['name'],r['amount'],r['unit']) for r in rows],[('ледяной воды','200','мл'),('растительного масла','две','ст. л.')]);self.assertEqual(d['entities'],es)
        validate(dict(text=t,entities=d['enhanced_entities']))
    def test_fallback_after_failed_list(self):
        t='Понадобятся 200 миллилитров ледяной воды, 1/0 г соли.'
        es=[mention(t,'воды'),mention(t,'соли')];self.assertIsNone(explicit_list(t));d=analyze(t,es)
        self.assertEqual(d['recipe_items'][0]['amount'],'200');self.assertIsNone(d['recipe_items'][1]['amount'])
    def test_no_partial_compounds_or_tools(self):
        for t,name in [('Добавьте 1 л 200 г соли.','соли'),('Добавьте 1/0 г соли.','соли'),('Добавьте 200 г. Мука готова.','Мука'),('Перемешайте двумя большими ложками соль.','соль')]:
            with self.subTest(t=t):
                d=analyze(t,[mention(t,name)]);self.assertIsNone(d['recipe_items'][0]['amount']);self.assertFalse(any(e['type']=='QUANTITY' for e in d['enhanced_entities']))
    def test_decimal_and_range(self):
        for q,val in [('1,5',1.5),('25–30',None)]:
            t='Добавьте '+q+' миллилитров холодной воды.';d=analyze(t,[mention(t,'воды')]);r=d['recipe_items'][0]
            self.assertEqual(r['amount'],q);self.assertEqual(r['unit'],'мл');self.assertEqual(r['normalized_amount']['value'],val)
            self.assertIn((q,'QUANTITY'),[(e['text'],e['type']) for e in d['enhanced_entities']])
