"""Syntactic citation gate, not a semantic truth or entailment detector."""
import re
from pathlib import PurePosixPath

PAT = re.compile(r'\[(\d+(?:\s*,\s*\d+)*)\]')
MARKERS = re.compile(r'\[[^\[\]]+\]')

def safe_ref(row):
    p=row.get('path'); page=row.get('page')
    return (isinstance(p,str) and bool(p) and not any(c in p for c in ('\\',':','\x00'))
        and not PurePosixPath(p).is_absolute() and all(s not in ('','.','..') for s in p.split('/'))
        and p.lower().endswith('.pdf') and type(page) is int and page>=1
        and isinstance(row.get('excerpt'),str) and bool(row['excerpt'].strip()))

def audit(answer, refs):
    """Require citation markers on each nonempty line (one claim per line contract)."""
    if not isinstance(answer,str) or not answer.strip():
        return {"valid":False,"reason":"empty answer","citation_ids":[]}
    if not isinstance(refs,list) or not refs or any(not isinstance(r,dict) or not safe_ref(r) or type(r.get('id')) is not int for r in refs):
        return {"valid":False,"reason":"invalid source metadata","citation_ids":[]}
    ids={r['id'] for r in refs}
    if len(ids)!=len(refs) or min(ids)<1:
        return {"valid":False,"reason":"duplicate/invalid source ids","citation_ids":[]}
    seen=set()
    lines=[s.strip() for s in answer.splitlines() if s.strip()]
    for line in lines:
        matches=PAT.findall(line)
        if not matches or any(PAT.fullmatch(m) is None for m in MARKERS.findall(line)) or '[]' in line:
            return {"valid":False,"reason":"uncited line or malformed citation","citation_ids":[]}
        parsed={int(x) for g in matches for x in g.split(',')}
        if not parsed.issubset(ids):
            return {"valid":False,"reason":"unknown citation id","citation_ids":[]}
        if not PAT.sub('',line).strip():
            return {"valid":False,"reason":"empty claim","citation_ids":[]}
        seen.update(parsed)
    return {"valid":True,"reason":"format and reference metadata only; entailment unverified","citation_ids":sorted(seen)}
