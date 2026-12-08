import unittest
from nlp.annotation import annotate
from nlp.lexicons import Lexicon
from nlp.quantity_parser import parse_number
class Tests(unittest.TestCase):
    def test_example(self):
        r=annotate('Добавить 200 г пшеничной муки и перемешать. Выпекать 20 минут при 180 градусах.',Lexicon(['пшеничная мука']))
        self.assertEqual([(e['text'],e['type']) for e in r['entities']],[('Добавить','ACTION'),('200','QUANTITY'),('г','UNIT'),('пшеничной муки','INGREDIENT'),('перемешать','ACTION'),('Выпекать','ACTION'),('20 минут','DURATION')])
    def test_offsets(self):
        r=annotate('Соль по вкусу. 1/2 ч. л. масла',Lexicon(['масло']))
        for e in r['entities']: self.assertEqual(r['text'][e['start']:e['end']],e['text'])
        self.assertEqual(len(r['tokens']),len(r['tags']))
    def test_empty(self): self.assertEqual(annotate('',Lexicon([]))['tags'],[])
    def test_fraction(self): self.assertEqual(str(parse_number('1 1/2')),'3/2')
if __name__=='__main__': unittest.main()
