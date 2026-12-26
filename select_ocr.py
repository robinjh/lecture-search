"""Select among OCR orientation candidates using text plausibility, without labels.

This heuristic is not a confidence score. It only ranks candidate transcriptions.
Prefer the unrotated candidate unless a rotated candidate clearly improves quality.
"""
import json, re, argparse, unicodedata
from pathlib import Path
from collections import defaultdict

TOK=re.compile(r"[A-Za-z]{2,}|[가-힣]{2,}|\d{1,}")
CLEAN=re.compile(r"(?:[A-Za-z0-9]+|[가-힣0-9]+)[.,!?;:]?")
def score(row):
    if row.get('error'):return -1.0
    t=unicodedata.normalize('NFKC',str(row.get('text',''))).strip()
    if not t:return 0.0
    tokens=t.split()
    clean=[x for x in tokens if CLEAN.fullmatch(x)]
    # Reward character runs, not random isolated characters. Penalize implausible control/foreign symbols.
    words=sum(len(x) for x in clean if len(x.rstrip('.,!?;:'))>=2)
    weird=sum(1 for c in t if not(c.isspace() or c in '.,!?;:-()/%+=°' or re.fullmatch(r'[A-Za-z0-9가-힣]',c)))
    return words+0.15*sum(len(x.group()) for x in TOK.finditer(t))-2*weird

def merge(files):
    groups=defaultdict(list)
    for path in files:
        rows=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if not isinstance(rows,list):raise ValueError('OCR candidate must be a list')
        for row in rows:
            if not isinstance(row,dict) or type(row.get('page')) is not int or row.get('rotation') not in (0,90,180,270):
                raise ValueError('invalid candidate metadata')
            key=(row['path'],row['page'])
            if any(r['rotation']==row['rotation'] for r in groups[key]):
                raise ValueError('duplicate orientation')
            groups[key].append(row)
    out=[]
    for _,rows in sorted(groups.items()):
        baseline=next((r for r in rows if r['rotation']==0),None)
        if baseline is None:raise ValueError('unrotated baseline required')
        top=max(rows,key=lambda r:(score(r),-r['rotation']))
        if score(top)<=score(baseline)+max(5,0.15*max(0,score(baseline))):
            top=baseline
        selected=dict(top)
        selected['seconds']=round(sum(float(r.get('seconds',0)) for r in rows),4)
        selected['selection']='orientation-plausibility'
        selected['candidate_count']=len(rows)
        out.append(selected)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('inputs',nargs='+');a=p.parse_args()
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(merge(a.inputs),f,ensure_ascii=False,indent=2)
