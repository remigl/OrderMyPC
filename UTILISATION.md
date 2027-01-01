# Utiliser SmartSorter

## Supprimer les dossiers vides

Dans **Nettoyage**, choisissez un répertoire puis **Dossiers vides**. Cochez les chemins à retirer ou utilisez **Tout cocher**, puis **Supprimer la sélection**. Rien n’est coché au départ. Avec **Sous-dossiers**, un dossier contenant uniquement des sous-dossiers vides peut être proposé. Les enfants sont retirés en premier. Un parent dont un enfant reste présent est conservé.

Le répertoire choisi, la quarantaine, les dossiers liés détectés, les projets et les liens sont exclus. Un fichier caché suffit à empêcher la suppression. Les filtres de fichiers ne s’appliquent pas à cette vérification. La commande ne retire que les répertoires encore vides. **Historique** permet de recréer leur arborescence vide, sans rétablir les anciennes dates ni les autorisations spécifiques. Relancez l’analyse pour actualiser les statistiques.

## Nettoyer un répertoire

1. Dans **Nettoyage**, choisissez un répertoire et activez ou désactivez les sous-dossiers. Cliquez sur **Lister les fichiers**. Cet inventaire indépendant conserve votre analyse principale et ne sollicite pas le modèle IA. Il exclut les éléments cachés, les projets et les zones protégées.
2. Dépliez les types puis les extensions pour voir les chemins, dates de modification et tailles. Le filtre accepte des types complets ou des extensions, par exemple Images, .tmp, bak, log ou Sans extension. « Suggestions uniquement » repère les fichiers vides, ceux d’au moins 1 Gio, ceux de plus de 730 jours et les extensions tmp, bak, part, msi et exe. Une suggestion peut être utile à conserver.
3. Cochez uniquement les fichiers à retirer. Une coche de groupe sélectionne ses fichiers admissibles. Les dossiers liés détectés et les liens physiques restent protégés. Les changements de filtre effacent la sélection. **Examiner la sélection** affiche tous les chemins avant confirmation.
4. **Mettre en quarantaine** déplace les fichiers sous Quarantaine SmartSorter dans le répertoire choisi. Le fichier est placé directement dans cette quarantaine. Si le nom est occupé, un suffixe est ajouté, par exemple rapport (2).pdf. Le journal conserve le nom et le chemin d’origine. Les anciennes quarantaines restent en place et utilisables. Cela ne libère pas encore d’espace. Sélectionnez une ligne puis **Annuler / Restaurer** pour revenir en arrière. Un chemin d’origine occupé empêche la restauration.
5. Pour libérer de l’espace, sélectionnez dans **Quarantaine** les lignes de Nettoyage à effacer, cliquez sur **Supprimer définitivement la sélection de nettoyage**, contrôlez la liste, tapez SUPPRIMER puis confirmez. Cette action est irréversible et ne passe pas par la corbeille. Les fichiers de la quarantaine des doublons ne sont pas admissibles. Les répertoires vides restent sur place.

Les choix ne sont jamais exécutés automatiquement. Un fichier modifié, remplacé ou sans justificatif de mise en quarantaine ne peut pas être purgé par cette commande. Conservez votre base locale pour utiliser le journal et restaurer les fichiers.

## Copier les fichiers récents

1. Dans « Nouvelle analyse », ajoutez un ou plusieurs dossiers sources. Laissez « Sous-dossiers » coché pour inclure leur contenu.
2. Choisissez « Modification », « Création » ou « Création ou modification ». Ce dernier choix utilise la plus récente des deux dates pour le filtre et le rangement. Les jours sont ceux du calendrier local. Pour une copie sans filtre, « Automatique » utilise la modification.
3. « Après le » 01/01/2026 commence le 2 janvier. « Depuis le (inclus) » commence le 1er janvier. Les deux dates d’une période sont incluses.
4. Saisissez par exemple pdf, jpg, docx ou laissez le champ vide pour tous les formats admissibles. Choisissez une destination existante, séparée des sources.
5. Cliquez sur « Préparer la copie ». L’aperçu utilise le type de fichier, sans appliquer les règles de rangement personnalisées ni les propositions de renommage. Un PDF daté du 15 mars 2026 ira dans 2026/03/Documents PDF. Les conflits reçoivent un suffixe. Retirez les lignes inutiles avant « Vérifier et appliquer ». Les originaux restent en place.

Un dossier lié n’est copié que si tous ses fichiers sont retenus. Les ensembles incomplets sont signalés et ignorés. Un ensemble complet conserve son arborescence dans le mois du fichier le plus récent, sous la catégorie du dossier. Les analyses planifiées ne déclenchent aucune copie.

