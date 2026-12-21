# Labylex — corpus pédagogique (étape 1, seuil validé)

Le corpus Natures validé (blob Git `e66b99f30cadf8db04b313a479d60678188702df`, 5 765 entrées) est la seule source positive. Les formes sont recherchées dans Lexique 4.00 par couple lemme / nature grammaticale, en conservant les accents au moment de la jointure. Les deux adjectifs « mauvaise » et « ouverte » autorisent explicitement les familles adjectivales de « mauvais » et « ouvert ». Les graphies identiques après retrait des accents sont fusionnées uniquement à la fin.

Sources : Lexique 4, Boris New, Christophe Pallier, G. Schalchli, J. Bourgin et M. Gimenes (2026), [Lexique 4: A major upgrade of the “Lexique” French lexical database](https://www.lexique.org/), Behavior Research Methods, 58(5), 140. Les données dérivées de Lexique 4 sont mises à disposition sous [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Modifications : restriction au corpus Natures, regroupement des formes et normalisation pour le jeu, calcul d'une sélection prudente pour implantation. Les fichiers d'origine fournis restent inchangés.

## Fichiers
- `pedagogical.json.gz` : corpus JSON compressé, 29 002 formes normalisées. Chaque clé correspond à [lemme normalisé retenu, fréquence de la forme dans l'analyse retenue, fréquence de ce lemme, présence directe dans Natures (0/1), indicateur d'ambiguïté (0 dans ce fichier)].
- `implant-pool.json` : 4 304 formes de longueur 5–8, de fréquence attestée >= 1, dont 1 788 inflexions nouvellement admises, après la mise à l’écart de deux graphies lors de la relecture.
- `corpus-audit.json` : comptages, contrôles et empreintes des trois sources.
- `../scripts/build_pedagogical_corpus.py` : reconstruction à partir des deux fichiers Lexique fournis et de Natures.
- `../scripts/test_pedagogical_corpus.py` : tests de non-régression sur un petit corpus synthétique.

Les 3 047 nouvelles graphies ambiguës (au moins une analyse non issue de Natures) sont mises de côté pour la sélection pédagogique, même lorsqu'un sens courant existe. Le lexique de validation reste intégral, avec 154 419 graphies normalisées jouables de 4 à 49 lettres. La comparaison TSV / JSON fournit exactement le même ensemble. Les mots de 5 à 8 lettres sont sélectionnés selon la fréquence de la forme (et non celle du lemme). Le seuil de fréquence de la forme est fixé à 1 après validation de Pierre ; le seuil de fréquence du lemme pour mesurer la qualité des grilles reste 10 (critère inchangé, distinct de la sélection des implants).

Contrôle complémentaire : lecture de la sélection initiale (1 218) et des 3 088 nouveaux candidats, et rapprochement avec l'ancien audit Wiktionnaire du dépôt. Les marques sur des sens secondaires ne sont pas assimilées automatiquement à une exclusion (par exemple « amour », « faire », « panier »). Cet audit précédent signale à tort certaines flexions ordinaires en all_flagged (conclu, états, nôtres, parte) : leurs analyses autorisées ont été vérifiées. Deux flexions nouvelles sont écartées de l'implantation par prudence : CRISSE (registre vulgaire au Québec) et FACIALE (acception sexuelle possible hors contexte). Elles restent des réponses valides ; cette exclusion ne modifie pas le corpus pédagogique de 29 002 formes. La sélection positive et le contrôle de graphie réduisent les risques, mais ne garantissent pas l'absence de polysémie, d'homonymes inconnus, ou de mots problématiques apparus fortuitement dans une grille.

Aucune modification de l'interface ou du générateur de grilles ; les simulations du moteur sont l'étape suivante.
