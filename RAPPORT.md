# Rapport de TP – CI/CD M1

Nom(s) : Adam Benyekkou
Dépôt : https://github.com/adam-benyekkou/VinciTasks

## Jour 1 – Contrôle des changements et premier pipeline

### Règles de protection activées et justification

Le contrôle est porté par un **ruleset** nommé `main` (Settings → Rules → Rulesets),
ciblant la branche par défaut (`~DEFAULT_BRANCH`) et actif. Bypass : aucun.

| Règle | Paramètre | Risque couvert |
|---|---|---|
| `pull_request` | `required_approving_review_count: 0` | Empêche tout commit direct sur `main` : chaque changement passe par une PR, donc par un diff relu, tracé et rattaché à une description. Le nombre d'approbations est à 0 faute de second relecteur (dépôt solo) ; la règle reste réglée à 1 dès qu'un collaborateur approuve. |
| Modèle de PR obligatoire | `.github/pull_request_template.md` | Force à écrire le pourquoi, le comment tester et l'impact sécurité, ce qui rend une régression détectable avant fusion même sans relecteur. |
| `CODEOWNERS` | `* @adam-benyekkou`, `/.github/workflows/ @adam-benyekkou` | Désigne le propriétaire du code et des workflows CI ; la revue code owner est désactivée tant que le dépôt est solo, mais la règle est prête à être armée avec un binôme. |
| Rejet des revues obsolètes | `dismiss_stale_reviews_on_push: true` | Un push après approbation annule l'approbation : on ne peut pas faire approuver une version puis glisser des changements non relus sous la même PR. |
| Interdiction de suppression | `deletion` | Protège `main` d'une suppression accidentelle ou malveillante de la branche, qui emporterait l'historique et le point d'entrée des PR. |
| Interdiction de réécriture d'historique | `non_fast_forward` | Bloque `force-push` et `rebase` sur la branche protégée : l'historique publié reste auditable et les clones des autres membres ne divergent pas. |

Le ruleset a été créé avec une condition `ref_name` vide : aucune règle ne s'appliquait
réellement. Il a été corrigé (`include: ["~DEFAULT_BRANCH"]`) puis vérifié via
`GET /repos/{owner}/{repo}/rules/branches/main`, qui renvoie les règles actives (cinq après les ajouts du TP 1C et du bonus).

