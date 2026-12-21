# Labylex — moteur de référence validé

## Moteur Python
`scripts/labylex_engine.py` est une référence informatique sans interface, qui précède son intégration dans le jeu web. Il utilise le corpus validé (154 419 graphies jouables ; 29 002 formes pédagogiques ; 10 770 implants de 5 à 8 lettres et 444 implants de quatre lettres pour les petits formats) et vérifie que le Lexique JSON est identique à la source auditée.

- Grilles 4×4, 5×5, 6×6, 7×7 ; déplacements horizontaux/verticaux uniquement, sans réutiliser de case dans un chemin.
- Nombre d'implants obligatoire 3 / 4 / 5 / 5. Chaque implantation ajoute au moins une case ; les croisements de lettres identiques sont autorisés. Un même lemme canonique n'est pas implanté deux fois. Pour les formats 4×4 et 5×5, au plus un mot de quatre lettres peut être implanté, uniquement en dernier recours après les tentatives de placement de mots de 5 à 8 lettres. Les formats 6×6 et 7×7 utilisent exclusivement la liste longue. Les tirages incomplets sont rejetés, même s'ils satisfont tous les critères lexicaux.
- Remplissage par pondération A de v4 et cible d'environ 35–45 % de voyelles (arrondi ; si les implants imposent un autre ratio, ils ne sont pas écrasés).
- La correction est composée exclusivement des implants et de leurs chemins originaux ; le statut trouvé est indépendant de l'itinéraire utilisé par le joueur. Toute réponse valide du lexique complet est reconnue. Chaque graphie distincte (chant, chanter, chantera) est créditée séparément ; le même mot ne peut être crédité deux fois. La valeur des points reste à appliquer dans l’interface.
- La qualité est mesurée par les lemmes pédagogiques sans seuil de fréquence supplémentaire, minimum 10 / 16 / 20 / 24, un mot commun de 7 lettres ou plus, et au plus 25 % de cases inutilisées par le lexique intégral. Les cases inutilisées par le corpus pédagogique sont également mesurées. Les lemmes sont représentés par un lemme canonique par graphie. Le générateur de grilles acceptées refuse de relâcher silencieusement les seuils en cas d'échec.

## Historique : simulation des candidats
```bash
python scripts/test_pedagogical_corpus.py
python scripts/test_labylex_engine.py
python scripts/simulate_final.py /chemin/vers/lexique.json --output simulation-final.json
```
 4 000 grilles candidates déterministes, 1 000 par taille, graine 20261221000 + taille. Vérification indépendante de 16 027 chemins et des corrections. Aucune erreur. Les 4 000 grilles sont toutes distinctes au sein de chaque taille. Les seuils de richesse n'ont pas été modifiés pendant la simulation.

| Taille | Grilles acceptées | Parmi elles, cible d'implants atteinte |
|---|---:|---:|
| 4×4 | 115/1000 | 52/115 |
| 5×5 | 135/1000 | 111/135 |
| 6×6 | 270/1000 | 266/270 |
| 7×7 | 271/1000 | 271/271 |

Le test pilote historique (engine-pilot.json, commit 57071caa999a72deebf7af4c38c00d8cc189bef7) évaluait le corpus et les seuils précédents. La simulation de 4 000 candidats (simulation-final.json) précédait la décision de rendre l'objectif obligatoire. Le test supplémentaire de 8 000 candidats comparant les stratégies de mots courts est documenté dans experiments/short/README.md. Les deux scripts historiques continuent de distinguer la satisfaction des critères lexicaux et l'atteinte du nombre d'implants.

## Vérification de la règle définitive
```bash
python scripts/test_pedagogical_corpus.py
python scripts/test_labylex_engine.py
python scripts/verify_playable_grids.py /chemin/vers/lexique.json --output verification-playable-grids.json
```
11 tests unitaires incluant la comparaison indépendante du solveur sur 50 petites grilles et le rejet d'une grille lexicalement acceptable mais incomplète. Le moteur de référence a renvoyé 250 grilles acceptées par taille (1 000 au total), en 5 632 tirages : 4 250 implants et chemins vérifiés indépendamment, aucun échec ni doublon de grille dans chaque taille.

| Taille | Implants obligatoires | Tirages moyens | Maximum observé | Mot de 4 lettres utilisé |
|---|---:|---:|---:|---:|
| 4×4 | 3 | 7,956 | 74 | 134/250 |
| 5×5 | 4 | 7,048 | 35 | 62/250 |
| 6×6 | 5 | 3,676 | 16 | 0/250 |
| 7×7 | 5 | 3,848 | 27 | 0/250 |

La fonction generate_playable est le point d'entrée de production du moteur Python : elle applique les deux pools audités, vérifie les seuils et le nombre d'implants et s'arrête explicitement après 200 tentatives si aucune grille ne convient. Aucune baisse silencieuse de qualité. Le temps moyen de génération mesuré est inférieur à 28 ms sur cet environnement Python, mais les performances sur ordinateur et smartphone dans le navigateur restent à vérifier après portage. La proportion de voyelles reste une cible approximative de remplissage et non un critère d'élimination. Aucune modification de la branche principale ni de l'interface.
