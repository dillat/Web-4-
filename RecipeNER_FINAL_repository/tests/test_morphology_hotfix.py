"""Regression for ambiguous noun readings before a true ingredient head."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from nlp.ingredient_names import nominative


def reading(pos, source, target, gender='masc', case='gent', score=.9):
    tag = SimpleNamespace(POS=pos, case=case, number='sing', gender=gender)
    result = SimpleNamespace(word=target, tag=SimpleNamespace(gender=gender))
    return SimpleNamespace(word=source, tag=tag, score=score,
                           inflect=lambda grams: result)


class MorphologyHotfix(unittest.TestCase):
    def test_ambiguous_adjectives_before_head(self):
        # Deliberately allow the noun reading to outrank the adjective.
        # The complete phrase, not isolated token scores, must select the head.
        readings = {
            'красного': [reading('NOUN','красного','красный'),
                         reading('ADJF','красного','красный',score=.1)],
            'винного': [reading('NOUN','винного','винный'),
                        reading('ADJF','винного','винный',score=.1)],
            'уксуса': [reading('NOUN','уксуса','уксус')],
            'пшеничной': [reading('ADJF','пшеничной','пшеничная','femn')],
            'муки': [reading('NOUN','муки','мука','femn')],
            'высшего': [reading('ADJF','высшего','высший')],
            'сорта': [reading('NOUN','сорта','сорт')],
            'маслом': [reading('NOUN','маслом','масло','neut','ablt')],
            'сливочным': [reading('ADJF','сливочным','сливочное','neut','ablt')],
        }
        nominative.cache_clear()
        try:
            with patch('nlp.ingredient_names.morph', return_value=SimpleNamespace(parse=readings.__getitem__)):
                for original, expected in [
                    ('красного винного уксуса','красный винный уксус'),
                    ('пшеничной муки высшего сорта','пшеничная мука высшего сорта'),
                    ('маслом сливочным','масло сливочное'),
                ]:
                    with self.subTest(original=original):
                        self.assertEqual(nominative(original), expected)
        finally:
            nominative.cache_clear()
