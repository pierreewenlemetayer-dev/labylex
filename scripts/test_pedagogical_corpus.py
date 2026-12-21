"""Small independent regression fixtures for the Natures/Lexique join."""
import csv, json, tempfile, unittest
from pathlib import Path
from build_pedagogical_corpus import build, norm

class CorpusTest(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(norm('cœur'), 'COEUR')
        self.assertEqual(norm('pêche'), 'PECHE')
        self.assertEqual(norm('Noël'), 'NOEL')
    def test_positive_join_and_homographs(self):
        rows=[
            ('chanter','chanter','VER',20,20,50),
            ('chantaient','chanter','VER',1,1,50),
            ('chante','chanter','VER',11,11,50),
            ('chante','chant','NOM',0.1,11,1),
            ('pêche','pêche','NOM',20,20,22),
            ('pêches','pêche','NOM',15,15,22),
            ('peche','pecher','VER',12,12,30),
            ('peches','pecher','VER',12,12,30),
            ('fleur','fleur','NOM',20,20,40),
            ('fleurs','fleur','NOM',15,15,40),
            ('mauvaise','mauvais','ADJ',20,20,40),
            ('mauvaises','mauvais','ADJ',15,15,40),
            ('mauvais','mauvais','ADJ',15,15,40),
            ('mauvais','mauvais','NOM',1,15,1),
            ('chanson','chanson','NOM',20,20,20),
            ('chanteur','chanteur','NOM',20,20,20),
            ('chantons','chanter','VER',1,1,50),
            ('chantes','chanter','VER',0.999,0.999,50),
            ('allo','allo','ONO',2,2,2),
            ('crisser','crisser','VER',2,2,5),
            ('crisse','crisser','VER',1.5,1.5,5),
        ]
        cols=['1_Mot','4_Lemme','5_Cgram','10_FreqMot','11_FreqOrtho','12_FreqLemme']
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with (root/'lex.tsv').open('w',newline='') as f:
                wr=csv.writer(f,delimiter='\t');wr.writerow(cols);wr.writerows(rows)
            (root/'lex.json').write_text(json.dumps({'entries':{w:[l,g,fl] for w,l,g,f,fo,fl in rows},'excluded':[]}))
            (root/'natures.js').write_text('window.NATURES_DATA = '+json.dumps(
               [['chanter',['verbe']],['pêche',['nom']],['fleur',['nom']],['mauvaise',['adjectif']],['crisser',['verbe']]])+';')
            result=build(root/'lex.tsv',root/'lex.json',root/'natures.js',root/'out')
            pedagogical=json.loads((root/'out/pedagogical.json').read_text())
            pool=set(json.loads((root/'out/implant-pool.json').read_text()))
            valid=set(json.loads((root/'out/valid-words.json').read_text()))
            self.assertTrue({'CHANTAIENT','CHANTONS','MAUVAISES','FLEURS','PECHE'}<=pedagogical.keys())
            self.assertTrue({'CHANTE','PECHES','MAUVAIS','CHANTEUR','CHANSON'}<=valid)
            self.assertTrue({'CHANTE','PECHES','MAUVAIS','CHANTEUR','CHANSON'}.isdisjoint(pedagogical))
            self.assertTrue({'CHANTER','FLEURS'}<=pool)
            self.assertIn('CHANTONS',pool)
            self.assertNotIn('CHANTES',pool)
            self.assertNotIn('CHANTAIENT',pool)
            self.assertIn('CRISSE',valid)
            self.assertNotIn('CRISSE',pool)
            self.assertIn('CRISSE',result['implant_manual_exclusions'])
            self.assertEqual(result['added_after_ambiguity_filter'],6)

if __name__=='__main__': unittest.main()
