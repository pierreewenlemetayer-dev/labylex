# Labylex

Jeu de recherche de mots dans une grille de lettres, conçu pour le travail ludique du vocabulaire au collège. Application statique, sans compte ni serveur applicatif.

## Jouer

Choisir une grille de 4 × 4, 5 × 5, 6 × 6 ou 7 × 7. Former des mots d'au moins quatre lettres en reliant des cases voisines horizontalement ou verticalement, sans réutiliser une case au sein d'un même mot. Saisir le mot avec le clavier physique ou le clavier AZERTY intégré. Une lettre vaut un point ; une même forme ne peut être comptée deux fois. Pas de chronomètre ni de pénalité. Le résultat affiche quelques mots implantés, en vert s'ils ont été trouvés, avec le chemin cliquable.

## Architecture et données

- `index.html`, `styles.css`, `js/app.js` : interface en français.
- `js/worker.js` : chargement local des données, génération et validation hors du fil principal.
- `js/engine.js` : portage du moteur Python validé ; aucune grille ne contourne les contraintes de qualité.
- `data/runtime/` : dictionnaire normalisé réparti en 12 fragments, avec contrôle d'intégrité via SHA-256 lorsque disponible.
- `data/implant-pool.json` et `data/implant-pool-four.json` : mots sélectionnés pour l'implantation et le corrigé ; distincts du dictionnaire d'acceptation.

Voir [le moteur de référence](data/README-engine.md) et [le corpus pédagogique](data/README-pedagogical.md) pour les choix précis. Les données issues de Lexique 4 sont attribuées à Lexique et distribuées selon CC BY-SA 4.0, selon la documentation du corpus.

## Test local

Servir le dépôt par HTTP (les modules et le Web Worker nécessitent HTTP/HTTPS) :

    python3 -m http.server 8000

Ouvrir http://localhost:8000/. Pour GitHub Pages, servir la racine de la branche choisie.

Tests du moteur web (Node.js, sans dépendance d'exécution) :

    npm test

Test de navigation et de saisie sur ordinateurs et smartphones (dépendances de développement uniquement) :

    npm install --no-save playwright
    npx playwright install chromium
    node tests/browser.test.js

Le test de navigateur peut aussi utiliser une installation locale définie par `CHROMIUM_PATH`.

Régénérer les données web depuis les corpus déjà validés :

    python3 scripts/build_web_runtime.py

