"""Build the two Labylex dictionaries using the validated Natures corpus.
Usage: python scripts/build_pedagogical_corpus.py Lexique400.tsv lexique.json natures.js output_directory
No lexical item outside the positive Natures selection is deliberately added
except documented grammatical inflections of approved lemma/POS pairs.
The conservative implant pool additionally excludes newly added spellings
with any unrelated Lexique analysis. It is not a semantic safety guarantee.
"""
import argparse
import csv
import hashlib
import gzip
import json
import re
import unicodedata
from collections import defaultdict, Counter
from pathlib import Path

VOWELS = 'AEIOU'
# Manual review of the expanded pool: avoid ambiguous stand-alone displays.
# These forms remain in the full playable dictionary.
IMPLANT_EXCLUSIONS = {'CRISSE': 'registre vulgaire au Québec',
                      'FACIALE': 'acception sexuelle possible hors contexte',
                      'CHOUTE': 'forme familière non retenue dans Natures'}
# Extend the existing caution for CRISSE to its newly eligible verbal forms.
RISK_LEMMAS = {'CRISSER'}
# Lexique leaves the tense empty for these two attested forms of jouer.
SUBJUNCTIVE_TAG_CORRECTIONS = {('jouasse','jouer'): 'sub:imp:1', ('jouasses','jouer'): 'sub:imp:2'}
EXPAND = {'nom': {'NOM'}, 'adjectif': {'ADJ'}, 'verbe': {'VER', 'AUX'}}
# The only two non-lemma Natures entries whose base is not itself in Natures.
# Explicitly preserve their adjective relationship; never expand other POS.
INFLECTED_SEEDS = {('mauvaise', 'ADJ'): 'mauvais', ('ouverte', 'ADJ'): 'ouvert'}
OTHER = {
    'adverbe': {'ADV'}, 'interjection': {'ONO'}, 'onomatopée': {'ONO'},
    'préposition': {'PRE'}, 'coordination': {'CON'}, 'subordination': {'CON'},
    'pronom:personnel': {'PRO:per'}, 'pronom:adverbial': {'PRO:per','ADV'},
    'pronom:indéfini': {'PRO:ind'}, 'pronom:démonstratif': {'PRO:dem'},
    'pronom:relatif': {'PRO:rel'}, 'pronom:possessif': {'PRO:pos'},
    'pronom:interrogatif': {'PRO:int'},
    'déterminant:indéfini': {'ADJ:ind'}, 'déterminant:possessif': {'ADJ:pos'},
    'déterminant:démonstratif': {'ADJ:dem'}, 'déterminant:interrogatif': {'ADJ:int'},
    'déterminant:exclamatif': {'ADJ:int'}, 'déterminant:article défini': {'ART:def'},
    'déterminant:article indéfini': {'ART:ind'},
    'déterminant:article contracté': {'ART:def','PRE'},
    'déterminant:article partitif': {'ART:ind','ART:def'},
}
def exact(s):
    # Preserve the accents during lexical matching.
    return unicodedata.normalize('NFC', s).lower().replace('œ','oe').replace('æ','ae')

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.upper().replace('Œ','OE').replace('Æ','AE')) if not unicodedata.combining(c))

def valid(s):
    return s.isalpha() and bool(re.fullmatch('[A-Z]{4,49}', norm(s)))

def freq(s):
    return float(s or 0)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n',encoding='utf-8')

