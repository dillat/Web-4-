"""Conservative word-number grammar; spans refer to unchanged source text."""
import re
from ..quantity_parser import UNIT, NUM

# Explicit inflections avoid accepting arbitrary suffixes or ordinal numbers.
CARD = r'(?:один|одна|одно|одну|одного|одной|одному|дв[ае]|двух|двум|двумя|тр[иёе]х|три|трём|трем|тремя|четыре|четыр[её]х|четыр[её]м|пять|пяти|шесть|шести|семь|семи|восемь|восьми|девять|девяти|десять|десяти|одиннадцать|двенадцать|тринадцать|четырнадцать|пятнадцать|шестнадцать|семнадцать|восемнадцать|девятнадцать|двадцать|тридцать|сорок|пятьдесят|шестьдесят|семьдесят|восемьдесят|девяносто|сто)'
FRACTION = r'(?:половин[ауые]|четверт[ьи]|треть|трети|полтор[аы]|полутора)'
TENS = r'(?:двадцать|тридцать|сорок|пятьдесят|шестьдесят|семьдесят|восемьдесят|девяносто)'
SMALL = r'(?:один|одна|одно|одну|два|две|три|четыре|пять|шесть|семь|восемь|девять)'
WORD = rf'(?:{CARD}[ \t]+с[ \t]+половиной|{TENS}[ \t]+{SMALL}|{FRACTION}|{CARD})'
ATOM = rf'(?:{WORD}|{NUM})'
NUMBER = rf'{ATOM}(?:[ \t]*[-–—][ \t]*{ATOM})?'
# Word expressions must not begin inside a word, fraction, or numeric range.
LEFT = r'(?<![\w/\-–—])'
TIME = r'(?:секунд[уы]?|сек\.|минут[уы]?|мин\.|час(?:а|ов)?|суток|дн(?:я|ей)|день)'
EXTRA_UNIT = r'(?:столов(?:ая|ую|ой|ые|ых)[ \t]+лож(?:ка|ку|ки|ек)|чайн(?:ая|ую|ой|ые|ых)[ \t]+лож(?:ка|ку|ки|ек)|лож(?:ка|ку|ки|ек))'
MEAS = re.compile(rf'{LEFT}(?P<quantity>{NUMBER})[ \t]+(?P<unit>{EXTRA_UNIT}|{UNIT})(?!\w)', re.I)
DUR = re.compile(rf'{LEFT}{NUMBER}[ \t]+{TIME}(?!\w)|\b(?:полчаса|полминуты|полдня)\b',re.I)
BEFORE = re.compile(rf'{LEFT}({NUMBER})[ \t]+(?:(?:крупных|мелких|средних)[ \t]+)?$',re.I)

def candidates(text, ingredients):
    """Yield (start,end,type,rule,priority). Existing rules remain available."""
    for m in DUR.finditer(text):
        if any(c.isalpha() for c in m.group().split()[0]):
            yield (*m.span(),'DURATION','duration_words',0)
    for m in MEAS.finditer(text):
        # Bare spoon can be a utensil; require an immediately following ingredient.
        unit=m.group('unit').lower()
        if unit.startswith('лож') and not any(re.fullmatch(r'[ \t]+',text[m.end():a]) for a,b in ingredients if a>=m.end()):
            continue
        if m.group('quantity')[0].isalpha() or re.fullmatch(EXTRA_UNIT,unit,re.I):
            yield (*m.span('quantity'),'QUANTITY','quantity_words',2.5)
            yield (*m.span('unit'),'UNIT','quantity_words',2.5)
    for a,b in ingredients:
        m=BEFORE.search(text[:a])
        if m and m.group(1)[0].isalpha():
            # Do not treat a standalone imperative «три» as a number at clause start.
            if m.group(1).lower()=='три' and (not text[:m.start()].strip() or text[:m.start()].rstrip().endswith(('.', '!', '?', ';'))):
                continue
            yield (*m.span(1),'QUANTITY','words_before_ingredient',3)
