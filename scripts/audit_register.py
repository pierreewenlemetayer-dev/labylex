import gzip,json,re,unicodedata,urllib.request,collections
from pathlib import Path
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower().replace('œ','oe').replace('æ','ae')) if not unicodedata.combining(c))
url='https://raw.githubusercontent.com/pierreewenlemetayer-dev/lexilab/main/data/lexique.json'
with urllib.request.urlopen(url) as f: lex=json.load(f)
forms={norm(w) for w in list(lex['entries'])+lex['excluded']}
lemmas={norm(v[0]) for v in lex['entries'].values()}
pattern=re.compile(r'\b(familiar|colloquial|slang|vulgar|offensive|derogatory|pejorative|sexual|sexuality|sexist|racist|profanity|obscene|insulting|discriminatory|familier|argotique|argot|vulgaire|grossier|injurieux|insultant|péjoratif|sexuel|sexuelle|sexualité|sexiste|raciste|discriminatoire|populaire)\b',re.I)
hits=collections.defaultdict(list)
labels=collections.Counter()
total=0
with gzip.open('wiktionary.gz','rt',encoding='utf-8') as f:
    for line in f:
        d=json.loads(line)
        if d.get('lang_code')!='fr': continue
        w=norm(d.get('word',''))
        if w not in forms and w not in lemmas: continue
        total+=1
        for s in d.get('senses',[]):
            tags=s.get('tags',[])+s.get('raw_tags',[])+s.get('topics',[])
            labels.update(tags)
            if 'form-of' in tags or 'alt-of' in tags or s.get('form_of') or s.get('alt_of'): continue
            matched=[t for t in tags if pattern.search(t.replace('-',' '))]
            hits[w].append({'word':d['word'],'pos':d.get('pos'),'labels':matched,'gloss':s.get('glosses',[])[:1]})
assert total>10000,total
out={w:s for w,s in hits.items() if any(x['labels'] for x in s)}
assert len(out)>100,len(out)
Path('audit-register.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
Path('audit-register-summary.json').write_text(json.dumps({'entries_checked':total,'candidates':len(out),'mixed_candidates':sum(any(not x['labels'] for x in s) for s in out.values()),'labels':dict(labels.most_common())},ensure_ascii=False,indent=2))
print(total,len(out))

review={w:{'status':'mixed' if any(not x['labels'] for x in ss) else 'all_flagged','labels':sorted({t for x in ss for t in x['labels']})} for w,ss in out.items()}
Path('audit-register-review.json').write_text(json.dumps(review,ensure_ascii=False,separators=(',',':')))
