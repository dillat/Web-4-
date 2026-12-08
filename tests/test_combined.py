import unittest
from unittest.mock import patch
from nlp.enhanced.combined import Combined, LineSafe
from nlp.validation import validate
from nlp.tokenizer import tokenize

class FakeLexicon:
    def __init__(self,names): pass
    def matches(self,tokens):
        for t in tokens:
            if t['text']=='муки': yield t['start'],t['end']

class FakeActions:
    def verbal(self,word): return {'влить'} if word=='влейте' else set()
    def matches(self,text,tokens):
        for t in tokens:
            if t['text']=='Влейте': yield t['start'],t['end'],'action_morphology'

class Tests(unittest.TestCase):
    def test_combination(self):
        with patch('nlp.enhanced.combined.MorphLexicon',FakeLexicon), patch('nlp.enhanced.combined.ActionLexicon',FakeActions):
            m=Combined([{'ingredients':[{'name':'Мука пшеничная'}],'recipe_text':'Влейте'}])
            r=validate(m.predict('Влейте четверть стакана муки.'))
            self.assertEqual([(e['text'],e['type']) for e in r['entities']],[('Влейте','ACTION'),('четверть','QUANTITY'),('стакана','UNIT'),('муки','INGREDIENT')])
            self.assertEqual(m.support,{'влить':1})
    def test_line(self):
        class Lex:
            def matches(self,tokens): yield 0, len('мука\nпшеничная')
        text='мука\nпшеничная'
        self.assertEqual(list(LineSafe(Lex(),text).matches(tokenize(text))),[])
