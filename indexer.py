import os, re, sqlite3, sys
from pathlib import Path
import pymupdf

TOK = re.compile(r"\w+")

def words(s): return " ".join(TOK.findall(s.lower()))

def grams(s): return " ".join(g for w in TOK.findall(s.lower()) for g in ([w] if len(w) < 2 else (w[i:i+2] for i in range(len(w) - 1))))

def snippets(s, n=900, ov=100):
  s, i = " ".join(s.split()), 0
  while i < len(s):
    yield s[i:i+n]
    if i + n >= len(s): break
    i += n - ov

def bad(e):
  try: return e.is_symlink() or bool(getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400)
  except OSError: return True

def iter_pdfs(root):
  stack = [root]
  while stack:
    try:
      with os.scandir(stack.pop()) as it:
        for e in it:
          if bad(e) or e.name.startswith("."): continue
          if e.is_dir(follow_symlinks=False):
            if e.name[0] != ".": stack.append(Path(e.path))
          elif e.is_file(follow_symlinks=False) and e.name.lower().endswith(".pdf"):
            p = Path(e.path)
            if p.resolve().is_relative_to(root): yield p
    except OSError as exc: print(f"Traversal error: {type(exc).__name__}",file=sys.stderr)

def index(r, d):
  raw, db = Path(r), Path(d)
  if raw.is_symlink() or getattr(raw.lstat(),"st_file_attributes",0)&0x400: sys.exit("ROOT reparse path denied")
  root = raw.resolve()
  if not root.is_dir(): sys.exit("Invalid ROOT")
  if os.path.lexists(db): sys.exit("DB exists")
  dbr = db.resolve()
  if dbr.is_relative_to(root): sys.exit("DB within ROOT")
  fd = os.open(dbr, os.O_CREAT|os.O_EXCL|os.O_WRONLY)
  os.close(fd)
  con, pages, chunks = sqlite3.connect(str(dbr)), 0, 0
  files, failed, empty = 0, 0, 0
  try:
    con.execute("CREATE VIRTUAL TABLE chunks USING fts5(path UNINDEXED,page UNINDEXED,text UNINDEXED,words,grams)")
    sql = "INSERT INTO chunks VALUES (?,?,?,?,?)"
    for pdf in iter_pdfs(root):
      rel = pdf.relative_to(root).as_posix()
      files += 1
      try:
        with pymupdf.open(pdf) as doc:
          for n, pg in enumerate(doc, 1):
            pages += 1
            rows = [(rel, n, sn, words(sn), grams(sn)) for sn in snippets(pg.get_text())]
            if rows: con.executemany(sql, rows); chunks += len(rows)
            else: empty += 1
      except Exception as exc:
        failed += 1
        print(f"FAILED {rel}: {type(exc).__name__}",file=sys.stderr)
    con.commit()
  finally: con.close()
  print(f"files={files} pages={pages} chunks={chunks} textless_pages={empty} failed_pdfs={failed}")

if __name__ == "__main__":
  if len(sys.argv) != 3: sys.exit("Usage: python indexer.py ROOT DB")
  index(sys.argv[1], sys.argv[2])
