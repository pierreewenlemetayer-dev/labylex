"""Final preregistered Labylex trial: 1,000 candidate grids per size.

No tuning of parameters during this run. Accepted and rejected candidates
are counted separately. Correction examples contain implants only.
"""
import argparse
import hashlib
import json
import random
import statistics
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from labylex_engine import (
    TARGET_PLANTS, MIN_COMMON_LEMMAS, MIN_COMMON_LONG_LENGTH,
    MAX_UNUSED_FRACTION, load_corpus, make_candidate, measure, register_submission,
    correction, validate_implants
)


def stats(values):
    if not values:
        return None
    s=sorted(values)
    return {'mean':round(statistics.mean(s),3),
            'min':s[0],'p10':s[(len(s)-1)//10],
            'median':statistics.median(s),'p90':s[(len(s)-1)*9//10],'max':s[-1]}


def aggregate(rows, n):
    if not rows:
        return {}
    fields=('total_words','pedagogical_words','common_words','common_lemmas',
            'common_longest','longest','implanted')
    m={k:stats([getattr(q,k) for q in rows]) for k in fields}
    for k in ['unused_cells','unused_pedagogical_cells','vowel_count']:
        m[k.replace('_cells','')+'_pct']=stats([round(100*getattr(q,k)/(n*n),3) for q in rows])
    return m


def example(grid, q):
    return {'board':[grid.letters[i:i+grid.size] for i in range(0,len(grid.letters),grid.size)],
            'quality':asdict(q),'implants':correction(grid,[])}


def simulate(corpus, draws, seed):
    groups=[]
    for n,target in TARGET_PLANTS.items():
        rng=random.Random(seed+n)
        started=time.perf_counter()
        all_rows, accepted=[],[]
        all_boards, accepted_boards=set(),set()
        implants, accepted_implants=Counter(),Counter()
        accepted_lemmas=set()
        paths_verified=0
        example_grid=None
        rejection=Counter()
        all_vowels=accepted_vowels=0
        exact_target_all=exact_target_accepted=0
        accepted_by_minimum=Counter()
        for _ in range(draws):
            grid=make_candidate(n,corpus,rng)
            q=measure(grid,corpus)
            all_rows.append(q)
            all_boards.add(grid.letters)
            validate_implants(grid,corpus)
            # Independent verification of original path geometry and actual
            # word, without using the engine's neighbor table.
            found=set()
            occupied=set()
            assert len({p.lemma for p in grid.plants})==len(grid.plants)
            for i,p in enumerate(grid.plants):
                path=p.path
                assert len(path)==len(p.word)==len(set(path))
                assert all(0<=j<n*n for j in path)
                assert all(abs(a//n-b//n)+abs(a%n-b%n)==1 for a,b in zip(path,path[1:]))
                assert ''.join(grid.letters[j] for j in path)==p.word
                assert p.word in corpus.valid_words and p.word not in corpus.implant_exclusions
                assert set(path)-occupied
                occupied.update(path)
                if i%2==0:
                    assert register_submission(grid,path,corpus,found)==p.word
                    assert register_submission(grid,path,corpus,found) is None
                paths_verified+=1
                implants[p.word]+=1
            rows=correction(grid,found)
            assert len(rows)==len(grid.plants)
            assert all((r['word'],r['path'],r['found'])==(p.word,list(p.path),p.word in found)
                       for r,p in zip(rows,grid.plants))
            vowels_in_range=round(n*n*.35)<=q.vowel_count<=round(n*n*.45)
            all_vowels+=vowels_in_range
            exact_target_all+=q.implanted==target
            long_ok=q.common_longest>=MIN_COMMON_LONG_LENGTH
            unused_ok=q.unused_cells<=n*n*MAX_UNUSED_FRACTION
            lemma_ok=q.common_lemmas>=MIN_COMMON_LEMMAS[n]
            if not lemma_ok: rejection['lemmas']+=1
            if not long_ok: rejection['long_word']+=1
            if not unused_ok: rejection['unused_cells']+=1
            assert q.lexically_accepted==(long_ok and unused_ok and lemma_ok)
            if long_ok and unused_ok:
                for k in range(1, MIN_COMMON_LEMMAS[n]+1):
                    if q.common_lemmas>=k: accepted_by_minimum[k]+=1
            if q.lexically_accepted:
                accepted.append(q)
                accepted_boards.add(grid.letters)
                accepted_implants.update(p.word for p in grid.plants)
                accepted_lemmas.update(p.lemma for p in grid.plants)
                accepted_vowels+=vowels_in_range
                exact_target_accepted+=q.implanted==target
                if example_grid is None:
                    example_grid=example(grid,q)
        group={'size':n,'draws':draws,'accepted':len(accepted),
               'minimum_pedagogical_lemmas':MIN_COMMON_LEMMAS[n],
               'target_implants':target, 'all_unique_boards':len(all_boards),
               'accepted_unique_boards':len(accepted_boards),
               'paths_verified':paths_verified,
               'all_unique_implants':len(implants),
               'accepted_unique_implants':len(accepted_implants),
               'accepted_unique_implant_lemmas':len(accepted_lemmas),
               'all_exact_target':exact_target_all,'accepted_exact_target':exact_target_accepted,
               'all_implant_count_distribution':dict(sorted(Counter(q.implanted for q in all_rows).items())),
               'accepted_implant_count_distribution':dict(sorted(Counter(q.implanted for q in accepted).items())),
               'all_vowels_in_rounded_range':all_vowels,
               'accepted_vowels_in_rounded_range':accepted_vowels,
               'rejection_criteria_overlap':dict(rejection),
               'accepted_by_minimum_lemmas':dict(accepted_by_minimum),
               'all_metrics':aggregate(all_rows,n),'accepted_metrics':aggregate(accepted,n),
               'sample_accepted':example_grid,'elapsed_seconds':round(time.perf_counter()-started,3)}
        groups.append(group)
        print(f'{n}×{n}: {len(accepted)}/{draws} accepted, {paths_verified} paths checked, '
              f'{exact_target_accepted}/{len(accepted)} reached implant target',flush=True)
    return {'kind':'final_candidate_simulation','seed':seed,'draws_per_size':draws,
            'source':dict(corpus.source),'valid_words':len(corpus.valid_words),
            'pedagogical_forms':len(corpus.pedagogical),'quality_forms':len(corpus.common),
            'implant_pool':len(corpus.pool),'word_frequency_filter':None,
            'quality_lemma_frequency_filter':None,'groups':groups}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lexique_json',type=Path)
    p.add_argument('--data-dir',type=Path,default=Path('data'))
    p.add_argument('--draws',type=int,default=1000)
    p.add_argument('--seed',type=int,default=20261221000)
    p.add_argument('--output',type=Path,default=Path('simulation-final.json'))
    a=p.parse_args()
    if a.draws<1: p.error('--draws must be positive')
    corpus=load_corpus(a.lexique_json,a.data_dir)
    r=simulate(corpus,a.draws,a.seed)
    r['input_sha256']={name:hashlib.sha256((a.data_dir/name).read_bytes()).hexdigest()
                       for name in ('pedagogical.json.gz','implant-pool.json','corpus-audit.json')}
    a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
