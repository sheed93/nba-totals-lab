# LUNA 1.0 — La lunette des absences

**État :** utilisée par VENUS 2.0 depuis le 31.12.2026, à la demande du propriétaire.

- **Marqueur absent** : −0,122 point sur le total par point habituel manquant (erreur type 0,018).
- **Protecteur du cercle absent** : +2,148 points par contre habituel manquant (erreur type 0,365).
- Une absence ne compte que pour ce que la saison ne montre pas encore : `part des matchs joués − chance de jouer ce soir`. Un blessé de longue date ne compte presque plus, un joueur de retour compte dans l'autre sens.
- Un joueur « incertain » compte pour moitié. Cette moitié est une hypothèse, à mesurer avec les annonces archivées depuis le 30.12.2026.

## Mesure
2 493 matchs rejoués avec les seules données du passé. Gain de LUNA dans la formule de production : 2024-25 −0,11 [−0,27 ; +0,04], 2025-26 −0,09 [−0,18 ; +0,01], 2026-27 −0,17 [−0,32 ; −0,02], ensemble −0,11 [−0,19 ; −0,03] point d'erreur.

**Limite :** dans ce rejeu, les absents sont lus dans la feuille de match. En direct, LUNA ne connaît que les annonces. `LUNA-0.9/evaluate.py` mesure donc chaque jour le gain réel (`luna_1_0`), avec un verdict à 200 matchs.

La règle précédente (lien fermé jusqu'à 200 matchs jugés) concernait l'indice 0.9, qui additionnait seulement les points des absents. Sa mesure continue à part.

# LUNA 1.1 — À côté de LUNA 1.0 depuis le 31.12.2026

**État :** calculée et enregistrée avant chaque match (`luna_1_1_total` dans le registre), jamais utilisée dans le total de NEPTUNE.

Une absence redistribue les points au lieu de les retirer : les coéquipiers en rattrapent 96 % pour un joueur à 8–12 points, 80 % au-delà de 25 (7 419 matchs manqués, trois saisons). Trois effets :
- **Star** : −0,100 × points² / 20. Un absent à 10 points enlève 0,5 point au total, un absent à 30 points 4,5.
- **Protection** : +1,695 par contre habituel manquant.
- **Influence personnelle** : 0,260 × ce que les totaux ont vraiment fait dans ses matchs manqués, par rapport à VENUS sans LUNA. 25 matchs de doute sont ajoutés : peu de matchs manqués, peu d'effet. La mémoire est `data/luna_influence.json`, complétée une fois par jour.

2 493 matchs rejoués avec ce code (`study_1_1.py`), 1.1 contre 1.0 : 2024-25 −0,09 [−0,18 ; −0,02], 2025-26 −0,02 [−0,08 ; +0,05], 2026-27 −0,02 [−0,12 ; +0,08], ensemble −0,05 [−0,10 ; −0,01] point d'erreur. Placebo (influence donnée à un autre joueur au hasard) : aucun gain. 17 variantes essayées, ce qui flatte un peu la meilleure.

**Verdict** (`luna_1_1` dans `luna_evaluation.json`) : lu une seule fois, sur les 200 premiers matchs jugés. LUNA 1.1 ne remplace 1.0 que si l'intervalle à 95 % du gain est au-dessus de zéro, et avec l'accord du propriétaire.
