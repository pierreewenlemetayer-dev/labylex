# Labylex — moteur de référence et test pilote

## Moteur Python
`scripts/labylex_engine.py` est une référence informatique sans interface, qui précède son intégration dans le jeu web. Il utilise le corpus validé (154 419 graphies jouables ; 29 002 formes pédagogiques ; 4 304 implants autorisés) et vérifie que le Lexique JSON est identique à la source auditée.

- Grilles 4×4, 5×5, 6×6, 7×7 ; déplacements horizontaux/verticaux uniquement, sans réutiliser de case dans un chemin.
- Cibles d'implantation 3 / 4 / 5 / 5. Chaque implantation ajoute au moins une case ; les croisements de lettres identiques sont autorisés. Un même lemme canonique n'est pas implanté deux fois. Les tentatives de placement sont bornées ; une grille peut contenir moins que la cible, comme en v4.
- Remplissage par pondération A de v4 et cible d'environ 35–45 % de voyelles (arrondi ; si les implants imposent un autre ratio, ils ne sont pas écrasés).
- La correction est composée exclusivement des implants et de leurs chemins originaux ; le statut trouvé est indépendant de l'itinéraire utilisé par le joueur. Toute réponse valide du lexique complet est reconnue.
- La qualité est mesurée par les lemmes pédagogiques de fréquence de lemme >= 10 (seuil historique), minimum 10 / 16 / 20 / 24, un mot commun de 7 lettres ou plus, et au plus 25 % de cases inutilisées par le lexique intégral. Les cases inutilisées par le corpus pédagogique sont également mesurées. Les lemmes sont représentés par un lemme canonique par graphie. Le générateur de grilles acceptées refuse de relâcher silencieusement les seuils en cas d'échec.

## Vérification et test pilote
```bash
python scripts/test_labylex_engine.py
python scripts/pilot_labylex_engine.py /chemin/vers/lexique.json --output engine-pilot.json
```
Six tests unitaires (dont 50 grilles minuscules vérifiées par énumération indépendante) ; 400 grilles pilotes déterministes, 100 par taille. 1 630 chemins implantés contrôlés. Les 400 grilles sont toutes distinctes au sein de chaque taille. Aucune erreur de chemin ou de correction.

Seules 2 grilles sur 400 satisfont les seuils de qualité historiques avec le corpus pédagogique seul. Les diagnostics sur les MÊMES grilles montrent que, si l'on comptait les lemmes du corpus pédagogique de fréquence >= 1, 10 / 17 / 29 / 37 grilles sur 100 passeraient les seuils inchangés. Cette modification de la qualité n'est pas encore appliquée. Les simulations finales (4 000 grilles) restent à effectuer après arbitrage. Aucune modification de la branche principale ni de l'interface.
