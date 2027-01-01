# Tri par modèle local • 0.2.4

## Analyse hybride pendant l’inventaire

Dans « Nouvelle analyse », l’assistance locale est activée par défaut, y compris pour les analyses planifiées. Choisissez le serveur, le modèle et le seuil dans « Analyse IA ». Ces trois réglages et le port sont mémorisés. Le serveur doit être démarré. Aucun modèle n’est téléchargé ni lancé en arrière-plan par le scan lui-même.

Les règles explicites et les dossiers liés sont prioritaires. Un thème unique reconnu localement suffit généralement. Les documents génériques, les formats inconnus, les indices contradictoires ou certains titres et formats incohérents peuvent justifier une requête. Le programme ignore les fichiers vides, les liens physiques, les fichiers signalés sensibles et les noms sans indice exploitable. Ces heuristiques ne détectent pas toutes les informations sensibles.

Seuls le nom et les métadonnées sont transmis au serveur local pour le classement automatique. L’option d’extrait concerne le traitement manuel. Le cache est réutilisé après vérification du modèle. La colonne Classement montre le résultat utilisé par {classement}. Les détails indiquent le modèle, les indices et la confiance quand une réponse a été obtenue. La confiance est déclarative. Une réponse trop faible, générique, invalide ou absente laisse le classement local en place. En cas de conflit non résolu, le type est conservé. Si le serveur est indisponible, le scan continue et la barre d’état le signale. Relancez une analyse après avoir changé de modèle ou de seuil.

Le traitement manuel ci-dessous reste disponible pour demander un second avis ciblé.

## Dossiers liés

Avant le classement IA, les règles locales réservent les ensembles reconnus. Leurs membres ne sont pas envoyés au modèle pour un tri séparé. La catégorie proposée reste modifiable par « Dossier entier ». Cette protection fonctionne aussi sans Ollama.

## Configuration

SmartSorter contacte uniquement 127.0.0.1. Les anciens fournisseurs distants, clés API, réglages de facturation et URL libres ont été retirés. Aucun modèle n’est inclus dans les paquets Windows. Il faut un serveur et un modèle déjà installés sur le PC.

- **Ollama** — le modèle proposé est qwen2.5:7b. Dans Analyse IA, cliquez sur Démarrer Ollama si nécessaire, ou ouvrez Ollama depuis Windows puis cliquez sur Actualiser. Le port par défaut est 11434. Un serveur lancé par le bouton reste disponible après fermeture et reçoit OLLAMA_NO_CLOUD=1. Les modèles annoncés distants sont refusés.
- **LM Studio** — chargez un modèle local compatible avec le format de réponse JSON structuré puis démarrez le serveur local sur le port 1234. Cliquez sur Actualiser. Ce fournisseur n’a pas été vérifié avec un modèle réel.

### Utiliser Ministral 3 (8B)

Dans Analyse IA, choisissez Ollama puis Démarrer Ollama. Choisissez **ministral-3:8b**. Si le modèle manque, cliquez sur Installer le modèle sélectionné et confirmez le téléchargement depuis le registre Ollama (environ 6 Go). Autre méthode, exécutez `ollama pull ministral-3:8b` puis Actualiser. La liste propose les deux préréglages même s’ils ne sont pas encore installés. Après téléchargement, le tri s’effectue localement et sans clé API. La sélection du modèle est vérifiée avant le traitement du lot.

[Modèle officiel Ollama](https://ollama.com/library/ministral-3:8b)

Aucun téléchargement automatique. Utilisez un serveur local de confiance. SmartSorter bloque les redirections HTTP et les proxys système pour ses appels IA. Il ne contrôle pas les autres programmes, notamment le comportement interne d’un serveur tiers.

## Analyser et classer

1. Lancez une nouvelle analyse des dossiers. Pour les métadonnées audio et vidéo, activez Médias avec ffprobe installé. Les données EXIF et les propriétés Office XML sont lues sans cette option.
2. Dans l’explorateur, sélectionnez des lignes puis choisissez IA locale. Pour plusieurs pages, utilisez Ajouter la sélection ou Tous les résultats. Le clic droit remplace la sélection par les lignes surlignées. Ouvrir directement Analyse IA sans sélection propose l’inventaire hors liens physiques.
3. Vérifiez le nombre de fichiers, le modèle et les données de chaque ligne. Les noms complets, extensions, tailles, dates et métadonnées disponibles sont inclus. Un titre Office, un appareil photo, un artiste ou un album peuvent fournir des indices même si le nom est générique. Les chemins complets et les empreintes sont exclus de la requête.
4. Le texte extrait reste exclu par défaut. Cocher Inclure un extrait ajoute jusqu’à 2 500 caractères du texte déjà indexé. Ce réglage est distinct de la lecture locale. Pour désactiver aussi l’extraction lors de l’inventaire, mettre text à false dans les paramètres JSON et ne pas activer l’OCR.
5. Cliquez sur Analyser localement puis confirmez. Les fichiers sont traités l’un après l’autre. Pause et arrêt prennent effet entre les requêtes. En cas d’interruption, relancez le même lot pour réutiliser les réponses validées dans SQLite. Le cache dépend des données, du modèle et de la consigne.
6. Examinez les indices. Le seuil initial est de 80 %. La confiance déclarée par un modèle reste indicative. Une catégorie hors liste, une réponse invalide ou un résultat incertain ne déclenche aucun déplacement.
7. Cliquez sur Simuler le classement. Le modèle de dossiers proposé est {categorie_ia}/{annee_ia}. L’année et sa source sont affichées. Les dates EXIF, d’enregistrement ou du nom sont privilégiées, puis une année unique dans le nom ou les métadonnées, puis la date de fichier. Vérifiez les nombres ambigus. Les règles personnalisées sont suspendues pour les modèles IA. Les noms restent inchangés sauf si vous cochez Utiliser les noms suggérés. L’extension d’origine est conservée.
8. Choisissez une destination et calculez l’aperçu. Retirez les lignes indésirables. Pour appliquer, choisissez Copie ou Déplacement et recalculez l’aperçu. La confirmation finale est obligatoire.

L’IA ne commande aucune opération sur le disque. Les réponses et l’index restent dans la base de données locale non chiffrée. Les modèles peuvent se tromper, même avec une confiance élevée. Conservez une sauvegarde indépendante.
