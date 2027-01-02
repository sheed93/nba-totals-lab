# VÉNUS

Les totaux NBA, et rien d'autre : points de chaque match et de chaque équipe. Même site et mêmes habitudes que JUPITER. **Outil de recherche : aucun avantage sur le marché n'est démontré.**

- Prévisions : `engine/venus.py` (VENUS 2.0), écrites par NEPTUNE dans `predictions_ledger.jsonl`. Vénus Coach les lit, il ne les change pas.
- `vcoach/coach.py` : le Coach. `vcoach/bridge.py` : le Pont vers JUPITER. `vcoach/publish.py` : un passage complet, appelé à la fin de `JUPITER/run.py` avec les prix que JUPITER vient de lire.
- Intuitions et ultime : le code de JUPITER (`intuition.py`, `ultimate.py`), dans un dossier à part. L'ultime observe à chaque passage de la tâche, pas toutes les 5 minutes.
- Données : `data/venus/` sur la branche `data`, en ajout seul. Si Vénus échoue, JUPITER continue.
- Site : `VENUS/site/`, avec la feuille de style de JUPITER. L'ancien site NEPTUNE reste à `neptune.html`.

## Le Coach (1.0, 02.01.2027)
Chance = prix du marché + part × écart de Vénus. Un choix demande une marge positive au prix payable, frais compris, et un seul choix par match : un total et ses deux équipes racontent presque la même chose.

Vénus a deux mémoires, la longue (75 %) et la forme des cinq derniers matchs (25 %). Rejeu de 2026-27, 341 matchs avec une ligne équilibrée (`python VENUS/study.py data`) :

| Cas | Matchs | Bon côté | Intervalle à 95 % | Part de départ |
| --- | --- | --- | --- | --- |
| Mémoires d'accord, écart de moins de 8 points de chance | 110 | 64,5 % | 55,5 à 73,6 % | 0,6 |
| Mémoires divisées | 152 | 49,3 % | 40,8 à 57,2 % | 0 |
| Écart de 8 points ou plus | 79 | 41,8 % | 30,4 à 53,2 % | 0 |

- **Limite** : la règle a été trouvée sur ces mêmes matchs, parmi une vingtaine de découpages. Elle est à l'essai. Ensemble, les 341 matchs donnent 52,5 % : rien de prouvé.
- Points d'équipe : aucun historique de prix. Part de départ 0,4, sur parole.
- Le direct corrige les parts lentement : l'archive pèse autant qu'environ 600 lignes.
- Verdict à 100 puis 200 choix jugés : l'intervalle du gain, par match, doit être entièrement positif. Règle fixée le 02.01.2027, avant le premier choix.

## Le Pont vers JUPITER (1.0, 02.01.2027)
Mêmes matchs, mêmes informations, absences réelles connues :

| Saison | Matchs | Erreur JUPITER (total) | Vénus | Pont | Gain du Pont |
| --- | --- | --- | --- | --- | --- |
| 2025-26 | 1 076 | 15,14 | 14,77 | 14,80 | -0,34 (-0,49 à -0,18) |
| 2026-27 | 356 | 14,33 | 13,90 | 13,97 | -0,35 (-0,56 à -0,13) |

Le Pont prend les points d'équipe de JUPITER et les rapproche de Vénus aux trois quarts. Par équipe, le gain est net en 2025-26 (-0,10) et pas tout à fait en 2026-27 (-0,11, de -0,22 à 0,00). Les poids de Vénus 2.0 ont été réglés sur 2025-26 : seule 2026-27 est une vraie vérification. Verdict en direct à 200 puis 400 matchs. D'ici là, rien ne change dans JUPITER.

## Le registre (depuis le 28.12.2026)
`vcoach/games.py` écrit une ligne par match fini dans `games_AAAA.jsonl`, jamais modifiée : score, rythme, tirs à 3 points, ligne et prix, prévision **annoncée** ce jour-là (avec sa version) et prévision **recalculée** avec la formule actuelle et les seules données d'avant. Les deux ne sont jamais mélangées. Sur les 15 matchs où les deux existent avec la même formule, l'erreur est de 9,69 et 9,67 points : le recalcul est fidèle.

Au 02.01.2027, 34 matchs : 18 sur 33 du bon côté de la ligne, erreur 12,0 contre 11,7 pour le marché. Trop peu pour conclure. Sur les 341 matchs rejoués de la saison, les chances annoncées à 57 % et plus n'arrivent que 47 % du temps : les grandes certitudes de Vénus face au marché sont trompeuses.

## L'auto-amélioration (1.0, 02.01.2027)
`vcoach/learn.py`, recalculé à chaque passage depuis le registre. Seules les prévisions écrites avant le match comptent.
1. Marge d'erreur : moyenne pondérée entre 18,3 points (poids de 400 matchs) et ce qui est observé.
2. Confiance face au marché : voir le Coach.
3. Recette : quatre autres tournent à côté (forme à 40 % ou 10 %, sans LUNA, LUNA x 1,5). Tous les 200 matchs, l'une peut remplacer l'actuelle si son gain est sûr à 99,5 % **et** si elle était aussi meilleure sur les saisons rejouées. Sinon rien ne change.

Cela ne touche que le Coach et le site de Vénus : ni `engine/venus.py`, ni JUPITER. `learning.csv` garde une ligne par soirée.

## Tests
    python -m unittest discover -s VENUS/tests
