from .validation import validate
from .relations import structure
from time import perf_counter

def analyze(text, predictor, model):
    t=perf_counter(); entities=predictor(text)
    entities=[{k:e[k] for k in ('text','type','start','end')} | {'score':e.get('score')} for e in entities]
    entities.sort(key=lambda e:e['start']); validate(dict(text=text,entities=entities))
    ingredients,steps=structure(text,entities)
    return dict(entities=entities,ingredients=ingredients,steps=steps,metadata=dict(model=model,processing_time_ms=round((perf_counter()-t)*1000,3),entity_count=len(entities)))

def predict(text):
    from api.model_registry import registry
    return analyze(text,registry.get('crf'),'crf')
