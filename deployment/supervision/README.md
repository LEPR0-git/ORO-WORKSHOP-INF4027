# ORO supervision + ORO Predict

Installation indépendante sur le VPS existant, sans remplacer les conteneurs oro-full ni leurs volumes. Exécuter comme lepro :

```bash
git clone --branch integration-supervision-prediction --single-branch https://github.com/LEPR0-git/ORO-WORKSHOP-INF4027.git ~/oro-dashboard-deploy
cd ~/oro-dashboard-deploy
bash deployment/supervision/deploy-dashboard.sh
```

Le script clone le projet de Christ au commit 495b54e0844e8710f1959506e0bb84f5d4cf52e0, lance son Compose natif (PostgreSQL, API, worker, scheduler, gateway), puis construit le dashboard. Identifiants propres au responsable : admin et mot de passe aléatoire dans ~/oro-supervision/dashboard/admin-password.txt (permissions 600). Le navigateur utilise HTTP Basic uniquement via HTTPS. Les données citoyennes ne sont pas envoyées à Christ ; seulement les identifiants métier des incidents et rapports validés, les dates et le secteur. Les photos locales sont montées en lecture seule, protégées, et ouvertes sur demande. Le lien OpenStreetMap est externe et volontaire, les coordonnées seront transmises à ce site si ouvert. La carte intégrée représente les coordonnées relatives sans fond routier.

Le dashboard ne modifie ni les signalements, ni les zones, ni les soldes MongoDB. Il garde les interventions et le journal de collecte dans SQLite indépendant. Le statut COLLECTE ne modifie pas le cycle métier du moteur de validation. Ne pas relancer l'ancien deploy-full.sh sans vérifier le vhost Nginx. Pour une vraie production : comptes nominatifs, rotation des secrets, contrôle d'accès MongoDB, sauvegardes, RBAC et audit plus complet.

## Flux prévision

- Un responsable doit associer chaque zone confirmée ORO à un secteur stable et un incident identifié (et non assimiler arbitrairement une zone GPS à un incident). Plusieurs zones du même incident peuvent partager le même identifiant et secteur après contrôle. Correspondance immuable dans cette V1.
- Transférer les événements validés. Le service utilise les dates d'origine et de création de l'outbox, et la date réelle de réception côté Christ. Le re-jeu du même événement est idempotent selon le contrat Christ. Les événements sans preuve de date sont ignorés, signalés dans skipped. Les corrections/révocations ne sont pas gérées dans cette V1.
- Attester une journée close seulement avec une preuve réelle de couverture complète du secteur, y compris les jours à zéro incident. Le bouton synchronise d'abord les zones associées. Il ne prouve pas par lui-même que la couverture est complète. Pas d'attestation fictive ni de génération de données de démonstration.
- Demander une prévision 24 h/72 h ; Christ exige au moins 28 jours consécutifs de couverture confirmée et une version active de modèle. Son entraînement exige aussi un jeu de données plus important. Le nombre attendu d'incidents validés distincts est un indicateur de priorité, pas une probabilité de débordement ni une tournée optimisée.
- Les workers de Christ sont démarrés selon sa configuration native ; l'absence de données peut produire des jobs d'entraînement non aboutis. La synchronisation depuis la supervision est manuelle à ce stade ; aucun flux automatisé ne fabrique des attestations.

Le déploiement n'a pas été exécuté sur le VPS par l'auteur de cette intégration. Le script fait les smoke tests avant exposition HTTPS et restaure le vhost en cas d'échec. Conserver les données et les secrets existants.