## Analyse hybride

Démarrez votre serveur local et sélectionnez le modèle dans « Analyse IA ». Lancez l’analyse normale. Ouvrez l’Explorateur et comparez « Type » et « Classement ». Sélectionnez une ligne pour consulter les indices. Le modèle de dossiers {classement}/{annee}/{mois_numero} - {mois_nom} utilise les propositions fiables et les thèmes locaux. Choisissez {type} pour un classement par format. Les règles personnalisées restent prioritaires et les fichiers liés restent groupés. L’analyse seule ne déplace ni ne renomme de fichier.

## Garder des fichiers ensemble

1. Relancez une analyse sans filtre, sous-dossiers compris. Dans « Structure », laissez la détection automatique ou choisissez de conserver chaque source entière ou chaque sous-dossier direct. Pour des dossiers frères qui dépendent les uns des autres, prenez le parent commun comme source entière.
2. L’Explorateur affiche toujours les fichiers séparément. Consultez le détail pour voir la raison du regroupement. Sélectionnez un fichier, cliquez sur « Dossier entier », choisissez si nécessaire le dossier et indiquez la catégorie. La confirmation remplace la sélection par tous les fichiers indexés de cet ensemble.
3. Vérifiez la simulation. Une seule ligne « Dossier × N » doit apparaître pour cet ensemble. Double-cliquez pour contrôler son contenu. Les noms et les chemins internes restent inchangés. En cas de conflit, seul le dossier extérieur reçoit un suffixe.
4. Si un élément manque, relancez une analyse complète en incluant les fichiers cachés. Les liens et les éléments protégés peuvent empêcher le transfert. Fermez les applications qui utilisent le dossier. Pour changer de disque, choisissez Copie. Le déplacement en bloc exige le même volume.

Un seul lien reconnu protège tout le dossier parent, y compris les éléments sans rapport. Vérifiez sa portée, surtout dans un répertoire de téléchargements. Les références externes, absolues ou propriétaires peuvent échapper à la détection ou cesser de fonctionner après déplacement. Les choix manuels sont à renouveler après une nouvelle analyse. Une copie interrompue peut laisser un répertoire temporaire .part.

## 1. Inventorier

Ouvrir Nouvelle analyse avec Ctrl+N, ajouter des dossiers ou les déposer dans la fenêtre. Un lecteur monté est un dossier sélectionnable. Le mode expert accepte les extensions sans point, séparées par des virgules, les noms de dossiers à exclure, des tailles en octets. Les filtres de dates sont accessibles directement dans Nouvelle analyse. Le profil Économique utilise un fil. Équilibré utilise la moitié des processeurs logiques disponibles, avec un minimum de un et un maximum de huit. Performance maximale en utilise jusqu’à seize. Le choix est mémorisé. Sur disque mécanique, essayez Économique si les accès simultanés ralentissent le scan. Le moteur actif est indiqué dans Nouvelle analyse. Les lectures initiales et la recherche des doublons utilisent Rust dans les versions Windows distribuées. La pause et l’arrêt prennent effet entre les lots de lecture et pendant les longs calculs d’empreintes. L’IA locale et les opérations sur les originaux restent séquentielles.

L’analyse lit les fichiers. Elle écrit son index séparément et ne lance aucun document. Le système peut actualiser le dernier accès. Les liens, jonctions, fichiers hors ligne et certains dossiers sensibles ou de projets sont ignorés. Ces protections par noms et marqueurs ne reconnaissent pas tous les projets. Limiter la sélection à des documents indépendants. Les fichiers d’une application portable peuvent dépendre les uns des autres.

Pause et Arrêter agissent entre les étapes. Un extracteur déjà lancé peut terminer avant l’arrêt. À la réouverture, l’inventaire validé reste disponible. Relancer l’analyse pour actualiser les résultats. Un arrêt pendant le calcul des doublons peut laisser les groupes incomplets. Refaire une analyse avant toute décision.

## 2. Explorer et choisir

Cliquer sur un rectangle ou double-cliquer sur un groupe du tableau de bord. Le classement des dossiers additionne les fichiers directement contenus. Les dossiers vides se consultent séparément. Ctrl+F ouvre la recherche. Combiner catégorie, mois et texte, puis appuyer sur Entrée. Les pages affichent 200 lignes. Cliquer sur un en-tête de séparation et le faire glisser pour modifier la largeur.

Sélectionner des lignes avec Ctrl ou Maj puis utiliser Ajouter la sélection. Tous les résultats inclut les autres pages filtrées. Vider efface toute la sélection. Le clic droit permet notamment de copier le chemin, de retirer des lignes ou de préparer le [tri local des noms et métadonnées](IA.md). Les exports contiennent des chemins et éventuellement du texte confidentiel. Choisir un nouveau nom.

