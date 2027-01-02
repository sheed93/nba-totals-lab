# JUPITER : statistiques joueurs et équipes NBA

**État : Jupiter 2.4 (31.12.2026).** Jupiter collecte les statistiques, enregistre ses prévisions et ses probabilités avant chaque match, relève les vrais prix du marché, compare le tout aux résultats et publie son propre site (`JUPITER/site`). **Aucun avantage sur le marché n'est démontré : ne pas miser sur ses sorties.**

## Version 2.4 (31.12.2026)
- « Qui manque ? Qui prend la place ? » sur chaque match, avec des comptes qui s'additionnent.
- Moteur joueurs 5.0 et LUNA 1.1 enregistrés à côté des moteurs actuels ; avancement dans « Formules à l'essai ».
- Comptage des joueurs incertains ; « neutre » sous un demi-point d'écart.
- Coach : âge des prix affiché, avertissement au-delà d'une heure, équipes toujours dans l'ordre visiteur – domicile.
- Contrôle : 21 résultats de Coach rejugés depuis les feuilles de match, 0 écart ; 616 vues du site sans erreur ni débordement.

## Contenu
- `run.py` : passage complet : collecte et règlement (toutes les 3 h), prévisions, prix du marché. Écrit dans la branche `data`, dossier `data/jupiter`.
- `collect.py` : collecte seule.
- `evaluate.py` : rejoue une saison et compare le moteur à la moyenne de saison.
- `jupiter/facts.py` : format unique (un joueur, un match) et règle « ce qui était connu à cette date ».
- `jupiter/espn.py` : lecture d'ESPN ; une ligne douteuse est refusée et signalée.
- `jupiter/store.py` : fichiers par saison, en ajout seul.
- `jupiter/quality.py` : matchs manquants et écarts avec les totaux officiels.
- `jupiter/stats.py` : moyennes, taux par 36 minutes, usage, parts de rebonds et de passes, rythme.
- `jupiter/ledger.py` : registre des prévisions et bilan ; `jupiter/scoring.py` : erreurs et intervalles.
- `jupiter/odds.py` : probabilités ; `jupiter/markets.py` : prix Polymarket et suivi sur le papier.
- `jupiter/teams.py` : moteur `jupiter-4.0-teams`, équipes ; `jupiter/coach.py` : COACH.
- `jupiter/confidence.py` : note de confiance ; `jupiter/publish.py` : fichiers du site ; `jupiter/mail.py` et `morning_mail.py` : le mail du matin, au même style que le site (hier soir, choix, vainqueurs, intuitions, fiabilité, ce soir), et celui du soir (`evening` : les cinq intuitions avant les matchs), envoyés comme image car Gmail retire les couleurs de fond. Il remplace celui de NEPTUNE (`engine/daily_email.py`, conservé mais plus envoyé) depuis le 1.1.2027.
- `site/` : le site, sans dépendance ni compilation.
- `jupiter/projection.py` : moteur `jupiter-2.0-baseline`, joueurs et équipes. Figé pendant son évaluation.
- `jupiter/absences.py` : moteur `jupiter-3.0-absences`, joueurs seulement, à côté du premier.

