"""Strict, bounded quantity normalization; does not alter NER spans."""
import re
from fractions import Fraction
from .quantity_parser import NUM, parse_number

WORDS={}
for value,forms in enumerate(('ноль нуль','один одна одно одну одного одной одному','два две двух двум двумя','три трех трем тремя','четыре четырех четырем','пять пяти','шесть шести','семь семи','восемь восьми','девять девяти','десять десяти','одиннадцать','двенадцать','тринадцать','четырнадцать','пятнадцать','шестнадцать','семнадцать','восемнадцать','девятнадцать')):
    WORDS.update(dict.fromkeys(forms.split(),value))
WORDS.update(zip('двадцать тридцать сорок пятьдесят шестьдесят семьдесят восемьдесят девяносто сто'.split(),range(20,101,10)))
FRACTIONS={w:v for forms,v in [('половина половину половины половине',Fraction(1,2)),('четверть четверти',Fraction(1,4)),('треть трети',Fraction(1,3)),('полтора полторы полутора',Fraction(3,2))] for w in forms.split()}
QUAL={'по вкусу','по желанию','по необходимости','немного','несколько','щепотка','на глаз','небольшое количество'}

def atom(s):
    if re.fullmatch(NUM,s): return parse_number(s)
    if s in FRACTIONS: return FRACTIONS[s]
    if s in WORDS: return Fraction(WORDS[s])
    if s.endswith(' с половиной'):
        v=atom(s[:-len(' с половиной')])
        if v is not None and v.denominator==1: return v+Fraction(1,2)
    parts=s.split()
    if len(parts)==2:
        a,b=(WORDS.get(p,-1) for p in parts)
        if 20<=a<=90 and a%10==0 and 1<=b<=9: return Fraction(a+b)
    return None

def normalize_amount(raw):
    s=' '.join(raw.lower().replace('ё','е').split())
    if s in QUAL: return dict(kind='qualitative')
    if len(s)>200: return dict(kind='unknown')
    try:
        parts=re.split(r'\s*[-–—‑]\s*',s)
        if len(parts) not in (1,2): return dict(kind='unknown')
        values=[atom(p) for p in parts]
        if any(v is None or v<0 or v>10**12 for v in values): return dict(kind='unknown')
        if len(values)==1: return dict(kind='exact',value=float(values[0]))
        if values[0]<=values[1]: return dict(kind='range',min=float(values[0]),max=float(values[1]))
    except (ValueError,ZeroDivisionError,OverflowError): pass
    return dict(kind='unknown')

# Extended cardinal grammar, kept separate from the frozen NER rules.
for value, forms in [(100,'сто ста'),(200,'двести двухсот'),(300,'триста трехсот'),(400,'четыреста четырехсот'),(500,'пятьсот пятисот'),(600,'шестьсот шестисот'),(700,'семьсот семисот'),(800,'восемьсот восьмисот'),(900,'девятьсот девятисот'),(2,'двое двоих'),(3,'трое троих'),(4,'четверо четверых'),(20,'двадцати'),(30,'тридцати'),(40,'сорока'),(50,'пятидесяти'),(60,'шестидесяти'),(70,'семидесяти'),(80,'восьмидесяти'),(90,'девяноста')]:
    WORDS.update(dict.fromkeys(forms.split(),value))
THOUSAND={'тысяча','тысячи','тысяч','тысячу','тысяче'}
PAIR={'пара','пару','пары','парой','паре'}
QUAL.update({'чуть-чуть','малость'})
_old_atom=atom

def atom(s):
    if s in PAIR: return Fraction(2)
    v=_old_atom(s)
    if v is not None: return v
    parts=s.split()
    if not parts: return None
    if parts[-1] in ('четверти','четвертых','трети','третьих','половины') and len(parts)>1:
        n=atom(' '.join(parts[:-1])); d=4 if parts[-1].startswith('четвер') else 3 if parts[-1].startswith('трет') else 2
        if n is not None and n.denominator==1 and 0<n<=d: return n/d
    if any(p in THOUSAND for p in parts):
        indices=[i for i,p in enumerate(parts) if p in THOUSAND]
        if len(indices)!=1: return None
        i=indices[0]; a=atom(' '.join(parts[:i])) if i else Fraction(1); b=atom(' '.join(parts[i+1:])) if i+1<len(parts) else Fraction(0)
        if a is not None and b is not None and a.denominator==b.denominator==1 and 1<=a<=999 and 0<=b<1000: return a*1000+b
        return None
    if len(parts)>1 and WORDS.get(parts[0],0) in range(100,1000,100):
        tail=atom(' '.join(parts[1:]));
        if tail is not None and tail.denominator==1 and 0<tail<100: return Fraction(WORDS[parts[0]])+tail
    return None

_base_normalize=normalize_amount

def normalize_amount(raw):
    if len(raw)>200: return dict(kind='unknown')
    s=' '.join(raw.lower().replace('ё','е').split())
    m=re.fullmatch(r'(?:около|примерно|приблизительно|порядка) (.+)',s)
    out=_base_normalize(m.group(1) if m else s)
    if out['kind'] in ('exact','range') and (m or any(p in PAIR for p in s.split())): out['approximate']=True
    return out

