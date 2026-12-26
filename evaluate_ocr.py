"""Score locally generated reference labels; never claim archive-wide OCR accuracy."""
import json, argparse, unicodedata, statistics
from pathlib import Path

def normalize(text):
    return " ".join(unicodedata.normalize("NFKC",str(text)).casefold().split())
def edit_distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):
            nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
def report(labels, results):
    labels=json.loads(Path(labels).read_text(encoding='utf-8-sig'))
    raw=json.loads(Path(results).read_text(encoding='utf-8-sig'))
    if not isinstance(raw,list):raw=[raw]
    rows={(r["path"],r["page"]):r for r in raw}
    out=[]
    for lab in labels:
        row=rows.get((lab["path"],lab["page"]),{})
        a,b=normalize(lab["expected"]),normalize(row.get("text",""))
        ac,bc=a.replace(" ",""),b.replace(" ","")
        aw,bw=a.split(),b.split()
        out.append({**{k:lab[k] for k in ("path","page","language","font_size","foreground_gray","rotation")},
                    "reference_chars":len(ac),"character_edits":edit_distance(ac,bc),"reference_words":len(aw),
                    "word_edits":edit_distance(aw,bw),"seconds":row.get("seconds"),
                    "error":row.get("error") or ("missing" if not row else None)})
    def agg(x):
        chars=sum(r["reference_chars"] for r in x);words=sum(r["reference_words"] for r in x)
        times=[r['seconds'] for r in x if r.get('seconds') is not None]
        return {"pages":len(x),"errors":sum(bool(r['error']) for r in x),"CER":round(sum(r['character_edits'] for r in x)/chars,4) if chars else None,
                "WER":round(sum(r['word_edits'] for r in x)/words,4) if words else None,
                "median_seconds":round(statistics.median(times),4) if times else None}
    return {"all":agg(out),"languages":{k:agg([r for r in out if r['language']==k]) for k in ("en","ko")},
            "upright":agg([r for r in out if not r["rotation"]]),"rotated":agg([r for r in out if r["rotation"]]),"pages":out}
def main():
    a=argparse.ArgumentParser();a.add_argument("labels");a.add_argument("results");args=a.parse_args()
    print(json.dumps(report(args.labels,args.results),indent=2))
if __name__=='__main__': main()
