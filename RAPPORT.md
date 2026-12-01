# Rapport de TP – CI/CD M1

Nom(s) : Sofyane Ikich
Dépôt : https://github.com/sofyane927/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

### Règles de protection choisies et justification
- **Restrict deletions** : empêche la suppression accidentelle de la branche principale.
- **Block force pushes** : empêche de réécrire l'historique et de faire disparaître du code.
- **Require a pull request before merging** : empêche d'envoyer du code sans relecture, cause des incidents de production.
- **Dismiss stale approvals** : une approbation devient invalide si du code est ajouté après la relecture.
- **Require conversation resolution** : aucun commentaire de relecture ne peut être ignoré avant la fusion.
- **Bypass list vide** : personne, même le propriétaire, ne peut contourner les règles.

**Choix : 0 approbation obligatoire.** Je travaille seul sur le dépôt, et GitHub interdit à l'auteur d'une PR de l'approuver. Un camarade (hm-950) a relu la PR et laissé un commentaire.

### Preuve du refus de push direct (capture)
Un `git push` direct sur `main` est refusé (GH013 : Repository rule violations, « Changes must be made through a pull request »).

![Refus du push direct](refus-push-direct.png)

### Durée du pipeline avant / après cache
- Premier pipeline (sans cache) : durée totale du job 8 s, dont 4 s pour l'étape `pip install`.
- Mesures avec le cache pip activé (job `Tests (Python 3.12)`, étape « Installer les dépendances ») :

| Exécution | Durée de `pip install` |
|---|---|
| Sans cache (TP 1B) | 4 s |
| Cache activé, premier passage (cache vide, créé en fin de job) | 4 s |
| Cache activé, second passage (`Cache restored from key`) | 3 s |

Le premier passage ne gagne rien : le cache est encore vide et n'est enregistré qu'à la fin du job. Au second passage, pip réutilise les paquets déjà téléchargés et l'installation passe de 4 à 3 s, soit environ 25 % de moins. Le gain est faible ici car VinciTasks n'a que quelques dépendances légères (Flask, pytest, ruff), et ces mesures à la seconde près varient d'une exécution à l'autre. Sur un projet avec beaucoup de dépendances, souvent lourdes, le cache fait gagner plusieurs dizaines de secondes à chaque exécution. Multiplié par le nombre de jobs de la matrice et de pushs par jour, cela accélère nettement le retour d'information aux développeurs et réduit la consommation de minutes CI. Le cache est indexé sur `requirements-dev.txt` : dès que ce fichier change, une nouvelle clé est créée et les dépendances sont réinstallées proprement.

### Pipeline obligatoire avant fusion (TP 1C)
Règles ajoutées au ruleset de `main` :
- **Require status checks to pass** avec les checks `Lint (ruff)`, `Tests (Python 3.11)` et `Tests (Python 3.12)` : aucun code ne peut être fusionné si le lint ou les tests échouent, sur l'une ou l'autre version de Python.
- **Require branches to be up to date before merging** : la PR doit être testée sur la dernière version de `main`, pour éviter que deux PR vertes séparément ne cassent `main` une fois combinées.

Preuve du blocage : sur une PR où `test_health` est volontairement cassé, les deux jobs de test échouent (`Required checks failing`) et le bouton **Merge pull request** est grisé. La PR a ensuite été fermée sans être fusionnée.

![PR bloquée par les checks obligatoires](pr-bloquee.png)

### Analyse de l'échec volontaire
J'ai modifié `test_health` pour attendre `"ko"`. La CI a échoué : la ligne `AssertionError: assert 'ok' == 'ko'` (tests/test_tasks.py:4) indique la cause, avec le bilan `1 failed, 7 passed`. Après `git revert`, le pipeline est repassé au vert.

