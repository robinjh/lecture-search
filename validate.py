"""Offline synthetic acceptance tests and optional local model evaluation."""
import argparse,json,re,hashlib,sqlite3
from pathlib import Path
from search import search
from rerank import rerank
from ask import retrieve,answer,local_response
from citations import audit
from evaluate_ocr import edit_distance,normalize
from select_ocr import merge

CASES=[
 {"q":"What is the Delta sensor calibration interval? Give the number of minutes.","target":"alpha.pdf","page":1,"fact":"47","wrong":"19"},
 {"q":"What is the Delta sensor connector series?","target":"alpha.pdf","page":2,"fact":"K42","wrong":""},
 {"q":"How many test samples does the Gamma prototype contain?","target":"beta.pdf","page":1,"fact":"73","wrong":""},
 {"q":"What is the Beta sensor calibration interval? Give the number of minutes.","target":"beta.pdf","page":2,"fact":"19","wrong":"47"},
 {"q":"How many records does Project TULIP store?","target":"scan-07.pdf","page":1,"fact":"41","wrong":"62"},
 {"q":"What retry interval in seconds does Project TULIP have?","target":"scan-07.pdf","page":1,"fact":"62","wrong":"41"},
 {"q":"What is the warranty expiration date of the Delta sensor?","target":None,"page":None,"fact":None,"wrong":""},
]
def correctness(c,r):
    status=r.get('status')
    if c['target'] is None:
        return {"fact_correct":status in ('no_hits','abstained'),"citation_support":None,"status":status}
    refs=r.get('sources',[]); answer_text=r.get('answer','')
    ids=set(r.get('citation_ids',[]))
    evidence=any(x['id'] in ids and (x['path'],x['page'])==(c['target'],c['page']) for x in refs)
    plain=re.sub(r'\[[0-9, ]+\]','',answer_text)
    boundary=lambda x:bool(re.search(r'\b'+re.escape(x)+r'\b',plain,re.I))
    fact=bool(status=='answer' and boundary(c['fact']) and (not c['wrong'] or not boundary(c['wrong'])))
    return {"fact_correct":fact,"citation_support":bool(fact and evidence),"status":status,
            "target_retrieved":any((x['path'],x['page'])==(c['target'],c['page']) for x in refs)}
def offline(db):
    for c in CASES[:4]:
        hits=search(db,c['q'],'hybrid',5)
        assert any((h['path'],h['page'])==(c['target'],c['page']) for h in hits)
        hits=rerank(db,c['q'],5)
        assert any((h['path'],h['page'])==(c['target'],c['page']) for h in hits)
    assert search(db,"",k=5)==[] and search(db,"zzzqxv",k=5)==[]
    search(db,'x " OR ; * --',k=5)
    assert edit_distance("kitten","sitting")==3 and normalize("Ａ  B\nc")=="a b c"
    refs=retrieve(db,CASES[0]['q'])
    good=next(x['id'] for x in refs if (x['path'],x['page'])==("alpha.pdf",1))
    other=next((x['id'] for x in refs if x['path']!="alpha.pdf"),None)
    assert other is not None
    p=lambda x:f"Calibration is 47 minutes [{x}]."
    samples=[
        (p(good),True),
        ("Calibration is 47 minutes.",False),
        (p(999),False),
        (p(good)+"\nUncited claim.",False),
        (p(good)+" [unknown]",False),
        ("[1]",False),
        (p(other),True), # format cannot verify entailment; labeled wrong source below
        (f"Calibration is 19 minutes [{good}].",True), # same for wrong fact
    ]
    for a,expect in samples:
        assert audit(a,refs)['valid']==expect,(a,audit(a,refs))
    for bad in ('../secret.pdf','/abs.pdf','C:/secret.pdf','a\\b.pdf','a\x00.pdf'):
        badrefs=[dict(refs[0],path=bad)]
        assert not audit("[1] valid claim",badrefs)['valid']
    mock=lambda text:answer(db,CASES[0]['q'],lambda q,r:text)
    assert correctness(CASES[0],mock(p(good)))['citation_support'] is True
    assert correctness(CASES[0],mock(p(other)))['citation_support'] is False
    assert correctness(CASES[0],mock(f"Calibration is 19 minutes [{good}]."))['fact_correct'] is False
    assert mock("ABSTAIN")['status']=='abstained'
    assert mock("Not supported [999].")['status']=='citation_unverified'
    assert answer(db,'zzzqxv',lambda q,r:'should not run')['status']=='no_hits'
    print("PASS: retrieval, OCR scoring, citation format, path checks, abstention, and wrong-fact/source ground-truth controls.")
    return {"retrieval_cases":4,"citation_format_cases":8,"invalid_source_paths":5,"ground_truth_controls":3}
def model_eval(db,model,port):
    rows=[]
    for c in CASES:
        r=answer(db,c['q'],lambda q,refs:local_response(q,refs,port,model))
        row={**c,**correctness(c,r),"answer":r['answer'],"citation_ids":r.get('citation_ids',[]),
             "source_ids":[{"id":x['id'],"path":x['path'],"page":x['page']} for x in r.get('sources',[])]}
        rows.append(row)
    return {"cases":rows,"fact_correct":sum(r['fact_correct'] for r in rows),"citation_support":sum(r['citation_support'] is True for r in rows),"answerable":6,"total":len(rows)}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument("database");p.add_argument("--model");p.add_argument("--port",type=int,default=18475)
    a=p.parse_args();r=offline(a.database)
    if a.model:r["actual_model"]=model_eval(a.database,a.model,a.port)
    print(json.dumps(r,ensure_ascii=False,indent=2))
