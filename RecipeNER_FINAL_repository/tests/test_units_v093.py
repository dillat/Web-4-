import json,unittest
from unittest.mock import patch
from nlp.units import UNITS,AMBIGUOUS,resolve_unit,match_unit,key
from nlp.normalization import normalize_amount
from nlp.recipe_items import parse_segment,explicit_list,build_recipe_items
from api.main import app
from fastapi.testclient import TestClient

class UnitsV093Tests(unittest.TestCase):
    def assert_item(self,s,name,value,unit):
        r=parse_segment(s,False);self.assertIsNotNone(r,s)
        self.assertEqual((r['name'],r['normalized_amount'].get('value'),r['unit']),(name,value,unit),s)
        return r
    def local(self,s,name,old=None):
        i=s.index(name);return build_recipe_items(s,[dict(start=i,end=i+len(name),text=name,type='INGREDIENT')],[old or dict(amount=None,unit=None)])[0]
    def test_catalogue(self):
        for u in UNITS:
            for f in set((u.key,*u.forms,*u.aliases)):
                with self.subTest(form=f,unit=u.key):
                    if key(f) in AMBIGUOUS:self.assertIsNone(resolve_unit(f));continue
                    self.assertEqual(resolve_unit(f),u);self.assertEqual(match_unit(f+' соли')[0],u)
            if u.factor is not None:self.assertIn(u.base,{'г','мл'});self.assertGreater(u.factor,0)
    def test_train_unit_forms(self):
        for s in ['г','шт','ст. л.','ч. л.','стак.','мл','зуб.','кг','пуч.','пакет.','бан.','л','щепот.','горст.','пач.','ломт.','упак.','веточ.','вилок','дол.','бут.']:
            self.assertIsNotNone(resolve_unit(s),s)
    def test_spoons(self):
        for s in ['ст. л.','ст.л.','ст.л','ст л','ст. л','ст. ложка','стол. л.','столовая ложка','столовой ложки']:
            self.assert_item('1 '+s+' соли','соли',1,'ст. л.')
        for s in ['ч.л.','ч.л','ч л','ч. ложка','чайная ложка','чайной ложки']:
            self.assert_item('1 '+s+' перца','перца',1,'ч. л.')
    def test_implicit_one(self):
        for s,n,u in [('щепотку соли','соли','щепотка'),('горсть орехов','орехов','горсть'),('горстка изюма','изюма','горстка'),('столовая ложка меда','меда','ст. л.'),('банка томатов','томатов','банка'),('веточка укропа','укропа','веточка'),('зубчик чеснока','чеснока','зубчик'),('стакан молока','молока','стакан')]:
            self.assertEqual(self.assert_item(s,n,1,u)['quantity_source'],'inferred')
    def test_countable(self):
        for s,n,v in [('два яйца','яйца',2),('три яичных желтка','яичных желтка',3),('один яичный белок','яичный белок',1),('половина лимона','лимона',.5),('две луковицы','луковицы',2)]:
            self.assertEqual(self.assert_item(s,n,v,'шт.')['unit_source'],'inferred')
        self.assertIsNone(self.assert_item('200 муки','муки',200,None)['unit_source'])
        self.assertIsNone(self.local('Добавьте яйца.','яйца')['amount'])
    def test_metric_and_partitives(self):
        for s,n,v,u in [('2 литра воды','воды',2,'л'),('200г муки','муки',200,'г'),('1,5г соли','соли',1.5,'г'),('две головки чеснока','чеснока',2,'головка'),('три веточки тимьяна','тимьяна',3,'веточка'),('пять щепоток соли','соли',5,'щепотка'),('две горсти зелени','зелени',2,'горсть'),('4 горошины перца','перца',4,'горошина')]:self.assert_item(s,n,v,u)
    def test_fractions(self):
        for s,n,v,u in [('½ ч.л. перца','перца',.5,'ч. л.'),('1½ ч. л. соли','соли',1.5,'ч. л.'),('1 ½ стакана воды','воды',1.5,'стакан'),('1 1/2 стакана воды','воды',1.5,'стакан'),('пол чайной ложки перца','перца',.5,'ч. л.'),('полстакана молока','молока',.5,'стакан'),('пол-литра воды','воды',.5,'л'),('пол-лимона','лимона',.5,'шт.'),('три четверти стакана','',.75,'стакан')]:
            if n:self.assert_item(s,n,v,u)
            else:self.assertEqual(normalize_amount('три четверти')['value'],v)
    def test_grouped_and_spelled_fractions(self):
        self.assert_item('1 000 г муки','муки',1000,'г')
        self.assert_item('1\u202f000,5 г муки','муки',1000.5,'г')
        self.assert_item('три восьмых стакана воды','воды',.375,'стакан')
        self.assert_item('две целых пять десятых стакана воды','воды',2.5,'стакан')
        self.assert_item('десяток яиц','яиц',1,'десяток')
        self.assertEqual(normalize_amount('1 2')['kind'],'unknown')
    def test_ranges(self):
        for s in ['от 100 до 200 г муки','100–200 г муки','100 до 200 г муки']:
            self.assertEqual(parse_segment(s)['normalized_amount'],dict(kind='range',min=100,max=200))
        self.assertEqual(normalize_amount('две-три'),dict(kind='range',min=2,max=3))
    def test_local_decimal_and_abbreviation(self):
        for s,n,v,u in [('Добавьте 1,5 г соли.','соли',1.5,'г'),('Добавьте 1.5 г соли.','соли',1.5,'г'),('Добавьте 1 ст. л. соли.','соли',1,'ст. л.'),('Добавьте ½ ч.л. перца.','перца',.5,'ч. л.'),('Добавьте щепотку соли.','соли',1,'щепотка')]:
            r=self.local(s,n);self.assertEqual((r['normalized_amount']['value'],r['unit']),(v,u),s)
    def test_no_truncation(self):
        for s,n in [('Добавьте 1/0 г соли.','соли'),('Добавьте 1 л 200 г соли.','соли'),('Добавьте -2 г соли.','соли'),('Добавьте 5–2 г соли.','соли'),('200 г. Мука','Мука'),('200 г\nМука','Мука')]:
            self.assertIsNone(self.local(s,n)['amount'],s)
    def test_compound(self):
        for s,n,v,u in [('1 кг 200 г муки','муки',1200,'г'),('1 л 250 мл воды','воды',1250,'мл'),('1 г 250 мг соли','соли',1.25,'г')]:
            r=self.assert_item(s,n,v,u);self.assertEqual(r['quantity_source'],'derived');self.assertEqual(len(r['components']),2)
        for s in ['1 л 200 г муки','2 г 1 кг муки','1 кг 2–3 г муки']:self.assertIsNone(parse_segment(s,False))
    def test_packaging(self):
        for s,n,v,u,size,total in [('2 банки по 400 г томатов','томатов',2,'банка',400,800),('2 пачки масла по 180 г','масла',2,'пачка',180,360),('3 пакетика по 10 г дрожжей','дрожжей',3,'пакетик',10,30)]:
            r=self.assert_item(s,n,v,u);self.assertEqual(r['package_size']['normalized_amount']['value'],size);self.assertEqual(r['package_total']['normalized_amount']['value'],total)
    def test_modifiers(self):
        for s in ['2 ст. л. с горкой муки','2 ст. л. муки с горкой']:
            self.assertEqual(self.assert_item(s,'муки',2,'ст. л.')['modifier'],'с горкой')
        self.assertEqual(parse_segment('неполный стакан муки')['normalized_amount']['kind'],'qualitative')
        self.assertEqual(parse_segment('не более 200 г муки')['normalized_amount']['kind'],'unknown')
    def test_postfix(self):
        for s in ['Мука — 200 г','Мука 200 г','Мука (200 г)','Мука: 200 г','Мука, 200 г']:
            self.assert_item(s,'Мука',200,'г')
        self.assertEqual(self.local('Мука (200 г)','Мука')['normalized_amount']['value'],200)
    def test_distributed(self):
        r=explicit_list('Ингредиенты:\nпо 2 г соли и перца\n1 яйцо');self.assertEqual([(x['name'],x['normalized_amount']['value']) for x in r],[('соли',2),('перца',2),('яйцо',1)])
    def test_alternatives_and_qualitative(self):
        r=explicit_list('Понадобятся 100 г орехов или изюма, два яйца и соль по вкусу.');self.assertEqual(r[0]['alternatives'],['орехов','изюма']);self.assertEqual(r[2]['normalized_amount']['kind'],'qualitative')
        self.assertEqual(parse_segment('соль по вкусу и желанию')['normalized_amount']['kind'],'qualitative')
    def test_ambiguous_units(self):
        self.assert_item('2 кружки молока','молока',2,'кружка')
        self.assert_item('2 кружка лимона','лимона',2,'кружок')
        self.assertIsNone(resolve_unit('кружки'))
    def test_unknowns(self):
        for s in ['1/0 г соли','-2 г соли','1 л 200 г соли','5–2 г соли','200гмуки','2 кружки непонятного продукта']:self.assertIsNone(parse_segment(s,False),s)
    def test_no_duplicate_sum(self):
        s='200 г муки. 50 г муки.';es=[dict(start=m.start(),end=m.end(),text='муки',type='INGREDIENT') for m in __import__('re').finditer('муки',s)]
        rows=build_recipe_items(s,es,[dict(amount=None,unit=None)]*2);self.assertEqual([x['normalized_amount']['value'] for x in rows],[200,50])
    def test_diagnostic_fixture(self):
        from pathlib import Path
        cases=json.loads((Path(__file__).parent/'fixtures'/'quantity_diagnostics_v093.json').read_text(encoding='utf8'))
        for c in cases:
            with self.subTest(id=c['id'],text=c['text']):
                r=parse_segment(c['text'],False);expected=c['expected']
                if expected is None:self.assertIsNone(r);continue
                self.assertIsNotNone(r);got=dict(name=r['name'],unit=r['unit'],**r['normalized_amount'])
                self.assertEqual({k:got.get(k) for k in expected},expected)
    def test_api_contract(self):
        with patch('api.main.registry.get',return_value=lambda t:[]):
            r=TestClient(app).post('/extract',json={'text':'Ингредиенты:\nдва яйца\n2 банки по 400 г томатов\nщепотка соли','model':'crf_enhanced'})
        self.assertEqual(r.status_code,200);data=r.json();self.assertEqual(data['entities'],[]);self.assertEqual(data['ingredients'],[])
        self.assertEqual(data['recipe_items'][0]['unit_source'],'inferred');self.assertEqual(data['recipe_items'][1]['package_total']['normalized_amount']['value'],800);self.assertEqual(data['recipe_items'][2]['quantity_source'],'inferred')
