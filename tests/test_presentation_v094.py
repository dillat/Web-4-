import copy
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from nlp.recipe_items import explicit_list,parse_segment,build_recipe_items
from nlp.presentation import enhanced_entities
from nlp.validation import validate


def mention(t,s,k='INGREDIENT',start=0):
    a=t.index(s,start);return dict(text=s,start=a,end=a+len(s),type=k,score=.8)


class PresentationTests(unittest.TestCase):
    def result(self,t,es=None):
        es=es or [];old=copy.deepcopy(es)
        rows=build_recipe_items(t,es,[dict(amount=None,unit=None) for e in es if e['type']=='INGREDIENT'])
        spans=enhanced_entities(t,es,rows);validate(dict(text=t,entities=spans));self.assertEqual(es,old)
        return rows,spans
    def test_range_and_units(self):
        t='Понадобятся 25–30 миллилитров масла, щепотка соли.'
        rows,es=self.result(t,[mention(t,'масла'),mention(t,'соли')]);got={(e['text'],e['type']) for e in es}
        self.assertIn(('25–30','QUANTITY'),got);self.assertIn(('миллилитров','UNIT'),got);self.assertIn(('щепотка','UNIT'),got)
        self.assertNotIn(('1','QUANTITY'),got);self.assertEqual(rows[0]['normalized_amount']['min'],25)
    def test_independent_alternatives(self):
        t='Понадобятся половина лимона или немного красного винного уксуса, 3 яйца.'
        rows,es=self.result(t);r=rows[0];self.assertEqual((r['name'],r['unit'],r['normalized_amount']['value']),('лимона','шт.',.5))
        a,b=r['alternative_items'];self.assertEqual((b['name'],b['amount'],b['unit']),('красного винного уксуса','немного',None));self.assertEqual(b['normalized_amount']['kind'],'qualitative');self.assertEqual(a['amount'],'половина')
        self.assertNotIn('шт.',[e['text'] for e in es]);self.assertIn('немного',[e['text'] for e in es]);self.assertIn('красного винного уксуса',[e['text'] for e in es])
    def test_shared_alternative(self):
        r=parse_segment('100 г бекона или гуанчале');self.assertEqual([(a['amount'],a['unit']) for a in r['alternative_items']],[('100','г'),('100','г')]);self.assertEqual(r['name'],'бекона')
        r=parse_segment('2 яйца или 3 желтка');self.assertEqual([a['amount'] for a in r['alternative_items']],['2','3'])
        r=parse_segment('лимон или 100 г уксуса');self.assertIsNone(r['amount']);self.assertEqual(r['alternative_items'][1]['amount'],'100')
    def test_qualitative_scope(self):
        rows=explicit_list('Понадобятся 5 г муки, соль и перец по вкусу.');self.assertEqual([r['amount'] for r in rows],['5','по вкусу','по вкусу'])
        rows=explicit_list('Понадобятся 5 г соли и перец по вкусу.');self.assertEqual([r['amount'] for r in rows],['5','по вкусу'])
        rows=explicit_list('Понадобятся соль, перец по вкусу.');self.assertIsNone(rows[0]['amount'])
    def test_instruction_measures_not_tools(self):
        t='Понадобятся 10 г соли, щепотка орегано и 20 мл масла. Смешайте с небольшим количеством соли. Перемешайте двумя большими ложками. Посыпьте дополнительной щепоткой орегано, сбрызните парой капель масла.'
        es=[]
        for word in ('соли','орегано','масла'):
            a=t.index(word);es.extend([mention(t,word),mention(t,word,start=a+len(word))])
        rows,es=self.result(t,sorted(es,key=lambda e:e['start']));got={(e['text'],e['type']) for e in es}
        for pair in [('небольшим количеством','QUANTITY'),('щепоткой','UNIT'),('парой','QUANTITY'),('капель','UNIT')]:self.assertIn(pair,got)
        self.assertNotIn(('двумя','QUANTITY'),got);self.assertEqual(len(rows),3)
    def test_conflict_and_repeated_evidence(self):
        t='Понадобятся 25–30 миллилитров масла, 25–30 миллилитров молока.'
        es=[mention(t,'25','QUANTITY'),mention(t,'масла'),mention(t,'молока')];_,got=self.result(t,es)
        self.assertEqual(sum(e['text']=='25–30' for e in got),2);self.assertNotIn('25',[e['text'] for e in got]);self.assertEqual(len(es),3)
    def test_api(self):
        t='Понадобятся 25–30 миллилитров масла и половина лимона или немного уксуса.'
        with patch('api.main.registry.get',return_value=lambda _:[]):
            client=TestClient(app);res=client.post('/extract',json=dict(text=t,model='crf_enhanced'));self.assertEqual(res.status_code,200,res.text);r=res.json();self.assertEqual(r['entities'],[]);self.assertTrue(r['enhanced_entities']);self.assertEqual(r['recipe_items'][1]['alternative_items'][1]['amount'],'немного')
            cmp=client.post('/compare',json=dict(text=t,models=['crf_enhanced','rubert_enhanced'])).json();self.assertEqual(cmp['agreement'][0]['union'],0);self.assertEqual(cmp['spans'],[])
    def test_local_alternative(self):
        t='Добавьте половину лимона или немного уксуса.'
        rows,spans=self.result(t,[mention(t,'лимона'),mention(t,'уксуса')]);self.assertEqual(len(rows),1)
        self.assertEqual([a['amount'] for a in rows[0]['alternative_items']],['половину','немного'])
        self.assertEqual(rows[0]['unit'],'шт.')
    def test_adjacent_unit(self):
        t='Понадобятся 200г муки, ½ ч.л. соли.'
        _,spans=self.result(t);got={(e['text'],e['type']) for e in spans}
        self.assertIn(('200','QUANTITY'),got);self.assertIn(('г','UNIT'),got);self.assertIn(('½','QUANTITY'),got);self.assertIn(('ч.л.','UNIT'),got)
    def test_no_ingredient_anchor_no_recovery(self):
        _,es=self.result('Перемешайте двумя большими ложками.');self.assertEqual(es,[])
