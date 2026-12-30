# JUPITER : statistiques joueurs et équipes NBA

**État : phase 3.** Jupiter collecte les statistiques, enregistre les prévisions de deux moteurs avant chaque match et les compare aux résultats. Rien n'est affiché sur le site et aucune probabilité n'est produite. Ne pas miser sur ses sorties.

## Contenu
- `run.py` : passage complet : collecte, règlement, prévisions. Écrit dans la branche `data`, dossier `data/jupiter`.
- `collect.py` : collecte seule.
- `evaluate.py` : rejoue une saison et compare le moteur à la moyenne de saison.
- `jupiter/facts.py` : format unique (un joueur, un match) et règle « ce qui était connu à cette date ».
- `jupiter/espn.py` : lecture d'ESPN ; une ligne douteuse est refusée et signalée.
- `jupiter/store.py` : fichiers par saison, en ajout seul.
- `jupiter/quality.py` : matchs manquants et écarts avec les totaux officiels.
- `jupiter/stats.py` : moyennes, taux par 36 minutes, usage, parts de rebonds et de passes, rythme.
- `jupiter/ledger.py` : registre des prévisions et bilan ; `jupiter/scoring.py` : erreurs et intervalles.
- `jupiter/projection.py` : moteur `jupiter-2.0-baseline`, joueurs et équipes. Figé pendant son évaluation.
- `jupiter/absences.py` : moteur `jupiter-3.0-absences`, joueurs seulement, à côté du premier.

## Données
- `players_AAAA.csv` et `teams_AAAA.csv` : saison régulière, play-in et playoffs, de 2024-25 à aujourd'hui. AAAA est l'année de fin de saison.
- `quality.json` : matchs attendus et présents, écarts, lignes refusées, dernier passage.
- Un passage toutes les 4 heures. GitHub en saute beaucoup : le gardien de NEPTUNE relance Jupiter après 4 h de silence. Les quatre derniers jours sont relus : une correction ajoute une nouvelle version, l'ancienne reste.
- Les matchs attendus viennent du calendrier ESPN et de l'archive de NEPTUNE. S'il en manque plus de 1 % (et plus d'un), rien n'est publié et la tâche échoue.
- Les écarts avec les totaux officiels sont listés, jamais corrigés : ils existent déjà chez ESPN.

## Prévisions
- `forecasts_AAAA-MM.csv` : 7 statistiques par joueur et par équipe, pour les matchs des 36 prochaines heures.
- Une ligne n'est jamais modifiée. Si la prévision change, une nouvelle ligne est ajoutée. La dernière enregistrée avant le vrai début du match fait foi.
- Joueurs concernés : au moins 10 matchs dans la saison et 10 minutes de moyenne. Le statut annoncé (« Out », « Day-To-Day ») est noté.
- Un joueur qui ne joue pas annule sa prévision : ni réussite, ni erreur.
- `evaluation.json` : bilan sur les matchs réglés, pour les joueurs à 20 minutes de moyenne ou plus et pour les équipes.
- Verdict du moteur 2.0 lu seulement à 400 puis 700 matchs, sur points, rebonds et passes : l'intervalle doit être entièrement favorable. Règle fixée le 30.12.2026, avant la première prévision réelle.
- Si la collecte est incomplète, aucune prévision n'est faite.

## Absences (moteur 3.0)
- Pour chaque coéquipier : ses minutes habituelles, multipliées par la différence entre sa présence dans les derniers matchs du joueur et sa chance de jouer ce soir. Une longue absence est donc déjà prise en compte, et un retour reprend des minutes.
- Un joueur qui revient après au moins 5 matchs manqués est prévu avec moins de minutes.
- Points, passes, tirs à 3 points et balles perdues augmentent aussi par minute quand des coéquipiers importants manquent. Aucun effet de ce type n'est appliqué aux rebonds, contres et interceptions, ni aux équipes : il n'a pas été démontré.
- Hypothèse à mesurer : un joueur « Day-To-Day », ou « Out » avec un retour prévu au plus tard le jour du match, a 50 % de chances de jouer. `announced_status` dans `evaluation.json` compte la réalité.
- Les absences viennent d'ESPN, sinon de l'archive de NEPTUNE. Sans rapport lisible, le moteur 3.0 ne prévoit rien.
- Constantes réglées sur 2024-25 et 2025-26. Rejeu 2026-27 (3 915 lignes, 347 matchs), en supposant les vraies absences annoncées avant le match :

| Joueurs | Moyenne de saison | 2.0 | 3.0 | Écart 3.0 − 2.0 |
| --- | --- | --- | --- | --- |
| Minutes | 4,31 | 4,09 | 3,99 | -0,150 à -0,070 |
| Points | 5,18 | 5,14 | 5,09 | -0,087 à -0,021 |
| Rebonds | 1,99 | 1,97 | 1,97 | -0,011 à +0,004 |
| Passes | 1,53 | 1,51 | 1,51 | -0,014 à +0,000 |
| Tirs à 3 points | 1,04 | 1,04 | 1,04 | -0,008 à -0,001 |
| Balles perdues | 1,05 | 1,04 | 1,03 | -0,012 à -0,004 |

- Verdict de 3.0 contre 2.0 lu à 400 puis 700 matchs communs, sur les minutes et les points. Règle fixée avant sa première prévision réelle.

## Règles
- L'identifiant ESPN fait référence, comme dans NEPTUNE et LUNA.
- Une donnée absente reste absente ; elle ne devient jamais zéro.
- Une saison n'est jamais mélangée à une autre. La précédente sert seulement de point de départ.
- Un match importé après coup n'est utilisable qu'en rejeu (`replay=True`), 6 h après son début, et porte la mention `RECONSTRUCTED`. Ses valeurs peuvent contenir des corrections ultérieures.
- JUPITER n'écrit rien dans NEPTUNE ni LUNA. Il lit seulement la liste des matchs et, en secours, les absences archivées par NEPTUNE.
- Le moteur n'utilise que la saison régulière.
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
    python JUPITER/run.py
    python JUPITER/evaluate.py data/jupiter 2027

## Historique
Les travaux 0.1 à 1.3 restent dans les branches `jupiter-foundation`, `jupiter-1.2-data-flow`, `jupiter-1.3-vault` et `feat/jupiter-1.3-box-sync`. Ce sont des archives : ne pas les fusionner, elles modifient le moteur de NEPTUNE. L'archive SQLite et sa sauvegarde chiffrée y restent : l'historique de la branche `data` les remplace.

Historique : SportsDataverse (sportsdataverse.org), CC BY 4.0. Les droits d'ESPN restent distincts.