def build(tsv, jpath, npath, out, min_implant_length=5):
    if min_implant_length not in (4,5):
        raise ValueError('Implants must have at least four or five letters')
    out.mkdir(parents=True,exist_ok=True)
    j=json.loads(jpath.read_text(encoding='utf-8-sig'))
    n=json.JSONDecoder().raw_decode(npath.read_text(encoding='utf-8-sig').split('window.NATURES_DATA =',1)[1].lstrip())[0]
    with tsv.open(encoding='utf-8-sig',newline='') as f:
        rows=[(exact(r['1_Mot']), exact(r['4_Lemme']), r['5_Cgram'],
               freq(r['10_FreqMot']), freq(r['11_FreqOrtho']), freq(r['12_FreqLemme']), r['9_InfoVER'])
              for r in csv.DictReader(f,delimiter='\t')]
    # Verify both representations give exactly the same playable dictionary.
    words={norm(w) for w in set(j['entries'])|set(j['excluded']) if valid(w)}
    from_tsv={norm(w) for w,l,g,f,fo,fl,tags in rows if valid(w)}
    assert words == from_tsv, (len(words-from_tsv),len(from_tsv-words))
    index=defaultdict(list)
    by_normal=defaultdict(list)
    for r in rows:
        index[r[0]].append(r)
        if valid(r[0]): by_normal[norm(r[0])].append(r)
    direct={norm(w) for w,cs in n if valid(w)} & words
    approved_exact=defaultdict(set)
    anchors=defaultdict(set)
    seed_misses=[]
    exceptions=[]
    for w,cs in n:
        x=exact(w)
        for c in cs:
            allowed=(EXPAND|OTHER).get(c,set())
            approved_exact[x].update(allowed)
            if c not in EXPAND: continue
            analyses=[r for r in index[x] if r[2] in EXPAND[c]]
            if not analyses: seed_misses.append([w,c]); continue
            for _,l,g,*_ in analyses:
                if x==l or INFLECTED_SEEDS.get((x,g))==l:
                    anchors[l,g].add(x)
                    if x!=l: exceptions.append([w,l,g])
    # Match the attested form, not a homograph from another lexical family.
    matched=defaultdict(list)
    expanded_by_pos=defaultdict(set)
    for r in rows:
        w,l,g,f,fo,fl,tags=r
        if not valid(w): continue
        v=norm(w)
        if (l,g) in anchors:
            expanded_by_pos[g].add(v)
            matched[v].append(r)
        elif g in approved_exact.get(w,set()):
            matched[v].append(r)
    pedagogical=direct|set(matched)
    assert pedagogical<=words
    new=pedagogical-direct
    ambiguous_new=set()
    for w in new:
        if any((l,g) not in anchors and g not in approved_exact.get(x,set())
               for x,l,g,*_ in by_normal[w]):
            ambiguous_new.add(w)
    # Retain frequencies only as reference metadata, not a selection filter.
    # Choose one attested canonical lemma per normalized form.
    data={}
    for w in sorted(pedagogical):
        rs=matched[w]
        if rs:
            best=max(rs,key=lambda r:(r[3],r[5],r[1],r[2]))
            lem=norm(best[1]) if valid(best[1]) or best[1].isalpha() else w
            data[w]=[lem,best[3],best[5],int(w in direct),int(w in ambiguous_new)]
        else:
            # Validated Natures word, but the Lexique class does not align.
            # Keep the direct Natures form, but never propagate it.
            data[w]=[w,0,0,1,0]
    candidates={w for w,(l,f,fl,d,a) in data.items() if min_implant_length<=len(w)<=8 and not a}
    # Exclude an imperfect subjunctive only if EVERY approved analysis of
    # the normalized spelling belongs exclusively to this verbal tense.
    # A homograph in another authorized tense or grammatical category
    # remains eligible (e.g. FINIT = finit / finît).
    def subjunctive_imperfect_only(analyses):
        return bool(analyses) and all(
            g in {'VER','AUX'} and bool(tokens := [x for x in tags.split(',') if x])
            and all(x.startswith('sub:imp:') for x in tokens)
            for _,_,g,_,_,_,tags in analyses)
    def corrected_tags(row):
        w,l,g,f,fo,fl,tags=row
        if g=='VER' and not tags and (w,l) in SUBJUNCTIVE_TAG_CORRECTIONS:
            tags=SUBJUNCTIVE_TAG_CORRECTIONS[w,l]
        return w,l,g,f,fo,fl,tags
    subjunctive_exclusions={w for w in candidates if subjunctive_imperfect_only(
        [corrected_tags(row) for row in matched[w]])}
    manual_exclusions={w:IMPLANT_EXCLUSIONS.get(w,'famille déjà signalée : registre vulgaire au Québec')
                       for w,v in data.items() if not v[4] and (w in IMPLANT_EXCLUSIONS or v[0] in RISK_LEMMAS)}
    pool=candidates-manual_exclusions.keys()-subjunctive_exclusions
    # Exactly preserve the well-tested v4 weighting method A.
    weights=Counter()
    for w,v in j['entries'].items():
        if not w.isalpha() or not re.fullmatch('[A-Z]+',norm(w)): continue
        f=freq(v[2])
        if f>0:
            for c in norm(w): weights[c]+=f
    # Auditable snapshot, with a preferred approved lexical lemma per form.
    # Every form in the pedagogical selection contributes to diversity,
    # regardless of frequency, except the previously flagged risk spellings.
    # The tense exclusion applies to implantation only.
    common={w for w,(l,f,fl,d,a) in data.items() if not a and w not in manual_exclusions}
    report={
       'sources':{'lexique_tsv_sha256':digest(tsv),'lexique_json_sha256':digest(jpath),'natures_sha256':digest(npath)},
       'source_rows':len(rows),'natures_entries':len(n),'valid_words':len(words),'initial_natures':len(direct),
       'pedagogical':len(pedagogical),'added':len(new),'anchors':len(anchors),
       'new_ambiguous':len(ambiguous_new),'eligible_common_forms':len(common),
       'seed_class_mismatches':seed_misses,'inflected_seed_exceptions':exceptions,
       'direct_no_matched_analysis':sorted(w for w in direct if not matched[w]),
       'new_by_pos_overlapping':{g:len(v-direct) for g,v in expanded_by_pos.items()},
       'implant_min_form_frequency':None,
       'quality_min_lemma_frequency':None,
       'implant_candidates_before_manual_exclusions':len(candidates),
       'implant_subjunctive_imperfect_exclusions':sorted(subjunctive_exclusions),
       'implant_manual_exclusions':{w:manual_exclusions[w] for w in sorted(candidates & manual_exclusions.keys())},
       'quality_manual_exclusions':{w:manual_exclusions[w] for w in sorted(manual_exclusions)},
       'implant_pool':len(pool),'implant_pool_direct':len(pool&direct),
       'implant_pool_added':len(pool-direct),
       'pool_by_length':dict(Counter(map(len,pool))),
       'frequency_comparison':{str(t):sum(min_implant_length<=len(w)<=8 and f>=t and not a for w,(l,f,fl,d,a) in data.items()) for t in (1,2,5,10,20)},
       'excluded_ambiguous_by_length':sum(min_implant_length<=len(w)<=8 for w in ambiguous_new),
       'weights':dict(weights),
       'natures_missing_playable':sorted(w for w,cs in n if valid(w) and norm(w) not in words),
    }
    if min_implant_length != 5:
        report['implant_pool_min_length']=min_implant_length
    safe_data={w:v for w,v in data.items() if not v[4]}
    assert len(safe_data)==len(pedagogical)-len(ambiguous_new)
    assert direct<=safe_data.keys() and pool<=safe_data.keys() and common<=safe_data.keys()
    report['pedagogical_after_ambiguity_filter']=len(safe_data)
    report['added_after_ambiguity_filter']=len(safe_data)-len(direct)
    raw_natures=npath.read_bytes()
    report['natures_git_blob']=hashlib.sha1(b'blob '+str(len(raw_natures)).encode()+b'\0'+raw_natures).hexdigest()
    report['pool_distinct_lemmas']=len({data[w][0] for w in pool})
    report['common_distinct_lemmas']=len({data[w][0] for w in common})
    dump(out/'pedagogical.json',safe_data)
    (out/'pedagogical.json.gz').write_bytes(gzip.compress((out/'pedagogical.json').read_bytes(),mtime=0))
    dump(out/'implant-pool.json',sorted(pool))
    dump(out/'valid-words.json',sorted(words))
    (out/'corpus-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (out/'implant-review.tsv').write_text('word\tlemma\tform_frequency\tlemma_frequency\tsource\n'+'\n'.join(
        '\t'.join(map(str,[w,*data[w][:3], 'Natures' if w in direct else 'inflection'])) for w in sorted(pool))+'\n',encoding='utf-8')
    (out/'ambiguous-review.tsv').write_text('word\tapproved_analyses\tall_analyses\n'+'\n'.join(
        w+'\t'+repr(matched[w])+'\t'+repr(by_normal[w]) for w in sorted(ambiguous_new) if min_implant_length<=len(w)<=8)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('tsv','lexique_json','natures_js','output'): p.add_argument(name,type=Path)
    p.add_argument('--min-implant-length',type=int,choices=(4,5),default=5)
    a=p.parse_args()
    build(a.tsv,a.lexique_json,a.natures_js,a.output,a.min_implant_length)
