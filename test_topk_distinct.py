from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
from contextlib import closing
from search import search
from indexer import words,grams
with TemporaryDirectory() as d:
    db=Path(d)/'synthetic.db'
    with closing(sqlite3.connect(db)) as c:
        c.execute('CREATE VIRTUAL TABLE chunks USING fts5(path UNINDEXED,page UNINDEXED,text UNINDEXED,words,grams)')
        a='needle needle needle'
        b='needle filler unrelated context more words'
        c.executemany('INSERT INTO chunks VALUES (?,?,?,?,?)',[('a.pdf',1,a,words(a),grams(a)) for _ in range(60)])
        c.execute('INSERT INTO chunks VALUES (?,?,?,?,?)',('b.pdf',1,b,words(b),grams(b)))
        c.commit()
    for mode in ('word','char','hybrid'):
        hits=search(db,'needle',mode,k=2)
        paths=[h['path'] for h in hits]
        print(mode,paths)
        assert paths==['a.pdf','b.pdf']
print('PASS result cap applies to distinct pages, not chunks')