# Application grammar v0.9.3. All values remain bounded, no guessing units.
UNICODE_FRACTIONS={'½':'1/2','⅓':'1/3','⅔':'2/3','¼':'1/4','¾':'3/4','⅕':'1/5','⅖':'2/5','⅗':'3/5','⅘':'4/5','⅙':'1/6','⅚':'5/6','⅛':'1/8','⅜':'3/8','⅝':'5/8','⅞':'7/8','⅐':'1/7','⅑':'1/9','⅒':'1/10'}
for value,forms in [(1,'одним одною одних'),(2,'двоим двоими'),(3,'троим троими'),(4,'четырьмя четверым четверыми'),(5,'пятью пятеро пятерых'),(6,'шестью шестеро шестерых'),(7,'семью семеро семерых'),(8,'восемью восьмью восьмеро'),(9,'девятью девятеро'),(10,'десятью десятеро'),(11,'одиннадцати одиннадцатью'),(12,'двенадцати двенадцатью'),(13,'тринадцати тринадцатью'),(14,'четырнадцати четырнадцатью'),(15,'пятнадцати пятнадцатью'),(16,'шестнадцати шестнадцатью'),(17,'семнадцати семнадцатью'),(18,'восемнадцати восемнадцатью'),(19,'девятнадцати девятнадцатью'),(20,'двадцатью'),(30,'тридцатью'),(50,'пятьюдесятью'),(60,'шестьюдесятью'),(70,'семьюдесятью'),(80,'восемьюдесятью'),(200,'двумстам двумястами двухстах'),(300,'тремстам тремястами трехстах'),(400,'четыремстам четырьмястами четырехстах'),(500,'пятистам пятьюстами пятистах'),(600,'шестистам шестьюстами шестистах'),(700,'семистам семьюстами семистах'),(800,'восьмистам восемьюстами восьмистах'),(900,'девятистам девятьюстами девятистах')]:
    WORDS.update(dict.fromkeys(forms.split(),value))
FRACTIONS.update({'пол':Fraction(1,2),'полу':Fraction(1,2)})
QUAL.update({'небольшим количеством','небольшого количества','небольшому количеству','небольшое количество','по мере необходимости','сколько потребуется','сколько возьмет','чуть','чуток','немножко','немножечко','достаточное количество','произвольное количество','по своему вкусу','по вкусу и желанию','без ограничения','неполный','неполная','неполное'})
_v092_normalize=normalize_amount

def normalize_amount(raw):
    if not isinstance(raw,str) or len(raw)>200:return dict(kind='unknown')
    s=' '.join(raw.casefold().replace('ё','е').split())
    if s in QUAL:return dict(kind='qualitative')
    # Keep unicode fractions adjacent to the integer as mixed fractions.
    for glyph,frac in UNICODE_FRACTIONS.items():
        s=re.sub(r'(?<=\d)'+glyph,' '+frac,s).replace(glyph,frac)
    s=s.replace('⁄','/').replace('−','-')
    s=re.sub(r'^от\s+(.+?)\s+до\s+(.+)$',r'\1–\2',s)
    s=re.sub(r'^(.+?)\s+до\s+(.+)$',r'\1–\2',s)
    s=re.sub(r'^[≈~]\s*','примерно ',s)
    # One-sided bounds are not exact amounts; scaling leaves them untouched.
    if re.match(r'^(?:до|не более|не менее|более|менее|минимум|максимум)\b',s):return dict(kind='unknown')
    return _v092_normalize(s)

# Fractions expressed with an ordinal denominator and digit-grouped numbers.
DENOMINATORS={}
for d,forms in [(2,'вторая вторую второй вторых половина половины'),(3,'треть третья третью трети третьих'),(4,'четверть четвертая четвертую четверти четвертых'),(5,'пятая пятую пятых'),(6,'шестая шестую шестых'),(7,'седьмая седьмую седьмых'),(8,'восьмая восьмую восьмых'),(9,'девятая девятую девятых'),(10,'десятая десятую десятых'),(100,'сотая сотую сотых'),(1000,'тысячная тысячную тысячных')]:
    DENOMINATORS.update(dict.fromkeys(forms.split(),d))
GROUPED=r'\d{1,3}(?:[ \t\u00a0\u202f]\d{3})+(?:[.,]\d+)?'
_before_extended_atom=atom

def atom(s):
    if re.fullmatch(GROUPED,s):return Fraction(re.sub(r'\s','',s).replace(',','.'))
    p=s.split()
    if len(p)>=2 and p[-1] in DENOMINATORS:
        d=DENOMINATORS[p[-1]]
        n=atom(' '.join(p[:-1]))
        if n is not None and n.denominator==1 and 0<=n<=d:return n/d
    for sep in (' целая ',' целых ',' целую '):
        if sep in s:
            a,b=s.split(sep,1);a,b=atom(a),atom(b)
            if a is not None and b is not None and a.denominator==1 and 0<=b<1:return a+b
            return None
    return _before_extended_atom(s)
