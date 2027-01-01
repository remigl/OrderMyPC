# SmartSorter · OrderMyPC

**Dossiers vides** — Dans Nettoyage, sélectionnez les répertoires vides à retirer. Les nouvelles mises en quarantaine conservent les fichiers directement dans Quarantaine SmartSorter.

**Moteur multicœur** — Les paquets Windows incluent le module Rust. Le lancement depuis les sources reste possible en Python seul.

**Nettoyage par extension** — Listez un répertoire, comparez les volumes et cochez des types, des extensions ou des fichiers. Les fichiers passent en quarantaine avant toute suppression définitive. Voir le [guide](UTILISATION.md).

**Copie filtrée** — Dans Nouvelle analyse, choisissez une période, des extensions et une destination, puis cliquez sur « Préparer la copie ». Vérifiez les chemins année/mois/type avant confirmation. [Guide](UTILISATION.md)

Version 0.3.1 pour Windows 10 et 11 x64. SmartSorter inventorie des dossiers, explique ses propositions et demande confirmation avant de toucher aux fichiers. Les fonctions de base ne nécessitent ni compte ni connexion réseau.

**Analyse hybride par défaut.** SmartSorter consulte le modèle local lorsqu’un fichier reste difficile à classer. Le type et le classement sont visibles côte à côte. Le modèle de dossiers par défaut utilise {classement}.

**Après mise à jour**, relancez une analyse récursive. Les fichiers liés restent dans leur dossier avec leurs ressources. Dans l’Explorateur, « Dossier entier » permet aussi de conserver un ensemble choisi manuellement. Voir [le guide](UTILISATION.md).

## Tri par IA locale

Ollama et LM Studio sont les deux serveurs locaux pris en charge. Deux préréglages Ollama sont proposés, Qwen 2.5 7B et **Ministral 3 (8B)**. Le bouton d’installation demande confirmation avant de télécharger le modèle choisi. Le modèle se charge depuis votre PC. SmartSorter analyse les noms et métadonnées en lot, sans extrait par défaut. Les propositions passent par un aperçu en simulation. Voir le [guide du tri local](IA.md).

## Démarrage

- Version portable — décompresser entièrement SmartSorter-Portable.zip dans un nouveau dossier accessible en écriture. Lancer SmartSorter.exe. Conserver le sous-dossier runtime.
- Installation — lancer SmartSorter-Setup.exe puis utiliser SmartSorter dans le menu Démarrer. Les exécutables locaux ne sont pas signés.
- Sources — avec CPython 3.13 x64, exécuter les commandes suivantes à la racine du dépôt.

```powershell
python -m pip install -r requirements.txt
python app.py
```

## Essai sans risque

Lancer `python demo.py` pour fabriquer dans le dossier parent du dépôt un petit jeu de fichiers artificiels. Sélectionner uniquement le dossier « À trier » qui vient d’être créé. Choisir « Résultat » comme cible de la simulation. Les emplacements de test doivent être hors d’un projet ou d’un répertoire protégé.

## Vérification et compilation

```powershell
python compile_native.py
python -m unittest -v
python build.py
python benchmark.py 3000 3
```

La compilation utilise Rust stable x64 MSVC, Cargo, les outils de compilation Visual C++, CPython 3.13 x64, Qt 5 via PyQt5, Pillow et le compilateur C# du .NET Framework 4.x de Windows. Le script construit deux lanceurs et rassemble un environnement Python autonome. Les deux sorties de dist sont contrôlées par démarrage hors écran. Le test de l’installateur utilise un dossier temporaire, sans créer de raccourci. Les binaires ne sont pas versionnés.

## Documentation

- [Guide d’utilisation et précautions](UTILISATION.md)
- [Confidentialité et IA](IA.md)
- [Architecture et choix techniques](ARCHITECTURE.md)
- [État des phases et limites connues](ROADMAP.md)
- [Évolutions](CHANGELOG.md)

Le moteur reste en phase de validation. Sur des données importantes, conserver une sauvegarde indépendante et commencer par une copie. Les modules externes d’extraction sont facultatifs. Les licences de Python, Qt, PyQt5 et Pillow s’appliquent séparément à leurs composants. Vérifier les conditions de redistribution, notamment celles de PyQt5, avant diffusion des binaires.
