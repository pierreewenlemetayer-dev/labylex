import json, random, re, unicodedata, urllib.request, statistics, time, hashlib
from collections import Counter
from pathlib import Path
BASE='https://raw.githubusercontent.com/pierreewenlemetayer-dev/'
def get(path):
    with urllib.request.urlopen(BASE+path,timeout=120) as r: return r.read()
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.upper().replace('Œ','OE').replace('Æ','AE')) if not unicodedata.combining(c))
def valid(s):
    return s.isalpha() and bool(re.fullmatch('[A-Z]{4,49}',norm(s)))
def corpus():
    raw=get('lexilab/main/data/lexique.json')
    nraw=get('natures/main/js/data.js')
    lex=json.loads(raw)
    nature=json.JSONDecoder().raw_decode(nraw.decode('utf-8-sig').split('window.NATURES_DATA =',1)[1].lstrip())[0]
    words={norm(w) for w in lex['entries'] if valid(w)} | {norm(w) for w in lex['excluded'] if valid(w)}
    accessible={norm(w) for w,c in nature if valid(w)} & words
    weights=Counter(); lemma_weights=Counter(); common=set(); seen=set()
    lemmas={}
    for w,v in lex['entries'].items():
        if not w.isalpha() or not re.fullmatch('[A-Z]+',norm(w)): continue
        if not isinstance(v,list) or len(v)<3: raise ValueError(v)
        f=float(v[2] or 0)
        if f>0:
            for c in norm(w): weights[c]+=f
            key=(v[0],v[1])
            if key not in seen and re.fullmatch('[A-Z]+',norm(v[0])):
                seen.add(key)
                for c in norm(v[0]): lemma_weights[c]+=f
        if f>=10 and valid(w): common.add(norm(w))
        if valid(w): lemmas.setdefault(norm(w),set()).add(norm(v[0]))
    assert len(words)>100000 and len(accessible)>2000 and {'CHAT','MANGEAIENT'}<=words
    return words,accessible,weights,lemmas,lemma_weights,common,{'lexique_sha256':hashlib.sha256(raw).hexdigest(),'natures_sha256':hashlib.sha256(nraw).hexdigest()}
END=''
def trie(words):
    root={}
    for w in words:
        node=root
        for c in w: node=node.setdefault(c,{})
        node[END]=w
    return root
def neighbors(n):
    return [[j for j in (i-n,i+n,i-1 if i%n else -1,i+1 if i%n<n-1 else -1) if 0<=j<n*n] for i in range(n*n)]
def solve(board,root,used=None):
    n=int(len(board)**.5)
    assert n*n==len(board)
    adj=neighbors(n); found={}
    def dfs(i,node,mask,path):
        child=node.get(board[i])
        if child is None: return
        mask|=1<<i; path=path+(i,)
        if END in child:
            found.setdefault(child[END],path)
            if used is not None: used.update(path)
        for j in adj[i]:
            if not mask>>j&1: dfs(j,child,mask,path)
    for i in range(len(board)): dfs(i,root,0,())
    return found
