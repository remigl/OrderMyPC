# SmartSorter • Plan de développement

## Version 0.3.1

Vérifier sur des répertoires fictifs les suppressions imbriquées, les fichiers ajoutés après inventaire, les dossiers protégés, les noms identiques et la restauration des anciens chemins.

## Version 0.3.0

Comparer sous Windows les deux versions sur 3 000 fichiers mixtes, trois répétitions, médiane des durées. Vérifier la parité des empreintes, les changements après mise en cache, la sélection paginée et les deux distributions. Les temps dépendent du stockage et du processeur. Les scans avec OCR et IA nécessitent des mesures distinctes.

## Version 0.2.4

Nettoyage sélectif par type, extension et fichier. Tests synthétiques du choix par groupe, de l’annulation, des dépendances, de la restauration et de la suppression confirmée. L’inventaire de nettoyage reste en mémoire pendant la consultation.

## Version 0.2.3

Copie filtrée par période avec sélection des extensions et aperçu année/mois/type. Tests synthétiques des bornes, de la date de création, de la préservation des sources, des collisions, des ensembles et du parcours Qt.

## Version 0.2.2

Analyse hybride intégrée à l’inventaire. Test réel avec Qwen 2.5 7B et trois fichiers synthétiques. Seul le billet de train a nécessité le modèle. Vérifications supplémentaires avec réponses simulées, seuil, cache, conflit de thèmes et serveur absent. Les performances sur de gros lots ambigus restent à mesurer.

## Version 0.2.1

Protection par dossier, sélection manuelle et simulation groupée. Cas synthétiques couverts avec dépendances, sélection incomplète, collisions et annulation. Prochaine étape envisagée pour les dossiers mixtes, isoler plusieurs ensembles indépendants après validation de leurs limites par l’utilisateur.

Chaque étape inclut une vérification sur un répertoire synthétique isolé.

1. Fondations — parcourir plusieurs racines sans suivre les liens, indexer dans SQLite, filtrer et paginer dans Qt. Tester exclusions, pause, arrêt et relecture.
2. Rangement — calculer les dates, rendre les modèles, simuler, vérifier chaque source, copier ou déplacer sans écrasement, journaliser et inverser. Tester collisions et modifications concurrentes.
3. Doublons — grouper par taille puis échantillons et SHA-256, isoler les liens physiques, conserver un original, comparer les octets et restaurer. Tester deux noms différents et des faux positifs.
4. Documents — lire des extraits bornés, exploiter les métadonnées, proposer et corriger des noms. Tester les formats et noms réservés.
5. IA — soumettre sur demande un extrait contrôlé, valider le JSON et limiter les dépenses. Tester sans données réelles avec serveur simulé.
6. Analyse avancée — similarité, règles, graphiques et nettoyage indicatif. Mesurer les temps à froid et à chaud.
7. Livraison — faire tourner les tests, lancer Qt hors écran, compiler les lanceurs, vérifier l'installation isolée et documenter les limites.
## État de la version 0.2.0

Le tri local remplace la phase 5 initiale. Un essai réel avec Ollama et Qwen 2.5 7B sur des fichiers artificiels a reconnu une facture à partir du nom et une fiche de paie à partir du titre Office. Le texte est facultatif. Les résultats incertains sont exclus du plan. Le chargement et le dialogue de Ministral 3 (8B) ont été testés sur des réponses simulées. La suite compte 24 tests réussis et un ignoré (liens physiques). LM Studio reste à vérifier avec un modèle réel. Le temps par fichier dépend du matériel. La liste est paginée mais les propositions du lot restent en mémoire.

## Historique de la version 0.1.0

| Phase | Développé et contrôlé | Limites et suite |
| --- | --- | --- |
| 1 | Inventaire multi-dossiers, filtres, SQLite, réouverture, arrêt et 13 rubriques Qt. Essai sur jeu artificiel. | Reprise d’un parcours arrêté depuis le dernier dossier, validation réseau et lecteurs amovibles à faire. |
| 2 | Modèles, simulation, copie, déplacement, annulation, collision et changement de source. EXDEV simulé. | Tester un vrai transfert USB, les déconnexions, ACL et flux NTFS. Les plans volumineux restent en mémoire. |
| 3 | Échantillons, SHA-256, comparaison complète et conservation manuelle ou par critère. Test d’une collision partielle et d’une restauration. | Le bac à sable refuse la création d’un lien physique. Exclusion vérifiée par simulation. Comparateur visuel côte à côte à enrichir. |
| 4 | Extraits UTF-8 et XML, dates, mots-clés, images, renommage. Essais de texte, DOCX minimal, image et PDF sans couche texte. | OCR, anciens formats et tableaux complexes à valider avec les outils externes. Le moteur de dates ne distingue pas toujours une échéance de la date d’émission. |
| 5 | Requête locale simulée, cache, contrôle JSON, refus du distant par défaut, suggestion à revoir, coût estimé. | Tester les fournisseurs réels et leur facturation. Clés en mémoire uniquement. Pas de coffre persistant. |
| 6 | Règles, comparaison d’images et de textes, graphiques et filtres, minuteur en arrière-plan. Essais sur données artificielles. | Vérifier les codecs réels avec FFmpeg. Étendre GPS, surveillance événementielle, détection de raccourcis invalides, recherche libre et apprentissage des corrections. |
| 7 | Démarrages Qt, compilation Windows x64, archive autonome, installation temporaire, tests du parcours de quarantaine. | Vérifier sur des Windows 10 et 11 vierges, raccourci interactif, signature, installation et désinstallation en conditions réelles. |

## Validation

- 24 tests automatisés, dont 23 réussis et un ignoré (création de lien physique interdite). Aucun document personnel utilisé comme donnée de test.
- Mesures locales avec benchmark.py, fichiers texte distincts de même longueur, dans des sous-dossiers de 1 000 fichiers. Le chronomètre exclut création et nettoyage. Il inclut l’extraction et les empreintes des candidats. Ces chiffres ne prédisent pas les temps d’un disque réseau ou de documents avec OCR.
- 10 000 fichiers, premier essai avant réutilisation des petits extraits : 50,93 s à froid et 2,02 s avec le cache. Nouvel essai pendant la mesure à grande échelle : 49,86 s puis 2,46 s. Aucune erreur rapportée.
- 100 000 fichiers, mesure démarrée avant l’optimisation des petits extraits : 761,55 s au premier passage, 21,93 s avec le cache. Aucune erreur rapportée. Des tests et compilations ont tourné en parallèle.
- Aucun test à un million de fichiers. Le coût du parcours à froid et la mémoire des gros plans restent des points d’optimisation.
