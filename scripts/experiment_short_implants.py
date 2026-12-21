"""Paired candidate-draw experiment for a maximum of one 4-letter implant.

All four policies use the same per-candidate seed, unchanged public
dictionary and criteria, and the same approved long-word pool. No policy
is adopted by running this experiment.
"""
import argparse
import hashlib
import json
import random
import statistics
import time
from pathlib import Path
from collections import Counter
from labylex_engine import (TARGET_PLANTS, load_corpus, make_candidate, measure,
                            validate_implants, correction)
POLICIES = ('none','mixed','fallback','last_slot')

def run(corpus, short, draws, seed):
    groups=[]
    for n in (4,5):
        for mode in POLICIES:
            target=TARGET_PLANTS[n]
            start=time.perf_counter()
            count=Counter()
            accepted_count=Counter()
            accepted_richness=[]
            complete_richness=[]
            total_richness=[]
            paths=0
            grids=set()
            target_short=0
            for i in range(draws):
                rng=random.Random(seed+n*100000+i)
                grid=make_candidate(n,corpus,rng,short_pool=short,short_policy=mode)
                q=measure(grid,corpus)
                validate_implants(grid,corpus,short_pool=short if mode!='none' else ())
                assert len({p.lemma for p in grid.plants})==len(grid.plants)
                k=sum(len(p.word)==4 for p in grid.plants)
                assert k<=1
                assert mode!='none' or k==0
                paths+=len(grid.plants)
                for p in grid.plants:
                    assert ''.join(grid.letters[j] for j in p.path)==p.word
                    assert len(set(p.path))==len(p.path)
                    assert all(abs(a//n-b//n)+abs(a%n-b%n)==1 for a,b in zip(p.path,p.path[1:]))
                    assert p.word in corpus.valid_words
                assert len(correction(grid,[]))==len(grid.plants)
                count[(q.implanted,k)]+=1
                grids.add(grid.letters)
                total_richness.append(q.common_lemmas)
                if q.lexically_accepted:
                    accepted_count[(q.implanted,k)]+=1
                    accepted_richness.append(q.common_lemmas)
                    if q.implanted==target:
                        complete_richness.append(q.common_lemmas)
                        target_short+=k
            total_accepted=sum(accepted_count.values())
            complete=sum(v for (c,k),v in count.items() if c==target)
            strict=sum(v for (c,k),v in accepted_count.items() if c==target)
            g={'size':n,'policy':mode,'draws':draws,'target':target,'unique_boards':len(grids),
               'all_average_implants':round(sum(c*v for (c,k),v in count.items())/draws,4),
               'all_target_reached':complete,
               'all_short_used':sum(v for (c,k),v in count.items() if k),
               'all_average_pedagogical_lemmas':round(statistics.mean(total_richness),3),
               'accepted_lexically':total_accepted,
               'accepted_with_full_target':strict,
               'accepted_average_implants':round(sum(c*v for (c,k),v in accepted_count.items())/total_accepted,4) if total_accepted else None,
               'accepted_average_pedagogical_lemmas':round(statistics.mean(accepted_richness),3) if accepted_richness else None,
               'strict_average_pedagogical_lemmas':round(statistics.mean(complete_richness),3) if complete_richness else None,
               'strict_with_short_word':target_short,'paths_verified':paths,
               'elapsed_seconds':round(time.perf_counter()-start,3)}
            print(n,mode,'full target',complete,'quality',total_accepted,'both',strict,'strict short',target_short,flush=True)
            groups.append(g)
    return {'experiment':'one_4_letter_implant','seed':seed,'draws_per_policy_and_size':draws,
            'long_pool':len(corpus.pool),'short_pool':len(short),'groups':groups}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lexique_json',type=Path)
    p.add_argument('short_pool_json',type=Path)
    p.add_argument('--data-dir',type=Path,default=Path('data'))
    p.add_argument('--draws',type=int,default=1000)
    p.add_argument('--seed',type=int,default=20261222000)
    p.add_argument('--output',type=Path,default=Path('simulation-short-implants.json'))
    a=p.parse_args()
    if a.draws<1: p.error('--draws must be positive')
    c=load_corpus(a.lexique_json,a.data_dir)
    short=tuple(json.loads(a.short_pool_json.read_text()))
    assert short==tuple(sorted(set(short)))
    assert all(len(w)==4 and w in c.pedagogical and w in c.valid_words for w in short)
    r=run(c, short, a.draws, a.seed)
    r['input_sha256']={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in
                       [a.data_dir/'implant-pool.json',a.data_dir/'pedagogical.json.gz',a.data_dir/'corpus-audit.json',a.short_pool_json]}
    a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
