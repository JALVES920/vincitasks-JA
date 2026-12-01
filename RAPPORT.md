# Rapport de TP · Chaîne CI/CD de VinciTasks

| | |
|---|---|
| **Étudiant** | Sofyane Ikich |
| **Formation** | Mastère DevOps · Sup de Vinci 2026-2027 |
| **Module** | CI/CD – M1 |
| **Dépôt** | https://github.com/sofyane927/vincitasks |
| **Modalité** | Individuel |

## Sommaire

1. [Contexte](#contexte)
2. [Jour 1 · Contrôle des changements et premier pipeline CI](#jour-1--contrôle-des-changements-et-premier-pipeline-ci)
   - [TP 1A · Dépôt et règles de contribution](#tp-1a--dépôt-et-règles-de-contribution)
   - [TP 1B · Premier pipeline d'intégration continue](#tp-1b--premier-pipeline-dintégration-continue)
   - [TP 1C · Industrialisation du pipeline](#tp-1c--industrialisation-du-pipeline)
   - [Bonus · Hook pre-commit](#bonus--hook-pre-commit)
   - [Difficultés rencontrées (jour 1)](#difficultés-rencontrées-jour-1)
3. [Jour 2 · Artefacts, versionnement et déploiement continu](#jour-2--artefacts-versionnement-et-déploiement-continu)
   - [TP 2A · Construire et publier l'image](#tp-2a--construire-et-publier-limage)
   - [TP 2B · Déploiement continu en recette et en production](#tp-2b--déploiement-continu-en-recette-et-en-production)
   - [TP 2C · Release versionnée et retour arrière](#tp-2c--release-versionnée-et-retour-arrière)
   - [Bonus · docker-compose et Kubernetes](#bonus--docker-compose-et-kubernetes)
   - [Difficultés rencontrées (jour 2)](#difficultés-rencontrées-jour-2)
4. [Bilan des jours 1 et 2](#bilan-des-jours-1-et-2)
5. [Jour 3 · Sécurité dans le pipeline](#jour-3--sécurité-dans-le-pipeline-secrets-sast-sca)
6. [Jour 4 · DAST, non-régression, performance du pipeline](#jour-4--dast-non-régression-performance-du-pipeline)

## Contexte

VinciTasks est une API de gestion de tâches écrite en Python (Flask). Au départ, le code était poussé directement sur la branche principale, sans revue ni test automatique, ce qui avait causé deux incidents de production.

L'objectif des deux premiers jours est de construire une chaîne CI/CD complète : aucune modification n'entre dans `main` sans revue ni tests, et chaque fusion produit une image Docker versionnée, déployée automatiquement en recette puis en production après approbation, avec une procédure de retour arrière éprouvée.

---

## Jour 1 · Contrôle des changements et premier pipeline CI

### TP 1A · Dépôt et règles de contribution

#### Règles de contribution (PR #1)

- **`.github/CODEOWNERS`** désigne le responsable de chaque partie du code : `@sofyane927` pour l'ensemble du dépôt, et explicitement pour `/.github/workflows/`, car une modification des pipelines peut contourner tous les contrôles.
- **`.github/pull_request_template.md`** impose une structure à chaque PR : *Pourquoi*, *Quoi*, *Comment tester* (tests, CI au vert) et *Impact sécurité* (aucun secret, dépendances justifiées). Ce modèle a été utilisé dans les PR suivantes.

#### Protection de la branche `main`

Ruleset `protect-main`, actif sur la branche par défaut :

| Règle | Réglage | Risque couvert |
|---|---|---|
| Restrict deletions | Activé | Suppression accidentelle ou malveillante de la branche principale |
| Block force pushes | Activé | Réécriture de l'historique et disparition de code déjà validé |
| Require a pull request before merging | Activé, 0 approbation (voir ci-dessous) | Code envoyé en production sans passer par une revue ni par la CI |
| Dismiss stale pull request approvals | Activé | Code ajouté après la relecture, donc fusionné sans avoir été relu |
| Require review from Code Owners | Activé | Modification d'une zone sensible (les workflows) sans l'accord de son responsable |
| Require conversation resolution | Activé | Remarque de relecture ignorée au moment de la fusion |
| Require status checks to pass | Activé au TP 1C | Fusion d'un code qui ne passe pas le lint ou les tests |
| Liste de contournement (bypass) | Vide | Personne, propriétaire compris, ne peut passer outre les règles |

**Choix : 0 approbation obligatoire.** Je travaille seul sur le dépôt, et GitHub n'autorise pas l'auteur d'une PR à l'approuver. Conformément à l'énoncé, la relecture a été faite par un camarade (hm-950) en commentaire. La règle *Require review from Code Owners* prendra tout son sens en équipe, quand l'auteur d'une modification ne sera pas le propriétaire du code concerné.

#### Preuve du refus de push direct

Un `git push` direct sur `main` est refusé par GitHub (`GH013: Repository rule violations`, « Changes must be made through a pull request ») :

![Refus du push direct](refus-push-direct.png)

#### Première PR fonctionnelle : champ priorité (PR #2)

Ajout d'un champ `priority` (valeurs `basse`, `normale`, `haute`, valeur par défaut `normale`) sur la branche `feat/priorite-taches` :

- `app/db.py` : colonne `priority TEXT NOT NULL DEFAULT 'normale'` ;
- `app/routes.py` : lecture du champ, validation (réponse **400** si la valeur est inconnue), ajout dans `_to_dict` ;
- `tests/test_tasks.py` : deux tests, `test_default_priority` (priorité `normale` par défaut) et `test_invalid_priority` (valeur `urgente` refusée avec le code 400).

Commits au format *Conventional Commits* : `feat: ajout du champ priorite`, puis `test: ajout des tests sur la priorite des taches`. La PR utilise le modèle (cases *Tests unitaires* et *Aucun secret* cochées) et a été relue et commentée par hm-950 avant la fusion.

### TP 1B · Premier pipeline d'intégration continue

Le workflow `.github/workflows/ci.yml` se déclenche sur chaque push et chaque PR vers `main`, avec la seule permission `contents: read`. Il installe les dépendances, lance `ruff check .` puis `pytest --junitxml=rapport-tests.xml`.

**Première exécution :** durée totale du job **8 s**, dont **4 s** pour l'étape `pip install`.

#### Analyse de l'échec volontaire

`test_health` a été modifié pour attendre `"status" == "ko"`. La CI a échoué, et la cause apparaît directement dans les logs :

```
AssertionError: assert 'ok' == 'ko'   (tests/test_tasks.py:4)
1 failed, 7 passed
```

La modification a ensuite été annulée (retour à `"ok"`, voir les difficultés rencontrées) et le pipeline est repassé au vert.

**Délai de détection :** une vingtaine de secondes entre le push et l'apparition de la croix rouge (l'exécution CI a duré 15 s). Ce délai est déterminant pour l'équipe : plus une erreur est signalée tôt, moins elle coûte à corriger. Le développeur a encore le contexte en tête, personne n'a construit de code par-dessus, et le code défaillant n'atteint jamais la branche principale.

### TP 1C · Industrialisation du pipeline

#### Structure du workflow

| Élément | Mise en œuvre | Intérêt |
|---|---|---|
| Job `lint` | `Lint (ruff)` | Rejeter rapidement un code mal écrit, avant de lancer les tests |
| Job `test` | `needs: lint`, matrice Python **3.11** et **3.12**, `fail-fast: false` | Garantir le fonctionnement sur les deux versions supportées ; voir le résultat des deux même si l'une échoue |
| Artefact JUnit | `actions/upload-artifact@v4` avec `if: always()` (`rapport-tests-py3.11`, `rapport-tests-py3.12`) | Conserver le rapport de tests, surtout en cas d'échec |
| Cache pip | `cache: pip`, clé basée sur `requirements-dev.txt` | Accélérer l'installation des dépendances |
| `concurrency` | `group: ci-${{ github.ref }}`, `cancel-in-progress: true` | Annuler une exécution devenue obsolète quand un nouveau commit arrive sur la même branche |
| Badge | En tête du `README.md` | Rendre l'état de la CI visible au premier coup d'œil |

#### Mesures du cache pip

Job `Tests (Python 3.12)`, étape « Installer les dépendances » :

| Exécution | Durée de `pip install` |
|---|---|
| Sans cache (TP 1B) | 4 s |
| Cache activé, premier passage (cache vide, enregistré en fin de job) | 4 s |
| Cache activé, second passage (`Cache restored from key`) | 3 s |

Le premier passage ne gagne rien : le cache est encore vide et n'est enregistré qu'à la fin du job. Au second passage, pip réutilise les paquets déjà téléchargés et l'installation passe de 4 à 3 s, soit environ 25 % de moins.

Le gain est faible ici, car VinciTasks n'a que quelques dépendances légères, et des mesures à la seconde près varient d'une exécution à l'autre. Sur un projet aux dépendances nombreuses ou lourdes, le cache fait gagner plusieurs dizaines de secondes par job. Multiplié par le nombre de jobs de la matrice et de pushs quotidiens, il accélère nettement le retour d'information et réduit la consommation de minutes CI. La clé étant calculée sur `requirements-dev.txt`, toute modification des dépendances crée un nouveau cache.

#### Pipeline obligatoire avant fusion

Règles ajoutées au ruleset de `main` :

- **Require status checks to pass**, avec `Lint (ruff)`, `Tests (Python 3.11)` et `Tests (Python 3.12)` : aucun code ne peut être fusionné si le lint ou les tests échouent, sur l'une ou l'autre version de Python ;
- **Require branches to be up to date before merging** : la PR doit être testée sur la dernière version de `main`, pour éviter que deux PR validées séparément ne cassent `main` une fois combinées.

**Preuve du blocage :** sur une PR où `test_health` est volontairement cassé (PR #6), les deux jobs de test échouent (`Required checks failing`) et le bouton **Merge pull request** est grisé. La PR a été fermée sans être fusionnée.

![PR bloquée par les checks obligatoires](pr-bloquee.png)

### Bonus · Hook pre-commit

Le fichier `.pre-commit-config.yaml` lance ruff (version 0.7.4, identique à la CI) avant chaque commit. Une erreur de lint est ainsi détectée sur le poste du développeur, avant même le push.

- Activation, une fois par poste : `pip install pre-commit`, puis `pre-commit install`.
- Vérification avec `pre-commit run --all-files` : `ruff ... Passed` sur le code actuel. Sur un fichier contenant un import inutilisé, le hook échoue (`Failed`, règle `F401`) et bloque le commit.

Le hook ne remplace pas la CI : il peut être contourné (`git commit --no-verify`) ou ne pas être installé. La CI reste le contrôle obligatoire avant la fusion.

### Difficultés rencontrées (jour 1)

| Problème | Cause | Solution |
|---|---|---|
| Premier `git push` refusé (`Permission denied (publickey)`) | Aucune clé SSH configurée | Génération d'une clé ed25519 et ajout de la clé publique dans GitHub |
| Ruff en échec (règle `W292`) | Absence de saut de ligne en fin de fichier | Correction avec `ruff check . --fix` |
| Le workflow n'était pas pris en compte | Faute de frappe dans le dossier (`worflows` au lieu de `workflows`) | Renommage du dossier |
| `git revert HEAD` sans effet | L'éditeur Vim s'est ouvert et a été quitté sans valider | Retour à `"ok"` commité manuellement |

---

## Jour 2 · Artefacts, versionnement et déploiement continu

### TP 2A · Construire et publier l'image

#### Dockerfile

| Exigence | Mise en œuvre | Justification |
|---|---|---|
| Multi-stage | Étape `build` qui installe les dépendances dans `/install` ; l'image finale ne copie que ce résultat | Aucun cache ni outil de build dans l'image livrée |
| Image de base | `python:3.12-slim` | Moins de paquets, donc une image plus légère et moins de vulnérabilités potentielles |
| Utilisateur non root | UID `10001` | Si l'application est compromise, l'attaquant n'a pas les droits root dans le conteneur |
| Serveur | `gunicorn -b 0.0.0.0:8000 wsgi:app` | Serveur de production, contrairement au serveur de développement de Flask |
| Version | Argument de build `APP_VERSION` recopié en variable d'environnement | `/health` indique quelle version tourne réellement |
| Base de données | `VINCITASKS_DB=/tmp/vincitasks.db` | Seul emplacement accessible en écriture à l'utilisateur non root |
| Santé | `HEALTHCHECK` qui appelle `/health` (en Python, l'image slim ne contenant pas `curl`) | Docker sait si l'application répond, pas seulement si le processus tourne |
| Cache des couches | `requirements.txt` copié et installé avant le code | Une modification du code ne relance pas l'installation des dépendances |

Le `.dockerignore` exclut notamment `.git`, `.venv`, `tests`, `*.db`, les caches et la documentation.

**Test en local :** `/health` renvoie `{"status":"ok","version":"0.0.1-local"}`, `docker exec vt id` affiche `uid=10001(vincitasks)` et le healthcheck passe à l'état `healthy`.

#### Taille des images

| Image de base | Taille (`docker images`) |
|---|---|
| `python:3.12-slim` | 132 Mo |
| `python:3.12` (complète) | 1,12 Go |

L'image slim est environ 8,5 fois plus légère : elle se télécharge et se déploie plus vite, et elle ne contient pas les outils inutiles en production (compilateurs, bibliothèques système), ce qui réduit la surface d'attaque.

#### Publication sur GHCR

Le workflow `cd.yml` construit et publie l'image sur `ghcr.io/sofyane927/vincitasks` à chaque fusion dans `main` et à chaque tag `v*.*.*` :

- permissions du job `image` limitées à `contents: read` et `packages: write` ;
- Buildx (`docker/setup-buildx-action@v3`) et connexion à GHCR avec le jeton temporaire `GITHUB_TOKEN`, sans aucun secret écrit en clair ;
- tags calculés par `docker/metadata-action@v5` : `type=sha` et `type=semver,pattern={{version}}` ;
- `APP_VERSION` transmise en `build-args` ;
- cache de build `type=gha` (`mode=max`), qui évite de reconstruire les couches inchangées.

#### Première version : v1.0.0

Après le tag annoté `v1.0.0`, le package porte les tags `1.0.0` et `sha-4b6a7f9`. L'image tirée depuis GHCR répond `{"status":"ok","version":"1.0.0"}`.

Digest de l'image 1.0.0 :
`sha256:19f563cac62cc63fa777a7f78ba97d58b29a537f542d3cea2b21c741045a3ac0`

**Tag ou digest ?** Un tag (`1.0.0`, `sha-4b6a7f9`) est une étiquette lisible mais mobile : il peut être déplacé vers une autre image et ne garantit donc pas ce qui sera déployé. Un digest est l'empreinte SHA-256 du contenu de l'image : il est immuable et désigne toujours exactement la même image, c'est pourquoi on déploie par digest. Ici, les tags `1.0.0` et `sha-4b6a7f9` pointent d'ailleurs vers le même digest, puisqu'il s'agit de la même image.

### TP 2B · Déploiement continu en recette et en production

#### Environnements

| Environnement | Règles de protection | Justification |
|---|---|---|
| `recette` | Aucune approbation ; branches autorisées : `main` et tags `v*` | Déploiement automatique pour vérifier rapidement chaque version, uniquement à partir de code validé |
| `production` | **Required reviewers** : sofyane927 ; branches autorisées : `main` et tags `v*` | Aucune mise en production sans décision humaine, et jamais depuis une branche de travail |

**Choix : Prevent self-review non activé.** Travaillant seul, j'aurais été dans l'impossibilité d'approuver mes propres déploiements. L'énoncé prévoit de l'activer en binôme.

#### Pipeline de déploiement

`cd.yml` enchaîne trois jobs : `image`, puis `deploy-recette`, puis `deploy-production`.

- **Sorties du job `image`** : la version (`steps.meta.outputs.version`) et la référence immuable `ghcr.io/sofyane927/vincitasks@sha256:...` (sortie `digest` de `build-push-action`).
- **Déploiement par digest** (`scripts/deploy.sh`) : on installe exactement l'image construite, même si un tag est déplacé entre-temps.
- **Test de fumée** (`scripts/smoke-test.sh`) : il interroge `/health` jusqu'à 20 fois, toutes les 2 secondes, et échoue si l'application ne répond pas ou si la version qui répond n'est pas celle attendue. Testé en local : version `1.0.0` attendue, succès ; version `9.9.9` attendue, échec `Version inattendue`.
- **Permissions minimales** : `contents: read` et `packages: write` pour `image` ; `contents: read` (lecture des scripts) et `packages: read` (téléchargement de l'image) pour les déploiements ; aucune permission par défaut (`permissions: {}`).
- **Aucun secret en clair** : seul le jeton temporaire `GITHUB_TOKEN` est utilisé.
- **Prévention des injections** : les valeurs issues du workflow sont transmises aux scripts par variables d'environnement, jamais insérées directement dans les commandes.
- **Compatibilité Windows/Linux** : `.gitattributes` force les scripts `.sh` en fins de ligne LF, sans quoi ils échoueraient sur le runner Linux.
- **Traçabilité** : le job de production écrit un résumé dans `$GITHUB_STEP_SUMMARY` (image, version, commit, auteur).

#### Déroulé complet (fusion de la PR #10)

| Étape | Durée | Horaire (UTC) |
|---|---|---|
| Construire et publier l'image | 27 s | 13:49:52 → 13:50:19 |
| Déployer en recette (automatique) | 13 s | 13:50:25 → 13:50:38 |
| Attente d'approbation | environ 5 min | 13:50:38 → 13:55:35 |
| Déployer en production | 14 s | 13:55:35 → 13:55:49 |

Le déploiement en production a été approuvé par sofyane927 avec le commentaire « Recette OK, je valide la mise en production ». Image déployée : `ghcr.io/sofyane927/vincitasks@sha256:5ff00a62aaf0231fb64e2d87e9bcebcc7f4aa941a486e0071d89f4d16d4f8359` (version `sha-7fd3e5f`).

L'automatisation est rapide (moins d'une minute de travail machine) : l'essentiel du délai vient de la décision humaine, ce qui est voulu pour la production.

Attente d'approbation avant la production :

![Attente d'approbation](attente-approbation.png)

Résumé du déploiement en production :

![Résumé du déploiement](resume-deploiement.png)

Pipeline complet terminé :

![Pipeline complet](pipeline-complet.png)

### TP 2C · Release versionnée et retour arrière

#### Release automatique v1.1.0

Le job `release` de `cd.yml` ne s'exécute que sur les tags (`if: startsWith(github.ref, 'refs/tags/v')`), après la production, avec la seule permission `contents: write`. Il lance `gh release create "$GITHUB_REF_NAME" --generate-notes --verify-tag`.

Après le tag `v1.1.0`, le pipeline a enchaîné image, recette, approbation, production, puis release. La release est publiée avec des notes générées automatiquement à partir des PR : https://github.com/sofyane927/vincitasks/releases/tag/v1.1.0. Sur `main`, le job `release` est bien ignoré (`skipped`).

**Pourquoi un incrément mineur (1.0.0 → 1.1.0) ?** Selon le versionnement sémantique (MAJEUR.MINEUR.CORRECTIF), on incrémente le numéro mineur lors de l'ajout d'une fonctionnalité **rétrocompatible**. Le champ `priorite` est une nouveauté, mais il est facultatif et vaut `normale` par défaut : un client qui crée des tâches sans ce champ fonctionne exactement comme avant. Il ne s'agit donc ni d'un simple correctif (incrément correctif), ni d'un changement cassant (incrément majeur).

#### Workflow de retour arrière

`rollback.yml` se lance manuellement (`workflow_dispatch`) avec une entrée obligatoire `version`. Le job :

1. s'exécute dans l'environnement `production`, donc **avec approbation obligatoire** ;
2. vérifie le format de la version (`X.Y.Z`) ;
3. tire l'image `ghcr.io/sofyane927/vincitasks:<version>` et **échoue explicitement**, avec un message clair, si elle n'existe pas ;
4. récupère le digest de cette image et la déploie **par digest** ;
5. lance le test de fumée sur la version demandée, puis écrit un résumé.

#### Exercice d'incident : retour de 1.1.0 à 1.0.0

Scénario : la version 1.1.0 est déclarée défectueuse par le support ; il faut revenir à la 1.0.0.

| Événement | Heure (UTC) |
|---|---|
| Décision de revenir à 1.0.0 (lancement de *Rollback production*) | 14:15:25 |
| Demande d'approbation affichée | 14:15:27 |
| Approbation (« Incident 1.1.0 : retour arrière vers 1.0.0 validé ») | environ 14:16:03 |
| Début du job | 14:16:04 |
| Test de fumée réussi (la version `1.0.0` répond) | 14:16:16 |

**Temps de restauration mesuré : 51 secondes**, de la décision au test de fumée réussi.

| Phase | Durée | Part du total |
|---|---|---|
| Attente de l'approbation humaine | environ 37 s | plus de 70 % |
| Démarrage du runner et récupération du code | environ 5 s | environ 10 % |
| Téléchargement de l'image, déploiement, test de fumée | 2 s + 1 s + 2 s | environ 10 % |

L'image redéployée a le digest `sha256:19f563cac62c…3ac0`, identique à celui de la 1.0.0 publiée au TP 2A : c'est exactement la même image qui est revenue en production.

**Pistes pour réduire ce temps :**

1. **Raccourcir l'attente de l'approbation**, qui représente la plus grande part du délai : désigner plusieurs approbateurs d'astreinte sur l'environnement `production`, ou prévoir un environnement dédié au retour arrière vers une version déjà validée, avec une approbation allégée.
2. **Supprimer le redéploiement** : conserver l'ancienne version active à côté de la nouvelle (déploiement *blue/green*). Le retour arrière se résume alors à rebasculer le trafic, ce qui est quasi instantané. Le retour arrière peut aussi être déclenché **automatiquement** si le test de fumée échoue après un déploiement.

Ce chiffre ne couvre que l'intervalle entre la décision et la restauration. Dans un incident réel, il faut y ajouter le temps de **détection** : une supervision avec alertes sur `/health` réduirait aussi ce délai.

![Retour arrière réussi](rollback-reussi.png)

### Bonus · docker-compose et Kubernetes

#### docker-compose

Le fichier `docker-compose.yml` construit et lance VinciTasks en une commande (`docker compose up -d --build`, puis `docker compose down`). Vérifié en local : `/health` renvoie `{"status":"ok","version":"0.0.0-compose"}`, le conteneur est `healthy` et tourne avec l'utilisateur 10001.

#### Manifestes Kubernetes

Le dossier `k8s/` contient :

- **`deployment.yaml`** : 2 réplicas de l'image **référencée par digest** (version 1.0.0).
  - Stratégie **RollingUpdate** avec `maxUnavailable: 0` et `maxSurge: 1` : les pods sont remplacés un par un, sans jamais descendre sous 2 pods prêts, donc sans interruption de service.
  - **readinessProbe** sur `/health` : aucun trafic n'est envoyé à un pod tant qu'il n'est pas prêt. Une **livenessProbe** redémarre un pod qui ne répond plus.
  - Sécurité : utilisateur non root (10001), pas d'élévation de privilèges, toutes les capacités Linux retirées, limites CPU et mémoire.
- **`service.yaml`** : un Service `ClusterIP` qui expose les pods sur le port 80 et répartit le trafic entre eux.

**Limites :** faute de cluster Kubernetes disponible, les manifestes n'ont pas été appliqués (seule la syntaxe YAML a été vérifiée). Par ailleurs, la base SQLite est stockée dans `/tmp`, donc propre à chaque pod et perdue à chaque redémarrage : en production réelle, une base de données partagée (par exemple PostgreSQL) serait nécessaire.

### Difficultés rencontrées (jour 2)

| Problème | Cause | Solution |
|---|---|---|
| L'environnement `production` ne demandait pas d'approbation | Le reviewer avait été saisi sans être sélectionné dans la liste, la règle n'était pas enregistrée | Vérification de la configuration via l'API GitHub avant la fusion, puis correction ; sans cela, la production aurait été déployée sans contrôle humain |
| Journal du test de fumée trompeur (`curl: (56) Connection reset by peer`) alors que l'étape réussissait | L'application met une à deux secondes à démarrer et le script fourni n'affichait rien en cas de succès | Le script affiche désormais chaque nouvel essai et le succès (PR #15), par exemple `Test de fumée OK (essai 2) : {"status":"ok","version":"sha-89829f2"}` |
| Chaque fusion dans `main` relance le déploiement, y compris pour de la documentation | Le CD se déclenche sur tout push dans `main` | Après l'incident, les déploiements en production suivants (rapport, bonus, correctif du journal) ont été **refusés** pour maintenir la 1.0.0 ; amélioration possible : `paths-ignore` sur la documentation |
| Manifestes Kubernetes non testables | Aucun cluster disponible | Limite indiquée dans le rapport ; syntaxe vérifiée uniquement |

---

## Bilan des jours 1 et 2

À l'issue des deux premiers jours, la chaîne CI/CD de VinciTasks garantit que :

- **aucun code n'entre dans `main` sans PR, relecture et CI au vert** (lint et tests sur Python 3.11 et 3.12) ;
- **chaque fusion produit une image Docker versionnée et traçable** (tags `sha` et semver, digest immuable) ;
- **chaque version est déployée automatiquement en recette**, puis **en production après approbation humaine**, avec un test de fumée qui vérifie la version réellement en service ;
- **un retour arrière est possible en moins d'une minute**, mesuré lors d'un exercice d'incident.

**Point d'attention identifié pour le jour 3 :** le fichier `app/config.py` du code de départ contient des valeurs sensibles écrites en dur (`SECRET_KEY` et clés d'accès au stockage). Elles devront être retirées du code et gérées comme des secrets.

---

## Jour 3 · Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 · DAST, non-régression, performance du pipeline
