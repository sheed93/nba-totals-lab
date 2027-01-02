# ORBIT apprend

ORBIT veille sur VÉNUS (avec la chaîne de NEPTUNE), JUPITER et LUNA, chacun séparément, puis cherche ce que l'un peut apprendre à l'autre. Le contrôle du code et les réparations restent dans `agents-maintenance`. Ici, il lit les résultats.

- `orbit/health.py` : fraîcheur et règle « écrit avant le match », projet par projet. Un fichier cassé n'en cache jamais un autre.
- `orbit/observe.py` : ce que disent les résultats de chaque projet, avec le niveau de preuve.
- `orbit/lab.py` : le laboratoire. Une idée est une fonction ; la même tourne sur les saisons rejouées (`study.py`, `evidence.json`) et sur les prévisions vraiment écrites avant les matchs.
- `run.py` : un passage par jour. Écrit seulement `data/orbit/site/orbit.json` et `data/orbit/memory.jsonl`, en ajout seul.
- `site/` : la page ORBIT.

**Il ne change aucune formule.** Une idée prouvée devient une question posée au propriétaire.

## Règles (02.01.2027, avant le premier verdict)
- Passé : « solide » si le gain est net à 95 % sur chaque saison ; « indice » s'il existe sur chacune et est net sur une au moins.
- Direct : verdict à 200, 400 et 800 matchs seulement, à 99,5 %. Une preuve acquise n'est pas reprise.

## Résultats du 02.01.2027
Différence d'erreur ; en dessous de zéro, l'idée aide.

| Idée | 2024-25 | 2025-26 (1 076 matchs) | 2026-27 (356) | Passé |
| --- | --- | --- | --- | --- |
| Pont des joueurs, Vénus vers JUPITER | | -0,020 (-0,024 à -0,016) | -0,016 (-0,023 à -0,011) | solide |
| Pont des équipes, Vénus vers JUPITER | | -0,103 (-0,175 à -0,029) | -0,110 (-0,220 à 0,003) | indice |
| Écart de JUPITER, vers Vénus | | -0,056 (-0,085 à -0,027) | -0,021 (-0,068 à 0,026) | indice |
| LUNA dans le total (déjà utilisée) | -0,107 | -0,110 (-0,221 à 0,010) | -0,156 (-0,306 à 0,000) | indice |
| Contres, moitié moyenne de saison | | -0,0014 | -0,0011 | indice |
| Rythme de Vénus sur les joueurs | | +0,012 | +0,008 | écartée |
| Matchs déséquilibrés | -0,145 | -0,019 | -0,096 | écartée, rien de net |

Limites : les absences sont les vraies, connues après coup. Les joueurs sont rejoués avec le moteur 2.0, qui ignore les absences ; en direct, le test porte sur le moteur 3.0. Le Pont des joueurs pourrait donc y gagner moins, et ses 15 premiers matchs en direct vont dans l'autre sens. Le gain reste petit : 0,4 % de l'erreur. Essayé aussi, sans résultat : fatigue des matchs enchaînés, et erreur passée d'une équipe qui se répéterait.

## Tests
    python -m unittest discover -s ORBIT/tests
