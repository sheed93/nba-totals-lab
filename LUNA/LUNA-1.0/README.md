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
