import unittest,tempfile
from pathlib import Path
from nlp.enhanced.refined import repair
from nlp.validation import validate
from scripts.generate_enhanced import generate

def row(text,items=()):
    return validate(dict(text=text,entities=[dict(start=text.index(w),end=text.index(w)+len(w),text=w,type=k,rule='old') for w,k in items]))
class RefinedTests(unittest.TestCase):
    def test_hyphen(self):
        r=repair(row('Какао-порошок', [('Какао','INGREDIENT')]),{'какао-порошок'})
        self.assertEqual([(e['text'],e['type']) for e in r['entities']],[('Какао-порошок','INGREDIENT')])
    def test_unknown(self):
        self.assertEqual(repair(row('лук-неизвестный'),{'лук-порей'})['entities'],[])
    def test_grater(self):
        r=repair(row('На мелкой тёрке трём сыр',[('трём','QUANTITY'),('сыр','INGREDIENT')]),set())
        self.assertEqual(r['entities'][0]['type'],'ACTION')
    def test_number(self):
        r=row('Добавить к трём яйцам',[('трём','QUANTITY')]); self.assertEqual(repair(r,set()),r)
    def test_cut(self):
        self.assertEqual(repair(row('Нарезать морковь соломкой',[('соломкой','INGREDIENT')]),set())['entities'],[])
    def test_food(self):
        r=row('Подать с соломкой',[('соломкой','INGREDIENT')]); self.assertEqual(repair(r,set()),r)
    def test_dataset(self):
        class Model:
            def predict(self,text): return row(text)
        train=[dict(id=1,recipe_text='Смешать',ingredients=[dict(name='Соль',raw='')])]
        old=[dict(recipe_id=1,kind=k,label_source='weak',**row(t)) for k,t in [('instructions','Смешать'),('ingredient_list','Соль')]]
        with tempfile.TemporaryDirectory() as d:
            result=generate(train,old,Model(),Path(d)/'new.jsonl'); self.assertEqual(result['examples'],2); self.assertEqual(result['changed_tokens'],0)
            old[0]['text']='wrong'
            with self.assertRaises(ValueError): generate(train,old,Model(),Path(d)/'bad.jsonl')
