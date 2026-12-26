import posixpath, re, unicodedata
from search import search

FILLER = set(
    "a an the is are be to of in on for with about what which who where when why how can please tell me "
    "무엇 뭐 어떻게 왜 언제 어디 알려줘 설명 관련 대한 대해 인가요 있나요 주세요".split()
)
TOK = re.compile(r"[가-힣]+|[a-z0-9]+")

def _norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s or ""))).strip().lower()

def _safe(p):
    if not isinstance(p,str) or not p or p.startswith('/') or ':' in p or '\\' in p or any(x in ('','.','..') for x in p.split('/')): return None
    return p

def _terms(q):
    toks = TOK.findall(_norm(q))
    return list(dict.fromkeys([t for t in toks if t not in FILLER] or toks))

def _shingles(nt):
    c = nt.replace(" ", "")
    s = set(TOK.findall(nt)) | {c[i:i + 3] for i in range(max(0, len(c) - 2))}
    return s or ({c} if c else set())

def rerank(db, query, k=5):
    if not isinstance(query,str): return []
    query=query[:512]
    try: k=max(0,min(int(k),50))
    except (ValueError,TypeError):return []
    terms = _terms(query)
    q = " ".join(terms) if terms else _norm(query)
    if k <= 0 or not q:
        return []
    pool = {}
    for m in ("word", "char"):
        for r, h in enumerate(search(db, q, mode=m, k=50) or [], 1):
            p, g, t = _safe(h.get("path")), h.get("page", 0), str(h.get("text", ""))
            if not p or type(g) is not int or g<1 or not t.strip(): continue
            n = _norm(t)
            pool.setdefault((p, g, n), [p, g, t, n, 0.0])[4] += 1.0 / (60 + r)
    scored = []
    for p, g, t, n, rrf in pool.values():
        cov = sum(w in n for w in terms) / len(terms) if terms else 0.0
        scored.append((round(rrf + 0.02 * cov, 6), p, g, t, n))
    scored.sort(key=lambda x: (-x[0], x[1], (0, x[2]) if type(x[2]) is int else (1, str(x[2])), x[4]))
    out, seen, shs, cnt = [], set(), [], {}
    for sc, p, g, t, n in scored:
        if len(out) >= k:
            break
        if cnt.get(p, 0) >= 2 or n in seen:
            continue
        sh = _shingles(n)
        if any(sh and x and len(sh & x) / len(sh | x) >= 0.8 for x in shs):
            continue
        seen.add(n)
        shs.append(sh)
        cnt[p] = cnt.get(p, 0) + 1
        out.append({"path": p, "page": g, "text": t, "score": sc})
    return out
