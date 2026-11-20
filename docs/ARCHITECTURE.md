# ORO — état technique et architecture cible

## Inclus et exécutable

- FastAPI + SQLite (API de démonstration) : rapport JSON, upload photo validée puis réencodée, export GeoJSON, statut, compteurs, génération reproductible de signalements artificiels, baseline naïve, suggestion de points triés par priorité, rapport textuel déterministe, demande d'entraînement enregistrée sans exécution.
- Tableau de bord HTML/Leaflet : carte, filtres limités, comptes, baseline, état modèle, signalements fictifs.
- Scripts PyTorch : génération d'illustrations, MobileNetV3-small train/val/test, sauvegarde checkpoint/metrics, inférence batch, CSV et planche d'images étiquetées, export ONNX optionnel.
- Script de décalage descriptif des distributions avant/après sur données synthétiques.
- Passerelle Node.js Fastify minimale (proxy métier en lecture / création JSON), distincte du démonstrateur Python.
- React Native/Expo : caméra, GPS, upload, file locale rudimentaire, bouton de vérification de manifeste ; modèle natif non intégré.

## NON inclus — ne pas confondre avec une fonctionnalité finie

- Authentification et permissions, stockage objet S3, PostgreSQL/PostGIS réel.
- Entraînement déclenché réellement par l'API, Redis + workers, MLflow, Evidently, alertes de production.
- Modèle de vision serveur entraîné sur de vraies photos, seuils calibrés, quantification INT8.
- Optimisation réelle OR-Tools/OSRM (la démo trie simplement les priorités).
- Modèle LightGBM entraîné sur historiques réels (la démo calcule une moyenne de signalements).
- Exécution Ollama / LLM (la démo utilise du texte déterministe traçable).
- Déploiement ONNX avec signature, installation atomique et rollback sur téléphone.

## Architecture cible

```text
React Native -- HTTPS --> Node Fastify [auth, validation, rapports]
                              |-> PostgreSQL + PostGIS [spatial, incidents, bacs]
                              |-> stockage privé des photos
                              |-> Redis queue ----> Python workers [vision/train]
Vue dashboard --------------->|                 |-> MLflow + Evidently
                                                |-> LightGBM + OR-Tools/OSRM
                                                |-> Ollama optionnel + outils contrôlés
Version ONNX publiée ---------> stockage de modèles signé + manifeste
```

## Phases recommandées

1. Fiabiliser la collecte offline et les permissions/identifiants idempotents.
2. Migrer de SQLite à PostgreSQL/PostGIS et séparer les photos des entrées métier.
3. Constitution du dataset local ; mesurer rappel/faux rejets sur un vrai test terrain.
4. Brancher ONNX Runtime dans un build natif et le registre signé des versions.
5. Ajouter file de jobs + MLflow, vrais modèles serveur et évaluation MLOps.
6. Obtenir les historiques de bacs/collectes ; tester baseline vs LightGBM.
7. Ajouter OSRM/OR-Tools avec contraintes de véhicules + validation agent.
8. Ajouter LLMOps uniquement pour rapports fondés sur appels métier autorisés.

## Sécurité

Les endpoints `/api/v1/admin/*` et `/api/v1/demo/seed` ne sont pas authentifiés : uniquement LOCAL. Ne jamais exposer ce dépôt sur un IP publique avant durcissement ; protéger photos/géolocalisation et ne pas exposer de rapports de citoyens sans droits.
