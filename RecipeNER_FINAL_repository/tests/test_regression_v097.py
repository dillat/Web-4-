import copy
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from api.main import app
from nlp.recipe_items import parse_segment, explicit_list, morph
from nlp.normalization import normalize_amount
from nlp.ingredient_names import nominative, add_display_names, _fallback
from nlp.units import UNITS, AMBIGUOUS, key
from nlp.validation import validate


def mention(text, fragment, kind, start=0):
    a=text.index(fragment,start)
    return dict(text=fragment,start=a,end=a+len(fragment),type=kind,score=.8)


def api(text, entities, model='crf_enhanced'):
    before=copy.deepcopy(entities)
    with patch('api.main.registry.get',return_value=lambda _:entities):
        r=TestClient(app).post('/extract',json={'text':text,'model':model})
    if r.status_code!=200:raise AssertionError(r.text)
    d=r.json();assert d['entities']==before and entities==before
    validate(dict(text=text,entities=d['enhanced_entities']))
    return d


class RegressionV097(unittest.TestCase):
    def assert_amount(self,text,name,unit,kind='exact',value=None,lo=None,hi=None,approx=False):
        r=parse_segment(text,False);self.assertIsNotNone(r,text)
        self.assertEqual((r['name'],r['unit']),(name,unit),text)
        n=r['normalized_amount'];self.assertEqual((n['kind'],n.get('value'),n.get('min'),n.get('max'),n.get('approximate',False)),(kind,value,lo,hi,approx),text)
        return r

    def test_count_with_weight(self):
        r=self.assert_amount('один небольшой кочан белокочанной капусты весом около одного килограмма','белокочанной капусты','кг',value=1,approx=True)
        self.assertEqual(r['components'],[{'amount':'один','unit':'кочан'},{'amount':'около одного','unit':'кг'}])
        self.assertEqual(r['evidence'],'один небольшой кочан белокочанной капусты весом около одного килограмма')

    def test_weight_forms(self):
        for t,n,u,v,approx in [('небольшой кочан капусты весом 1 кг','капусты','кг',1,False),('1 кочан капусты (около 1 кг)','капусты','кг',1,True),('яблоко весом 150 г','яблоко','г',150,False),('два кочана капусты весом по полкилограмма','капусты','кг',1,False),('2 кочана капусты общим весом около 1,5 кг','капусты','кг',1.5,True),('2 кочана капусты весом 500 г каждый','капусты','г',1000,False)]:
            with self.subTest(text=t):self.assert_amount(t,n,u,value=v,approx=approx)

    def test_weight_ranges(self):
        self.assert_amount('2–3 кочана капусты весом по 500–600 г','капусты','г','range',lo=1000,hi=1800)
        self.assert_amount('1 кочан капусты массой 800–1000 г','капусты','г','range',lo=800,hi=1000)
        self.assert_amount('2 кочана капусты весом по около 1 кг','капусты','кг',value=2,approx=True)

    def test_no_assumed_weight_scope(self):
        r=self.assert_amount('два кочана капусты весом 1 кг','капусты','кочан',value=2)
        self.assertIn('весом 1 кг',r['modifier'])
        self.assertIsNone(parse_segment('1 кочан капусты весом 1 литр',False))
        self.assertIsNone(parse_segment('2 кочана капусты общим весом по 1 кг',False))

    def test_explicit_size_measure(self):
        for t,n,u,v in [('2 больших кочана капусты','капусты','кочан',2),('1 небольшая горсть зелени','зелени','горсть',1),('две большие луковицы','большие луковицы','шт.',2)]:
            with self.subTest(t=t):self.assert_amount(t,n,u,value=v)

    def test_nominative_fallback(self):
        for a,b in [('мясного фарша','мясной фарш'),('круглого риса','круглый рис'),('белокочанной капусты','белокочанная капуста'),('томатной пасты','томатная паста'),('растительного масла','растительное масло'),('сметаны','сметана'),('воды','вода'),('бульона','бульон'),('смешанного фарша из свинины и говядины','смешанный фарш из свинины и говядины'),('пшеничной муки высшего сорта','пшеничная мука высшего сорта'),('свежей зелени','свежая зелень'),('соленых огурцов','соленые огурцы'),('маслин без косточек','маслины без косточек'),('красного винного уксуса','красный винный уксус'),('маслом сливочным','масло сливочное')]:
            with self.subTest(a=a):self.assertEqual(key(_fallback(a,False)),key(b))
        self.assertEqual(_fallback('яичных желтка',True),'яичные желтки')
        self.assertEqual(_fallback('неизвестного продукта',False),'неизвестного продукта')

    def test_nominative_active_analyzer(self):
        # Runs with pymorphy3 on the project machine, and fallback otherwise.
        for a,b in [('мясного фарша','мясной фарш'),('круглого риса','круглый рис'),('белокочанной капусты','белокочанная капуста'),('томатной пасты','томатная паста'),('растительного масла','растительное масло'),('сметаны','сметана'),('воды','вода'),('бульона','бульон'),('репчатые луковицы','репчатые луковицы'),('средняя морковь','средняя морковь'),('смешанного фарша из свинины и говядины','смешанный фарш из свинины и говядины'),('пшеничной муки высшего сорта','пшеничная мука высшего сорта'),('свежей зелени','свежая зелень')]:
            with self.subTest(a=a):self.assertEqual(key(nominative(a)),key(b))

    def test_alternatives_all_display_names_and_amounts(self):
        t='Понадобятся 300 миллилитров воды или бульона, половина лимона или немного красного винного уксуса.'
        d=api(t,[]);a,b=d['recipe_items']
        self.assertEqual([(key(x['display_name']),x['unit'],x['normalized_amount']['value']) for x in a['alternative_items']],[('вода','мл',300),('бульон','мл',300)])
        self.assertEqual([(key(x['display_name']),x['unit'],x['normalized_amount']['kind']) for x in b['alternative_items']],[('лимон','шт.','exact'),('красный винный уксус',None,'qualitative')])
        self.assertEqual(a['name'],'воды');self.assertEqual(a['alternatives'],['воды','бульона'])

    def test_cabbage_spans_preserve_source(self):
        t='Понадобится один небольшой кочан белокочанной капусты весом около одного килограмма, 500 г мясного фарша.'
        raw=[mention(t,'белокочанной капусты','INGREDIENT'),mention(t,'одного','QUANTITY'),mention(t,'килограмма','UNIT')]
        d=api(t,raw);r=d['recipe_items'][0];self.assertEqual(key(r['display_name']),'белокочанная капуста')
        self.assertEqual((r['unit'],r['normalized_amount']['value'],r['normalized_amount']['approximate']),('кг',1,True))
        es={(e['text'],e['type']) for e in d['enhanced_entities']}
        for x in [('один','QUANTITY'),('кочан','UNIT'),('белокочанной капусты','INGREDIENT'),('около одного','QUANTITY'),('килограмма','UNIT')]:self.assertIn(x,es)
        self.assertNotIn(('белокочанная капуста','INGREDIENT'),es)

    def test_duration_boundary_repair(self):
        t='Тушите на слабом огне около сорока-сорока пяти минут до готовности.'
        d=api(t,[mention(t,'Тушите','ACTION'),mention(t,'пяти минут','DURATION')]);self.assertEqual(d['steps'][0]['duration'],'сорока-сорока пяти минут')
        self.assertIn('сорока-сорока пяти минут',[e['text'] for e in d['enhanced_entities']])
        self.assertEqual(d['entities'][1]['text'],'пяти минут')
        d=api('Добавьте 2 г соли.',[]);self.assertFalse(any(e['type']=='DURATION' for e in d['enhanced_entities']))

    def test_all_unambiguous_catalogue_variants_in_parser(self):
        # Syntax coverage only, not semantic applicability to salt.
        count=0
        for u in UNITS:
            for f in set((u.key,*u.forms,*u.aliases)):
                if key(f) in AMBIGUOUS:continue
                with self.subTest(unit=u.key,form=f):self.assert_amount('2 '+f+' соли','соли',u.key,value=2)
                count+=1
        self.assertGreater(count,900)

    def test_numeric_display_normalize_inputs(self):
        for s,kind,val,lo,hi,approx in [('0','exact',0,None,None,False),('500','exact',500,None,None,False),('1,5','exact',1.5,None,None,False),('≈1','exact',1,None,None,True),('~1','exact',1,None,None,True),('25–30','range',None,25,30,False),('≈2–3','range',None,2,3,True),('0,0000001','exact',1e-7,None,None,False),('по вкусу','qualitative',None,None,None,False)]:
            with self.subTest(s=s):
                n=normalize_amount(s);self.assertEqual((n['kind'],n.get('value'),n.get('min'),n.get('max'),n.get('approximate',False)),(kind,val,lo,hi,approx))

    def test_previous_critical_examples(self):
        for t,n,u,v in [('1,5 г соли','соли','г',1.5),('1 ст.л. соли','соли','ст. л.',1),('две столовые ложки масла','масла','ст. л.',2),('200 миллилитров воды','воды','мл',200),('2 яйца','яйца','шт.',2),('щепотка соли','соли','щепотка',1),('½ ч. л. перца','перца','ч. л.',.5),('1 кг 200 г муки','муки','г',1200),('3 пакетика по 10 г дрожжей','дрожжей','пакетик',3)]:
            with self.subTest(t=t):self.assert_amount(t,n,u,value=v)

    def test_capitalized_list_entries_after_abbreviation(self):
        for t,n,u in [('2 ст. л. Масло растительное','Масло растительное','ст. л.'),('2 ч.л. Соль','Соль','ч. л.'),('2 зуб. Чеснок','Чеснок','зубчик')]:
            with self.subTest(t=t):self.assert_amount(t,n,u,value=2)
        rows=explicit_list('Ингредиенты:\n2 ст. л. Масло растительное\n100 г Мука')
        self.assertEqual([r['unit'] for r in rows],['ст. л.','г'])
        t='Добавьте 200 г. Мука готова.';d=api(t,[mention(t,'Мука','INGREDIENT')]);self.assertIsNone(d['recipe_items'][0]['amount'])

    def test_qualitative_food_name_overlaps_unit_dictionary(self):
        for food in ['Листья салата','Лист лавровый','Ягода','Кубик бульонный']:
            with self.subTest(food=food):
                r=parse_segment('по вкусу '+food,False)
                self.assertEqual((r['name'],r['unit'],r['normalized_amount']['kind']),(food,None,'qualitative'))
                r=parse_segment(food,True);self.assertEqual((r['name'],r['amount'],r['unit']),(food,None,None))
        r=parse_segment('несколько щепоток соли',False);self.assertEqual(r['unit'],'щепотка')

    def test_no_morphology_on_frozen_entities(self):
        t='Понадобится 500 г мясного фарша.'
        e=mention(t,'мясного фарша','INGREDIENT');d=api(t,[e])
        self.assertEqual(d['entities'],[e]);self.assertEqual(d['ingredients'][0]['name'],'мясного фарша')
        self.assertEqual(key(d['recipe_items'][0]['display_name']),'мясной фарш')

if __name__=='__main__':unittest.main()
