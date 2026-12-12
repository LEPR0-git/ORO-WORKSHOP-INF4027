# ORO — intégration réelle, sans prédiction du ramassage

Sur le VPS déjà configuré, en utilisateur lepro :

```bash
cd ~/oro-deploy
git pull --ff-only origin integration-deploiement-test
bash deployment/full/deploy-full.sh
```

Le script clone Auth et Réception/Validation à des commits épinglés. La validation utilise le commit 102b47407256f499e3e2d14a113a30c13f737841, qui contient le checkpoint MobileNetV2 V4. Le fichier doit correspondre au SHA-256 5a4e8c3861bdff1723824adbe6f1fdb6de11763dc83cca246188f62d9c85c0bd avant tout basculement. Le script arrête l'installation en cas d'empreinte invalide ; aucun fallback mock. Il construit l'image PyTorch CPU et active les workers de validation, de regroupement métier, d'expiration et d'outbox.

MongoDB local replica set (choix validé par le responsable du déploiement), réseau privé sans port MongoDB publié, volumes persistants, JWT RS256 et secret interservices générés sur le VPS. L'adaptateur Green Tokens vérifie les événements outbox et appelle le crédit idempotent du service Auth. Le mode GPS est offline : pas de vérification externe. L'adaptateur et les workers doivent encore être testés de bout en bout.

Le script vérifie MongoDB, JWT, le chargement MobileNet, l'authentification et l'historique avant de basculer Nginx vers les vrais services. L'ancien backend et sa base SQLite restent disponibles pour retour arrière ; les anciens signalements ne sont pas migrés. Le compte de test est recréé avec le même mot de passe, mais un nouvel identifiant. Les photos ne sont pas exposées par Nginx. Ne pas relancer deployment/deploy.sh en mode server/all après basculement.

Le microservice de prédiction du ramassage et PostgreSQL ne font plus partie du déploiement actuel. Si le script antérieur a déjà lancé un stack oro-predict, cette version ne le supprime pas automatiquement, afin de préserver les données.

APK public de test, signé debug, déjà publié automatiquement :
https://github.com/LEPR0-git/ORO-WORKSHOP-INF4027/releases/tag/oro-test-48972489379-1

Le script révisé n'a pas été exécuté sur le VPS par l'assistant. Les tests des services réels et les tests mobiles restent à faire. MongoDB local sans authentification propre est isolé dans le réseau Docker de test ; ne pas considérer cette configuration comme une configuration de production.
