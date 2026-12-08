import json, logging
from threading import RLock
from importlib.util import find_spec
from . import config
from .errors import ServiceError
from nlp.annotation import annotate
from nlp.lexicons import Lexicon

class Registry:
    def __init__(self): self.cache={}; self.lock=RLock()
    def status(self):
        status = {'stub':True,'baseline':config.TRAIN.is_file(),'crf':config.CRF.is_file() and all(find_spec(x) is not None for x in ('joblib','sklearn_crfsuite')),'rubert':(config.RUBERT/'config.json').is_file() and any((config.RUBERT/x).is_file() for x in ('model.safetensors','pytorch_model.bin')) and all(find_spec(x) is not None for x in ('torch','transformers'))}
        status['baseline_enhanced']=config.TRAIN.is_file() and all(find_spec(x) is not None for x in ('pymorphy3','pymorphy3_dicts_ru'))
        status['crf_enhanced']=config.CRF_ENHANCED.is_file() and all(find_spec(x) is not None for x in ('joblib','sklearn_crfsuite'))
        path=config.RUBERT_ENHANCED
        status['rubert_enhanced']=(path/'config.json').is_file() and any((path/x).is_file() for x in ('model.safetensors','pytorch_model.bin')) and all(find_spec(x) is not None for x in ('torch','transformers'))
        return status
    def get(self,name):
        with self.lock:
            if name in self.cache: return self.cache[name]
            if not self.status().get(name):
                raise ServiceError('model_unavailable',f'Модель {name} недоступна',503)
            try:
                if name=='stub':
                    # Explicit development stub, not an evaluated model.
                    fn=lambda text: []
                elif name=='baseline':
                    with config.TRAIN.open(encoding='utf-8') as f:
                        lex=Lexicon(i['name'] for line in f if line.strip() for i in json.loads(line)['ingredients'])
                    fn=lambda text: annotate(text,lex)['entities']
                elif name=='baseline_enhanced':
                    from nlp.enhanced.refined import Refined
                    with config.TRAIN.open(encoding='utf-8') as f:
                        model=Refined([json.loads(line) for line in f if line.strip()])
                    fn=lambda text: model.predict(text)['entities']
                elif name in ('crf','crf_enhanced'):
                    import joblib
                    from nlp.crf import predict
                    model=joblib.load(config.CRF_ENHANCED if name=='crf_enhanced' else config.CRF)
                    fn=lambda text: predict(model,text,with_scores=True)
                elif name in ('rubert','rubert_enhanced'):
                    from transformers import AutoTokenizer,AutoModelForTokenClassification
                    from nlp.rubert import predict
                    path=config.RUBERT_ENHANCED if name=='rubert_enhanced' else config.RUBERT
                    tok=AutoTokenizer.from_pretrained(path,local_files_only=True,use_fast=True)
                    model=AutoModelForTokenClassification.from_pretrained(path,local_files_only=True)
                    fn=lambda text: predict(model,tok,text,with_scores=True)
                def safe(text):
                    with self.lock:
                        try: return fn(text)
                        except Exception:
                            logging.getLogger(__name__).exception("Inference failed: %s",name)
                            raise ServiceError("inference_failed","Ошибка обработки текста",500) from None
                self.cache[name]=safe; return safe
            except Exception:
                logging.getLogger(__name__).exception('Model loading failed: %s',name)
                raise ServiceError('model_unavailable',f'Модель {name} недоступна',503) from None
registry=Registry()