Dans Doublons, chaque ligne appartient à un groupe confirmé par SHA-256. Le nombre « En double » inclut les originaux. Le gain potentiel les exclut. Choisir par clic droit un exemplaire à conserver ou utiliser une règle de conservation. Une seule copie sélectionnée peut ne produire aucune proposition si elle est l’original préféré. La quarantaine déplace les copies dans « Quarantaine SmartSorter » sous la cible choisie. Elle ne libère pas d’espace sur le même disque. Il n’existe pas de purge automatique.

Fichiers similaires utilise des indices visuels, textuels ou multimédias. Un score élevé ne garantit pas l’identité. Le module Nettoyage signale notamment les fichiers vides, installateurs, gros fichiers et fichiers anciens. Examiner chaque cas.

## 3. Prévisualiser

Organiser ouvre les options. Choisir une cible existante en dehors des sources, par exemple un dossier vide. Le mode Simulation ne permet aucune écriture. En mode Copie ou Déplacement, le modèle de nom est également appliqué. Renommage conserve le dossier. Utiliser / entre les niveaux et laisser le champ Dossiers vide pour une cible à plat.

Variables disponibles dans les modèles

```
{type} {categorie} {sous_categorie} {annee} {mois} {mois_nom}
{mois_numero} {jour} {date} {heure} {emetteur} {artiste} {album}
{extension} {nom_original} {compteur} {objet} {reference} {type_document}
```

L’extension est conservée. Les valeurs manquantes de certaines variables deviennent « À vérifier ». La source de la date apparaît dans l’explorateur. Vérifier les dates extraites, car la première date lisible n’est pas toujours la date d’émission.

Exemple de règle dans Règles personnalisées

```json
[{"active":true,"mode":"ET","conditions":[["ext","=","pdf"],["text","contient","EDF"],["text","contient","Facture"]],"target":"Administratif/Factures/EDF/{annee}"}]
```

Le bouton Ajouter crée une règle simple. Pour réordonner ou combiner, modifier la liste JSON. Les champs proposés incluent size en octets. La première règle applicable gagne. Recalculer l’aperçu à chaque modification. Double-cliquer sur une proposition pour en modifier le nom, sauf en quarantaine. Retirer les opérations indésirables, vérifier les chemins complets puis confirmer. Les conflits détectés sont suffixés. Une nouvelle collision bloque l’écriture.

## 4. Restaurer

Ctrl+H ouvre l’historique. Sélectionner des lignes, puis annuler ces lignes ou leur session. Quarantaine ne présente que les opérations encore restaurables. Un original réapparu bloque la restauration. Annuler une copie retire la copie après contrôle des deux versions. Les répertoires créés restent en place. Réanalyser ensuite.

Après un plantage, utiliser Vérifier les interruptions. L’application compare les empreintes des déplacements interrompus. Vérifier manuellement les autres cas et les éventuels fichiers .part. Ne pas supprimer de fichier tant que son original n’a pas été confirmé. Ne pas utiliser deux instances simultanées ni modifier les dossiers pendant une opération.

## Options, données et désinstallation

Le minuteur s’exécute lorsque la fenêtre reste en arrière-plan avec des sources sélectionnées. Il relance seulement une analyse. Zéro le désactive. L’import de profil le remet à zéro. L’index, le journal, les extraits, les réponses IA et les réglages sont stockés sans chiffrement applicatif dans %LOCALAPPDATA%\SmartSorter\data ou .smartsorter en mode portable. Conserver ces dossiers privés. La quarantaine se trouve à la destination choisie.

Pour désinstaller, fermer SmartSorter, retirer son raccourci et son dossier %LOCALAPPDATA%\Programs\SmartSorter\0.3.1. Conserver les données tant qu’une restauration reste nécessaire. La version portable se retire avec son répertoire après sauvegarde de .smartsorter.

## Extracteurs facultatifs

Le texte UTF-8 et les formats Office XML sont lus directement. Pour les PDF, rendre pdftotext disponible dans PATH ou utiliser celui de Calibre installé dans son répertoire Windows standard. Les scans demandent aussi pdftoppm et Tesseract avec fra et eng. Pour les anciens DOC, XLS et PPT, utiliser antiword, xls2csv et catppt. Les métadonnées et échantillons multimédias demandent ffprobe et ffmpeg. Utiliser des outils de confiance à jour. Un échec est signalé, sans exécuter de macro. Les limites de temps et de lecture ne remplacent pas une isolation des décodeurs. Éviter les documents suspects.
