import unittest
from nlp.enhanced import MorphLexicon,annotate
from nlp.validation import validate

class TestEnhanced(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lex=MorphLexicon(['Мука пшеничная','Яйцо куриное','Масло сливочное','Разрыхлитель теста','Сироп кленовый','Сок лимона'])
    def check(self,text,expected):
        r=validate(annotate(text,self.lex))
        self.assertEqual([e['text'] for e in r['entities'] if e['type']=='INGREDIENT'],expected)
    def test_heads(self): self.check('муку, яйцами, разрыхлитель, сиропом',['муку','яйцами','разрыхлитель','сиропом'])
    def test_order(self): self.check('пшеничной муки и сливочным маслом',['пшеничной муки','сливочным маслом'])
    def test_original_order(self): self.check('муки пшеничной',['муки пшеничной'])
    def test_no_modifier_alias(self): self.check('лимона',[])
    def test_line(self): self.check('сливочное\nмасло',['масло'])
    def test_ambiguity(self): self.check('теста',['теста'])
    def test_quantity(self):
        r=validate(annotate('Добавить 200 г муки.',self.lex))
        self.assertEqual([e['type'] for e in r['entities']],['ACTION','QUANTITY','UNIT','INGREDIENT'])
    def test_empty(self): self.check('',[])
