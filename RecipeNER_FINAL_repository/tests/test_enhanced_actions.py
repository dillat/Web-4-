import unittest
from nlp.enhanced.actions import ActionLexicon
from nlp.enhanced.annotation import annotate
from nlp.annotation import annotate as original
from nlp.lexicons import Lexicon
from nlp.validation import validate

class TestActions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actions=ActionLexicon(); cls.lex=Lexicon(['яблоко','молоко','сахар'])
    def get(self,text):
        return [e['text'] for e in validate(annotate(text,self.lex,self.actions))['entities'] if e['type']=='ACTION']
    def test_imperative(self):
        self.assertEqual(self.get('Влейте молоко, разогрейте, переверните и подавайте.'),['Влейте','разогрейте','переверните','подавайте'])
    def test_narration(self):
        self.assertEqual(self.get('Выложила, выкладываем, нарежем, помешивая.'),['Выложила','выкладываем','нарежем','помешивая'])
    def test_oven(self):
        self.assertEqual(self.get('Печь пирог. Поставить в печь.'),['Печь','Поставить'])
    def test_number(self):
        self.assertEqual(self.get('Добавить три яблока.'),['Добавить'])
    def test_participle(self):
        self.assertEqual(self.get('Растопленное масло, нарезанные яблоки.'),[])
    def test_old(self):
        self.assertEqual(self.get('Добавить 200 г сахара. Выпекать 20 минут.'),['Добавить','Выпекать'])
    def test_disabled(self):
        text='Добавить 200 г сахара. Выпекать 20 минут.'
        self.assertEqual(annotate(text,self.lex),original(text,self.lex))
    def test_empty(self): self.assertEqual(self.get(''),[])
