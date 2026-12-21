# Labylex — moteur de référence et test pilote

## Moteur Python
`scripts/labylex_engine.py` est une référence informatique sans interface, qui précède son intégration dans le jeu web. Il utilise le corpus validé (154 419 graphies jouables ; 29 002 formes pédagogiques ; 10 770 implants autorisés) et vérifie que le Lexique JSON est identique à la source auditée.

- Grilles 4×4, 5×5, 6×6, 7×7 ; déplacements horizontaux/verticaux uniquement, sans réutiliser de case dans un chemin.
- Cibles d'implantation 3 / 4 / 5 / 5. Chaque implantation ajoute au moins une case ; les croisements de lettres identiques sont autorisés. Un même lemme canonique n'est pas implanté deux fois. Les tentatives de placement sont bornées ; une grille peut contenir moins que la cible, comme en v4.
- Remplissage par pondération A de v4 et cible d'environ 35–45 % de voyelles (arrondi ; si les implants imposent un autre ratio, ils ne sont pas écrasés).
- La correction est composée exclusivement des implants et de leurs chemins originaux ; le statut trouvé est indépendant de l'itinéraire utilisé par le joueur. Toute réponse valide du lexique complet est reconnue. Chaque graphie distincte (chant, chanter, chantera) est créditée séparément ; le même mot ne peut être crédité deux fois. La valeur des points reste à appliquer dans l’interface.
- La qualité est mesurée par les lemmes pédagogiques sans seuil de fréquence supplémentaire, minimum 10 / 16 / 20 / 24, un mot commun de 7 lettres ou plus, et au plus 25 % de cases inutilisées par le lexique intégral. Les cases inutilisées par le corpus pédagogique sont également mesurées. Les lemmes sont représentés par un lemme canonique par graphie. Le générateur de grilles acceptées refuse de relâcher silencieusement les seuils en cas d'échec.

## Vérifications et simulation finale
```bash
python scripts/test_pedagogical_corpus.py
python scripts/test_labylex_engine.py
python scripts/simulate_final.py /chemin/vers/lexique.json --output simulation-final.json
```
Neuf tests unitaires (dont 50 grilles minuscules vérifiées par énumération indépendante). 4 000 grilles candidates déterministes, 1 000 par taille, graine 20261221000 + taille. Vérification indépendante de 16 027 chemins et des corrections. Aucune erreur. Les 4 000 grilles sont toutes distinctes au sein de chaque taille. Les seuils de richesse n'ont pas été modifiés pendant la simulation.

| Taille | Grilles acceptées | Parmi elles, cible d'implants atteinte |
|---|---:|---:|
| 4×4 | 115/1000 | 52/115 |
| 5×5 | 135/1000 | 111/135 |
| 6×6 | 270/1000 | 266/270 |
| 7×7 | 271/1000 | 271/271 |

Le test pilote historique (engine-pilot.json, commit 57071caa999a72deebf7af4c38c00d8cc189bef7) évaluait le corpus et les seuils précédents. Les résultats actuels sont dans simulation-final.json. Le nombre cible d'implants reste une cible et non un minimum strict ; notamment les grilles 4×4 répondent souvent aux critères lexicaux avec deux implants. Le choix de rendre la cible obligatoire doit être validé avant intégration web. Aucune modification de la branche principale ni de l'interface.
