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
- Mesures avec cache : à compléter au TP 1C.

### Analyse de l'échec volontaire
J'ai modifié `test_health` pour attendre `"ko"`. La CI a échoué : la ligne `AssertionError: assert 'ok' == 'ko'` (tests/test_tasks.py:4) indique la cause, avec le bilan `1 failed, 7 passed`. Après `git revert`, le pipeline est repassé au vert.

Entre mon push et l'affichage de la croix rouge, il s'est écoulé une vingtaine de secondes (l'exécution CI a duré 15 s). . Cette durée est importante : plus l'erreur est signalée tôt, plus elle est simple à corriger. Le développeur a encore le contexte en tête, personne n'a bâti du code par-dessus, et le code défaillant n'atteint jamais la branche principale.

### Difficultés rencontrées
- Le premier `git push` a échoué (Permission denied (publickey)) faute de clé SSH. J'ai généré une clé ed25519 et ajouté la clé publique dans GitHub.
- Ruff signalait l'absence de saut de ligne en fin de fichier (W292), corrigé avec `ruff check . --fix`.
- Faute de frappe dans le dossier du workflow (`worflows` au lieu de `workflows`), donc rien n'était commité. J'ai renommé le dossier.
- `git revert` a ouvert Vim, que j'ai quitté sans valider. J'ai finalement commité le retour à `"ok"` à la main.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline