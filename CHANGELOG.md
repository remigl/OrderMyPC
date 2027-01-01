# Versions

## 0.3.1 - Dossiers vides et quarantaine à plat

- Sélection des dossiers vides et contrôle avant suppression, avec recréation depuis le journal.
- Mise en quarantaine sans sous-dossier par fichier, suffixes en cas de conflit et compatibilité avec les anciens chemins.

## 0.3.0 - Performances

- Module Rust via PyO3 et Rayon pour les lectures initiales et les empreintes.
- Écritures SQLite par lots, réutilisation des lignes inchangées et inventaire de nettoyage en mémoire.
- Chargement des fichiers à la demande dans Nettoyage, par groupes de 250. Profils adaptés au processeur.

## 0.2.4 - Nettoyage par type et extension

- Inventaire indépendant avec volumes, chemins et sélection à trois niveaux.
- Mise en quarantaine restaurable et suppression définitive séparée, avec vérification de l’identité et du contenu.
- Correction du numéro de version affiché dans la fenêtre.

## 0.2.3 - Copie par année, mois et type

- Filtrage par création, modification ou date la plus récente. Calendrier avec bornes inclusives ou début strict.
- Aperçu de copie multi-dossiers, filtre par extensions et conservation des dossiers liés complets.

## 0.2.2 - Analyse hybride

- Recours sélectif au modèle local pendant le scan, avec repli si le serveur est absent.
- Colonne Classement, explications et modèle de dossiers {classement}. Conservation des règles et des ensembles.
- Mémorisation du modèle, du serveur, du port et du seuil de confiance.

## 0.2.1 - Dossiers liés

- Détection de fichiers compagnons, volumes et références locales. Conservation des sous-dossiers et noms internes, y compris avec le tri IA.
- Choix de la structure au scan et commande « Dossier entier ». Blocage des sélections incomplètes, du renommage individuel et de la quarantaine partielle.
- Correction d’un plantage lors de la libération du graphique du tableau de bord.

## 0.2.0 — Tri par IA locale

- Préréglages Qwen 2.5 7B et Ministral 3 (8B), installation facultative via Ollama.
- Analyse par lots avec Ollama ou LM Studio sur 127.0.0.1. Retrait des serveurs distants et de la saisie des clés.
- Nom, métadonnées Office, EXIF et multimédia, extrait facultatif. Aperçu des données par fichier.
- Catégories contrôlées, seuil de confiance, indices et année de classement avec sa source.
- Simulation des dossiers proposés et renommage facultatif. Conservation du nom original par défaut.

## 0.1.0 — 27 décembre 2026

Première version Windows de SmartSorter dans OrderMyPC.

- Inventaire SQLite et explorateur français, filtres, export, graphiques et carte proportionnelle.
- Modèles chronologiques, règles, simulation, copie, déplacement, renommage et annulation.
- Doublons par contenu, choix de conservation, quarantaine vérifiée et restauration.
- Extraits, métadonnées, OCR optionnel, recherche de similarité et propositions IA sur demande.
- Générateur de démonstration, tests automatiques, script de mesure, version portable et installateur local.

Voir ROADMAP.md pour les fonctions partielles et les tests restant à réaliser.
