"""Integration verification of actual returned grids under the accepted rules."""
import argparse
import hashlib
import json
import random
import statistics
import time
from pathlib import Path
from labylex_engine import (TARGET_PLANTS, MIN_COMMON_LEMMAS, MIN_COMMON_LONG_LENGTH,
                            MAX_UNUSED_FRACTION, load_corpus, generate_playable,
                            validate_implants, correction, register_submission,
                            solve)


def stats(values):
    s=sorted(values)
    return {'mean':round(statistics.mean(s),3),
            'median':statistics.median(s),
            'p95':s[(len(s)-1)*95//100],
            'max':s[-1]}


def verify(corpus, per_size, seed):
    groups=[]
    for n,target in TARGET_PLANTS.items():
        rng=random.Random(seed+n)
        attempts=[]; timings=[]; boards=set(); short_used=0; lemmas=[]
        total_words=[]; paths_verified=0; unused_pedagogical=[]; vowel_range=0
        for _ in range(per_size):
            start=time.perf_counter()
            grid,q,count=generate_playable(n,corpus,rng,max_attempts=200)
            timings.append(round(1000*(time.perf_counter()-start),3))
            attempts.append(count)
            assert q.accepted and q.lexically_accepted and q.implanted==len(grid.plants)==target
            validate_implants(grid,corpus)
            boards.add(grid.letters)
            short=sum(len(p.word)==4 for p in grid.plants)
            assert short<=int(n in (4,5))
            short_used+=short
            assert len({p.lemma for p in grid.plants})==target
            # Recompute the accepted grid's statistical quality from its
            # exhaustive solution instead of trusting the acceptance flag.
            found,used,safe=solve(grid.letters,n,corpus.trie,corpus.pedagogical)
            selected=found.keys() & corpus.common
            assert len({corpus.pedagogical[w][0] for w in selected})==q.common_lemmas>=MIN_COMMON_LEMMAS[n]
            assert max(map(len,selected),default=0)==q.common_longest>=MIN_COMMON_LONG_LENGTH
            assert n*n-len(used)==q.unused_cells<=n*n*MAX_UNUSED_FRACTION
            lemmas.append(q.common_lemmas)
            total_words.append(len(found))
            unused_pedagogical.append(round(100*(n*n-len(safe))/(n*n),3))
            vowel_range+=round(n*n*.35)<=q.vowel_count<=round(n*n*.45)
            # Verify independently paths, membership, and exact correction.
            discoveries=set()
            occupied=set()
            for i,p in enumerate(grid.plants):
                path=p.path
                assert len(path)==len(p.word)==len(set(path))
                assert all(0<=j<n*n for j in path)
                assert all(abs(a//n-b//n)+abs(a%n-b%n)==1 for a,b in zip(path,path[1:]))
                assert ''.join(grid.letters[j] for j in path)==p.word
                assert p.word in corpus.valid_words and p.word not in corpus.implant_exclusions
                assert p.word in (corpus.short_pool if len(p.word)==4 else corpus.pool)
                assert set(path)-occupied
                occupied.update(path)
                if i%2==0:
                    assert register_submission(grid,path,corpus,discoveries)==p.word
                    assert register_submission(grid,path,corpus,discoveries) is None
                paths_verified+=1
            rows=correction(grid,discoveries)
            assert len(rows)==target
            assert all((r['word'],r['path'],r['found'])==(p.word,list(p.path),p.word in discoveries)
                       for r,p in zip(rows,grid.plants))
        g={'size':n,'accepted':per_size,'required_implants':target,
           'total_candidate_draws':sum(attempts),'attempts_per_accepted_grid':stats(attempts),
           'python_generation_ms':stats(timings),'accepted_with_short_word':short_used,
           'unique_boards':len(boards),'paths_verified':paths_verified,
           'pedagogical_lemmas':stats(lemmas),'valid_words':stats(total_words),
           'unused_pedagogical_pct':stats(unused_pedagogical),
           'vowels_in_rounded_target_range':vowel_range}
        groups.append(g)
        print(f'{n}×{n}: {per_size} accepted, {sum(attempts)} candidate draws, '
              f'{paths_verified} paths checked, max retries {max(attempts)}',flush=True)
    return {'kind':'production_reference_verification','seed':seed,'accepted_per_size':per_size,
            'source':dict(corpus.source),'valid_word_count':len(corpus.valid_words),
            'long_implant_pool':len(corpus.pool),'short_implant_pool':len(corpus.short_pool),
            'groups':groups}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lexique_json',type=Path)
    p.add_argument('--data-dir',type=Path,default=Path('data'))
    p.add_argument('--per-size',type=int,default=250)
    p.add_argument('--seed',type=int,default=20261223000)
    p.add_argument('--output',type=Path,default=Path('verification-playable-grids.json'))
    a=p.parse_args()
    if a.per_size<1: p.error('--per-size must be positive')
    c=load_corpus(a.lexique_json,a.data_dir)
    r=verify(c,a.per_size,a.seed)
    r['input_sha256']={name:hashlib.sha256((a.data_dir/name).read_bytes()).hexdigest()
                       for name in ('pedagogical.json.gz','implant-pool.json','corpus-audit.json',
                                    'implant-pool-four.json','short-pool-audit.json')}
    a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
