# ORO — Sources de données et emplacements précis

Dernière vérification indicative : 19 novembre 2026. **Ne redistribuez pas les photographies brutes sans avoir vérifié la licence effective de chaque source, de sa version et des images individuelles.** Aucun dataset réel n'est inclus dans le ZIP.

## Arborescence

```text
ml/datasets/
  raw/
    taco/          # annotations.json + images téléchargées du TACO officiel
    trashnet/      # images de tri matière, 6 classes (pas des bacs pleins)
    overflow/      # exports Roboflow bacs pleins / bacs qui débordent
    local_photos/  # scènes Yaoundé : bac, dépôt sauvage, situations normales
    negative/      # images SANS déchets : rue, pieds, murs, objets, paysage...
  curated/mobile/
    relevant/      # photos contenant des déchets ou des bacs en situation pertinente
    irrelevant/    # scènes non pertinentes, légalement utilisables
  prepared/mobile/{train,val,test}/{relevant,irrelevant}/
  prepared/server/{train,val,test}/  # classes serveur, à adapter et annoter
  synthetic/       # images originales dessinées par generate_demo.py
```

## A. TACO — déchets dans le monde réel

- Source officielle : https://github.com/pedropro/TACO ; archive de recherche : https://zenodo.org/records/3354286
- Usage : photos de déchets de rue, objets au sol, scènes réelles ; données annotées de type COCO, donc utiles à la vision serveur et au filtre mobile.
- Destination : `ml/datasets/raw/taco/` ; y conserver les annotations COCO et les photos dans les sous-dossiers tels que fournis.
- Préparation : récupérer des scènes réellement pertinentes ; pour le classifieur mobile, placer **une copie des photos sélectionnées** dans `ml/datasets/curated/mobile/relevant/` après contrôle manuel.
- Limites : les petites ordures isolées ne sont pas forcément des dépôts sauvages ; ne permet pas d'inférer « bac plein » ; contrôler licence des photos individuelles et attribution.

## B. TrashNet — matières recyclables, PAS des débordements

- Source : https://github.com/garythung/trashnet et https://huggingface.co/datasets/garythung/trashnet
- Destination : `ml/datasets/raw/trashnet/` ; extraire les 6 classes d'origine sans les mélanger aux vraies étiquettes ORO.
- Usage : préentraînement expérimental / transferts de représentation sur matériaux ; **ne pas appeler ces étiquettes « bac plein » ou « dépôt sauvage ».**
- Préparation : sélectionner manuellement des photos utiles et ajouter un contexte réel ; certaines images de déchets isolés peuvent convenir pour « déchets présents », mais les résultats sur fond blanc ne prouvent rien sur les scènes urbaines.
- Licence : contrôler l'archive GitHub officielle, les mentions et la réutilisation envisagée.

## C. Roboflow Universe — débordement de bacs

- Exemple spécifique : https://universe.roboflow.com/s-workspace-yh78p/garbage-can-overflow-repcp (page affichant CC BY 4.0 lors de la vérification).
- Autre exemple : https://universe.roboflow.com/trash-qdazj/garbage-overflowing (page affichant CC BY 4.0 lors de la vérification).
- Source supplémentaire : https://universe.roboflow.com/mia-qopwb/new_waste
- Destination : `ml/datasets/raw/overflow/<nom_dataset>/<version>/`, en gardant l'export (COCO ou YOLO) et le fichier de licence.
- Usage : détection/classification bacs pleins, saturation, déchets à côté de bacs.
- Préparation : vérifier l'unité d'annotation, convertir les catégories vers ORO, examiner les doublons et sélectionner des images pour `curated/mobile/relevant/`.
- Les pages peuvent changer : vérifier et citer licence/version exacte au moment du téléchargement. Éviter les exports avec images provenant de sources non autorisées.

## D. Photos terrain camerounaises (le plus important)

- Source : photographies propres avec consentement et autorisation adaptée.
- Destination initiale : `ml/datasets/raw/local_photos/`, organisées par session/localité/date ; enlever ou sécuriser les métadonnées sensibles.
- Après validation : `ml/datasets/curated/mobile/relevant/`, ou `irrelevant/` si vraiment pas de déchets.
- Pour l'IA serveur : prévoir les classes `bac_plein`, `bac_non_plein`, `depot_sauvage`, `dechets_visibles`, `non_pertinent`. Étiquettes par des annotateurs qui voient les photos ; si besoin détection, annoter avec CVAT/Label Studio.
- Pour les séries temporelles : ajouter visites régulières, dates des ramassages, bacs identifiés, absence d'ordures et zone de couverture. **Les photos seules ne suffisent pas.**

## E. Photographies négatives (indispensables)

- Destination : `ml/datasets/raw/negative/`, puis `ml/datasets/curated/mobile/irrelevant/`.
- Photos à collecter : pieds, chaussées propres, murs, véhicules, vitrines, arbres, animaux, bacs vides, scènes de nuit et vues floues.
- Respecter les autorisations et les droits : ne pas télécharger arbitrairement des images trouvées sur Google.

## F. Séries temporelles pour les prévisions

Au prototype, `POST /api/v1/demo/seed` crée des **signalements fictifs** dans `ml/outputs/oro_demo.sqlite3`. Pour un vrai modèle LightGBM, préparer `ml/datasets/raw/local_timeseries/observations.csv` avec : `date,location_id,latitude,longitude,fill_level_observed,collected_at,has_incident,observation_coverage`. Il doit y avoir des observations négatives/contrôles.

Les historiques de ramassage des collectivités et leurs permissions d'accès sont à obtenir séparément. Aucun jeu public universel ne permettra de prédire fidèlement le remplissage des bacs de Yaoundé à partir de zéro.

## Conversion finale

Les images `raw` ne sont jamais utilisées directement dans une expérience « officielle ». Après dédoublonnage, licence, annotation et nettoyage, constituer :

```bash
mkdir -p ml/datasets/curated/mobile/relevant ml/datasets/curated/mobile/irrelevant
python ml/scripts/prepare_from_folders.py --source ml/datasets/curated/mobile --out ml/datasets/prepared/mobile
```

Le découpage du script est déterministe mais **ne garantit pas l'indépendance géographique** : si vous avez des rafales d'une même scène, regroupez manuellement les images par lieu/session avant train-val-test.

## Éthique et traçabilité

Conserver provenance, version de dataset, licence, consentement, mapping de classes et corrections dans un registre. Les `predictions.csv` produits par le modèle ne doivent jamais être réinjectés sans validation comme « vérité terrain ».
