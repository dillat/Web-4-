import re
from fractions import Fraction
NUM=r'(?:\d+\s+\d+\s*/\s*\d+|\d+\s*/\s*\d+|\d+(?:[.,]\d+)?)'
QUANTITY=rf'{NUM}(?:\s*[-–—]\s*{NUM})?'
UNIT=r'(?:ст\s*\.\s*л\.|ч\s*\.\s*л\.|грамм(?:а|ов)?|килограмм(?:а|ов)?|мл|кг|г|л|шт\.?|штук[аи]?|стакан(?:а|ов)?|стак\.|зубчик(?:а|ов)?|зуб\.|щепотк[аиу]|пуч(?:ок|ка|ков|\.)|горст[ьи]|ломтик(?:а|ов)?|бан(?:ка|ки|ок|\.)|пач(?:ка|ки|ек|\.)|упак\.|веточ\.|дол\.|бут\.)'
DURATION=rf'(?<!\w){QUANTITY}\s*(?:секунд[уы]?|сек\.|минут[уы]?|мин\.|час(?:а|ов)?|суток|дн(?:я|ей)|день)(?!\w)|\bночь\b'
MEASURE=re.compile(rf'(?<![\w/])(?P<quantity>{QUANTITY})\s*(?P<unit>{UNIT})(?!\w)',re.I)
QUALITATIVE=re.compile(r'\bпо (?:вкусу|желанию|необходимости)\b',re.I)
def parse_number(value):
    return sum((Fraction(x) for x in re.sub(r'\s*/\s*','/',value).replace(',','.').split()),Fraction(0))
