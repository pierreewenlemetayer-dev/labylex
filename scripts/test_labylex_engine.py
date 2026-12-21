"""Regression tests for the engine, independent exhaustive enumeration included."""
import random
import unittest
from unittest.mock import patch
from pathlib import Path
from collections import Counter
from labylex_engine import (
    Corpus, Grid, Plant, TARGET_PLANTS, accepted_word, correction, generate_playable,
    load_corpus, make_candidate, make_trie, measure, path_word, solve, validate_implants, register_submission
)


def fixture(words, pool):
    data = {w:[w, 1, 10, 1, 0] for w in pool}
    return Corpus(frozenset(words), data, tuple(pool), frozenset(pool),
                  {c:1 for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, make_trie(words), {})


class EngineTest(unittest.TestCase):
    def test_paths(self):
        letters = 'ABCDEFGHIJKLMNOP'
        self.assertEqual(path_word(letters, 4, (0, 1, 5, 6, 10)), 'ABFGK')
        for path in ((0, 5), (3, 4), (0, 1, 0), (-1, 0), (15, 16), (0, 2),
                     (0, True), (0, 1.0), ()):
            self.assertIsNone(path_word(letters, 4, path))

    def test_solver_against_independent_enumeration(self):
        rng = random.Random(219)
        for n in (2, 3):
            for _ in range(25):
                b = ''.join(rng.choices('ABC', k=n*n))
                independent = {}
                def walk(path):
                    word = ''.join(b[i] for i in path)
                    if len(path) >= 4:
                        independent.setdefault(word, []).append(tuple(path))
                    for i in range(n*n):
                        last = path[-1]
                        if i not in path and abs(last//n-i//n)+abs(last%n-i%n)==1:
                            walk(path+[i])
                for i in range(n*n):
                    walk([i])
                # Choose a subset of real paths, and an impossible word.
                selected = {w for w in independent if rng.random() < .22} | {'ZZZZ'}
                pedagogical = {w for w in selected if w.startswith('A')}
                found, used, safe = solve(b, n, make_trie(selected), pedestrian(pedagogical))
                expected = selected & independent.keys()
                self.assertEqual(set(found), expected)
                self.assertEqual(used, {i for w in expected for p in independent[w] for i in p})
                self.assertEqual(safe, {i for w in expected & pedagogical for p in independent[w] for i in p})
                for w, p in found.items():
                    self.assertIn(p, independent[w])

    def test_correction_is_not_the_solver(self):
        # Deliberately plant FLEUR (5). A second valid incidental word, LIRE,
        # is credited as a solution, but never appears in correction.
        b = 'FLEUXIRRAXXXXXXXXX'[:16]
        grid = Grid(4, b, (Plant('FLEUR','FLEUR',(0,1,2,3,7)),))
        corpus = fixture({'FLEUR','LIRE'},{'FLEUR'})
        validate_implants(grid, corpus)
        self.assertEqual(accepted_word(grid,(0,1,2,3,7),corpus),'FLEUR')
        self.assertEqual(accepted_word(grid,(1,5,6,2),corpus),'LIRE')
        self.assertEqual(correction(grid,['LIRE']),[{'word':'FLEUR','path':[0,1,2,3,7],'found':False}])
        self.assertEqual(correction(grid,['LIRE','fleur']),[{'word':'FLEUR','path':[0,1,2,3,7],'found':True}])
        self.assertIsNone(accepted_word(grid,(0,5,6,2),corpus))

    def test_preserve_original_path_even_if_alternative_exists(self):
        grid = Grid(4,'AAAAAAAAAAAAAAAA',(Plant('AAAAA','AAAAA',(15,14,13,12,8)),))
        corpus = fixture({'AAAAA'}, {'AAAAA'})
        validate_implants(grid, corpus)
        self.assertEqual(accepted_word(grid,(0,1,2,3,7),corpus),'AAAAA')
        self.assertEqual(correction(grid,['AAAAA'])[0]['path'],[15,14,13,12,8])

    def test_distinct_inflections_score_separately(self):
        grid = Grid(4,"CHANARETXXXXXXXX",(Plant("CHANTER","CHANTER",(0,1,2,3,7,6,5)),))
        corpus = fixture({"CHANT","CHANTER","CHANTERA"},{"CHANTER"})
        found=set()
        path=(0,1,2,3,7,6,5,4)
        for n,w in [(5,"CHANT"),(7,"CHANTER"),(8,"CHANTERA")]:
            self.assertEqual(register_submission(grid,path[:n],corpus,found),w)
        self.assertEqual(found,{"CHANT","CHANTER","CHANTERA"})
        self.assertIsNone(register_submission(grid,path[:7],corpus,found))
        self.assertEqual(len(correction(grid,found)),1)
        self.assertTrue(correction(grid,found)[0]["found"])

    def test_short_word_constraint(self):
        corpus=fixture({"AAAAA","AAAAB","AAAA","AAAB"},{"AAAAA","AAAAB"})
        for w in ("AAAA","AAAB"):
            corpus.pedagogical[w]=[w,1,1,1,0]
        short=("AAAA","AAAB")
        for mode in ("mixed","fallback","last_slot"):
            grid=make_candidate(4,corpus,random.Random(13),short_pool=short,short_policy=mode)
            self.assertLessEqual(sum(len(p.word)==4 for p in grid.plants),1)
            validate_implants(grid,corpus,short_pool=short)
        with self.assertRaises(ValueError):
            make_candidate(6,corpus,random.Random(13),short_pool=short,short_policy="mixed")
        grid=Grid(4,"AAAAAAAAAAAAAAAB",(Plant("AAAA","AAAA",(0,1,2,3)),Plant("AAAB","AAAB",(12,13,14,15))))
        with self.assertRaises(ValueError):
            validate_implants(grid,corpus,short_pool=short)

    def test_insufficient_quality_never_silently_accepted(self):
        corpus = fixture({'AAAAA'}, {'AAAAA'})
        with self.assertRaises(RuntimeError):
            generate_playable(6, corpus, random.Random(5),max_attempts=2)

    def test_complete_implant_count_is_mandatory(self):
        b="ABCDEFGHIJKLMNOP"
        path=(0,1,2,3,7,6,5,4,8,9,10,11,15,14,13,12)
        words={"".join(b[j] for j in path[i:i+4]) for i in range(11)}
        words.add("".join(b[j] for j in path[:7]))
        a,bword=("".join(b[j] for j in p) for p in (path[:5],path[5:10]))
        words.update((a,bword))
        corpus=fixture(words, (a,bword))
        corpus.pedagogical={w:[w,1,1,1,0] for w in words}
        corpus.common=frozenset(words)
        corpus.short_pool=tuple(w for w in words if len(w)==4)
        grid=Grid(4,b,(Plant(a,a,path[:5]),Plant(bword,bword,path[5:10])))
        q=measure(grid,corpus)
        self.assertTrue(q.lexically_accepted)
        self.assertFalse(q.accepted)
        # A lexically excellent incomplete board is never returned to the player.
        with patch("labylex_engine.make_candidate",return_value=grid) as make:
            with self.assertRaises(RuntimeError):
                generate_playable(4,corpus,random.Random(1),max_attempts=3)
            self.assertEqual(make.call_count,3)
            self.assertEqual(make.call_args.kwargs["short_policy"],"fallback")

    def test_duplicate_lemma_or_unchanged_plant_rejected(self):
        corpus = fixture({'AAAAA','AAAAAA'},{'AAAAA','AAAAAA'})
        corpus.pedagogical['AAAAAA'][0] = 'AAAAA'
        grid = Grid(4,'AAAAAAAAAAAAAAAA',(
            Plant('AAAAA','AAAAA',(0,1,2,3,7)),
            Plant('AAAAAA','AAAAA',(4,5,6,7,11,15))))
        with self.assertRaises(ValueError):
            validate_implants(grid,corpus)
        corpus.pedagogical['AAAAAA'][0] = 'AAAAAA'
        # Second shorter word would add no tile.
        grid = Grid(4,'AAAAAAAAAAAAAAAA',(
            Plant('AAAAAA','AAAAAA',(0,1,2,3,7,6)),
            Plant('AAAAA','AAAAA',(0,1,2,3,7))))
        with self.assertRaises(ValueError):
            validate_implants(grid,corpus)


def pedestrian(words):
    return {w:[w,1,10,1,0] for w in words}


if __name__ == '__main__':
    unittest.main()
