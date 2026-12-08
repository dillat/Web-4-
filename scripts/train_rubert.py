from nlp.reference import load_reference, digest as reference_digest
import argparse,json,time,random,hashlib,platform,sys
from pathlib import Path
from nlp.rubert import LABELS,encode,predict
from nlp.validation import validate
from nlp.metrics import evaluate
from scripts.evaluate_baseline import read

def digest(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(); p.add_argument('train'); p.add_argument('dev'); p.add_argument('--output',required=True); p.add_argument('--epochs',type=float,default=3); p.add_argument('--batch-size',type=int,default=16); p.add_argument('--max-length',type=int,default=256); p.add_argument('--limit',type=int); p.add_argument('--allow-partial',action='store_true')
    p.add_argument('--resume-from-checkpoint', default=None)
    a=p.parse_args()
    import torch,transformers,accelerate
    from transformers import AutoTokenizer,AutoModelForTokenClassification,Trainer,TrainingArguments,DataCollatorForTokenClassification,set_seed
    train=read(a.train); dev=load_reference(a.dev,'dev',a.allow_partial)
    if not train or not dev or any(r.get('label_source')!='weak' for r in train): raise ValueError('Invalid dataset provenance')
    if not a.allow_partial and len(dev)!=200: raise ValueError('Expected 200 development texts')
    if {r['recipe_id'] for r in train}&{r['recipe_id'] for r in dev}: raise ValueError('Recipe leakage')
    if a.limit is not None: train=random.Random(42).sample(train,min(a.limit,len(train)))
    set_seed(42); name='cointegrated/rubert-tiny2'; tok=AutoTokenizer.from_pretrained(name,use_fast=True)
    model=AutoModelForTokenClassification.from_pretrained(name,num_labels=len(LABELS),id2label=dict(enumerate(LABELS)),label2id={v:i for i,v in enumerate(LABELS)})
    rows=[]
    for r in train:
        r=validate(r)
        for enc,_,labels in encode([t['text'] for t in r['tokens']],tok,r['tags'],a.max_length): rows.append(dict(enc,labels=labels))
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    args=TrainingArguments(output_dir=str(out/'checkpoints'),num_train_epochs=a.epochs,per_device_train_batch_size=a.batch_size,learning_rate=3e-5,weight_decay=.01,seed=42,report_to='none',save_strategy='epoch',save_total_limit=2,logging_steps=50)
    trainer=Trainer(model=model,args=args,train_dataset=rows,data_collator=DataCollatorForTokenClassification(tok))
    t=time.perf_counter(); trainer.train(resume_from_checkpoint=a.resume_from_checkpoint); training=time.perf_counter()-t
    trainer.save_model(str(out/'model')); tok.save_pretrained(out/'model')
    t=time.perf_counter(); pred=[dict(recipe_id=r['recipe_id'],kind=r['kind'],text=r['text'],entities=predict(model,tok,r['text'],a.max_length)) for r in dev]; inference=time.perf_counter()-t
    result=evaluate(dev,pred); result.update(training_seconds=training,inference_seconds=inference,train_examples=len(train),chunks=len(rows),partial=a.allow_partial or a.limit is not None,parameters=vars(a),seed=42,base_model=name,revision=getattr(model.config,'_commit_hash',None),versions=dict(torch=torch.__version__,transformers=transformers.__version__,python=sys.version),platform=platform.platform(),train_sha256=digest(a.train),dev_sha256=digest(a.dev),history=trainer.state.log_history)
    result['training_arguments']=args.to_dict()
    result['labels']=dict(enumerate(LABELS))
    result['versions']['accelerate']=accelerate.__version__
    (out/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); (out/'predictions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in pred),encoding='utf-8')
if __name__=='__main__': main()
