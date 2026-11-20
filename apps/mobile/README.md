# Mobile ORO - état honnête

Ébauche React Native/Expo pour caméra, GPS, soumission HTTP, file locale simple et bouton de vérification de version. Ce **n'est pas** une application mobile livrable en production : les URI de photos peuvent devenir invalides après redémarrage, la synchronisation ne gère pas d'identifiants idempotents, et le modèle ONNX n'est pas encore câblé dans l'application.

Installer depuis `apps/mobile` avec `npm install` puis `npx expo start` (la version Expo peut nécessiter d'aligner les dépendances avec `npx expo install --fix`). L'API de démonstration doit être accessible depuis le téléphone. Mettre l'IP locale du PC dans `App.tsx` ; pour l'HTTP non chiffré, un build Android dédié peut demander une configuration réseau supplémentaire. **Ne pas envoyer de vrais signalements personnels sans HTTPS et sécurité.**

## Étape suivante IA embarquée

Utiliser un **development build natif** React Native (pas Expo Go) et `onnxruntime-react-native`, puis ajouter le prétraitement RGB 224x224 + normalisation ImageNet, l'inférence locale, les seuils calibrés, le manifeste signé et un mécanisme de téléchargement/rollback. Une version `.pt` ne peut pas être chargée directement par ONNX Runtime. La commande `ml/scripts/export_onnx.py` produit un ONNX candidat, à valider avant publication.

## Attention

Le bouton « Mettre à jour le modèle IA » n'installe pas encore de poids : il consulte uniquement la version annoncée. Le code indique clairement ce manque au lieu de simuler une mise à jour réussie.
