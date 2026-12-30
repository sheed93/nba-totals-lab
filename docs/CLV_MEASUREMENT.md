# NEPTUNE — Spécification de mesure CLV

**Statut :** collecte active sur le flux intraday NEPTUNE ; les observations de clôture et la couverture CLV restent en maturation.  
**Référence :** CLV-01 · 2026-12-29

## Périmètre
Cette couche mesure les observations de marché autour des prévisions NEPTUNE. Elle ne modifie ni la formule prédictive, ni les coefficients de JUPITER/VÉNUS, ni les prévisions ou règlements historiques.

## Règles canoniques
- Prévision : dernière prévision valide capturée strictement avant le tipoff.
- Entrée : premier snapshot valide entre T−24 h et T−1 h, bornes incluses.
- Closing : dernier snapshot valide strictement avant le tipoff.
- Une entrée est immuable après création. Les arrivées tardives sont conservées à part et comptées.
- Les timestamps sont stockés en UTC. L'affichage local utilise Europe/Zurich sans réécriture.
- Une correction du tipoff avant la création d'entrée s'applique à la future entrée. Après création, l'entrée et son contexte restent inchangés ; la correction est historisée.
- Toute comparaison entrée/closing doit partager le même game_id, market_id et provider.

## Identité du marché
Le market_id canonique est dérivé des six propriétés de contrat, avec l'identifiant natif du marché fournisseur inclus dans l'empreinte afin de distinguer deux marchés Polymarket qui partagent le même contrat sémantique. La ligne et les cotes restent des observations, jamais des composants d'identité. La ligne et les cotes sont des observations, jamais des composants d'identité. Deux providers constituent deux marchés différents et ne sont pas comparés entre eux.

## Provenance
- source : fournisseur publiant l'observation (par ex. Polymarket ou bookmaker).
- entry_source : méthode d'acquisition de l'entrée (live_feed, manual_recovery, retry/recovery).
- closing_source : méthode d'acquisition du closing.
Ces champs décrivent des dimensions différentes.

## Métriques distinctes
- line_movement_raw = closing_line − entry_line
- clv_favorable (Over) = entry_line − closing_line
- clv_favorable (Under) = closing_line − entry_line
- edge_initial = projected_total − entry_line
- accuracy = projected_total − actual_total

Le mouvement brut ne dépend pas du side. Le CLV favorable dépend du side ; celui-ci reste nullable. Une absence de side ne bloque donc pas le calcul du mouvement brut. Les compteurs de mouvements bruts calculables et de CLV favorables calculables restent séparés via `summarize_metric_coverage`. Une prévision sans marché peut tout de même contribuer au compteur d'accuracy.

## Adaptateur Polymarket
`engine/polymarket_clv_adapter.py` normalise les observations Polymarket uniquement si un contrat de marché revu fournit explicitement les six champs canoniques. Il conserve l'identifiant natif Polymarket séparément du hash canonique et traite `outcomePrices` comme des probabilités de marché (0–1), jamais comme des cotes décimales. La question, le slug, la description et les libellés sportifs ne servent jamais à déduire la période, le périmètre, l'inclusion des prolongations ou les règles de règlement. Un contrat incomplet, un timestamp invalide ou une observation sans ligne ni prix valides est mise en quarantaine. Les tests d'intégration dédiés se trouvent dans `tests/test_polymarket_clv_adapter.py`.

L'adaptateur est branché au rafraîchissement intraday NEPTUNE pour les marchés NBA full-game totals dont le contrat explicite est défini dans `engine/clv_pipeline.py`. Les marchés ambigus ou les identités historiques qui associent plusieurs IDs fournisseur au même hash sont exclus des métriques dérivées ; les lignes historiques restent conservées. Les observations de clôture sont retenues uniquement si leur timestamp précède strictement le tipoff.

## Données manquantes
Une donnée absente reste null. Une observation contenant des cotes mais aucune ligne peut être conservée comme observation partielle, mais ne produit pas de line movement ni de CLV sur la ligne.

## Intégrité et sécurité
- Ledger append-only ; un record_id déjà présent n'est jamais remplacé.
- Les calculs doivent être idempotents.
- Les prévisions sans marché contribuent à l'accuracy, pas au CLV/ROI.
- Le CLV ne doit jamais être calculé entre deux providers.
- Les rapports historiques walk-forward restent séparés des prévisions prospectives.
- Le classeur Excel sert uniquement à l'inspection ; il n'écrit jamais le ledger.
- Aucun ajustement automatique de coefficients sur corrélations descriptives ou petits échantillons.

## Tests
Les tests T-CLV-01 à T-CLV-35 sont implémentés dans `tests/test_clv_measurement.py`. T-CLV-34 vérifie que les valeurs vides et non finies ne gonflent pas les compteurs de couverture ; T-CLV-35 vérifie qu'une entrée sans ligne est explicitement marquée partielle. Les tests d'adaptateur Polymarket ADAPTER-01 à ADAPTER-08 sont implémentés dans `tests/test_polymarket_clv_adapter.py`.

## Conditions avant intégration en production
1. Valider les contrats de données réels des snapshots et forecasts.
2. Maintenir des groupes de concurrence distincts pour le rafraîchissement quotidien, l'intraday et le settlement ; les publications utilisent un cycle fetch/reset/recompute/push avec retry.
3. Ajouter la persistance append-only de snapshots tardifs et d'événements de correction.
4. Brancher la mesure sur les flux existants sans réécrire les anciens enregistrements.
5. Exécuter des tests d'intégration sur données figées et vérifier le non-leakage.
6. Activer la collecte CLV uniquement après revue et approbation humaine.
