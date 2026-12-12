# Intégration réelle ORO — environnement de test
Sur le VPS déjà configuré (compte lepro):
```bash
cd ~/oro-deploy
git pull --ff-only origin integration-deploiement-test
bash deployment/full/deploy-full.sh
```

Le script clone trois dépôts à des commits épinglés, crée une instance MongoDB replica set isolée, génère RSA et secret interservices, démarre Auth, Réception/Validation et l'adaptateur Green Tokens, puis le stack ORO Predict (PostgreSQL, API, worker, scheduler). Les routes mobiles restent sur le DNS HTTPS existant. Le script teste les services, inscrit le compte de test existant dans Auth (même mot de passe, nouvel identifiant), vérifie le JWT interservices et conserve l'ancien service/SQLite pour retour arrière. Il ne migre pas les anciens signalements de test. Les photos ne sont pas exposées par Nginx.

Le fichier V4 n'est pas versionné dans le dépôt de validation. Le script recherche dans le HOME du VPS un fichier waste_mobilenetv2_v4.pt dont le SHA-256 correspond au fichier de contrôle du dépôt. Sans lui, la réception est active mais l'ensemble des workers de validation et de récompense reste désactivé (pas de faux positifs ni de crédits simulés). Si le modèle est ensuite disponible, relancer le script. GPS en mode offline : aucune validation externe Google Maps. MongoDB local de test, pas Atlas.

L'adaptateur de récompenses vérifie la décision outbox, l'identifiant utilisateur et l'idempotence avant d'appeler le service Auth. Il n'est pas exposé publiquement. Son fonctionnement n'a pas été validé par un test de bout en bout avec le vrai modèle.

Le service Predict reste accessible sur 127.0.0.1:8082. Le flux d'événements validés n'est pas raccordé : le contrat amont exige des identifiants d'incident et des révisions stables ainsi que des attestations de couverture, qui ne peuvent pas être inventés. Aucun entraînement ni prévision réelle n'est prétendu.

Ne pas relancer l'ancien deploy.sh en mode server/all après ce basculement : il écraserait la configuration Nginx d'intégration. Conserver les sauvegardes du vhost. Le nouveau script n'est pas encore testé sur le VPS.

APK : GitHub Actions construit et publie une préversion dans GitHub Releases, sans authentification Drive ni transfert manuel. Dépôt public, APK signé debug, adresse de test publique ; ne pas y joindre de secrets ou données citoyens. La disponibilité du téléchargement dépend du succès du workflow.
