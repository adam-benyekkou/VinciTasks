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

## Lancer avec Docker Compose

Une commande suffit, avec l'image publiée épinglée par version et digest :

```bash
docker compose up -d
curl http://localhost:8000/health
docker compose down
```

Le conteneur tourne en UID 10001, en lecture seule, sans capacités et avec un healthcheck sur `/health`.

## Hook pre-commit

`ruff` et `gitleaks` s'exécutent avant chaque commit. À activer une fois après `pip install -r requirements-dev.txt` :

```bash
pre-commit install
```

## Secrets

Aucun secret dans le code : l'application lit `SECRET_KEY`, `STORAGE_ACCESS_KEY_ID` et `STORAGE_SECRET_ACCESS_KEY` dans l'environnement. En production, `SECRET_KEY` est un secret de l'environnement GitHub `production` ; sans lui, le déploiement en production échoue. Le workflow `Security` lance gitleaks sur chaque PR vers `main` et chaque push sur `main`, et sur tout l'historique chaque semaine ou à la demande. Les exceptions sont justifiées dans `.gitleaksignore`. Le job `Secrets` relit aussi tout l'historique à chaque exécution. Les exceptions Trivy vont dans `.trivyignore`, avec justification, validateur et expiration à 30 jours au plus.

Le même workflow (déclenché aussi chaque lundi à 06:00 UTC) lance en parallèle :

| Job | Contrôle | Bloquant |
|---|---|---|
| `sast` | Semgrep (`p/python`, `p/owasp-top-ten`), résultats dans Security › Code scanning | non |
| `bandit` | bandit sur `app` et `wsgi.py`, sévérité moyenne ou plus | oui |
| `sca` | pip-audit (toute sévérité) et Trivy sur le dépôt (HIGH/CRITICAL corrigeables) | oui |
| `image` | Trivy sur l'image construite (mêmes seuils), puis SBOM CycloneDX conservé 90 jours | oui |

## Commits signés

Les commits sur `main` doivent être signés (clé SSH de signature) :

```bash
git config gpg.format ssh
git config user.signingkey ~/.ssh/<cle-de-signature>.pub
git config commit.gpgsign true
```

## Versions et releases

Le versionnement est géré par [release-please](https://github.com/googleapis/release-please) à partir des [Conventional Commits](https://www.conventionalcommits.org/fr/). Le workflow `Release Please` s'exécute à chaque push sur `main` :

1. il ouvre ou met à jour une PR `chore(main): release X.Y.Z` avec `CHANGELOG.md` et `version.txt` ;
2. la fusion de cette PR crée le tag `vX.Y.Z` et la GitHub Release.

| Commits | Version | Exemple |
|---|---|---|
| `feat!:` ou `BREAKING CHANGE` | majeure | `1.4.2` → `2.0.0` |
| `feat:` | mineure | `1.0.0` → `1.1.0` |
| `fix:` ou `perf:` | patch | `1.1.0` → `1.1.1` |
| `docs`, `ci`, `chore`, `test`, `refactor` | aucune PR de release | |

Chaque fusion publie l'image `sha-<commit>`. Un tag `vX.Y.Z` publié par release-please ajoute le tag `X.Y.Z` à l'image et passe `APP_VERSION` à `X.Y.Z`. Les tags `v*` ne peuvent être ni supprimés ni déplacés (ruleset `tags-release`).

La PR de release doit déclencher la CI pour être fusionnable. GitHub ne déclenche pas de workflow pour un événement créé avec `GITHUB_TOKEN` : le workflow utilise `secrets.RELEASE_PLEASE_TOKEN` (PAT) quand il existe, sinon `GITHUB_TOKEN`. Sans ce secret, lancer la CI manuellement sur la branche de release. Créer le PAT dans Settings › Developer settings › Personal access tokens (fine-grained), avec `Contents` et `Pull requests` en écriture, puis l'ajouter dans Settings › Secrets and variables › Actions.

`docker-compose.yml` référence l'image par tag **et** digest : après une nouvelle version, mettre à jour les deux.

## Environnements et déploiement continu

Chaque fusion dans `main` enchaîne : image → `recette` → `production`. Les jobs déploient l'image par **digest** (`ghcr.io/adam-benyekkou/vincitasks@sha256:…`), puis vérifient que `/health` renvoie la version attendue.

| Environnement | Règles | Branches autorisées |
|---|---|---|
| `recette` | aucune approbation | `main`, tags `v*` |
| `production` | approbation requise (le propriétaire, en solo) | `main`, tags `v*` |

La production attend l'approbation dans l'onglet Actions ; elle écrit ensuite un résumé (image, version, commit, auteur). Les scripts `scripts/deploy.sh` et `scripts/smoke-test.sh` sont en LF (`.gitattributes`) et appelés par `bash`, car le bit exécutable n'est pas fiable sous Windows.

## Releases et retour arrière

La GitHub Release est créée par release-please (voir ci-dessus), pas par un job `gh release create`. Un tag `vX.Y.Z` déclenche `CD` pour publier l'image `X.Y.Z` et la déployer.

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
| POST | /tasks/import | Import YAML d'une liste de titres (400 si le document n'est pas une liste ou contient un objet Python) |
