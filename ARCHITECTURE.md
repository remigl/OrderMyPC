# Architecture de SmartSorter

## Moteur 0.3.0

Le module sorter_native expose un pool Rayon par analyse via PyO3 et libère le verrou global Python pendant les traitements parallèles. Il lit au plus 128 préfixes à la fois (16 ou 64 000 octets par fichier), puis traite les échantillons et les SHA-256 complets des candidats aux doublons. Les empreintes restent compatibles avec hashlib. Le contrôle de pause et d’arrêt est rappelé tous les 4 Mio lors de la lecture intégrale. Le moteur ne modifie aucun fichier. Les transferts et le journal restent séquentiels.

Un seul fil écrit dans SQLite. Les données de fichiers inchangées sont réutilisées si les options correspondent. Seules les lignes différentes sont remplacées. Le nettoyage utilise une liste en mémoire et matérialise les lignes Qt quand un groupe est déplié. Le script benchmark.py mesure les passages avec un index vide, un index existant et le nettoyage, sans IA et sans vider le cache disque du système.

## Nettoyage

L’inventaire par extension réutilise le parcours protégé avec une base SQLite en mémoire, sans enrichissement documentaire ni détection des doublons. Les opérations de nettoyage utilisent le journal principal et une destination directe dans la quarantaine avec réservation des noms en cas de collision. Les anciens chemins à sous-dossier UUID restent reconnus. La table cleanup_receipts associe chaque déplacement à son chemin et son empreinte de système de fichiers. La purge compare le journal, cette empreinte et le SHA-256 avant suppression. Le mode Quarantaine des doublons garde ses propres contraintes.

## Unité de rangement

ensembles.py cherche des couples de noms complémentaires, des volumes et des références locales dans les 128 premiers Kio de certains fichiers textuels, indépendamment de l’extraction documentaire. Le scan transmet le groupe aux descendants. Le plan compare la sélection et les empreintes de l’index à l’arborescence réelle. Le journal conserve une action par ensemble et une empreinte SHA-256 du contenu et des chemins relatifs. Sous Windows, le renommage du dossier final refuse une cible existante. Une copie passe par un dossier temporaire vérifié. L’annulation refuse une arborescence modifiée.

## Choix

Ce dépôt initialement vide cible Windows x64. L’environnement de développement disposait de CPython 3.13, PyQt5, Pillow, SQLite et du compilateur .NET Framework. Le cache Rust était absent et l’accès réseau du compilateur indisponible. Ce choix permet de livrer une interface de bureau et des exécutables testables hors ligne. Il n’implémente pas la pile Rust, Tauri et React proposée. Le moteur s’appuie sur pathlib et des adaptateurs externes. Le lanceur, l’installation et les contrôles d’attributs sont spécifiques à Windows.

## Modules

| Fichier | Responsabilité |
| --- | --- |
| app.py | Navigation Qt, filtres SQL paramétrés, sélection, plans, réglages, minuteur et tâches de fond |
| treemap.py | Découpage récursif proportionnel au volume, clic et infobulles |
| indexer.py | Parcours itératif multi-racines, filtrage, index SQLite, empreintes et groupes |
| documents.py | Signature de format, métadonnées, lecture bornée, OCR optionnel, analyse sans IA |
| operations.py | Modèles, règles, validation, conflits, transferts, journal, récupération et opérations inverses |
| intelligence.py | Modèle sur boucle locale, schéma JSON, cache des propositions, comparaison perceptuelle |
| Launcher.cs et build.py | Paquet autonome et installation par utilisateur |

## Index et exécution

Chaque tâche crée sa connexion SQLite. Le mode WAL permet la consultation du dernier état validé. La table files représente le dernier inventaire, folders les dossiers visités, log le journal et ai les propositions. L’index réutilise les métadonnées si la configuration d’extraction et la signature système concordent. La signature associe volume, identifiant, taille, dates système et nombre de liens. Une modification qui conserve tous ces indicateurs peut tromper le cache. Relancer sur des fichiers stables.

Les fichiers de même taille passent par un échantillonnage au début, au milieu et à la fin. Les textes de 4 096 octets au plus fournissent déjà leur échantillon lors de l’extraction. Le calcul complet SHA-256 lit des blocs de 1 Mio pour les candidats restants. La quarantaine relit les deux empreintes et compare tous les octets. Les liens physiques multiples sont exclus. Les chiffres indiquent des octets logiques, sans tenir compte de la compression ni des blocs partagés.

Les opérations partent d’une liste explicite. Les conflits reçoivent un suffixe en simulation. Un conflit ultérieur bloque l’opération. Le journal enregistre la tentative avant le transfert, puis son résultat. Un transfert intervolume utilise un fichier provisoire exclusif, une synchronisation, une comparaison et une publication sans remplacement avant le retrait de la source. Une opération échouée peut laisser une copie ou un fichier .part. L’utilisateur doit examiner ces cas. Un lot n’est pas atomique. La restauration procède en sens inverse et refuse les données modifiées.

## Limites techniques

L’interface charge 200 lignes par page. Les ensembles de sélection, les plans et les images de similarité restent en mémoire. La recherche de similarité compare un voisinage limité. Les photos utilisent un dHash, les documents un extrait, le son une enveloppe d’énergie et la vidéo des miniatures. Les résultats restent indicatifs. La résolution des chemins et la copie ne constituent pas une défense contre un autre processus hostile modifiant les chemins en parallèle. Les flux NTFS annexes, listes de contrôle d’accès et attributs spéciaux ne sont pas garantis entre volumes. Éviter les sources chiffrées ou gérées par un logiciel tiers.
