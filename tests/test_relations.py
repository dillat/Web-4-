import unittest
from nlp.annotation import annotate
from nlp.lexicons import Lexicon
from nlp.inference import analyze
class RelationsTests(unittest.TestCase):
    def test_example(self):
        text='Добавить 200 г муки, 50 г сахара. Выпекать 30 минут.'
        r=analyze(text,lambda t:annotate(t,Lexicon(['мука','сахар']))['entities'],'baseline')
        self.assertEqual(r['ingredients'],[dict(name='муки',amount='200',unit='г'),dict(name='сахара',amount='50',unit='г')]); self.assertEqual(r['steps'][-1]['duration'],'30 минут')
    def test_after(self):
        r=analyze('Соль по вкусу.',lambda t:annotate(t,Lexicon([]))['entities'],'baseline'); self.assertEqual(r['ingredients'][0]['amount'],'по вкусу')
