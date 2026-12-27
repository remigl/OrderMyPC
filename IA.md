# Analyse IA facultative

Aucun appel n’est déclenché par l’inventaire. Le classement par mots-clés, les règles, les dates et les modèles fonctionnent indépendamment.

1. Démarrer un serveur local compatible. Pour Ollama, choisir http://127.0.0.1:11434/v1. Pour LM Studio, charger un modèle, activer son serveur et vérifier http://127.0.0.1:1234/v1. Adapter le port si nécessaire.
2. Dans Analyse IA, sélectionner le fournisseur puis Lister les modèles. Pour un serveur sans cette fonction, renseigner l’identifiant manuellement.
3. Pour un service distant, choisir le fournisseur, vérifier l’hôte HTTPS, saisir une clé et cocher l’autorisation. Un endpoint compatible doit accepter /models et /chat/completions sous l’adresse de base. Anthropic utilise /messages. Une clé est transmise au serveur choisi, y compris pour la liste de modèles. Elle reste seulement en mémoire. La changer à chaque changement d’hôte.
4. Dans l’explorateur, utiliser le clic droit pour préparer un extrait. Vérifier et éditer l’extrait et la consigne. Le masquage de motifs ne garantit pas l’anonymat. Ne jamais envoyer de données confidentielles sans autorisation. L’extrait complet et la consigne visible partent seulement après confirmation.
5. Le tarif saisi par million de jetons sert à estimer une réserve à partir de la longueur UTF-8 et du plafond de sortie. Le budget, remis à zéro au démarrage, inclut les tentatives et les recherches en cache. Ce calcul indicatif ne contrôle pas la facturation du fournisseur. Configurer aussi des limites auprès de celui-ci.
6. Examiner le JSON. La confiance est déclarative. Le modèle ne peut appeler aucune fonction de fichiers. Le nom proposé est repris dans un aperçu uniquement sur demande. Vérifier que l’extrait correspond encore à la source initiale après toute édition.

Les réponses doivent respecter exactement les champs et types indiqués dans la consigne. Les modèles qui ajoutent des balises Markdown ou des champs sont refusés. Une requête à la fois, délai réseau de 60 s. Une empreinte de la configuration, de la consigne et de l’extrait permet de réutiliser le résultat. Les extraits et résultats restent dans la base locale. Aucune connexion à un fournisseur réel n’a été utilisée pour les tests.
