# ORO — intégration de test

Ce déploiement est destiné à Ubuntu/Debian x86_64. Il utilise le client Flutter du dépôt LEPR0-git/oro-mobile, au commit a565eb753b6d3e0e7604998a63924c0c89825458, et une API de test compatible avec son contrat.

## Démarrer

Depuis le VPS, en utilisateur normal disposant de sudo :

```bash
git clone --branch integration-deploiement-test --single-branch https://github.com/LEPR0-git/ORO-WORKSHOP-INF4027.git oro-deploy
cd oro-deploy
bash deployment/deploy.sh
```

Modes : `all` (défaut), `server` (API uniquement), `build` (APK uniquement). L'installation Android accepte les licences SDK. Pour les notifications de certificat, définir LE_EMAIL avant le lancement.

API publique : https://master-1.southafricanorth.cloudapp.azure.com

APK : `~/oro-integration-test/artifacts/ORO-test-arm64.apk`. Le projet Flutter utilise la signature debug, même pour le build release. Ne pas distribuer comme APK de production.

Compte : test@oro.test ; mot de passe généré sur le serveur, consultable uniquement via sudo :

```bash
sudo grep '^ORO_TEST_PASSWORD=' /etc/oro-test/service.env
sudo systemctl status oro-test
curl -fsS https://master-1.southafricanorth.cloudapp.azure.com/api/v1/health
```

Laisser TCP 80 et 443 accessibles au public pour TLS, et SSH aux administrateurs. Le port 18000 reste lié à 127.0.0.1. Le script ne change pas les règles du pare-feu Azure ni les clés SSH. Le service conserve les données dans /var/lib/oro-test ; ne pas y envoyer de données réelles de citoyens.

## Limites

Le véritable code des microservices d'authentification, réception, validation IA serveur, regroupement de zones, récompenses et MongoDB Atlas n'est pas présent dans les dépôts examinés. Cette API de substitution à compte unique prend en charge la connexion JWT RSA, la réception d'une photo JPEG et l'historique privé SQLite. Les signalements restent EN_TRAITEMENT, aucun token n'est attribué et le résultat IA mobile n'est pas une validation serveur. Les autres API de démonstration du dépôt ne sont pas exposées.

Le script vérifie le certificat HTTPS, la connexion, le refus anonyme et la lecture authentifiée. Il exécute également flutter analyze et flutter test avant le build. Les tests n'ont pas encore été exécutés sur le VPS. Aucun transfert automatique vers Google Drive n'est configuré ; récupérer l'APK par SCP, puis le déposer dans Drive. Installer sur un VPS de test disposant de suffisamment de disque et de mémoire pour Android (environ 25 Go libres et 8 Go de RAM conseillés). Si les ports 80/443 sont déjà utilisés par un autre serveur web, examiner le conflit avant de continuer. Les modifications sont isolées dans un service et un vhost dédiés, mais le script n'est pas une transaction avec retour arrière automatique.
