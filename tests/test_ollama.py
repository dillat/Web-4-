import unittest
from scripts.annotate_ollama import resolve
class Test(unittest.TestCase):
    def test_repeat(self):
        r=resolve({'text':'Мука и Мука'},[{'text':'Мука','type':'INGREDIENT','occurrence':2}]); self.assertEqual(r['entities'][0]['start'],7)
    def test_missing(self):
        with self.assertRaises(ValueError): resolve({'text':'Мука'},[{'text':'Соль','type':'INGREDIENT','occurrence':1}])
    def test_overlap(self):
        with self.assertRaises(ValueError): resolve({'text':'красный лук'},[{'text':'красный лук','type':'INGREDIENT','occurrence':1},{'text':'лук','type':'INGREDIENT','occurrence':1}])

    def test_unique_wrong_occurrence(self):
        r=resolve({"text":"Курицу промыть"},[{"text":"промыть","type":"ACTION","occurrence":2}]); self.assertEqual(r["entities"][0]["start"],7); self.assertEqual(len(r["occurrence_corrections"]),1)
    def test_ambiguous_wrong_occurrence(self):
        with self.assertRaises(ValueError): resolve({"text":"Мука и Мука"},[{"text":"Мука","type":"INGREDIENT","occurrence":3}])
