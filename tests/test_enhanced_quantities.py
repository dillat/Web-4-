import unittest
from nlp.enhanced.annotation import annotate
from nlp.annotation import annotate as original
from nlp.lexicons import Lexicon
from nlp.validation import validate

class QuantitiesTests(unittest.TestCase):
    def setUp(self): self.lex=Lexicon(['молоко','сахар','яблоко','морковь','тесто'])
    def spans(self,text):
        r=validate(annotate(text,self.lex,quantities=True))
        return [(e['text'],e['type']) for e in r['entities'] if e['type'] in ('QUANTITY','UNIT','DURATION')]
    def test_fraction(self): self.assertEqual(self.spans('четверти стакана теста'),[('четверти','QUANTITY'),('стакана','UNIT')])
    def test_range(self): self.assertEqual(self.spans('Жарить две-три минуты. Затем одну-две минуты.'),[('две-три минуты','DURATION'),('одну-две минуты','DURATION')])
    def test_mixed(self): self.assertEqual(self.spans('две с половиной ложки сахара'),[('две с половиной','QUANTITY'),('ложки','UNIT')])
    def test_half_hour(self): self.assertEqual(self.spans('Оставить на полчаса.'),[('полчаса','DURATION')])
    def test_cardinal(self): self.assertEqual(self.spans('Добавить три яблока.'),[('три','QUANTITY')])
    def test_negative(self): self.assertEqual(self.spans('На четыре порции. При 180 градусах. Разделить на три части. Диаметр 20 см. Три морковь.'),[])
    def test_legacy(self): self.assertEqual(self.spans('200 г сахара. Выпекать 20 минут.'),[('200','QUANTITY'),('г','UNIT'),('20 минут','DURATION')])
    def test_disabled(self):
        text='Добавить 200 г сахара.'
        self.assertEqual(annotate(text,self.lex),original(text,self.lex))
    def test_empty(self): self.assertEqual(self.spans(''),[])
    def test_approx(self): self.assertEqual(self.spans('Около пяти минут.'),[('пяти минут','DURATION')])