Entre mon push et l'affichage de la croix rouge, il s'est écoulé une vingtaine de secondes (l'exécution CI a duré 15 s). Cette durée est importante : plus l'erreur est signalée tôt, plus elle est simple à corriger. Le développeur a encore le contexte en tête, personne n'a bâti du code par-dessus, et le code défaillant n'atteint jamais la branche principale.

### Difficultés rencontrées
- Le premier `git push` a échoué (Permission denied (publickey)) faute de clé SSH. J'ai généré une clé ed25519 et ajouté la clé publique dans GitHub.
- Ruff signalait l'absence de saut de ligne en fin de fichier (W292), corrigé avec `ruff check . --fix`.
- Faute de frappe dans le dossier du workflow (`worflows` au lieu de `workflows`), donc rien n'était commité. J'ai renommé le dossier.
- `git revert` a ouvert Vim, que j'ai quitté sans valider. J'ai finalement commité le retour à `"ok"` à la main.

### Bonus : hook pre-commit
Le fichier `.pre-commit-config.yaml` lance ruff (même version que la CI, 0.7.4) avant chaque commit. Une erreur de lint est ainsi détectée sur le poste du développeur, avant même le push, au lieu d'attendre le retour de la CI.

Activation, une seule fois par poste : `pip install pre-commit` puis `pre-commit install`.

Vérification avec `pre-commit run --all-files` : `ruff ... Passed` sur le code actuel. Sur un fichier contenant un import inutilisé, le hook échoue (`Failed`, erreur `F401`) et bloque le commit.

Le hook ne remplace pas la CI : il peut être contourné en local (`git commit --no-verify`) ou ne pas être installé. La CI reste le contrôle obligatoire avant la fusion.

## Jour 2 – Build, versionnement et déploiement continu

### Dockerfile
- **Multi-stage** : l'étape `build` installe les dépendances dans `/install`, l'image finale ne copie que ce résultat (pas de cache pip ni de fichiers de build).
- **Base `python:3.12-slim`** : image réduite, donc moins de paquets et moins de vulnérabilités potentielles.
- **Utilisateur non root (UID 10001)** : si l'application est compromise, l'attaquant n'a pas les droits root dans le conteneur.
- **gunicorn sur le port 8000** : serveur de production, contrairement au serveur de développement de Flask.
- **`APP_VERSION`** : argument de build recopié en variable d'environnement, renvoyé par `/health` pour savoir quelle version tourne.
- **Base SQLite dans `/tmp`** : seul dossier où l'utilisateur non root peut écrire.
- **HEALTHCHECK sur `/health`** : Docker sait si l'application répond vraiment, pas seulement si le processus tourne.
- **Ordre des couches** : `requirements.txt` est copié et installé avant le code, donc une modification du code ne relance pas l'installation des dépendances.

Test en local : `/health` renvoie `{"status":"ok","version":"0.0.1-local"}`, `docker exec vt id` affiche `uid=10001(vincitasks)` et le healthcheck passe à `healthy`.

### Taille des images

| Image de base | Taille (`docker images`) |
|---|---|
| `python:3.12-slim` | 132 Mo |
| `python:3.12` (complète) | 1,12 Go |

L'image slim est environ 8,5 fois plus légère : elle se télécharge et se déploie plus vite, et elle contient beaucoup moins d'outils inutiles en production (compilateurs, bibliothèques système), donc une surface d'attaque plus faible.

### Publication sur GHCR et première version
Le workflow `cd.yml` construit et publie l'image sur `ghcr.io/sofyane927/vincitasks` à chaque fusion dans `main` et à chaque tag `v*.*.*`. Le job `image` n'a que les permissions `contents: read` et `packages: write`. Il se connecte avec le jeton temporaire `GITHUB_TOKEN`, sans aucun secret écrit en clair. Le cache de build `type=gha` évite de reconstruire les couches qui n'ont pas changé.

Après le tag `v1.0.0`, le package porte les tags `1.0.0` et `sha-4b6a7f9`. L'image tirée depuis GHCR répond bien `{"status":"ok","version":"1.0.0"}`.

Digest de l'image 1.0.0 :
`sha256:19f563cac62cc63fa777a7f78ba97d58b29a537f542d3cea2b21c741045a3ac0`

**Tag ou digest ?** Un tag (`1.0.0`, `sha-4b6a7f9`) est une étiquette lisible et mobile : on peut la déplacer vers une autre image, donc elle ne garantit pas ce qui sera déployé. Un digest est l'empreinte SHA-256 du contenu de l'image : il est immuable et désigne toujours exactement la même image, c'est pourquoi on déploie par digest. Ici, les tags `1.0.0` et `sha-4b6a7f9` pointent d'ailleurs sur le même digest, puisqu'il s'agit de la même image.

### Environnements recette et production (TP 2B)

| Environnement | Règles de protection | Pourquoi |
|---|---|---|
| `recette` | Aucune approbation ; branches autorisées : `main` et tags `v*` | Déploiement automatique pour vérifier rapidement chaque version, mais uniquement à partir de code validé |
| `production` | **Required reviewers** : sofyane927 ; branches autorisées : `main` et tags `v*` | Aucune mise en production sans décision humaine, et jamais depuis une branche de travail |

**Choix : Prevent self-review non activé.** Je travaille seul sur le dépôt : avec cette option, personne ne pourrait approuver mes déploiements. Le PDF prévoit de l'activer uniquement en binôme.

### Pipeline de déploiement
Le workflow `cd.yml` enchaîne trois jobs : `image`, puis `deploy-recette`, puis `deploy-production`.
- Le job `image` expose deux sorties : la **version** et la **référence immuable** `ghcr.io/sofyane927/vincitasks@sha256:...`.
- Les deux déploiements se font **par digest** (`scripts/deploy.sh`), pour installer exactement l'image construite et testée, même si un tag est déplacé entre-temps.
- Le **test de fumée** (`scripts/smoke-test.sh`) interroge `/health` et échoue si la version qui répond n'est pas celle attendue. Testé en local : `1.0.0` attendue, OK ; `9.9.9` attendue, échec `Version inattendue`. L'application met une à deux secondes à démarrer : le premier appel échoue souvent (`curl: (56) Connection reset by peer`), c'est pourquoi le script réessaie jusqu'à 20 fois, toutes les 2 secondes. Le script du PDF n'affichait rien en cas de succès, ce qui rendait le journal trompeur ; il indique maintenant chaque nouvel essai et le succès (`Test de fumée OK (essai 2) : {"status":"ok","version":"..."}`).
- **Permissions minimales** : `contents: read` et `packages: write` pour `image` ; `contents: read` (récupérer les scripts) et `packages: read` (tirer l'image) pour les déploiements. Aucune permission par défaut (`permissions: {}`) et aucun secret en clair : seul le jeton temporaire `GITHUB_TOKEN` est utilisé.
- Les valeurs issues du workflow sont passées aux scripts par variables d'environnement, et non insérées directement dans les commandes, pour éviter toute injection.
- Un fichier `.gitattributes` force les scripts `.sh` en fins de ligne LF, sinon ils échoueraient sur le runner Linux.

### Déroulé complet (fusion de la PR #10)

| Étape | Durée | Horaire (UTC) |
|---|---|---|
| Construire et publier l'image | 27 s | 13:49:52 → 13:50:19 |
| Déployer en recette (automatique) | 13 s | 13:50:25 → 13:50:38 |
| Attente d'approbation | environ 5 min | 13:50:38 → 13:55:35 |
| Déployer en production (après approbation) | 14 s | 13:55:35 → 13:55:49 |

Le déploiement en production a été approuvé par sofyane927 avec le commentaire « Recette OK, je valide la mise en production ». L'image déployée est `ghcr.io/sofyane927/vincitasks@sha256:5ff00a62aaf0231fb64e2d87e9bcebcc7f4aa941a486e0071d89f4d16d4f8359` (version `sha-7fd3e5f`).

L'automatisation est rapide (moins d'une minute de travail machine au total) : l'essentiel du délai vient de l'attente de la décision humaine, ce qui est voulu pour la production.

Attente d'approbation avant la production :

![Attente d'approbation](attente-approbation.png)

Résumé du déploiement en production :

![Résumé du déploiement](resume-deploiement.png)

Pipeline complet terminé :

![Pipeline complet](pipeline-complet.png)

### Release automatique v1.1.0 (TP 2C)
Le job `release` de `cd.yml` ne s'exécute que sur les tags (`if: startsWith(github.ref, 'refs/tags/v')`), après le déploiement en production, avec la seule permission `contents: write`. Il lance `gh release create "$GITHUB_REF_NAME" --generate-notes --verify-tag`.

Après le tag `v1.1.0`, le pipeline a enchaîné image, recette, approbation, production, puis release. La release est publiée avec les notes générées automatiquement à partir des PR : https://github.com/sofyane927/vincitasks/releases/tag/v1.1.0. Sur `main`, le job `release` est bien ignoré (`skipped`).

**Pourquoi un incrément mineur (1.0.0 → 1.1.0) ?** Selon le versionnement sémantique (MAJEUR.MINEUR.CORRECTIF), on augmente le numéro mineur quand on ajoute une fonctionnalité **compatible avec l'existant**. Le champ `priorite` est une nouveauté, mais il est facultatif et vaut `normale` par défaut : un client qui crée des tâches sans ce champ continue de fonctionner exactement comme avant. Ce n'est donc pas un correctif seul (pas un incrément de correctif), ni un changement cassant (pas un incrément majeur).

### Workflow de retour arrière
`rollback.yml` se lance à la main (`workflow_dispatch`) avec une entrée obligatoire `version`. Le job :
- s'exécute dans l'environnement `production`, donc **avec approbation obligatoire** ;
- vérifie le format de la version (`X.Y.Z`) ;
- tire l'image `ghcr.io/sofyane927/vincitasks:<version>` et **échoue explicitement** avec un message clair si elle n'existe pas ;
- récupère le digest de cette image et déploie **par digest** ;
- lance le test de fumée avec la version demandée, puis écrit un résumé.

### Exercice d'incident : retour de 1.1.0 à 1.0.0

| Événement | Heure (UTC) |
|---|---|
| Décision de revenir à 1.0.0 (lancement de *Rollback production*) | 14:15:25 |
| Demande d'approbation affichée | 14:15:27 |
| Approbation (« Incident 1.1.0 : retour arrière vers 1.0.0 validé ») | environ 14:16:03 |
| Début du job | 14:16:04 |
| Test de fumée réussi (`1.0.0` répond) | 14:16:16 |

**Temps de restauration mesuré : 51 secondes** (de la décision au test de fumée réussi).

Répartition :
- attente de l'approbation humaine : environ 37 s (plus de 70 % du total) ;
- démarrage du runner et récupération du code : environ 5 s ;
- tirage de l'image : 2 s, déploiement : 1 s, test de fumée : 2 s.

L'image redéployée a le digest `sha256:19f563cac62c…3ac0`, exactement celui de la 1.0.0 publiée au TP 2A : c'est bien la même image qui est revenue en production, à l'octet près.

**Deux idées pour réduire ce temps :**
1. **Raccourcir l'attente de l'approbation**, qui représente la plus grande part du délai : prévoir plusieurs approbateurs d'astreinte dans l'environnement `production` (pour qu'il y ait toujours quelqu'un de disponible), ou un environnement dédié au retour arrière vers une version déjà validée, avec une approbation plus légère.
2. **Ne plus avoir à redéployer** : garder l'ancienne version prête à côté de la nouvelle (déploiement *blue/green*). Revenir en arrière consiste alors seulement à rebasculer le trafic vers l'ancienne version, ce qui est quasi instantané. On peut aussi déclencher le retour arrière **automatiquement** quand le test de fumée échoue après un déploiement, sans attendre qu'un humain lance le workflow.

Enfin, ce chiffre ne compte que le temps entre la décision et la restauration. Dans un vrai incident, il faut y ajouter le temps de **détection** du problème : une supervision avec alertes sur `/health` réduirait aussi ce délai.

Retour arrière réussi :

![Retour arrière réussi](rollback-reussi.png)

### Bonus : docker-compose
Le fichier `docker-compose.yml` construit et lance VinciTasks en une commande : `docker compose up -d --build`, puis `docker compose down` pour tout arrêter. Il reprend le Dockerfile (version `0.0.0-compose`, port 8000, base dans `/tmp`).

Vérifié en local : `/health` renvoie `{"status":"ok","version":"0.0.0-compose"}`, le conteneur est `healthy` et tourne avec l'utilisateur 10001.

### Bonus : manifestes Kubernetes
Le dossier `k8s/` contient :
- `deployment.yaml` : 2 réplicas de l'image **référencée par digest** (version 1.0.0). La stratégie **RollingUpdate** utilise `maxUnavailable: 0` et `maxSurge: 1` : les pods sont remplacés un par un sans jamais descendre sous 2 pods prêts, donc sans interruption de service. La **readinessProbe** sur `/health` empêche d'envoyer du trafic à un pod tant qu'il n'est pas prêt ; une **livenessProbe** redémarre un pod qui ne répond plus. Sécurité : utilisateur non root 10001, pas d'élévation de privilèges, toutes les capacités Linux retirées, limites CPU et mémoire.
- `service.yaml` : un Service `ClusterIP` qui expose les pods sur le port 80 et répartit le trafic entre eux.

Limites : les manifestes n'ont pas été appliqués, faute de cluster Kubernetes (syntaxe YAML vérifiée uniquement). Par ailleurs, la base SQLite est stockée dans `/tmp`, donc propre à chaque pod et perdue au redémarrage : en production réelle, il faudrait une base de données partagée (par exemple PostgreSQL).

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline