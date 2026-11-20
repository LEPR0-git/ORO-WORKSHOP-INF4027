# Scénario de présentation ORO (10-15 minutes)

1. **Collecte (3 min)** : démarrer API, ouvrir `/dashboard/`, expliquer la capture KoboCollect inspirée (photo+GPS+mode hors ligne), cliquer « Générer 160 signalements simulés ». Démontrer la carte et l'API GeoJSON. Dire explicitement : « données fictives pour tester les flux ».
2. **IA embarquée (4 min)** : lancer génération d'images symboliques, entraînement MobileNetV3, puis `label_after_training.py`. Ouvrir `ml/outputs/labeled/contact_sheet.jpg` et `predictions.csv`. Montrer les erreurs éventuelles, le rappel et les faux rejets. Dire : « ce test valide le pipeline de code, pas la capacité à reconnaître les déchets réels ».
3. **MLOps (2 min)** : ouvrir `mobile_mobilenet.metrics.json`; comparer epochs et métriques ; lancer `monitor_demo.py` après avoir généré les signalements; afficher `drift_report.json`. Expliquer qu'il s'agit d'un contrôle descriptif élémentaire, pas encore d'Evidently/MLflow automatisés.
4. **Prévisions et ramassage (2 min)** : afficher `/api/v1/forecast` et `/api/v1/routes/suggest`, expliquer baseline de volume et tri prioritaire, puis présenter LightGBM/OR-Tools comme étapes restantes après acquisition d'historiques réels.
5. **LLMOps (2 min)** : cliquer « Générer rapport explicable » ; expliquer que les fonctions retournent des faits de la base et que le texte est déterministe. Ollama/Gemma est une proposition d'évolution, non exécutée dans cette version. Montrer les champs `mode` et `evidence`.
6. **Version mobile (1 min)** : montrer la réponse de `/api/v1/models/mobile/latest` et le bouton de vérification dans l'ébauche mobile ; expliquer qu'aucun téléchargement réel du poids ONNX n'est implémenté.

## Commandes

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r services/demo_api/requirements.txt -r requirements-ml.txt
uvicorn services.demo_api.app:app --host 127.0.0.1 --port 8000
# second terminal
python ml/scripts/generate_demo.py --count 20
python ml/scripts/train_mobilenet.py --epochs 2 --batch-size 8
python ml/scripts/label_after_training.py
python ml/scripts/monitor_demo.py
```

## Questions difficiles à anticiper

- « D'où viennent vos performances ? » : métriques de démo sur illustrations artificielles, non généralisables ; il faudra évaluer sur photos réelles.
- « Le système prédit-il déjà le bac plein ? » : non, baseline moyenne des signalements. Nécessité de données de collecte et de remplissage pour modèle supervisé.
- « Où est le LLM ? » : non intégré ; texte traçable sans hallucination, connecteur LLM projeté.
- « Pourquoi le bouton entraîner ne lance-t-il rien ? » : sécurité et limites machine ; la tâche est enregistrée, l'exécution fiable par worker devra être développée.
- « Peut-on mettre à jour ONNX sur téléphone ? » : architecture spécifiée mais téléchargement/signature/activation ne sont pas encore codés.
