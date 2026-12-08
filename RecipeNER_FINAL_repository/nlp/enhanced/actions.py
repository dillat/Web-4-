"""EXP-007B: conservative culinary verb candidates; no global monkey patch."""
from functools import lru_cache
from ..lexicons import ACTION, key
from ..tokenizer import tokenize

# Domain prior; activated only by observed verbal forms in train instructions.
LEMMA_GROUPS = {
    'preparation': 'подготовить подготавливать мыть помыть промыть промывать очистить очищать чистить почистить просеять просеивать замочить замачивать разморозить размораживать обсушить обсушивать',
    'cutting': 'резать нарезать нарезывать разрезать разрезывать порезать рубить порубить измельчить измельчать натереть натирать тереть нашинковать шинковать толочь растолочь размять разминать',
    'mixing': 'добавить добавлять смешать смешивать перемешать перемешивать мешать помешивать соединить соединять взбить взбивать замесить замешивать вымесить вымешивать развести разводить растворить растворять',
    'transfer': 'положить класть выложить выкладывать переложить перекладывать налить наливать залить заливать влить вливать вылить выливать перелить переливать всыпать всыпывать пересыпать засыпать поставить ставить снять снимать убрать убирать вынуть вынимать достать доставать отправить отправлять',
    'shaping': 'раскатать раскатывать сформировать формировать свернуть сворачивать завернуть заворачивать перевернуть переворачивать разделить разделять распределить распределять накрыть накрывать разровнять разравнивать',
    'heating': 'выпекать испечь печь запекать запечь жарить пожарить обжарить обжаривать варить сварить отварить отваривать тушить потушить кипятить вскипятить довести доводить разогреть разогревать нагреть нагревать растопить растапливать',
    'finishing': 'оставить оставлять охладить охлаждать остудить остужать посолить солить поперчить перчить смазать смазывать посыпать посыпать украсить украшать подавать подать сервировать полить поливать',
    'general': 'сделать делать приготовить готовить',
}
LEMMAS = frozenset(key(w) for group in LEMMA_GROUPS.values() for w in group.split())
PREPOSITIONS = frozenset('в во на из с со к ко от до для без под над перед за о об по при через у около'.split())
AMBIGUOUS = frozenset('печь три соли мой моем мою мыла мыло ставлю'.split())

class ActionLexicon:
    def __init__(self, analyzer=None, active=None):
        if analyzer is None:
            import pymorphy3
            analyzer = pymorphy3.MorphAnalyzer()
        self.active = LEMMAS if active is None else frozenset(active)
        self.parse = lru_cache(maxsize=50000)(analyzer.parse)

    def verbal(self, word):
        return {key(p.normal_form) for p in self.parse(word.lower()) if p.tag.POS in {'VERB','INFN','GRND'}} & self.active

    def matches(self, text, tokens):
        # Retain all v1 action candidates for a controlled additive experiment.
        yield from ((m.start(),m.end(),'action_lexicon') for m in ACTION.finditer(text))
        for i,t in enumerate(tokens):
            w=t['text']; k=key(w)
            if not w.isalpha(): continue
            parses=self.parse(w.lower())
            candidates=self.verbal(w)
            if not candidates: continue
            prev=key(tokens[i-1]['text']) if i else ''
            nxt=key(tokens[i+1]['text']) if i+1<len(tokens) else ''
            nominal=any(p.tag.POS in {'NOUN','ADJF','NUMR','NPRO'} for p in parses)
            # Reject ambiguous nominal reading after preposition, or numeral before a noun/unit.
            if nominal and prev in PREPOSITIONS: continue
            if k=='три': continue  # conservative: leave ambiguous numeral to quantity component
            if nominal and k in AMBIGUOUS:
                if k=='печь':
                    if prev and prev not in {'.','!','?',':',';','и','затем','далее','нужно','можно','будем'}: continue
                elif parses[0].tag.POS not in {'VERB','INFN','GRND'}: continue
            elif nominal and parses[0].tag.POS not in {'VERB','INFN','GRND'}: continue
            yield t['start'],t['end'],'action_morphology'
