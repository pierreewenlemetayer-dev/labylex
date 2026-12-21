"""Generate compact, plain-text runtime shards from the audited dictionaries.
The source Lexique JSON remains untouched. Rows are WORD or WORD<TAB>LEMMA
(the latter only for words eligible for the pedagogical quality metric).
"""
import argparse, gzip, hashlib, json
from pathlib import Path
from labylex_engine import load_corpus, TARGET_PLANTS, MIN_COMMON_LEMMAS, MIN_COMMON_LONG_LENGTH, MAX_UNUSED_FRACTION

def sha(b): return hashlib.sha256(b).hexdigest()

def build(lexique, data):
    corpus=load_corpus(lexique,data)
    out=data/'runtime';out.mkdir(exist_ok=True)
    words=sorted(corpus.valid_words)
    shards=[]
    buf=bytearray();count=0
    def save():
        name=f'words-{len(shards):02d}.txt'
        payload=bytes(buf);(out/name).write_bytes(payload)
        shards.append({'file':name,'sha256':sha(payload),'rows':count,'bytes':len(payload)})
    for word in words:
        row=word+('\t'+corpus.pedagogical[word][0] if word in corpus.common else '')+'\n'
        r=row.encode('ascii')
        if len(buf)+len(r)>160_000:
            save();buf.clear();count=0
        buf.extend(r);count+=1
    if count:save()
    manifest={'version':1,'sources':dict(corpus.source),'words':len(words),'qualityWords':len(corpus.common),
              'shards':shards,'weights':dict(corpus.weights),'targets':TARGET_PLANTS,'minLemmas':MIN_COMMON_LEMMAS,
              'minLongWord':MIN_COMMON_LONG_LENGTH,'maxUnusedFraction':MAX_UNUSED_FRACTION,
              'longPool':{'file':'../implant-pool.json','count':len(corpus.pool),'sha256':sha((data/'implant-pool.json').read_bytes())},
              'shortPool':{'file':'../implant-pool-four.json','count':len(corpus.short_pool),'sha256':sha((data/'implant-pool-four.json').read_bytes())}}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print(f'{len(words)} mots, {len(corpus.common)} formes pédagogiques, {len(shards)} fragments, {sum(x["bytes"] for x in shards)} octets')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('lexique',type=Path);p.add_argument('--data-dir',type=Path,default=Path('data'));a=p.parse_args()
    build(a.lexique,a.data_dir)
