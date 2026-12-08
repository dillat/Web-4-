import unittest
from nlp.recipe_items import explicit_list, parse_segment, build_recipe_items
from nlp.presentation import enhanced_entities
from nlp.validation import validate
from api.main import app
from fastapi.testclient import TestClient
from unittest.mock import patch

class RegressionV095(unittest.TestCase):
    def check(self,text):
        rows=build_recipe_items(text,[],[])
        spans=enhanced_entities(text,[],rows)
        validate(dict(text=text,entities=spans))
        return rows,[(e['text'],e['type']) for e in spans]
    def test_fat_content(self):
        rows,spans=self.check('Понадобятся 20 г сметаны жирностью 20 процентов, 500 г творога жирностью 5–9 процентов, 2 яйца.')
        self.assertEqual([r['amount'] for r in rows],['20','500','2'])
        self.assertEqual(rows[0]['modifier'],'жирностью 20 процентов')
        self.assertEqual(spans.count(('20','QUANTITY')),1)
        self.assertNotIn(('5–9','QUANTITY'),spans)
    def test_shared_heads(self):
        for text,expected in [('3 ст. л. растительного или оливкового масла',['растительного масла','оливкового масла']),('200 г соленых или маринованных огурцов',['соленых огурцов','маринованных огурцов']),('2 ст. л. растительного или топленого масла для жарки',['растительного масла','топленого масла'])]:
            rows,spans=self.check('Понадобятся '+text+', 2 яйца.')
            self.assertEqual(rows[0]['alternatives'],expected)
            self.assertEqual(rows[0]['alternative_items'][0]['amount'],rows[0]['alternative_items'][1]['amount'])
            self.assertNotIn((expected[0],'INGREDIENT'),spans) # noncontiguous in original text
    def test_bare_alternatives_unchanged(self):
        r=parse_segment('половина лимона или немного уксуса');self.assertEqual([(a['amount'],a['unit']) for a in r['alternative_items']],[('половина','шт.'),('немного',None)])
        r=parse_segment('100 г орехов или изюма');self.assertEqual(r['alternatives'],['орехов','изюма'])
    def test_sized_measure(self):
        rows,spans=self.check('Понадобятся небольшой пучок свежего укропа, небольшой кусочек сливочного масла для смазывания формы, 2 яйца.')
        self.assertEqual([(r['name'],r['amount'],r['unit']) for r in rows[:2]],[('свежего укропа','1','пучок'),('сливочного масла','1','кусочек')])
        self.assertIn(('пучок','UNIT'),spans);self.assertIn(('кусочек','UNIT'),spans)
        self.assertNotIn(('1','QUANTITY'),spans)
        self.assertIsNone(parse_segment('небольшой огурец')['amount'])
    def test_purpose_and_additional(self):
        rows,spans=self.check('Понадобятся три ст. л. пшеничной муки плюс еще немного для обвалки, половина ч. л. молотой корицы по желанию, 3 ст. л. масла в тесто.')
        self.assertEqual([r['name'] for r in rows],['пшеничной муки','молотой корицы','масла']);self.assertEqual([r['modifier'] for r in rows],['плюс еще немного для обвалки','по желанию','в тесто'])
    def test_multiple_introductions(self):
        self.assertIsNone(explicit_list('Вам понадобится 200 г муки. Вам понадобится 50 г масла.'))
    def test_api(self):
        with patch('api.main.registry.get',return_value=lambda _:[]):
            r=TestClient(app).post('/extract',json={'text':'Понадобятся 200 г сметаны жирностью 20 процентов, 3 ст. л. растительного или оливкового масла.','model':'crf_enhanced'})
        self.assertEqual(r.status_code,200,r.text);d=r.json();self.assertEqual(d['entities'],[]);self.assertEqual(d['recipe_items'][1]['name'],'растительного масла');self.assertEqual(d['recipe_items'][0]['amount'],'200')