Le dépôt étant pour l'instant mono-utilisateur, le ruleset exige une PR mais aucune
approbation (GitHub interdit d'approuver sa propre PR). Conséquence assumée : la
protection contre le push direct est réelle, la revue croisée ne l'est pas encore.
Le passage à `required_approving_review_count: 1` + `require_code_owner_review: true`
est la seule modification à faire pour l'activer avec un binôme.

Le modèle de Pull Request `.github/pull_request_template.md` impose de décrire le
pourquoi, le comment tester et l'impact sécurité de chaque changement.

### Preuve du refus de push direct (capture)

```bash
git checkout main && git pull
echo "test" >> README.md
git commit -am "test: push direct interdit"
git push
```

Résultat : `remote: error: GH013: Repository rule violations found for refs/heads/main.`
— `! [remote rejected] main -> main (push declined due to repository rule violations)`.

![Refus du push direct sur main](docs/captures/etape4-push-refuse.png)

Commit local annulé avec `git reset --hard origin/main`.

### Durée du pipeline avant / après cache

Workflow `.github/workflows/ci.yml` (PR #4, branche `ci/premier-pipeline`), première exécution, sans cache :

| Mesure | Durée |
|---|---|
| Job `test` (total) | 20 s |
| Étape `pip install -r requirements-dev.txt` | 7 s |
| `ruff check .` | < 1 s |
| `pytest --junitxml=rapport-tests.xml` | 1 s |

### Cache pip : comparaison de `pip install` (étape 11)

Mesure de la durée de l'étape `pip install -r requirements-dev.txt` (horodatages de `gh run view`) :

| Passage | Cache | Durée |
|---|---|---|
| TP 1B (PR #4) | aucun | 7 s |
| PR #5, 1er passage | `cache: pip`, cache vide (miss, sauvegarde en fin de job) | 4 s |
| PR #5, 2e passage (relance) | cache restauré (hit) | 3 s |
| PR #5, 3e passage (relance) | cache restauré (hit) | 3 s |

Le gain est réel mais faible (7 s → 3 s) car les dépendances sont peu nombreuses.
Les logs confirment `Cache restored successfully` aux relances. Les durées varient d'1 s
d'un job à l'autre (3 à 4 s) ; le cache vaudra davantage quand les dépendances grossiront.

### Pipeline industrialisé (étapes 10 à 13)

- Jobs `Lint (ruff)` puis `Test (Python 3.11)` et `Test (Python 3.12)` (`needs: lint`, matrice, `fail-fast: false`).
- Rapport JUnit archivé par `upload-artifact@v4` avec `if: always()`, un artefact par version de Python.
- `concurrency: ci-${{ github.ref }}` avec `cancel-in-progress: true` : un nouveau push annule le run obsolète de la même branche.
- Badge CI en tête du `README.md`.

### Pipeline obligatoire (étape 12)

Le ruleset `main` exige désormais les status checks `Lint (ruff)`, `Test (Python 3.11)` et
`Test (Python 3.12)` (source : GitHub Actions) et `strict_required_status_checks_policy: true`
(branche à jour avant fusion). `GET /repos/.../rules/branches/main` renvoie la règle
`required_status_checks` avec ces trois contextes.

Vérification sur la PR #6 (test cassé volontairement, fermée sans fusion) : les deux jobs `Test`
échouent, `mergeStateStatus=BLOCKED`, et `gh pr merge 6 --merge` répond
`the base branch policy prohibits the merge` (exit 1).

![Fusion bloquée par la CI rouge](docs/captures/etape12-fusion-bloquee.png)

Limite : la capture est un rendu des commandes `gh` dans le terminal, pas la capture du
bouton « Merge » grisé dans le navigateur. La règle « à jour avant fusion » est configurée
mais n'a pas été exercée par un test dédié.

### Casse volontaire d'un test (étape 9)

- Commit `eb7b283` : `test_health` attend `"status" == "ko"`. Push à 13:50:54 UTC, run rouge (croix sur la PR) à 13:51:26 UTC.
- Cause lisible dans les logs de l'étape `Run pytest` : `AssertionError: assert 'ok' == 'ko'` puis `FAILED tests/test_tasks.py::test_health`, `Process completed with exit code 1`.
- `git revert HEAD` → commit `9af486a`, push, run vert en 12 s (`gh pr checks 4` : `test pass 9s`).

**Délai entre le push et la connaissance de l'échec : environ 32 s.** Cette durée compte car l'auteur est encore dans le contexte de son changement : la cause est dans le dernier commit, la correction coûte une minute. Plus le retour est tardif, plus le bug se mélange à d'autres changements, plus il faut chercher, et plus on risque qu'un coéquipier fusionne ou s'appuie sur du code cassé. Un retour rapide garde `main` vert et la boucle de livraison courte.

### Bonus : commits signés et hook pre-commit

- **Hook pre-commit** : `.pre-commit-config.yaml` lance `ruff` (v0.7.4, même version que `requirements-dev.txt`) avant chaque commit. Test : un fichier contenant `import os` est refusé (`F401`, exit 1, aucun commit créé). `pre-commit==4.0.1` a été ajouté aux dépendances de dev.
- **Signature SSH** : clé ed25519 dédiée, déclarée sur le compte comme clé de signature, configurée pour ce dépôt seulement. Les commits de la PR #8 sont `verified=true` côté GitHub (`gh api .../commits/<sha>`).
- **Règle `required_signatures`** ajoutée au ruleset `main` : le contrôle renvoie maintenant cinq règles. Test sur la PR #9 (commit non signé, fermée sans fusion) : checks verts, mais `mergeStateStatus=BLOCKED`, `verified=false reason=unsigned` et `gh pr merge` refusé (exit 1).
- **Limites** : la clé de signature n'a pas de passphrase (quiconque lit le fichier peut signer à mon nom) ; le hook n'est actif qu'après `pre-commit install`, c'est donc la CI qui reste le contrôle obligatoire.

### Difficultés rencontrées

- Le ruleset a d'abord été créé sans condition de branche : il apparaissait « actif »
  dans l'interface alors qu'aucune règle ne s'appliquait. Symptôme : l'API
  `/rules/branches/main` renvoyait `[]`. Corrigé en ciblant la branche par défaut.
- Compte GitHub du binôme inconnu : `CODEOWNERS` ne liste qu'un propriétaire pour
  l'instant, et la revue croisée prévue à l'étape 5 ne peut pas être exercée à deux.

## Jour 2 – Build, versionnement et déploiement continu

### TP 2A : image Docker (branche `feat/conteneurisation`)

`Dockerfile` multi-stage : l'étape `build` installe les dépendances dans `/install` (`pip install --prefix=/install`), l'image finale (`python:3.12-slim`) ne copie que `/install`, `app/` et `wsgi.py`. Elle tourne sous l'utilisateur UID 10001, lance `gunicorn -b 0.0.0.0:8000 wsgi:app`, reçoit `APP_VERSION` via `ARG` → `ENV`, écrit sa base dans `/tmp/vincitasks.db` et déclare un `HEALTHCHECK` sur `/health` (via `python urllib`, car `curl` n'existe pas dans l'image slim). `.dockerignore` exclut `.git`, `.venv`, `tests`, `*.db` et les fichiers inutiles au runtime.

Vérifications réelles :

| Commande | Résultat |
|---|---|
| `docker build --build-arg APP_VERSION=0.0.1-local -t vincitasks:local .` | exit 0 |
| `curl http://localhost:8000/health` | `{"status":"ok","version":"0.0.1-local"}` (HTTP 200) |
| `docker exec vt id` | `uid=10001(appuser) gid=10001(appuser)` |
| `docker inspect vt` (après 32 s) | `healthy` |
| `POST /tasks` avec `priority: haute` | 201, base SQLite écrite dans `/tmp` |

**Taille de l'image**

| Image de base | Taille (`docker images`) |
|---|---|
| `python:3.12-slim` (multi-stage) | **194 Mo** |
| `python:3.12` (complète, même Dockerfile) | **1,62 Go** |

L'image slim est environ 8 fois plus petite : moins à transférer, moins de paquets système donc une surface d'attaque réduite.

**Cache des couches** : après modification de `wsgi.py` seul, la couche `pip install` est restée `CACHED` ; seule la copie du code est refaite. C'est l'effet de l'ordre `COPY requirements.txt` → `pip install` → `COPY` du code.

Limite : le conteneur n'a pas été scanné pour les vulnérabilités (hors périmètre du TP 2A).

### TP 2A : publication de l'image et première version

`.github/workflows/cd.yml` (PR #12) : déclenché sur push `main` et tags `v*.*.*`, job `image` avec les seules permissions `contents: read` et `packages: write`. Étapes : Buildx, login `ghcr.io` avec `GITHUB_TOKEN`, tags via `metadata-action` (`type=sha`, `type=semver,pattern={{version}}`), build et push avec `APP_VERSION=${{ steps.meta.outputs.version }}`, cache `type=gha,mode=max`. Le nom de l'image est écrit en minuscules (`ghcr.io/adam-benyekkou/vincitasks`) car ghcr.io refuse les majuscules.

Premier run sur `main` (merge de la PR #12) : vert. Tag `v1.0.0` (annoté) poussé sur le même commit `175dad9` : run `CD` vert, tags publiés `1.0.0` et `sha-175dad9`.

Vérification (`docker buildx imagetools inspect`) : les deux tags renvoient le même digest, et `docker run ghcr.io/adam-benyekkou/vincitasks:1.0.0` répond `{"status":"ok","version":"1.0.0"}` avec `uid=10001`.

**Digest de l'image 1.0.0 :** `sha256:37fbe29f7e4be253570fb97f16c93516d1043511712ef667f8247ff1033a5013`

**Tag et digest.** Un tag (`1.0.0`, `sha-175dad9`) est une étiquette mobile : son auteur peut la repointer vers une autre image, donc son contenu n'est pas garanti. Le digest `sha256:` est l'empreinte du contenu même de l'image : il est immuable, et deux digests identiques désignent exactement la même image.

### Durcissement du pipeline : actions épinglées et tags protégés

- **Actions épinglées par SHA** (`ci.yml`, `cd.yml`) : les 7 actions utilisées sont référencées par leur commit complet, avec la version en commentaire (`@11d5960a… # v4`). Risque couvert : un tag comme `@v4` est mobile ; si le dépôt de l'action est compromis, un `v4` repointé exécuterait du code malveillant dans notre pipeline, avec accès à `GITHUB_TOKEN`. Un SHA est immuable. Contrepartie : les mises à jour deviennent manuelles (Dependabot pourrait les proposer).
- **Ruleset `tags-release`** (cible `refs/tags/v*`) : règles `deletion`, `update` et `non_fast_forward`, sans acteur de contournement. Risque couvert : un tag de version qui serait supprimé ou repointé vers un autre commit, alors que l'image `1.0.0` et le digest du rapport en dépendent. La création de nouveaux tags reste libre. Preuve : `git push origin :refs/tags/v1.0.0` et `git push --force origin HEAD:refs/tags/v1.0.0` sont refusés (`push declined due to repository rule violations`, exit 1), et `v1.0.0` pointe toujours sur `175dad9`.

- **Runners à version fixe** : `runs-on: ubuntu-24.04` dans `ci.yml` et `cd.yml` au lieu de `ubuntu-latest`. Risque couvert : `latest` est un label mobile que GitHub repointe vers une nouvelle version d'Ubuntu sans changement dans le dépôt (il désignait déjà Ubuntu 26.04), ce qui peut casser un build qui passait. Contrepartie : la montée de version devient un changement explicite.

- **Versionnement automatique** : le tag de version est créé par le pipeline lui-même (voir la section suivante).

Limite : les images de base du `Dockerfile` (`python:3.12-slim`) restent référencées par tag, pas par digest.

### Versionnement automatique par Conventional Commits

**Problème.** Le TP demande de pousser `v1.0.0` à la main. Ce geste est oubliable, et surtout le numéro dépend de la décision d'une personne. Or notre dépôt suit déjà les Conventional Commits : le type de chaque commit dit s'il apporte une fonction, une correction ou une rupture. Le numéro de version peut donc se déduire de l'historique.

**Règles** (`.github/scripts/next-version.sh`, lu depuis le dernier tag `vX.Y.Z`) :

| Commits depuis le dernier tag | Résultat | Exemple |
|---|---|---|
| `type!:` ou `BREAKING CHANGE` dans le corps | version majeure | `1.4.2` → `2.0.0` |
| au moins un `feat:` | version mineure | `1.0.0` → `1.1.0` |
| au moins un `fix:` ou `perf:` | patch | `1.1.0` → `1.1.1` |
| uniquement `docs`, `ci`, `chore`, `test`, `refactor` | aucun tag | l'image `sha-…` est publiée quand même |

La règle la plus forte l'emporte (un `feat` et un `fix` donnent une version mineure). Les sujets de merge (`Merge pull request …`) sont ignorés : seuls comptent les commits de la PR. Un `feat(api):` avec portée est reconnu.

**Déroulé dans `cd.yml`**, à chaque push sur `main` :

1. Le job `version` récupère l'historique complet (`fetch-depth: 0`) et exécute le script. Si HEAD porte déjà un tag `vX.Y.Z`, le script le réutilise, ce qui rend une relance du workflow inoffensive.
2. S'il y a un changement livrable, il crée un tag annoté `vX.Y.Z` (auteur `github-actions[bot]`) et le pousse.
3. Le job `image` (`needs: version`) construit et publie l'image dans **le même run**, avec les tags `sha-…` et `X.Y.Z` (`type=semver` alimenté par la sortie du job `version`). `APP_VERSION` reçoit `X.Y.Z`.

Le tag n'est pas laissé au déclencheur `tags: v*.*.*` : un tag poussé avec `GITHUB_TOKEN` ne déclenche volontairement aucun autre workflow (protection contre les boucles). Ce déclencheur est conservé pour un tag poussé à la main.

**Séparation des privilèges.** Seul le job `version` a `contents: write` (pour pousser le tag). Le job `image` garde `contents: read` et `packages: write`, conformément à la consigne. Une concurrence sérialisée (`group: cd-release`, sans annulation) empêche deux fusions rapprochées de calculer le même tag. Le ruleset `tags-release` autorise la création de tags mais interdit toujours leur suppression et leur déplacement.

**Tests.** `.github/scripts/test-next-version.sh` rejoue 10 cas sur un dépôt Git jetable : HEAD tagué, `docs`/`ci`/`chore` seulement, `fix`, `fix` + `perf`, `feat` + `fix`, `BREAKING CHANGE` dans le corps, `fix` puis `feat!` après un `v2.0.0`, sujet de merge ignoré. Il est exécuté par la CI (job `Lint (ruff)`), donc un changement du script qui casserait une règle bloque la fusion. Commande locale : `bash .github/scripts/test-next-version.sh`.

**Résultat réel.** À la fusion de la PR #18, le seul `feat:` depuis `v1.0.0` était l'ajout du compose : le workflow a créé lui-même `v1.1.0` sur `9746f84` et publié l'image `1.1.0` (digest `sha256:930b1dea41375b73312697cc1ddb12e2014dd00b3770d329a64337e7cc8e709e`, identique à `sha-9746f84`). `docker run` de cette image répond `{"status":"ok","version":"1.1.0"}` avec `uid=10001`.

**Limites.**
- Le type de commit fait foi : un `fix:` mal nommé `chore:` ne produit pas de version. En fusion par *squash*, c'est le titre de la PR qui compte, il doit donc respecter les Conventional Commits.
- Les types ne sont reconnus qu'en minuscules, et `revert:` ne crée pas de version.
- Le tag est annoté mais non signé, car il est créé par le bot.
- `compose.yaml` reste épinglé manuellement (tag et digest) : une nouvelle version ne le met pas à jour.
- Le tag `v1.1.0`, une fois créé, est irréversible (ruleset `tags-release`).

### Docker Compose durci

`compose.yaml` : image épinglée par version **et** digest (`:1.0.0@sha256:37fbe29f…`, jamais `latest`), `user: "10001:10001"`, `read_only: true` avec `tmpfs: /tmp` (la base SQLite y est écrite), `cap_drop: [ALL]`, `no-new-privileges`, healthcheck Python. Vérifié avec `docker compose up -d` : `healthy`, `/health` → version `1.0.0`, `id` → `uid=10001`, `docker inspect` → `readonly=true capdrop=[ALL]`, et `touch /app/x` → `Read-only file system`.

Remarques : le digest ci-dessus est celui de l'index OCI (build-push-action v6 y ajoute une attestation de provenance), pas celui du manifeste `linux/amd64`. Le package était lisible sans authentification : je n'ai donc pas eu à changer sa visibilité ; le jeton `gh` n'ayant pas le scope `read:packages`, je n'ai pas consulté la page Packages et j'ai vérifié via le registre.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
