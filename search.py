from contextlib import closing
import json, re, sqlite3, sys
from pathlib import Path
from indexer import grams, words

TOK = re.compile(r"\w+")
MAX_Q, MAX_K, MAX_T, RRF_K = 512, 50, 64, 60


def _fts_expr(text, fn):
    toks = list(dict.fromkeys(TOK.findall(fn(text))))[:MAX_T]
    return " OR ".join(f'"{t}"' for t in toks)


def _run(con, col, expr, limit):
    if col not in ("words", "grams"):
        raise ValueError("Invalid search column")
    if not expr:
        return []
    sql = (
        f"SELECT path,page,text,bm25(chunks) FROM chunks "
        f"WHERE {col} MATCH ? ORDER BY bm25(chunks),rowid"
    )
    rows, seen = [], set()
    for path, page, text, score in con.execute(sql, (expr,)):
        key = (path, page)
        if key not in seen:
            seen.add(key)
            rows.append({
                "path": path,
                "page": page,
                "text": text,
                "score": round(-float(score), 6),
            })
            # The result budget counts distinct pages; a long page must
            # not consume every candidate slot with its many chunks.
            if len(rows) >= limit:
                break
    return rows


def search(db, query, mode="hybrid", k=5):
    q = query.strip()[:MAX_Q] if isinstance(query, str) else ""
    try:
        k = min(max(int(k), 0), MAX_K)
    except (TypeError, ValueError):
        return []
    if not q or k == 0 or mode not in ("word", "char", "hybrid"):
        return []
    uri = f"{Path(db).resolve().as_uri()}?mode=ro"
    lim = max(k * 10, 50)
    with closing(sqlite3.connect(uri, uri=True)) as con:
        con.execute("PRAGMA query_only=ON")
        if mode == "word":
            return _run(con, "words", _fts_expr(q, words), lim)[:k]
        if mode == "char":
            return _run(con, "grams", _fts_expr(q, grams), lim)[:k]
        w_hits = _run(con, "words", _fts_expr(q, words), lim)
        c_hits = _run(con, "grams", _fts_expr(q, grams), lim)
    scores, items = {}, {}
    for hits in (w_hits, c_hits):
        for rank, hit in enumerate(hits, 1):
            key = (hit["path"], hit["page"])
            scores[key] = scores.get(key, 0.0) + 1.0 / (RRF_K + rank)
            items.setdefault(key, hit)
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0][0], x[0][1]))
    return [{**items[key], "score": round(sc, 6)} for key, sc in ranked[:k]]


if __name__ == "__main__":
    a = sys.argv[1:]
    res = (
        search(a[0], a[1], a[2] if len(a) > 2 else "hybrid", a[3] if len(a) > 3 else 5)
        if len(a) >= 2
        else []
    )
    print(json.dumps(res, ensure_ascii=False))
