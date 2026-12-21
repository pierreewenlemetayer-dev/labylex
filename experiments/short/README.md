# Labylex — essai d'un mot de quatre lettres

Expérience historique ayant conduit à l'adoption de la stratégie fallback. Les grilles 4×4 et 5×5 sont les seules concernées, au maximum un implant de quatre lettres par grille. Le corpus de réponse, les seuils qualitatifs, les pondérations de lettres et les objectifs 3/4 implants ne changent pas.

## Corpus
`implant-pool-four.json` contient 444 formes de quatre lettres issues du corpus pédagogique validé, sans filtre de fréquence. La procédure de constitution, les exclusions de registre déjà documentées et l'exclusion du subjonctif imparfait exclusif sont les mêmes que pour les mots de 5 à 8 lettres. Les 10 770 formes longues sont inchangées.

Pour reproduire la liste courte, construire dans un dossier expérimental les implants de 4 à 8 lettres :
```bash
python scripts/build_pedagogical_corpus.py Lexique400.tsv lexique.json natures.js /tmp/labylex-4-8 --min-implant-length 4
python -c 'import json; import sys; a=json.load(open(sys.argv[1])); print(json.dumps(sorted(w for w in a if len(w)==4),separators=(",",":")))' /tmp/labylex-4-8/implant-pool.json > experiments/short/implant-pool-four.json
python scripts/experiment_short_implants.py lexique.json experiments/short/implant-pool-four.json --output simulation-short-implants.json
```

## Comparaison (8 000 tirages)
1 000 grilles par politique et par format, mêmes graines par candidat :
- none : mots de 5 à 8 lettres exclusivement (moteur actuel).
- mixed : tirage parmi toutes les longueurs jusqu'à utilisation éventuelle d'un mot de quatre lettres.
- fallback : essai prioritaire de mots de 5 à 8 lettres ; si les 60 tentatives d'un emplacement échouent, possibilité de tirer un mot de quatre lettres si aucun n'a été implanté.
- last_slot : réserver en priorité un mot de quatre lettres au dernier emplacement (avec recours possible avant si nécessaire).

| Format | Politique | Objectif atteint | Objectif atteint + tous critères lexicaux |
|---|---|---:|---:|
| 4×4 | none | 342/1000 | 61/1000 |
| 4×4 | mixed | 451/1000 | 76/1000 |
| 4×4 | fallback | 844/1000 | 143/1000 |
| 4×4 | last_slot | 842/1000 | 127/1000 |
| 5×5 | none | 731/1000 | 100/1000 |
| 5×5 | mixed | 814/1000 | 108/1000 |
| 5×5 | fallback | 985/1000 | 138/1000 |
| 5×5 | last_slot | 992/1000 | 134/1000 |

26 001 chemins vérifiés ; aucune erreur de géométrie, de mot ou de correction. La contrainte d'un seul mot court par grille est testée, ainsi que l'interdiction sur les grands formats. Le moteur par défaut a produit 100 grilles exactement identiques à la version précédente avec les mêmes graines.

La stratégie fallback est recommandée : meilleure proportion de grilles réunissant tous les critères et le nombre cible d'implants. Parmi ces grilles, le mot court est utilisé dans 82/143 pour le 4×4 et 38/138 pour le 5×5. Le nombre cible obligatoire et l'activation de fallback dans le moteur de référence ont ensuite été validés : voir data/README-engine.md et verification-playable-grids.json. Aucun changement de la branche principale ni de l'interface.
