# ORO — Prototype pédagogique de gestion intelligente des déchets

> **ÉTAT : prototype démonstratif, non prêt pour la production.** Il comprend une API FastAPI réelle, un dashboard cartographique, des outils de génération de données simulées, un entraînement MobileNetV3 opérationnel avec dépendances ML, un script d'étiquetage des prédictions, une ébauche React Native et une passerelle Node.js facultative. **Les fonctions prédictives et LLM du dashboard sont des baselines/gabarits, pas des modèles ML/LLM déployés.**

## Démarrage rapide (Kali Linux / Linux)

```bash
cd ORO_Prototype
python3 -m venv .venv
source .venv/bin/activate
pip install -r services/demo_api/requirements.txt
uvicorn services.demo_api.app:app --host 127.0.0.1 --port 8000
```

Ouvrir `http://127.0.0.1:8000/dashboard/` ; documentation API : `http://127.0.0.1:8000/docs`. Cliquez sur « Générer 160 signalements simulés ». Le fond OpenStreetMap/Leaflet nécessite une connexion Internet.

## Première expérience IA (CPU)

```bash
pip install -r requirements-ml.txt
python ml/scripts/run_experiment.py --generate-demo --epochs 2
# ou lancer les trois scripts individuellement
python ml/scripts/monitor_demo.py
```

Résultats : `ml/outputs/mobile_mobilenet.pt`, `mobile_mobilenet.metrics.json`, `labeled/predictions.csv`, `labeled/contact_sheet.jpg`, `drift_report.json`.

**Très important :** Les illustrations synthétiques sont destinées à vérifier que le code marche, et non à prouver qu'une IA reconnaîtra de vrais déchets. Sans poids préentraînés (`--pretrained`) et sans images de terrain, les prédictions ne sont pas exploitables. Avec `--pretrained`, l'environnement télécharge les poids ImageNet à la première exécution.

## Vrais datasets

Lire `docs/DATASETS.md` : liens, licences à contrôler, emplacement exact, correspondances de classes et préparation des partitions. Avant tout entraînement terrain, constituer `ml/datasets/curated/mobile/{relevant,irrelevant}` puis exécuter `prepare_from_folders.py`.

## Tester avec des photographies personnelles

```bash
python ml/scripts/prepare_from_folders.py --source ml/datasets/curated/mobile --out ml/datasets/prepared/mobile
python ml/scripts/train_mobilenet.py --data ml/datasets/prepared/mobile --epochs 5 --pretrained
python ml/scripts/label_after_training.py --model ml/outputs/mobile_mobilenet.pt --input ml/datasets/prepared/mobile/test
```

Respecter le consentement, la confidentialité des photos et les licences.

## Optional Node.js gateway

```bash
cd services/node_api
npm install
npm run dev
```

Node sur `http://127.0.0.1:3000`; FastAPI continue de fonctionner sur `:8000`. La passerelle est volontairement minimale : pas d'authentification, pas de PostGIS et pas d'upload multipart.

## Mobile

Voir `apps/mobile/README.md`. Caméra, GPS et envoi existent dans l'ébauche, mais **pas encore de moteur ONNX intégré ni de mise à jour effective**.

## Docker facultatif

`docker compose up` lance le démonstrateur sur localhost:8000. Il ne lance pas les entraînements ML.

## Documentation et limites

- `docs/CAHIER_DES_CHARGES.pdf` — spécification regroupée (aussi accessible séparément à la racine du ZIP).
- `docs/DATASETS.md` — acquisition, licences et emplacements.
- `docs/SCENARIO_DEMO.md` — démonstration MLOps/LLMOps rigoureuse.
- `docs/ARCHITECTURE.md` — réalisé / non réalisé / chantiers suivants.

Toutes les routes administrateur de cette version sont **non authentifiées et réservées à un environnement local de test**. Ne pas exposer le port sur Internet.
