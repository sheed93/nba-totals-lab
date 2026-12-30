# JUPITER : statistiques joueurs et équipes NBA

**État : phase 0.** Le socle calcule et projette à partir de fichiers fournis. Rien n'est encore collecté, publié ni affiché, et aucune probabilité n'est produite. Ne pas miser sur ses sorties.

## Contenu
- `jupiter/facts.py` : format unique (un joueur, un match) et règle « ce qui était connu à cette date ».
- `jupiter/espn.py` : lecture des box-scores ESPN ; une ligne douteuse est refusée et signalée.
- `jupiter/stats.py` : moyennes, taux par 36 minutes, usage, parts de rebonds et de passes, rythme.
- `jupiter/projection.py` : moteur unique `jupiter-2.0-baseline`, joueurs et équipes.
- `jupiter/archive.py` : archive SQLite en ajout seul.
- `evaluate.py` : rejoue une saison et compare le moteur à la moyenne de saison.

## Règles
- L'identifiant ESPN fait référence, comme dans NEPTUNE et LUNA.
- Une donnée absente reste absente ; elle ne devient jamais zéro.
- Une saison n'est jamais mélangée à une autre. La précédente sert seulement de point de départ.
- Un match importé après coup n'est utilisable qu'en rejeu (`replay=True`), 6 h après son début, et porte la mention `RECONSTRUCTED`. Ses valeurs peuvent contenir des corrections ultérieures.
- JUPITER n'écrit rien dans NEPTUNE ni LUNA, et ne les importe pas.
- `13:60` (NBA Stats) se lit 14:00.

## Mesures
Erreur moyenne absolue sur 2026-27, au 29.12.2026 ; constantes choisies sur 2025-26. Joueurs ayant joué, avec au moins 10 matchs et 20 minutes de moyenne.
« Écart » : intervalle à 95 % de l'écart avec la moyenne de saison, calculé par match. Négatif = mieux.

| Statistique | Joueurs : moteur | Moyenne | Écart | Équipes : moteur | Moyenne | Écart |
| --- | --- | --- | --- | --- | --- | --- |
| Points | 5,14 | 5,18 | -0,067 à -0,012 | 9,33 | 9,73 | -0,659 à -0,144 |
| Rebonds | 1,97 | 1,98 | -0,025 à -0,001 | 4,99 | 5,20 | -0,330 à -0,103 |
| Passes | 1,51 | 1,53 | -0,028 à -0,008 | 3,76 | 3,88 | -0,199 à -0,029 |
| Tirs à 3 points | 1,04 | 1,04 | -0,005 à +0,005 | 2,84 | 2,85 | -0,082 à +0,051 |
| Interceptions | 0,81 | 0,82 | -0,013 à -0,005 | 2,26 | 2,34 | -0,132 à -0,029 |
| Contres | 0,57 | 0,57 | -0,003 à +0,003 | 1,72 | 1,77 | -0,091 à -0,016 |
| Balles perdues | 1,04 | 1,05 | -0,018 à -0,007 | 2,88 | 2,93 | -0,120 à +0,020 |

Joueurs : 3 927 lignes, 347 matchs. Équipes : 670 lignes, 335 matchs. Le gain est réel mais faible pour les joueurs, et n'est pas démontré face au marché.

## Commandes
    python -m unittest discover -s JUPITER/tests
    python JUPITER/evaluate.py player_box_2026.parquet player_box_2027.parquet

## Historique
Les travaux 0.1 à 1.3 restent dans les branches `jupiter-foundation`, `jupiter-1.2-data-flow`, `jupiter-1.3-vault` et `feat/jupiter-1.3-box-sync`. Ce sont des archives : ne pas les fusionner, elles modifient le moteur de NEPTUNE. La sauvegarde chiffrée y attend que l'archive contienne des données.

Données d'évaluation : SportsDataverse (sportsdataverse.org), CC BY 4.0. Les droits d'ESPN restent distincts.
