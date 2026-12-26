import json, os, sqlite3, sys
from contextlib import closing
from pathlib import Path, PurePosixPath
import pymupdf
from indexer import snippets, words, grams, iter_pdfs

def prepare(root, dest, limit=50, dpi=150, rotation=0):
    root=Path(root).resolve(); dest=Path(dest).resolve()
    limit,dpi,rotation=int(limit),int(dpi),int(rotation)
    if not 1<=limit<=99 or not 100<=dpi<=300 or rotation not in (0,90,180,270) or dest.is_relative_to(root): raise ValueError('limit/DPI invalid or output inside source')
    dest.mkdir(exist_ok=False)
    rows=[]
    for pdf in sorted(iter_pdfs(root)):
        try:
            with pymupdf.open(pdf) as doc:
                selected=0
                for n, pg in enumerate(doc, 1):
                    if pg.get_text().strip() or selected >= 3: continue
                    name=f'page-{len(rows)+1:02}.png'
                    pg.get_pixmap(matrix=pymupdf.Matrix(dpi/72,dpi/72).prerotate(rotation), alpha=False).save(dest/name)
                    rows.append(dict(id=name,path=pdf.relative_to(root).as_posix(),page=n,rotation=rotation))
                    selected+=1
                    if len(rows)>=limit: break
        except Exception as e:
            print(type(e).__name__, file=sys.stderr)
        if len(rows)>=limit: break
    (dest/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    print('prepared',len(rows))

def ingest(root, base, results, dest):
    root=Path(root).resolve(); base=Path(base).resolve(); dest=Path(dest).absolute()
    if dest.resolve().is_relative_to(root): raise ValueError('destination in archive')
    results=Path(results)
    manifest=json.loads((results.parent/'manifest.json').read_text(encoding='utf-8-sig'))
    allowed={(r['path'],r['page']) for r in manifest}
    raw=json.loads(results.read_text(encoding='utf-8-sig'))
    if not isinstance(raw,list) or len(raw)>99: raise ValueError('invalid results')
    fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY); os.close(fd)
    counts=dict(inserted_pages=0,inserted_chunks=0,skipped=0)
    with closing(sqlite3.connect(base.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(dest)) as con:
        src.backup(con)
        with con:
            con.execute('CREATE TABLE IF NOT EXISTS ocr_provenance(path TEXT NOT NULL,page INTEGER NOT NULL,method TEXT NOT NULL,chars INTEGER NOT NULL,PRIMARY KEY(path,page))')
            for row in raw:
                if not isinstance(row,dict): counts['skipped']+=1; continue
                p,n,t=row.get('path'),row.get('page'),row.get('text')
                if not isinstance(p,str) or type(n)!=int or n<1 or not isinstance(t,str) or not 20<=len(t.strip())<=50000 or row.get('error') or (p,n) not in allowed:
                    counts['skipped']+=1; continue
                pp=PurePosixPath(p)
                if pp.is_absolute() or '..' in pp.parts or any(c in p for c in ('\\',':','\x00')) or pp.suffix.lower()!='.pdf':
                    counts['skipped']+=1; continue
                pdf=(root/p).resolve()
                if not pdf.is_relative_to(root) or not pdf.is_file() or con.execute('SELECT 1 FROM chunks WHERE path=? AND page=? LIMIT 1',(p,n)).fetchone():
                    counts['skipped']+=1; continue
                with pymupdf.open(pdf) as doc:
                    if n>len(doc) or doc[n-1].get_text().strip():
                        counts['skipped']+=1; continue
                rows=[(p,n,s,words(s),grams(s)) for s in snippets(t)]
                if not rows: counts['skipped']+=1; continue
                con.executemany('INSERT INTO chunks VALUES(?,?,?,?,?)',rows)
                con.execute('INSERT INTO ocr_provenance VALUES(?,?,?,?)',(p,n,'Windows OCR ('+str(row.get('language','ko'))[:12]+')',len(t)))
                counts['inserted_pages']+=1; counts['inserted_chunks']+=len(rows)
        assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    print(json.dumps(counts)); return counts

if __name__=='__main__':
    if sys.argv[1]=='prepare': prepare(*sys.argv[2:])
    elif sys.argv[1]=='ingest': ingest(*sys.argv[2:])
    else: raise SystemExit('prepare ROOT DIR [LIMIT] [DPI] [ROTATION] | ingest ROOT BASE JSON NEW_DB')
