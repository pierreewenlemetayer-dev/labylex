"""Small reproducible integration test, not the 4,000-grid final simulation."""
import argparse
import json
import random
import statistics
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from labylex_engine import (TARGET_PLANTS, MIN_COMMON_LEMMAS, accepted_word,
                            correction, load_corpus, make_candidate, measure,
                            path_word, validate_implants, solve, MIN_COMMON_LONG_LENGTH, MAX_UNUSED_FRACTION)


def pilot(corpus, per_size=100):
    groups = []
    for n, target in TARGET_PLANTS.items():
        rng = random.Random(2026122100+n)
        boards = set()
        rows = []
        diagnostic = {'lemma_frequency_1': [], 'all_pedagogical': []}
        plants = 0
        sample = None
        started = time.monotonic()
        for i in range(per_size):
            grid = make_candidate(n, corpus, rng)
            validate_implants(grid, corpus)
            q = measure(grid, corpus)
            rows.append(q)
            # Diagnostic only, never changes the acceptance policy.
            all_found, _, _ = solve(grid.letters, n, corpus.trie, corpus.pedagogical)
            for key, threshold in (('lemma_frequency_1',1), ('all_pedagogical',0)):
                safe = [w for w in all_found if w in corpus.pedagogical and corpus.pedagogical[w][2] >= threshold and w not in corpus.implant_exclusions]
                distinct = len({corpus.pedagogical[w][0] for w in safe})
                longest = max(map(len,safe),default=0)
                diagnostic[key].append((distinct,longest,q.unused_cells <= n*n*MAX_UNUSED_FRACTION))
            boards.add(grid.letters)
            plants += len(grid.plants)
            words = [p.word for p in grid.plants]
            yes = set(words[::2])
            c = correction(grid, yes)
            assert [r['word'] for r in c] == words
            assert len({p.lemma for p in grid.plants}) == len(grid.plants)
            for p, r in zip(grid.plants, c):
                assert accepted_word(grid, p.path, corpus) == p.word
                assert r['path'] == list(p.path) and r['found'] == (p.word in yes)
            if sample is None or (q.lexically_accepted and len(grid.plants)==target and not sample['quality']['lexically_accepted']):
                sample = {'letters':[grid.letters[i:i+n] for i in range(0,n*n,n)],
                          'implanted':c,'quality':asdict(q)}
        def mean(attribute):
            return round(statistics.mean(getattr(r,attribute) for r in rows),3)
        group = {'size':n,'target':target,'draws':per_size,'paths_verified':plants,
                 'implant_count_distribution':dict(sorted(Counter(r.implanted for r in rows).items())),
                 'average_implants':mean('implanted'),'unique_boards':len(boards),
                 'accepted':sum(r.lexically_accepted for r in rows),
                 'common_lemma_minimum':MIN_COMMON_LEMMAS[n],
                 'average_common_lemmas':mean('common_lemmas'),
                 'average_pedagogical_words':mean('pedagogical_words'),
                 'average_total_words':mean('total_words'),
                 'average_unused_pct':round(100*mean('unused_cells')/(n*n),2),
                 'average_unused_pedagogical_pct':round(100*mean('unused_pedagogical_cells')/(n*n),2),
                 'vowel_range_with_rounding': [round(n*n*.35),round(n*n*.45)],
                 'in_vowel_range':sum(round(n*n*.35)<=r.vowel_count<=round(n*n*.45) for r in rows),
                 'elapsed_seconds':round(time.monotonic()-started,3),'sample':sample,
                 'alternative_quality_diagnostic':{key:{
                     'average_distinct_lemmas':round(statistics.mean(r[0] for r in vals),3),
                     'accepted_same_minimum':sum(r[0]>=MIN_COMMON_LEMMAS[n] and r[1]>=MIN_COMMON_LONG_LENGTH and r[2] for r in vals),
                     'accepted_by_minimum':{str(k):sum(r[0]>=k and r[1]>=MIN_COMMON_LONG_LENGTH and r[2] for r in vals) for k in range(3,MIN_COMMON_LEMMAS[n]+1)},
                     'with_long_word':sum(r[1]>=MIN_COMMON_LONG_LENGTH for r in vals)
                 } for key,vals in diagnostic.items()}}
        groups.append(group)
        print(n, 'accepted',group['accepted'],'implants',group['implant_count_distribution'],
              'mean common lemmas',group['average_common_lemmas'],flush=True)
    return {'kind':'pilot','source':corpus.source,'valid_words':len(corpus.valid_words),
            'pedagogical_forms':len(corpus.pedagogical),'pool':len(corpus.pool),
            'common_forms':len(corpus.common),'groups':groups}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('lexique_json',type=Path)
    p.add_argument('--data-dir',type=Path,default=Path('data'))
    p.add_argument('--output',type=Path,default=Path('engine-pilot.json'))
    p.add_argument('--per-size',type=int,default=100)
    a=p.parse_args()
    if a.per_size<1: p.error('--per-size must be positive')
    c=load_corpus(a.lexique_json,a.data_dir)
    r=pilot(c,a.per_size)
    a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