def check():
    b='CHESTARIMONUPLED'
    r=solve(b,trie(['CHAT','CHTA','CHAR','CHARE','CHACH','TARE','TARI']))
    assert r['CHAT']==(0,1,5,4) and 'CHTA' not in r and 'CHACH' not in r
    assert r['CHARE']==(0,1,5,6,2) # R to E is vertical
    assert 'CHAR' in r and 'TARE' in r and 'TARI' in r
    assert not solve('AXXB',trie(['AB'])) # diagonal only
    assert not solve('ABXX',trie(['ABA'])) # cannot reuse A
    assert solve('AAAA',trie(['AAAA','AAAAA']))=={'AAAA':(0,2,3,1)}
    # Independent exhaustive enumeration on tiny boards
    rng=random.Random(42)
    for n in (2,3):
        for _ in range(20):
            b=''.join(rng.choices('ABC',k=n*n))
            expected=set()
            def walk(p):
                if len(p)>=4: expected.add(''.join(b[i] for i in p))
                for j in range(n*n):
                    if j not in p and abs(j//n-p[-1]//n)+abs(j%n-p[-1]%n)==1: walk(p+[j])
            for i in range(n*n): walk([i])
            actual=solve(b,trie(expected|{'ZZZZ'}))
            assert set(actual)==expected
            for w,p in actual.items():
                assert len(set(p))==len(p) and ''.join(b[i] for i in p)==w
                assert all(abs(a//n-b//n)+abs(a%n-b%n)==1 for a,b in zip(p,p[1:]))
    print('Solver tests passed',flush=True)
SCRABBLE=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ',[9,2,2,3,15,2,2,2,8,1,1,5,3,6,6,2,1,6,6,6,6,2,1,1,1,1]))
def draw(n,method,weights,rng):
    def pick(chars,k): return rng.choices(chars,weights=[weights[c] for c in chars],k=k)
    if method.startswith('controlled'):
        lo,hi=(.40,.50) if method=='controlled_lemma45' else (.35,.45)
        v=rng.randint(round(n*n*lo),round(n*n*hi))
        b=pick('AEIOU',v)+pick('BCDFGHJKLMNPQRSTVWXYZ',n*n-v);rng.shuffle(b);return ''.join(b)
    return ''.join(pick('ABCDEFGHIJKLMNOPQRSTUVWXYZ',n*n))
def summary(vals):
    s=sorted(vals);return {'mean':round(statistics.mean(s),3),'p10':s[len(s)//10],'median':statistics.median(s),'p90':s[len(s)*9//10],'min':s[0],'max':s[-1]}
def implant(n,weights,rng,pool,count):
    b=['']*(n*n); adj=neighbors(n); planted=[]
    for _ in range(count):
        for attempt in range(60):
            w=rng.choice(pool)
            if w in planted: continue
            def place(p):
                if len(p)==len(w): return p
                opts=list(adj[p[-1]]) if p else list(range(n*n))
                rng.shuffle(opts)
                for i in opts:
                    if i not in p and b[i] in ('',w[len(p)]):
                        q=place(p+[i])
                        if q is not None:return q
                return None
            p=place([])
            if p is not None:
                for i,c in zip(p,w): b[i]=c
                planted.append(w)
                break
    empty=[i for i,c in enumerate(b) if not c]
    v=max(0,min(len(empty),rng.randint(round(n*n*.35),round(n*n*.45))-sum(c in 'AEIOU' for c in b if c)))
    fill=rng.choices('AEIOU',weights=[weights[c] for c in 'AEIOU'],k=v)+rng.choices('BCDFGHJKLMNPQRSTVWXYZ',weights=[weights[c] for c in 'BCDFGHJKLMNPQRSTVWXYZ'],k=len(empty)-v)
    rng.shuffle(fill)
    for i,c in zip(empty,fill):b[i]=c
    return ''.join(b),planted
def main():
    check()
    words,accessible,weights,lemmas,lemma_weights,common,source=corpus()
    pool=sorted(w for w in accessible & common if 5<=len(w)<=8)
    assert len(pool)>100
    root=trie(words); report={'source':source,'words':len(words),'accessible':len(accessible),'weights':dict(weights),'lemma_weights':dict(lemma_weights),'common_count':len(common),'groups':[]}
    for method in ('implant2','implant3','implant4','implant5'):
        for n in (4,5,6,7):
            rng=random.Random(20261220+n); rows=[]; examples=[]; planted_counts=Counter(); letters=Counter(); accepted_letters=Counter(); accepted_plants=Counter(); accepted=0; boards=set()
            for _ in range(1000):
                b,planted=implant(n,weights,rng,pool,int(method[-1])); planted_counts.update(planted); letters.update(b); boards.add(b)
                used=set(); t=time.perf_counter(); found=solve(b,root,used); ms=(time.perf_counter()-t)*1000
                row={'words':len(found),'accessible':len(found.keys()&accessible),'common':len(found.keys()&common),'common_lemmas':len(set().union(*(lemmas.get(w,{w}) for w in found.keys()&common))),'mean_length':statistics.mean(map(len,found)) if found else 0,'longest':max(map(len,found),default=0),'long7':sum(len(w)>=7 for w in found),'unused_pct':100*(1-len(used)/len(b)),'max_score':sum(map(len,found)),'ms':ms,'distinct_lemmas':len(set().union(*(lemmas.get(w,{w}) for w in found)))}
                assert set(planted)<=found.keys()
                row.update({'planted':len(planted),'rare_or_unclassified_pct':100*(1-len(found.keys()&common)/max(1,len(found))),'vowel_pct':100*sum(c in 'AEIOU' for c in b)/len(b),'max_repeat':max(Counter(b).values()),'common_longest':max(map(len,found.keys()&common),default=0)})
                if row['common_lemmas']>={4:10,5:16,6:20,7:24}[n] and row['common_longest']>=7 and row['unused_pct']<=25:
                    accepted+=1; accepted_letters.update(b); accepted_plants.update(planted)
                rows.append(row);examples.append((b,row))
            examples.sort(key=lambda x:x[1]['common_lemmas'])
            group={'method':method,'size':n,'metrics':{k:summary([r[k] for r in rows]) for k in rows[0]},'accepted_strict':accepted,'unique_boards':len(boards),'unique_planted':len(planted_counts),'top_planted':planted_counts.most_common(10),'letters':dict(letters),'accepted_letters':dict(accepted_letters),'accepted_unique_planted':len(accepted_plants),'accepted_top_planted':accepted_plants.most_common(10),'pass_rates':{str(k):sum(r['common_lemmas']>=k and r['longest']>=6 and r['unused_pct']<=25 for r in rows)/len(rows) for k in (4,6,8,10,12,16,20,24)},'examples':[{'board':examples[i][0],'metrics':examples[i][1],'common_words':sorted(solve(examples[i][0],root).keys()&common),'words':sorted(solve(examples[i][0],root),key=lambda w:(len(w),w))} for i in (100,500,900)]}
            report['groups'].append(group)
            print(method,n,group['metrics']['words'],flush=True)
    Path('simulation-v4.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
