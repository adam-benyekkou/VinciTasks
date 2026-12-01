![CI](https://github.com/adam-benyekkou/vincitasks/actions/workflows/ci.yml/badge.svg)

# VinciTasks

API de gestion de tâches utilisée comme fil rouge du module **CI/CD – M1** (Mastère DevOps, Sup de Vinci 2026-2027).

## Lancer en local

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest                           # tests
ruff check .                     # analyse de style
python wsgi.py                   # API sur http://localhost:8000
```

## Hook pre-commit

`ruff` s'exécute avant chaque commit. À activer une fois après `pip install -r requirements-dev.txt` :

```bash
pre-commit install
```

## Commits signés

Les commits sur `main` doivent être signés (clé SSH de signature) :

```bash
git config gpg.format ssh
git config user.signingkey ~/.ssh/<cle-de-signature>.pub
git config commit.gpgsign true
```

## Versions et releases

Les numéros de version ne se gèrent pas à la main : le pipeline CD les déduit des [Conventional Commits](https://www.conventionalcommits.org/fr/) fusionnés dans `main` depuis le dernier tag `vX.Y.Z`.

| Commits | Version | Exemple |
|---|---|---|
| `feat!:` ou `BREAKING CHANGE` | majeure | `1.4.2` → `2.0.0` |
| `feat:` | mineure | `1.0.0` → `1.1.0` |
| `fix:` ou `perf:` | patch | `1.1.0` → `1.1.1` |
| `docs`, `ci`, `chore`, `test`, `refactor` | aucun tag | |

À chaque fusion dans `main`, le workflow `CD` :

1. calcule la version (`.github/scripts/next-version.sh`) ;
2. s'il y a un changement livrable, crée et pousse le tag `vX.Y.Z` ;
3. construit l'image et la publie sur `ghcr.io/adam-benyekkou/vincitasks` avec les tags `sha-<commit>` et `X.Y.Z`.

Sans changement livrable, seule l'image `sha-<commit>` est publiée. Écrivez donc des messages de commit conformes, et des titres de PR conformes si vous fusionnez en *squash*. Les tags `v*` ne peuvent être ni supprimés ni déplacés (ruleset `tags-release`).

Tester la logique de calcul en local :

```bash
bash .github/scripts/test-next-version.sh
```

`compose.yaml` référence l'image par tag **et** digest : après une nouvelle version, mettre à jour les deux.

## Environnements et déploiement continu

Chaque fusion dans `main` enchaîne : image → `recette` → `production`. Les jobs déploient l'image par **digest** (`ghcr.io/adam-benyekkou/vincitasks@sha256:…`), puis vérifient que `/health` renvoie la version attendue.

| Environnement | Règles | Branches autorisées |
|---|---|---|
| `recette` | aucune approbation | `main`, tags `v*` |
| `production` | approbation requise (le propriétaire, en solo) | `main`, tags `v*` |

La production attend l'approbation dans l'onglet Actions ; elle écrit ensuite un résumé (image, version, commit, auteur). Les scripts `scripts/deploy.sh` et `scripts/smoke-test.sh` sont en LF (`.gitattributes`) et appelés par `bash`, car le bit exécutable n'est pas fiable sous Windows.

## Releases et retour arrière

Un tag poussé à la main déclenche `CD`, puis le job `release` crée la GitHub Release avec des notes générées (`gh release create … --generate-notes --verify-tag`). Les tags créés par le job `version` avec `GITHUB_TOKEN` ne déclenchent pas ce job : il faut pousser le tag manuellement.

Pour revenir à une version : Actions › **Rollback production** › Run workflow, saisir par exemple `1.0.0`. Le job passe par l'environnement `production` (approbation), vérifie que l'image existe, la déploie et lance le test de fumée.

## Points d'entrée

| Méthode | Route | Rôle |
|---|---|---|
| GET | /health | État et version de l'application |
| GET | /tasks | Liste des tâches |
| POST | /tasks | Crée une tâche `{"title": "..."}` |
| GET | /tasks/<id> | Détail d'une tâche |
| POST | /tasks/<id>/done | Marque une tâche comme terminée |
| GET | /tasks/search?q= | Recherche par titre |
| POST | /tasks/import | Import YAML d'une liste de titres |