## Données
- `players_AAAA.csv` et `teams_AAAA.csv` : saison régulière, play-in et playoffs, de 2024-25 à aujourd'hui. AAAA est l'année de fin de saison.
- `quality.json` : matchs attendus et présents, écarts, lignes refusées, dernier passage.
- Un passage toutes les 30 minutes. GitHub en saute beaucoup : le gardien de NEPTUNE relance Jupiter après 1 h de silence. Les quatre derniers jours sont relus : une correction ajoute une nouvelle version, l'ancienne reste.
- Les matchs attendus viennent du calendrier ESPN et de l'archive de NEPTUNE. S'il en manque plus de 1 % (et plus d'un), rien n'est publié et la tâche échoue.
- Les écarts avec les totaux officiels sont listés, jamais corrigés : ils existent déjà chez ESPN.

## Prévisions
- `forecasts_AAAA-MM.csv` : 7 statistiques par joueur et par équipe, pour les matchs des 36 prochaines heures.
- Une ligne n'est jamais modifiée. Une nouvelle ligne est ajoutée si la prévision bouge de plus de 2 %, ou si le statut du joueur change. La dernière enregistrée avant le vrai début du match fait foi.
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

## Remplaçants (moteur 5.0, à côté du 3.0 depuis le 31.12.2026)
- `jupiter-5.0-replacements` cherche **qui prend la place** des absents. Trois informations s'ajoutent au 3.0 : les minutes libérées par ceux qui jouent comme lui (rebonds, passes, tirs à 3 points, contres par minute), les minutes qu'il a vraiment gagnées cette saison sans ces absents, et sa part de matchs comme titulaire. Les points par minute suivent la règle du 3.0.
- Enregistré avant chaque match, jamais affiché ni comparé aux prix du marché.
- Réglé sur 2024-25 et 2025-26, rejoué avec ce code sur trois saisons. Écart 5.0 − 3.0 :

| Joueurs | 3.0 | 5.0 | Écart à 95 % | 2026-27 seule |
| --- | --- | --- | --- | --- |
| Minutes, 20 minutes et plus | 4,26 | 4,22 | -0,050 à -0,032 | -0,063 à -0,023 |
| Points, 20 minutes et plus | 5,15 | 5,15 | -0,010 à -0,002 | -0,016 à +0,001 |
| Minutes, remplaçants et grosse absence | 5,77 | 5,65 | -0,174 à -0,083 | -0,174 à +0,010 |
| Points, remplaçants et grosse absence | 4,38 | 4,34 | -0,059 à -0,024 | -0,083 à -0,004 |

- Verdict (`next_comparison` dans `evaluation.json`) à 400 puis 700 matchs communs, sur les minutes et les points des joueurs à 10 minutes de moyenne ou plus. Les remplaçants comptent donc : le gain vient surtout d'eux. Règle fixée avant sa première prévision réelle.

## Cohérence : essayée, pas retenue dans les prévisions (31.12.2026)
- Idée : les minutes prévues d'une équipe font 240, et les points des joueurs donnent ceux de l'équipe.
- Rejeu sur trois saisons, joueurs à 10 minutes et plus : imposer 240 minutes fait passer l'erreur sur les minutes de 4,48 à 4,61 (écart +0,11 à +0,16) ; ramener ensuite les points au total de l'équipe laisse l'erreur sur les points plus haute (4,71 → 4,74). Corriger seulement les équipes qui dépassent 240, ou de moitié, n'aide pas non plus. Additionner les joueurs ne prévoit pas mieux l'équipe que le moteur 4.0 (10,05 contre 9,33).
- Raison : quand des minutes manquent, elles vont en partie à des joueurs peu utilisés ou de retour, pas aux joueurs déjà prévus.
- Les prévisions restent donc libres. `place.py` fait le compte pour le site : équipe d'habitude − absents + coéquipiers nommés + reste = ce soir. Le reste est affiché, jamais caché.

## Joueurs incertains
- `doubt.py` compte, avec les annonces archivées depuis le 30.12.2026, combien d'incertains jouent vraiment. Verdict à 100 annonces : l'hypothèse « une fois sur deux » tient, ou elle est à corriger avec l'accord du propriétaire. L'archive garde aussi le mot d'ESPN (`probable`, `questionable`, `doubtful`).

## Équipes (moteur 4.0)
- Chaque équipe reçoit une note d'attaque et de défense, calculée sur tous les matchs de la saison : adversaires vraiment affrontés, domicile, matchs récents plus lourds (demi-vie 60 jours pour les points, 80 pour le reste), saison précédente comme point de départ. Points = rythme × efficacité.
- S'ajoutent les matchs joués la veille et les absences annoncées des deux côtés.
- Réglé sur 2024-25 et 2025-26 avec ce code (4 304 lignes). Validation croisée (une saison règle, l'autre juge) contre le moteur 2.0, puis 2026-27 (670 lignes) :

| Statistique | 2.0 | 4.0 | Écart à 95 % | 2026-27 : 2.0 | 4.0 |
| --- | --- | --- | --- | --- | --- |
| Points | 9,52 | 9,44 | -0,156 à -0,011 | 9,33 | 9,28 |
| Rebonds | 5,15 | 5,08 | -0,098 à -0,036 | 4,99 | 5,00 |
| Passes | 3,83 | 3,79 | -0,071 à -0,023 | 3,76 | 3,70 |
| Tirs à 3 points | 2,98 | 2,94 | -0,066 à -0,023 | 2,84 | 2,84 |
| Interceptions | 2,41 | 2,39 | -0,035 à -0,009 | 2,26 | 2,23 |
| Contres | 1,90 | 1,86 | -0,052 à -0,026 | 1,72 | 1,71 |
| Balles perdues | 3,03 | 2,98 | -0,064 à -0,033 | 2,88 | 2,83 |

- Sur 2026-27 seule, le gain n'est net que pour les interceptions et les balles perdues. Les absences utilisées dans ces rejeux sont les vraies, supposées annoncées.
- Vainqueur : Brier 0,2016 contre 0,2076 sur les saisons de réglage, mais 0,2281 contre 0,2254 sur 2026-27 (335 matchs).
- **Face au marché, toujours aucun avantage** : sur 335 totaux de match, erreur 14,06 pour le marché, 14,23 pour NEPTUNE, 14,54 pour ce moteur.
- Tourne à côté de 2.0. Verdict sur les points à 400 puis 700 matchs communs, règle fixée le 31.12.2026.

## Les intuitions du Coach (31.12.2026)
- `jupiter/intuition.py` partage une somme (100 %) de cinq façons entre les choix de COACH à marge positive : tranquille (perd le moins un mauvais soir), régulière (finit gagnante le plus souvent), équilibrée (plus petit paquet qui garde 95 % du meilleur rapport gain / risque), offensive (meilleur gain moyen), audacieuse (gagne le plus un bon soir). **Exemple fictif, pas un conseil de mise.**
- 1 à 10 paris, 50 % au plus sur un pari dès qu'il y en a deux. Régulière et offensive : moins de 10 % de chance de tout perdre, si c'est possible ; audacieuse : moins de 30 %. Deux intuitions diffèrent d'au moins 15 % de la somme ; s'il y a trop peu de choix, il y a moins de cinq intuitions.
- Refaites à chaque passage. `intuitions_AAAA-MM.csv`, en ajout seul : une nouvelle version si un pari change, si une part bouge de 5 points ou un prix de 2 centimes, et seulement avant le premier match de la soirée qui a un prix. La dernière version fait foi. Un pari annulé rend sa part.
- Limite : les paris sont supposés indépendants. Ceux d'un même match ne le sont pas tout à fait.
- Verdict à 50 puis 100 soirées jugées : l'intervalle du gain moyen doit être entièrement positif. Règle fixée le 31.12.2026, avant la première soirée.

### L'ultime, à l'essai (1.2, 02.01.2027)
- Demandée par Kilian. `watch.py` (workflow `jupiter_ultimate.yml`) refait les pronostics de COACH sur les joueurs toutes les 5 minutes, de la fin d'une soirée (dernier match + 3 h) jusqu'à 19h en Suisse, ou une heure avant le premier match si c'est plus tôt. Option `early` : commencer pendant les matchs, utilisée le 31.12.2026 pour le 1er janvier.
- Prix lus jusqu'à 36 h avant un match, pour l'ultime seulement : COACH, ses choix et les cinq intuitions gardent leurs 12 h.
- Chaque passage est noté dans `passes_AAAA-MM-JJ.csv` (choix possibles, et matchs qui ont des prix), publié toutes les 30 minutes et après le dernier passage. `run.py` note aussi les siens, en secours.
- Chaque passage note les meilleurs choix par gain moyen par franc (chance / prix − 1). À la fin, ce gain est moyenné sur tous les passages où le match avait des prix ; absent = zéro. Les 5 meilleures moyennes sont retenues, à parts égales. Il faut 2 heures de prix, un quart des passages, et une marge encore positive au dernier prix ; sinon il y a moins de 5 paris. Chance et prix affichés sont les derniers connus.
- Écrite dans `ultimate_AAAA-MM.csv`, en ajout seul, puis **bloquée à 19h** (ou une heure avant le premier match si c'est plus tôt). Si plus rien ne convient, une ligne vide (part 0) annule la version précédente. Elle ne modifie pas les cinq autres.
- Après le blocage, les passages continuent jusqu'au début du dernier match, sur les matchs qui restent : version « en direct » (`evening_AAAA-MM.csv`), affichée sur le site mais jamais jugée. Elle suit les absences et les prix de la soirée.
- `site/ultimate.json` : état en cours et bilan. Mail 5 minutes après le blocage : `morning_mail.py DATA SORTIE ultimate` ; `when` donne l'heure d'envoi.
- Limites : cent passages ne sont pas cent avis, c'est le même modèle sur presque les mêmes données. Bloquée plus tôt que les cinq autres, souvent de plusieurs heures, elle ignore les absences et les prix de la soirée.
- Jugée comme les cinq autres, à 50 puis 100 soirées, et comparée à elles sur les mêmes soirées (Statistic Lab). La soirée du 1er janvier, jouée avec la règle 1.1 (part = Kelly × présence), reste dans le bilan. Règle fixée le 31.12.2026, avant la première soirée.

## Jupiter, tout compris (31.12.2026)
- `jupiter/daily.py` écrit `site/daily.json` : pour chaque soirée et pour toutes, tout ce que Jupiter a annoncé avant les matchs, pas seulement les choix de COACH. Affiché en haut du Statistic Lab.
- Prévisions : dernière version avant le match (4.0 équipes, 3.0 joueurs, sinon 2.0), tous les joueurs qui ont joué, y compris sous 20 minutes de moyenne, face à la moyenne de saison.
- Paris : une ligne par sujet et statistique (`SEEN`), du côté préféré par JUPITER, au premier prix enregistré, frais compris. Les choix de COACH et le reste sont comptés à part, pour voir s'il trie bien.
- Les totaux sont aussi dans les mails : ceux de la veille le matin, ceux de toutes les soirées le soir.
- C'est une vue : rien n'est modifié et rien n'entre dans un calcul. Les verdicts officiels gardent leurs règles.

## En direct (31.12.2026)
- Page `#/direct` : toutes les 5 secondes tant qu'elle est ouverte, le navigateur lit par le relais Vercel `api/live.js` (ESPN en direct en secours) les scores, la feuille du match affiché et celle d'un autre match à tour de rôle. Rien n'est enregistré, rien n'entre dans les verdicts.
- « Attendu à ce moment » = prévision × part du match jouée. « Fin estimée » = réel + prévision × part restante. La chance d'un pari en cours applique `odds.js` à ce qui reste. Limite : ni le temps de jeu réel, ni les fautes, ni l'écart au score ne sont pris en compte.
- Code : `site/live.js` (lecture d'ESPN, testée) et la partie « live » de `site/app.js`.

## COACH
- Il lit le marché, JUPITER avec et sans LUNA et NEPTUNE (totaux), et n'écrit que dans `coach_AAAA-MM-JJ.csv`. Aucun ordre, aucune mise conseillée.
- Chance de COACH = prix du marché + part × écart de JUPITER (écart limité à 15 points). Un choix demande une marge positive au prix payable, frais compris, et un prix entre 12 et 88 centimes.
- Au plus 20 choix par soir, 3 par match, 7 par statistique, 1 par joueur. Les plus gros écarts sans expérience favorable (équipes, totaux, vainqueurs, écarts) vont dans « À surveiller ».
- **Expérience** : la part de départ vient de 85 812 prix d'avant-match de 2026-27, dont 60 679 comparables à une prévision. Pour des écarts de 2 à 15 points :

| Type d'écart | Appris avant le 5.12 | Vérifié après | Départ retenu |
| --- | --- | --- | --- |
| Joueurs, « plus de » (points, rebonds, passes, 3 points) | 0,66 | 0,68 | 0,65 |
| Joueurs, « moins de » | -0,44 | -0,20 | 0 |
| Interceptions et contres, « plus de » | 0,69 | 0,67 | 0,65 |
| Interceptions et contres, « moins de » | 0,39 | 0,55 | 0,40 |
| Points d'équipe | -0,22 à -0,42 | 0,21 à 0,24 | 0 |

- **Limite importante** : ces prix sont souvent le milieu d'un écart très large, donc pas achetables. Le gain du rejeu ne prouve rien. Le volume total ne sert pas de filtre : il contient les échanges faits pendant le match.
- Une absence qui va dans le même sens (LUNA) n'a pas donné de meilleurs choix dans ce rejeu : COACH l'affiche, sans bonus.
- Chaque match jugé corrige les parts : l'archive pèse autant qu'environ 300 lignes en direct.
- Verdict à 300 puis 600 choix jugés : l'intervalle à 95 % du gain, par match, doit être entièrement au-dessus de zéro. Règle fixée le 31.12.2026, avant le premier choix.
- Si la collecte a plus de 9 heures, COACH se tait.

## Journal commun
- `jupiter/journal.py` relit les registres de NEPTUNE (avec VENUS), LUNA, JUPITER et COACH, et écrit seulement `site/journal.json`. C'est une vue recalculée à chaque passage : aucune donnée source n'est modifiée et rien n'entre dans un calcul.
- **Autopsie d'une équipe** : résultat − prévision = rythme + nombre de tirs + adresse à 3 points + adresse à 2 points + lancers francs + prolongation + vision du moteur (ce qu'il attendait en plus de la moyenne des deux équipes). La somme est exacte. Il faut 10 matchs avant.
- **Autopsie d'un joueur** : temps de jeu + nombre de tirs + adresse.
- Sur 2026-27 (670 lignes, prévisions 2.0 recalculées), l'adresse explique 76 % des erreurs. Aucune cause n'est liée au match suivant de la même équipe : tous les intervalles à 95 % contiennent zéro.
- Une correction ne sera proposée que si une erreur se répète, puis testée en parallèle avant tout accord du propriétaire.

## Simulation
- Dans le navigateur (`odds.js`), chaque match à venir est joué 4 000 fois. Marge et total suivent les chances affichées ; points, rebonds et passes d'un joueur partagent une part de hasard.
- Contrôle : doubles-doubles annoncés 10,8 % et observés 10,9 % en 2025-26 ; 11,6 % et 11,8 % en 2026-27.

## Probabilités
- Chance de dépasser une ligne (toujours en demi-point), si le joueur joue. Joueurs : loi binomiale négative, plus points + rebonds + passes. Équipes : loi normale, sauf interceptions et contres.
- Constantes réglées sur 2024-25 et 2025-26, contrôlées sur 2026-27. Exemple, points des joueurs (moteur 3.0, 5 lignes par joueur-match) : annoncé 28 %, observé 28 % ; 50 % / 51 % ; 73 % / 74 %.
- `chances` dans `evaluation.json` : annoncé, observé et nombre de cas, à la moyenne de saison + 1/2.
- Points faibles connus sur 2026-27 : points d'équipe surestimés d'environ 1 point, balles perdues d'équipe d'environ 0,2.

## Marchés
- `quotes_AAAA-MM-JJ.csv` : meilleurs prix d'achat et de vente Polymarket dans les 12 h avant le match, pour les points d'équipe et six statistiques de joueurs. Seuls les écarts d'au plus 10 centimes sont gardés ; `markets.json` compte les autres.
- Un joueur dont le nom n'est pas reconnu sans ambiguïté est laissé de côté et listé.
- Suivi sur le papier, sans aucun ordre : première fois où l'avantage dépasse 5 centimes au prix réellement payé, frais compris (0,05 × prix × (1 − prix)). Une position par joueur ou équipe et par statistique ; les joueurs annoncés absents ou incertains sont exclus.
- Verdict lu à 200 puis 400 matchs ayant au moins une position : le gain moyen doit être positif avec un intervalle à 95 % entièrement au-dessus de zéro. Règle fixée le 30.12.2026, avant le premier prix enregistré.
- Limite : la quantité disponible au meilleur prix n'est pas connue ; un joueur qui ne joue pas est compté à part.

Rejeu ponctuel du 30.12.2026 sur les marchés déjà réglés de la saison (dernier prix affiché avant le match) :
- **Points d'équipe : le marché est meilleur.** Erreur 8,90 points contre 9,33 pour Jupiter (670 cas). L'écart entre les deux n'annonce rien (poids -0,06, intervalle -0,40 à +0,30).
- **Joueurs : Jupiter bat le prix affiché, mais ce n'est pas un gain.** Ce prix est souvent le milieu d'un écart de 20 à 30 centimes, sur des marchés à environ 200 $ de volume. Personne ne peut acheter à ce prix, d'où l'enregistrement des vrais prix.

## Confiance
- Une note par statistique, pour les joueurs et pour les équipes, dans `evaluation.json` (`confidence`). Elle répond à une question : quand Jupiter s'écarte du prix, faut-il le suivre ?
- Sur le dernier prix enregistré avant chaque match, on mesure la part de l'écart que les résultats confirment. La note est la borne basse de l'intervalle à 95 %, calculé par match. Elle vaut 0 tant qu'il y a moins de 200 matchs, ou si cette borne est négative.

## Site
- Adresse : https://sheed93.github.io/nba-totals-lab/JUPITER/site/ (GitHub Pages, publié depuis `main`).
- Il lit `data/jupiter/site` dans la branche `data` : `index.json` (matchs, bilan, constantes) et `day_0.json` à `day_6.json`, un fichier par jour de semaine américain, réécrit chaque semaine. Fenêtre : 4 jours passés, 2 jours à venir.
- `replay_AAAA.csv` et `jupiter/replay.py` : prévisions du moteur 2.0 recalculées pour les matchs que Jupiter n'a pas prévus à temps, avec les seules données connues le matin du match. Toujours marquées « recalculé », jamais lues par le registre, les verdicts, la confiance ou le mail.
- `lab.json` : une ligne par pronostic réglé de la saison, pour le Statistic Lab. Tous les calculs du laboratoire se font dans le navigateur.
- Les résultats de NEPTUNE sont copiés de `predictions_ledger.jsonl` et `backtest_report.json`, en lecture seule.
- `odds.js` refait les calculs de `odds.py` dans le navigateur, pour toutes les lignes. Un test compare les deux.
- Lunette LUNA : « Sans LUNA » montre le moteur 2.0, « Avec LUNA » le moteur 3.0 (joueurs) et 4.0 (équipes). Les minutes et les points des joueurs changent.
- Page LUNA : absents récents (annoncés « Out », vus dans l'un des cinq derniers matchs de leur équipe), incertains, et joueurs dont la prévision change. Une absence plus longue est déjà dans les moyennes.
- ORBIT surveille Jupiter en lecture seule, aux mêmes passages que NEPTUNE (dépôt `agents-maintenance`).
- Vainqueur du match : écart prévu = 1,58 + 1,114 × (domicile − extérieur), écart-type 14,53. Rejeu 2026-27 (335 matchs) : 65,4 % de vainqueurs trouvés, erreur de Brier 0,225 contre 0,250 au hasard.
- Scores en direct : ESPN, lu par le navigateur. Si ESPN ne répond pas, le site reste utilisable.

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
    node --check JUPITER/site/app.js
    python JUPITER/run.py
    python JUPITER/evaluate.py data/jupiter 2027

## Historique
Les travaux 0.1 à 1.3 restent dans les branches `jupiter-foundation`, `jupiter-1.2-data-flow`, `jupiter-1.3-vault` et `feat/jupiter-1.3-box-sync`. Ce sont des archives : ne pas les fusionner, elles modifient le moteur de NEPTUNE. L'archive SQLite et sa sauvegarde chiffrée y restent : l'historique de la branche `data` les remplace.

Historique : SportsDataverse (sportsdataverse.org), CC BY 4.0. Les droits d'ESPN restent distincts.

## Duel : NEPTUNE, JUPITER et DUO

- `jupiter/duel.py` compare NEPTUNE et JUPITER sur les mêmes matchs, avec leur dernier mot avant le début, et enregistre un prono commun, DUO (`duo-1.0`), dans `duo_AAAA-MM.csv` : ajout seul, avant le match.
- Total : 50 % NEPTUNE, 50 % JUPITER. Écart : 35 % NEPTUNE, 65 % JUPITER. Poids fixés le 31.12.2026.
- Étude (`site/duel_season.json`, 335 matchs rejoués du 09.11 au 29.12.2026). Erreur sur le total : NEPTUNE 14,23, JUPITER 14,53, DUO 14,19, marché 14,06. Sur l'écart : 11,72, 11,30, 11,16. Vainqueurs : 201, 219, 208.
- Gains nets (intervalle à 95 %) : DUO contre NEPTUNE sur l'écart, −0,56 [−0,96 ; −0,15] ; DUO contre JUPITER sur le total, −0,34 [−0,66 ; −0,03]. Les autres écarts ne sont pas prouvés, et DUO ne bat pas le marché.
- Limites : le dosage a été choisi sur ces mêmes matchs (appris sur la première moitié : 0,54 et 0,37, ce qui tient sur la seconde), et les absences du rejeu sont les vraies, connues après coup.
- Verdict en direct à 200 puis 400 matchs enregistrés : DUO est déclaré meilleur sur le total ou sur l'écart seulement s'il bat les deux moteurs, intervalle entier sous zéro. Il n'alimente ni NEPTUNE, ni VENUS, ni COACH.

### Corrections testées et non retenues (31.12.2026)
Erreur de JUPITER 4.0 sur le total, 1 076 matchs par saison passée et 335 en 2026-27. Actuel : 14,57 / 15,17 / 14,53.

- **Rythme trop élevé** : +0,3, +0,6 puis +1,4 possession selon la saison, surtout en début de saison (décembre 2026 : +0,8). Retirer exactement le biais de la saison, ce qui n'est possible qu'après coup, donnerait 14,52 / 15,09 / 14,51. Demi-vie plus courte ou retrait de l'erreur des derniers matchs : intervalle à 95 % toujours autour de zéro en 2026-27.
- **Forme récente** (3 à 20 derniers matchs) : au mieux −0,07 en 2026-27, et une perte de 0,07 à 0,11 quand le réglage appris sur une saison passée est jugé sur l'autre.
- **Prudence** (total rapproché de la moyenne de la ligue) : −0,09 à −0,20 en 2026-27, mais une perte sur les deux saisons passées.

Aucun nouveau modèle n'est ajouté : aucun gain ne tient sur les trois saisons.

### Affichage : le total du match d'abord (31.12.2026)
À la demande du propriétaire, le site et le mail jugent NEPTUNE, JUPITER et DUO sur le total des deux équipes : erreur en points, et bon ou mauvais côté de la ligne du marché, avec la même règle pour tous. Le vainqueur n'est plus un critère de réussite. Il reste dans la simulation et dans les données. Sur les 335 matchs rejoués, bon côté : NEPTUNE 185, JUPITER 163, DUO 182.

### Avec VENUS 2.0 (31.12.2026)
NEPTUNE utilise désormais VENUS 2.0. Sur les mêmes 335 matchs : NEPTUNE 14,15, JUPITER 14,53, DUO 14,30, marché 14,06. NEPTUNE bat JUPITER de 0,38 [0,08 ; 0,68]. DUO ne fait pas mieux que NEPTUNE seul (+0,15 [−0,01 ; +0,30]). Les chiffres plus haut concernent VENUS 1.2. La version de NEPTUNE est inscrite dans chaque ligne de DUO et le verdict en direct repart de zéro.

### Tableau de COACH et résumés (31.12.2026)
- `coach.board` donne au site les meilleurs pronostics du moment dans toutes les rubriques : d'abord ceux que l'expérience soutient, puis les autres, marqués « à confirmer ». Sur un total, l'avis de NEPTUNE passe en premier. C'est une vue : seuls les choix enregistrés (`CHOICE`) comptent dans le verdict, dont les règles n'ont pas changé.
- Le résumé « En bref » reprend les valeurs publiées : NEPTUNE, la part de LUNA, JUPITER et la ligne du marché (celle de NEPTUNE, sinon la plus équilibrée vue par COACH).
