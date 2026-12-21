"""Reference Labylex engine (Python, no UI).

A candidate is distinct from an accepted grid. Only implanted words are
returned by correction(); the exhaustive search is internal to quality
evaluation and accepts the full Lexique dictionary.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import random
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from build_pedagogical_corpus import norm, valid

VOWELS = "AEIOU"
CONSONANTS = "BCDFGHJKLMNPQRSTVWXYZ"
TARGET_PLANTS = {4: 3, 5: 4, 6: 5, 7: 5}
MIN_COMMON_LEMMAS = {4: 10, 5: 16, 6: 20, 7: 24}
MIN_COMMON_LONG_LENGTH = 7
MAX_UNUSED_FRACTION = 0.25
WORD_ATTEMPTS = 60
PATH_NODE_LIMIT = 20_000
END = ""


@dataclass(frozen=True)
class Plant:
    word: str
    lemma: str
    path: tuple[int, ...]


@dataclass(frozen=True)
class Grid:
    size: int
    letters: str
    plants: tuple[Plant, ...]


@dataclass
class Corpus:
    valid_words: frozenset[str]
    pedagogical: Mapping[str, Sequence]
    pool: tuple[str, ...]
    common: frozenset[str]
    weights: Mapping[str, float]
    trie: dict
    source: Mapping
    implant_exclusions: frozenset[str] = frozenset()
    short_pool: tuple[str, ...] = ()


@dataclass(frozen=True)
class GridQuality:
    total_words: int
    pedagogical_words: int
    common_words: int
    common_lemmas: int
    common_longest: int
    longest: int
    unused_cells: int
    unused_pedagogical_cells: int
    vowel_count: int
    implanted: int
    target: int
    lexically_accepted: bool
    accepted: bool


@lru_cache(maxsize=None)
def neighbors(size: int) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(j for j in (i-size, i+size,
                                    i-1 if i % size else -1,
                                    i+1 if i % size < size-1 else -1)
                       if 0 <= j < size*size)
                 for i in range(size*size))


def make_trie(words: Iterable[str]) -> dict:
    root = {}
    for w in words:
        node = root
        for c in w:
            node = node.setdefault(c, {})
        node[END] = w
    return root


def load_corpus(lexique_json: Path, data_dir: Path) -> Corpus:
    audit = json.loads((data_dir / "corpus-audit.json").read_text())
    raw = lexique_json.read_bytes()
    if hashlib.sha256(raw).hexdigest() != audit["sources"]["lexique_json_sha256"]:
        raise ValueError("Lexique JSON differs from the audited source")
    lexique = json.loads(raw)
    words = frozenset(norm(w) for w in set(lexique["entries"]) | set(lexique["excluded"]) if valid(w))
    with gzip.open(data_dir / "pedagogical.json.gz", "rt", encoding="utf-8") as f:
        pedagogical = json.load(f)
    pool = tuple(json.loads((data_dir / "implant-pool.json").read_text()))
    exclusions = set(audit["implant_manual_exclusions"])
    tense_exclusions = set(audit["implant_subjunctive_imperfect_exclusions"])
    quality_exclusions = set(audit["quality_manual_exclusions"])
    common = frozenset(w for w in pedagogical if w not in quality_exclusions)
    expected_pool = {w for w, v in pedagogical.items()
                     if 5 <= len(w) <= 8 and not v[4]} - exclusions - tense_exclusions
    if not (len(words) == audit["valid_words"]
            and len(pedagogical) == audit["pedagogical_after_ambiguity_filter"]
            and len(pool) == len(set(pool)) == audit["implant_pool"]
            and set(pool) == expected_pool
            and audit["implant_min_form_frequency"] is None
            and audit["quality_min_lemma_frequency"] is None
            and len(common) == audit["eligible_common_forms"]
            and set(pool) <= pedagogical.keys() <= words
            and all(not v[4] for v in pedagogical.values())
            and set(audit["weights"]) == set(VOWELS + CONSONANTS)
            and all(v > 0 for v in audit["weights"].values())):
        raise ValueError("Corpus integrity failure")
    # Production short-word whitelist is separately audited, preserving the
    # exact long-pool and audit snapshots used in historical simulations.
    short_audit = json.loads((data_dir / "short-pool-audit.json").read_text())
    short_raw = (data_dir / "implant-pool-four.json").read_bytes()
    short_pool = tuple(json.loads(short_raw))
    short_exclusions = set(short_audit["subjunctive_imperfect_exclusions"]) | set(short_audit["manual_exclusions"])
    expected_short = {w for w,v in pedagogical.items() if len(w)==4 and not v[4]} - quality_exclusions - short_exclusions
    if not (short_audit["sources"] == audit["sources"]
            and short_audit["sha256"] == hashlib.sha256(short_raw).hexdigest()
            and short_audit["allowed_sizes"] == [4,5]
            and short_audit["max_short_implants"] == 1
            and short_audit["policy"] == "fallback"
            and len(short_pool) == len(set(short_pool)) == short_audit["count"]
            and set(short_pool) == expected_short
            and set(short_pool) <= words):
        raise ValueError("Short implant corpus integrity failure")
    return Corpus(words, pedagogical, tuple(sorted(pool)), common,
                  audit["weights"], make_trie(words), audit["sources"],
                  frozenset(exclusions | tense_exclusions | short_exclusions | quality_exclusions),
                  tuple(sorted(short_pool)))


def path_word(letters: str, size: int, path: Sequence[int]) -> str | None:
    """Reject shortcuts, cell reuse, wrap-around, invalid indices and diagonals."""
    if len(letters) != size*size or not path:
        return None
    if any(type(i) is not int or not 0 <= i < len(letters) for i in path):
        return None
    if len(set(path)) != len(path):
        return None
    adj = neighbors(size)
    if any(b not in adj[a] for a, b in zip(path, path[1:])):
        return None
    return "".join(letters[i] for i in path)


def accepted_word(grid: Grid, path: Sequence[int], corpus: Corpus) -> str | None:
    """All valid Lexique forms can be found, including non-pedagogical ones."""
    word = path_word(grid.letters, grid.size, path)
    return word if word in corpus.valid_words else None


def register_submission(grid: Grid, path: Sequence[int], corpus: Corpus,
                        found_words: set[str]) -> str | None:
    """Credit each distinct playable spelling once, not each lemma once.

    Return a newly found word for the caller to award its points; duplicate
    paths to an already found spelling do not award points again.
    """
    word = accepted_word(grid, path, corpus)
    if word is None or word in found_words:
        return None
    found_words.add(word)
    return word


def correction(grid: Grid, found_words: Iterable[str]) -> list[dict]:
    """Only intended implants, exactly their original paths; no incidental word."""
    found = {norm(w) for w in found_words}
    return [{"word": p.word, "path": list(p.path), "found": p.word in found}
            for p in grid.plants]


def solve(letters: str, size: int, trie: dict,
          pedagogical: Mapping[str, Sequence] = frozenset()) -> tuple[dict, set, set]:
    """Exhaustive orthogonal search: one witness per word, all used cells."""
    if len(letters) != size*size:
        raise ValueError("Invalid grid size")
    adj = neighbors(size)
    found, used, used_pedagogical = {}, set(), set()

    def dfs(i, node, mask, path):
        child = node.get(letters[i])
        if child is None:
            return
        mask |= 1 << i
        path = path + (i,)
        if END in child:
            word = child[END]
            found.setdefault(word, path)
            used.update(path)
            if word in pedagogical:
                used_pedagogical.update(path)
        for j in adj[i]:
            if not (mask >> j) & 1:
                dfs(j, child, mask, path)

    for i in range(len(letters)):
        dfs(i, trie, 0, ())
    return found, used, used_pedagogical


def _place(word: str, board: Sequence[str], size: int, rng: random.Random,
           node_limit: int = PATH_NODE_LIMIT) -> tuple[int, ...] | None:
    """Find a compatible path without altering the board during exploration."""
    adj = neighbors(size)
    nodes = 0

    def search(path, mask, adds_cell):
        nonlocal nodes
        nodes += 1
        if nodes > node_limit:
            return None
        if len(path) == len(word):
            return path if adds_cell else None
        opts = list(adj[path[-1]]) if path else list(range(size*size))
        rng.shuffle(opts)
        c = word[len(path)]
        for i in opts:
            if not (mask >> i) & 1 and board[i] in ("", c):
                q = search(path + (i,), mask | (1 << i), adds_cell or not board[i])
                if q is not None:
                    return q
                if nodes > node_limit:
                    break
        return None

    return search((), 0, False)


def make_candidate(size: int, corpus: Corpus, rng: random.Random,
                   *, short_pool: Sequence[str] = (), short_policy: str = "none") -> Grid:
    """v4 placement method; optional short-word policies for experiments only."""
    if size not in TARGET_PLANTS:
        raise ValueError("Labylex sizes are 4, 5, 6, 7")
    if short_policy not in ("none","mixed","fallback","last_slot"):
        raise ValueError("Unknown short-word policy")
    if short_policy != "none" and (size not in (4,5) or not short_pool):
        raise ValueError("Short implants are restricted to 4x4 and 5x5")
    if short_policy == "none":
        short_pool = ()
    target = TARGET_PLANTS[size]
    board = [""] * (size*size)
    plants = []
    lemmas = set()
    short_used = False

    def try_pool(pool):
        nonlocal short_used
        for _attempt in range(WORD_ATTEMPTS):
            w = rng.choice(pool)
            lemma = corpus.pedagogical[w][0]
            if lemma in lemmas:
                continue
            path = _place(w, board, size, rng)
            if path is None:
                continue
            for i, c in zip(path, w):
                board[i] = c
            plants.append(Plant(w, lemma, path))
            lemmas.add(lemma)
            short_used = short_used or len(w)==4
            return True
        return False

    combined = corpus.pool + tuple(short_pool) if short_policy=="mixed" else corpus.pool
    for slot in range(target):
        if short_policy == "mixed" and not short_used:
            try_pool(combined)
        elif short_policy == "last_slot" and slot==target-1 and not short_used:
            if not try_pool(short_pool):
                try_pool(corpus.pool)
        else:
            if not try_pool(corpus.pool) and short_policy in ("fallback","last_slot") and not short_used:
                try_pool(short_pool)
    # Method A, as in v4: aim for 35–45% vowels with integer rounding.
    # Prior implants cannot be overwritten if their letters limit that range.
    empty = [i for i, c in enumerate(board) if not c]
    desired_vowels = rng.randint(round(size*size*.35), round(size*size*.45))
    existing_vowels = sum(c in VOWELS for c in board if c)
    v = max(0, min(len(empty), desired_vowels - existing_vowels))
    fill = (rng.choices(VOWELS, weights=[corpus.weights[c] for c in VOWELS], k=v)
            + rng.choices(CONSONANTS, weights=[corpus.weights[c] for c in CONSONANTS], k=len(empty)-v))
    rng.shuffle(fill)
    for i, c in zip(empty, fill):
        board[i] = c
    grid = Grid(size, "".join(board), tuple(plants))
    validate_implants(grid, corpus, short_pool=short_pool)
    return grid


def validate_implants(grid: Grid, corpus: Corpus, *, short_pool: Sequence[str] | None = None) -> None:
    """Check final paths, authorized pool, and the actual contribution of each implant."""
    if short_pool is None:
        short_pool = corpus.short_pool if grid.size in (4,5) else ()
    pool = set(corpus.pool) | set(short_pool)
    if sum(len(p.word)==4 for p in grid.plants)>int(bool(short_pool)) or (short_pool and grid.size not in (4,5)):
        raise ValueError("Invalid short-word implantation")
    if any(len(w)!=4 or w not in corpus.pedagogical or w not in corpus.valid_words or w in corpus.implant_exclusions for w in short_pool):
        raise ValueError("Invalid short candidate pool")
    seen_words, seen_lemmas, occupied = set(), set(), set()
    if len(grid.letters) != grid.size*grid.size or not re.fullmatch("[A-Z]+", grid.letters):
        raise ValueError("Invalid grid letters")
    if len(grid.plants) > TARGET_PLANTS[grid.size]:
        raise ValueError("Too many implants")
    for p in grid.plants:
        if (p.word not in pool or p.lemma != corpus.pedagogical[p.word][0]
                or p.word in seen_words or p.lemma in seen_lemmas
                or path_word(grid.letters, grid.size, p.path) != p.word
                or not (set(p.path) - occupied)):
            raise ValueError("Invalid implant")
        seen_words.add(p.word)
        seen_lemmas.add(p.lemma)
        occupied.update(p.path)


def measure(grid: Grid, corpus: Corpus) -> GridQuality:
    found, used, used_pedagogical = solve(grid.letters, grid.size, corpus.trie,
                                         corpus.pedagogical)
    if not {p.word for p in grid.plants} <= found.keys():
        raise ValueError("An implant is missing from the exhaustive solution")
    # Historical field name "common" now means pedagogically selected,
    # not a lexical frequency threshold.
    common = found.keys() & corpus.common
    lemmas = {corpus.pedagogical[w][0] for w in common}
    longest = max(map(len, common), default=0)
    cells = grid.size*grid.size
    unused = cells - len(used)
    # Retain the agreed unused-cell rule for ALL playable words. Also measure
    # pedagogical coverage separately to see whether it is substantially lower.
    lexical_ok = (len(lemmas) >= MIN_COMMON_LEMMAS[grid.size]
                and longest >= MIN_COMMON_LONG_LENGTH
                and unused <= cells*MAX_UNUSED_FRACTION)
    accepted = lexical_ok and len(grid.plants) == TARGET_PLANTS[grid.size]
    return GridQuality(len(found), len(found.keys() & corpus.pedagogical),
                       len(common), len(lemmas), longest, max(map(len, found), default=0),
                       unused, cells-len(used_pedagogical),
                       sum(c in VOWELS for c in grid.letters), len(grid.plants),
                       TARGET_PLANTS[grid.size], lexical_ok, accepted)


def generate_playable(size: int, corpus: Corpus, rng: random.Random,
                      max_attempts: int = 200) -> tuple[Grid, GridQuality, int]:
    """Generate an actual playable grid under the final, mandatory rules.

    A short word is permitted only as a last resort in the smaller sizes.
    Never relax the number of implants or the lexical-quality requirements.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    if size not in TARGET_PLANTS:
        raise ValueError("Labylex sizes are 4, 5, 6, 7")
    if size in (4,5) and not corpus.short_pool:
        raise ValueError("Missing audited short-word pool")
    for attempt in range(1, max_attempts+1):
        grid = make_candidate(size, corpus, rng, short_pool=corpus.short_pool if size in (4,5) else (),
                              short_policy="fallback" if size in (4,5) else "none")
        quality = measure(grid, corpus)
        if quality.accepted:
            return grid, quality, attempt
    raise RuntimeError(f"No grid met the quality thresholds after {max_attempts} attempts")
