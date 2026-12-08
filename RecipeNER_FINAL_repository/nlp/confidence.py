"""Mean predicted BIO-label probability, not calibrated span probability."""
import math

def attach_scores(entities,tokens,probabilities):
    if len(tokens)!=len(probabilities):
        raise ValueError('Probability alignment mismatch')
    for e in entities:
        values=[v for t,v in zip(tokens,probabilities) if e['start']<=t['start'] and t['end']<=e['end']]
        if not values or any(v is None or not math.isfinite(v) or not 0<=v<=1 for v in values):
            raise ValueError('Invalid token probabilities')
        e['score']=sum(values)/len(values)
