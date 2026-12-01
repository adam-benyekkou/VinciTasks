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

Workflow `.github/workflows/ci.yml` (PR #4, branche `ci/tp1-premier-pipeline`), première exécution, sans cache :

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

### TP 2A : image Docker (branche `feat/tp2-conteneurisation`)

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

**Tag `latest` non voulu.** Par défaut (`flavor: latest=auto`), `metadata-action` ajoute le tag `latest` dès qu'un tag semver est produit : les runs de `v1.0.0` et `v1.1.0` l'ont publié (`latest` pointait sur le digest de `1.1.0`). Or un `latest` est mobile et contredit l'épinglage par version et digest. Correctif : `flavor: latest=false` dans `cd.yml`. Il empêche les prochains `latest` ; celui déjà publié doit être supprimé à la main (Packages › vincitasks › version `latest`), le jeton `gh` n'ayant pas le droit de supprimer un package.

**Image `1.1.0` disparue du registre.** Après le correctif `latest=false`, le registre ne contenait plus `1.1.0`, `sha-9746f84` ni `latest` : ces trois tags partageaient le même digest, donc la même version de package, et la suppression de `latest` dans l'interface GHCR (hypothèse, non confirmée) les a emportés ensemble. Le tag git `v1.1.0` existe toujours (le ruleset l'interdit de le supprimer) mais n'a plus d'image. La version suivante, `v1.1.1`, a été publiée par le workflow à la suite d'un vrai correctif (`fix:` : la concurrence de la CI n'annule plus les runs sur `main`). Les digests `930b1dea…` des journaux de l'annexe correspondent à l'image `1.1.0` supprimée depuis.

**Limites.**
- Le type de commit fait foi : un `fix:` mal nommé `chore:` ne produit pas de version. En fusion par *squash*, c'est le titre de la PR qui compte, il doit donc respecter les Conventional Commits.
- Les types ne sont reconnus qu'en minuscules, et `revert:` ne crée pas de version.
- Le tag est annoté mais non signé, car il est créé par le bot.
- `compose.yaml` reste épinglé manuellement (tag et digest) : une nouvelle version ne le met pas à jour.
- Le tag `v1.1.0`, une fois créé, est irréversible (ruleset `tags-release`).

### TP 2B : environnements et déploiement continu

**Environnements.** Deux environnements GitHub, chacun limité aux déploiements depuis `main` et depuis un tag `v*` (`custom_branch_policies`) :

| Environnement | Règles de protection |
|---|---|
| `recette` | aucune approbation |
| `production` | un relecteur requis : `adam-benyekkou` (seul membre) ; auto-revue autorisée car travail en solo (`prevent_self_review: false`) |

En binôme, le relecteur serait le binôme et `prevent_self_review` serait activé : l'auteur du run ne pourrait pas approuver son propre déploiement. Les environnements ont été créés par l'API (`PUT /repos/…/environments/{nom}`, puis `POST …/deployment-branch-policies` pour `main` et `v*`) : ce sont des réglages du dépôt, pas des fichiers versionnés.

**Scripts.** `.gitattributes` force `*.sh text eol=lf`, sinon un poste Windows commite des scripts en CRLF et `bash` échoue sur le runner. `scripts/deploy.sh` supprime l'ancien conteneur `vincitasks-<env>` puis lance l'image sur le port 8000 ; `scripts/smoke-test.sh` interroge `/health` pendant 40 s et compare la version renvoyée à la version attendue. Les jobs les appellent par `bash scripts/…` : le bit exécutable n'est pas conservé par Git sous Windows.

**Jobs de déploiement.**

1. Le job `image` expose deux sorties : `version` (`steps.meta.outputs.version`) et `digest` (`steps.build.outputs.digest`, référence immuable `ghcr.io/adam-benyekkou/vincitasks@sha256:…`).
2. `deploy-recette` (`needs: image`, `environment: recette`, `packages: read`) se connecte à GHCR, déploie l'image **par digest** et lance le test de fumée.
3. `deploy-production` (`needs: [image, deploy-recette]`, `environment: production`) fait de même, puis écrit dans `$GITHUB_STEP_SUMMARY` un tableau image, version, commit et auteur.

Le digest est utilisé à la place du tag parce qu'un tag est une étiquette mobile alors que le digest est l'empreinte du contenu : le déploiement porte sur exactement l'image testée en recette.

**Déroulé réel (PR #23, fusion `89495f0`).** Le run `CD` #13 (`46658304863`) enchaîne les quatre jobs :

| Job | Début (UTC) | Fin (UTC) | Durée |
|---|---|---|---|
| Version (tag semver) | 13:37:33 | 13:37:42 | 9 s |
| Image (ghcr.io) | 13:37:44 | 13:38:12 | 28 s |
| Déploiement recette | 13:38:18 | 13:38:31 | 13 s |
| Déploiement production | 13:38:33 (attente) | 13:40:35 | 1 min 47 s d'attente, 14 s d'exécution |

Le job production est resté en `waiting` de 13:38:33 à 13:40:20, puis a été approuvé manuellement dans l'interface (seul relecteur). Les deux tests de fumée sont verts. Image déployée : `ghcr.io/adam-benyekkou/vincitasks@sha256:0169d2373fb1c7ab2160b46a31b45cc69484b68a826c0faef573a79d65f0e7a7`, version `sha-89495f0`, commit `89495f080235c4202b93455641651adb66e6252d`, auteur `adam-benyekkou` — les quatre champs du résumé de production.

Le même chemin a été rejoué aux fusions des PR #24 et #25 (documentation). La capture `etape7-attente-approbation.png` provient du run #15 (PR #25) : le job production est resté en `waiting` de 14:03:53 à 14:04:09, avec l'écran « adam-benyekkou requested your review to deploy to production », puis a été approuvé et a terminé en 14 s.

Captures : `docs/captures/etape7-pipeline-valide.png` (les quatre jobs verts du run #13), `docs/captures/etape7-attente-approbation.png` (run #15, production en attente) et `docs/captures/etape7-approbation-production.png` (événement d'approbation). Les statuts datés sont dans l'annexe F.

**Limites.**
- La cible est un conteneur Docker sur le runner GitHub, détruit avec la machine : le mécanisme d'environnement et d'approbation est réel, pas la persistance de la production.
- En solo, l'auto-approbation est autorisée ; la séparation des rôles ne serait effective qu'en binôme avec `prevent_self_review`.
- `deploy-recette` et `deploy-production` utilisent chacun un runner vierge ; sur un runner auto-hébergé unique, les deux conteneurs se disputeraient le port 8000.

### Docker Compose durci

`compose.yaml` : image épinglée par version **et** digest (`:1.0.0@sha256:37fbe29f…`, jamais `latest`), `user: "10001:10001"`, `read_only: true` avec `tmpfs: /tmp` (la base SQLite y est écrite), `cap_drop: [ALL]`, `no-new-privileges`, healthcheck Python. Vérifié avec `docker compose up -d` : `healthy`, `/health` → version `1.0.0`, `id` → `uid=10001`, `docker inspect` → `readonly=true capdrop=[ALL]`, et `touch /app/x` → `Read-only file system`.

Remarques : le digest ci-dessus est celui de l'index OCI (build-push-action v6 y ajoute une attestation de provenance), pas celui du manifeste `linux/amd64`. Le package était lisible sans authentification : je n'ai donc pas eu à changer sa visibilité ; le jeton `gh` n'ayant pas le scope `read:packages`, je n'ai pas consulté la page Packages et j'ai vérifié via le registre.

### TP 2C : release versionnée et retour arrière

**Release automatique.** Dans `cd.yml`, le job `release` suit `[image, deploy-production]` et ne s'exécute que sur un tag (`if: startsWith(github.ref, 'refs/tags/v')`). Il a `contents: write` et lance `gh release create "$GITHUB_REF_NAME" --generate-notes --verify-tag` avec `GH_TOKEN`. Un `actions/checkout` précède l'appel : sans dépôt local, `gh` ne sait pas quel dépôt interroger.

**Pourquoi v1.1.0 est une version mineure.** Le seul changement livrable entre `v1.0.0` et `v1.1.0` est `feat: ajouter un compose durci` (PR #14) : un ajout rétrocompatible, sans rupture de contrat, donc une mineure. Le champ priorité (PR #2) est bien présent dans le code de `v1.1.0` ; il a été fusionné avant `v1.0.0`, donc il n'apparaît pas dans les notes générées entre `v1.0.0` et `v1.1.0`. Aucun `feat!` ni `BREAKING CHANGE` ne justifie une majeure.

**Release publiée.** `v1.1.0` : <https://github.com/adam-benyekkou/VinciTasks/releases/tag/v1.1.0>, publiée le 2026-12-01T14:59:26Z, notes générées depuis `v1.0.0` (6 PR, comparaison `v1.0.0...v1.1.0`). Capture : `docs/captures/etape8-release-v1.1.0.png`.

**Limite du tag automatique.** Le job `version` pousse le tag avec `GITHUB_TOKEN` ; GitHub ne déclenche pas un nouveau workflow pour un événement créé par ce jeton. Le job `release` ne tourne donc pas dans le même run. Il fonctionne pour un tag poussé manuellement (déclencheur `tags: v*.*.*`). Le tag `v1.1.0` étant antérieur au job et le ruleset interdisant de le recréer, la release a été créée à la main avec la même commande `gh release create v1.1.0 --generate-notes --verify-tag`.

**Workflow de retour arrière.** `.github/workflows/rollback.yml` : `workflow_dispatch` avec l'entrée `version` obligatoire, job dans l'environnement `production` (donc approbation), permissions `contents: read` et `packages: read`. Il se connecte à GHCR, vérifie l'existence de l'image avec `docker manifest inspect` (échec explicite « Image introuvable »), déploie `ghcr.io/adam-benyekkou/vincitasks:<version>` avec `scripts/deploy.sh production`, puis lance `scripts/smoke-test.sh <version>`. L'image est tirée par tag, pas par digest, car l'opérateur choisit une version ; le test de fumée vérifie que la version restaurée répond bien.

**Exercice d'incident (1.1.0 défectueuse → 1.0.0).**

| Étape | Heure UTC | Delta depuis la décision |
|---|---|---|
| Décision | 14:59:40 | — |
| Dispatch du workflow | 14:59:42 | +2 s |
| Déploiement en attente d'approbation | 14:59:45 | +5 s |
| Approbation | 15:00:01 | +21 s |
| Démarrage du job | 15:00:04 | +24 s |
| Test de fumée lancé | 15:00:35 | +55 s |
| Test de fumée réussi | 15:00:37 | **+57 s** |
| Fin du job | 15:00:42 | +62 s |

Temps de restauration mesuré : **57 secondes** entre la décision et le test de fumée réussi (62 s jusqu'à la fin du job). Détail : 21 s d'attente d'approbation, 11 s de vérification de l'image, 16 s de tirage/déploiement, 2 s de test de fumée, le reste en préparation du runner. Capture : `docs/captures/etape10-rollback.png` (approbation et job vert).

**Deux idées pour réduire le temps.**
1. Supprimer l'attente d'approbation pour le rollback : environnement dédié sans relecteur, ou approbation automatique de secours (break-glass) avec alerte. Gain mesuré : ~21 s.
2. Garder les images chaudes : runner auto-hébergé avec les deux dernières versions pré-tirées, ou cache de registre. Gain : les ~16 s de tirage ; un `docker pull` direct, à la place de `docker manifest inspect`, supprime aussi les ~11 s de vérification séparée.

**Limites.**
- Le job `release` ne se déclenche pas pour les tags créés par `GITHUB_TOKEN` ; c'est une limite du déclenchement GitHub, pas du job.
- La release `v1.1.0` a été créée manuellement pour cette raison ; l'auteur est `adam-benyekkou`, pas `github-actions[bot]`.
- L'image `1.1.0` est absente de GHCR (voir plus haut) ; le rollback a été exercé vers `1.0.0`, qui existe.
- Le rollback déploie par tag : si le tag était repointé, il ne désignerait plus la même image. Les tags `v*` sont protégés par le ruleset, ce qui couvre ce risque.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline

## Convention de nommage des branches

Les branches suivent `<type>/tp<N>-<sujet>` : le type (`feat`, `fix`, `ci`, `chore`, `docs`) reste en préfixe, comme pour les commits, et `tp1` ou `tp2` indique le TP concerné. Elles ont été renommées après coup, en local et à distance (chaque SHA vérifié avant de supprimer l'ancien nom distant). Les PR déjà fusionnées gardent l'ancien nom de branche dans leur historique GitHub.

| TP | Branches |
|---|---|
| TP 1 (Jour 1, dont les bonus) | `chore/tp1-regles-contribution`, `feat/tp1-priorite-taches`, `docs/tp1-rapport-jour1`, `ci/tp1-premier-pipeline`, `ci/tp1-industrialiser`, `docs/tp1-rapport-1c`, `chore/tp1-commits-signes-precommit`, `docs/tp1-rapport-bonus` |
| TP 2 (Jour 2) | `feat/tp2-conteneurisation`, `ci/tp2-publication-image`, `docs/tp2-rapport-publication`, `feat/tp2-compose`, `ci/tp2-actions-sha`, `fix/tp2-dockerfile-sans-syntax`, `ci/tp2-runner-version-fixe`, `ci/tp2-versionnement-auto`, `docs/tp2-versionnement-auto`, `ci/tp2-deploiement`, `docs/tp2-rapport-deploiement`, `docs/tp2-capture-attente`, `docs/tp2-capture-review`, `ci/tp2-release-rollback`, `docs/tp2-rapport-2c` |

## Annexe : journaux de preuve

Sorties réelles des commandes, rejouées le 2026-12-01. Les identifiants de runs et de PR renvoient à GitHub.

### A. Jour 1 : contrôle des changements

#### Push direct sur main refusé (étape 4)

```text
$ echo test >> README.md && git commit -qam "test: push direct interdit"; git push; rc=$?; git reset -q --hard origin/main; exit $rc
ruff.................................................(no files to check)Skipped
remote: error: GH013: Repository rule violations found for refs/heads/main.        
remote: Review all repository rules at https://github.com/adam-benyekkou/VinciTasks/rules?ref=refs%2Fheads%2Fmain        
remote: 
remote: - Changes must be made through a pull request.        
remote: 
remote: - 3 of 3 required status checks are expected.        
remote: 
To https://github.com/adam-benyekkou/VinciTasks.git
 ! [remote rejected] main -> main (push declined due to repository rule violations)
error: failed to push some refs to 'https://github.com/adam-benyekkou/VinciTasks.git'
[exit 1]
```

#### Règles qui s'appliquent réellement à main

```text
$ gh api repos/adam-benyekkou/VinciTasks/rules/branches/main --jq '.[].type'
deletion
non_fast_forward
pull_request
required_status_checks
required_signatures
[exit 0]
```

#### Détail des status checks exigés

```text
$ gh api repos/adam-benyekkou/VinciTasks/rules/branches/main --jq '.[]|select(.type=="required_status_checks")|.parameters|{strict:.strict_required_status_checks_policy, checks:[.required_status_checks[].context]}'
{"checks":["Lint (ruff)","Test (Python 3.11)","Test (Python 3.12)"],"strict":true}
[exit 0]
```

#### PR #6 (test cassé) : checks et fusion bloquée

```text
$ gh pr checks 6 | grep -v hint | cut -f1,2,3; gh pr view 6 --json state,mergeStateStatus --jq '"state=" + .state + " mergeStateStatus=" + .mergeStateStatus'
Test (Python 3.11)	fail	10s
Test (Python 3.12)	fail	12s
Lint (ruff)	pass	8s
state=CLOSED mergeStateStatus=BLOCKED
[exit 0]
```

#### Commit signé : vérification locale et côté GitHub

```text
$ git log --show-signature -1 6ca0e7a --format='%h %s' | grep -E 'Good|^[0-9a-f]{7} '; gh api repos/adam-benyekkou/VinciTasks/commits/6ca0e7a --jq '"6ca0e7a verified=\(.commit.verification.verified) reason=\(.commit.verification.reason)"'
Good "git" signature for cavy.protocol.dev@proton.me with ED25519 key SHA256:cHQMtnG7m01ZL8FgwUOkjQ4UQJl+O8BIPoARQiWu7e4
6ca0e7a chore: ajouter un hook pre-commit ruff
6ca0e7a verified=true reason=valid
[exit 0]
```

#### Commit non signé (PR #9, fermée) : refusé par required_signatures

```text
$ gh api repos/adam-benyekkou/VinciTasks/commits/44cded4 --jq '"44cded4 verified=\(.commit.verification.verified) reason=\(.commit.verification.reason)"'
44cded4 verified=false reason=unsigned
[exit 0]
```

#### Tests et lint en local

```text
$ .venv/bin/python -m pytest -q; .venv/bin/ruff check .
.........                                                                [100%]
9 passed in 0.10s
All checks passed!
[exit 0]
```

### B. Jour 1 : pipeline CI

#### Durée de pip install : sans cache (TP 1B), puis cache vide, puis cache restauré (TP 1C)

```text
$ echo 'TP 1B, run 46432410487 (sans cache) :'; gh run view 46432410487 --json jobs --jq '.jobs[].steps[]|select(.name|test("pip install"))|"  "+.name+" "+.startedAt[11:19]+" -> "+.completedAt[11:19]'; for a in 1 2 3; do echo "TP 1C, run 46440589835, passage $a :"; gh run view 46440589835 --attempt $a --json jobs --jq '.jobs[]|select(.name|test("Test"))|.name+" : "+(.steps[]|select(.name|test("pip install"))|.startedAt[11:19]+" -> "+.completedAt[11:19])'; done
TP 1B, run 46432410487 (sans cache) :
  Run pip install -r requirements-dev.txt 13:50:08 -> 13:50:15
TP 1C, run 46440589835, passage 1 :
Test (Python 3.12) : 14:35:38 -> 14:35:42
Test (Python 3.11) : 14:35:32 -> 14:35:36
TP 1C, run 46440589835, passage 2 :
Test (Python 3.12) : 14:36:19 -> 14:36:22
Test (Python 3.11) : 14:36:18 -> 14:36:21
TP 1C, run 46440589835, passage 3 :
Test (Python 3.12) : 14:36:58 -> 14:37:02
Test (Python 3.11) : 14:36:57 -> 14:36:59
[exit 0]
```

#### Cache restauré (log setup-python, passage 2)

```text
$ gh run view 46440589835 --attempt 2 --log | grep -E 'Cache (hit|restored)' | head -2 | cut -f3-
2026-11-30T14:36:06.5465989Z Cache hit for: setup-python-Linux-x64-26.04-Ubuntu-python-3.12.16-pip-6a44610c05e8df4232ed888919cfe60c3a34f9f5081abf1243ed67ba85647c53
2026-11-30T14:36:06.8119671Z Cache restored successfully
[exit 0]
```

#### Test volontairement cassé (PR #4) : cause de l'échec

```text
$ gh run view 46432601678 --log-failed | grep -E 'AssertionError|FAILED|exit code' | cut -f3-
2026-11-30T13:51:22.8580269Z E       AssertionError: assert 'ok' == 'ko'
2026-11-30T13:51:22.8582646Z tests/test_tasks.py:4: AssertionError
2026-11-30T13:51:22.8585342Z FAILED tests/test_tasks.py::test_health - AssertionError: assert 'ok' == 'ko'
2026-11-30T13:51:22.8960098Z ##[error]Process completed with exit code 1.
[exit 0]
```

### C. Jour 2 : image, publication, compose

#### Tailles des images (slim multi-stage contre image complète)

```text
$ docker images --format 'table {{.Repository}}:{{.Tag}}\t{{.Size}}' | grep -E 'REPOSITORY|^vincitasks'
REPOSITORY:TAG                                       SIZE
vincitasks:full                                      1.62GB
vincitasks:local                                     194MB
[exit 0]
```

#### Image publiée : mêmes digests pour 1.1.0 et le tag sha

```text
$ for t in 1.1.0 sha-9746f84; do echo -n "$t  "; docker buildx imagetools inspect ghcr.io/adam-benyekkou/vincitasks:$t | grep -m1 Digest; done
1.1.0  Digest:    sha256:930b1dea41375b73312697cc1ddb12e2014dd00b3770d329a64337e7cc8e709e
sha-9746f84  Digest:    sha256:930b1dea41375b73312697cc1ddb12e2014dd00b3770d329a64337e7cc8e709e
[exit 0]
```

#### Image publiée : exécution (version, utilisateur non root)

```text
$ docker rm -f vlog >/dev/null 2>&1; docker run -d --name vlog -p 8003:8000 ghcr.io/adam-benyekkou/vincitasks:1.1.0 >/dev/null; for i in $(seq 1 20); do curl -sf localhost:8003/health && break; sleep 1; done; echo; docker exec vlog id; docker rm -f vlog >/dev/null
{"status":"ok","version":"1.1.0"}

uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)
[exit 0]
```

#### Compose durci : état, utilisateur, lecture seule

```text
$ docker compose up -d 2>&1 | tail -1; for i in $(seq 1 20); do curl -sf localhost:8000/health && break; sleep 1; done; echo; docker compose exec vincitasks id; docker inspect vincitasks --format 'image={{.Config.Image}}{{println}}user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} capdrop={{.HostConfig.CapDrop}} secopt={{.HostConfig.SecurityOpt}}'; docker compose exec vincitasks sh -c 'touch /app/x'; docker compose down 2>&1 | tail -1
 Container vincitasks Started 
{"status":"ok","version":"1.0.0"}

uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)
image=ghcr.io/adam-benyekkou/vincitasks:1.0.0@sha256:37fbe29f7e4be253570fb97f16c93516d1043511712ef667f8247ff1033a5013
user=10001:10001 readonly=true capdrop=[ALL] secopt=[no-new-privileges:true]
touch: cannot touch '/app/x': Read-only file system
 Network vincitasks_default Removed 
[exit 0]
```

### D. Jour 2 : versionnement automatique et protection des tags

#### Test du calcul de version (10 cas, dépôt jetable)

```text
$ bash .github/scripts/test-next-version.sh
ok   HEAD tague v1.0.0 -> 'v1.0.0'
ok   docs/ci/chore seulement -> ''
ok   fix -> 'v1.0.1'
ok   fix + perf -> 'v1.0.1'
ok   feat + fix -> 'v1.1.0'
ok   BREAKING CHANGE dans le corps -> 'v2.0.0'
ok   HEAD deja tague -> 'v2.0.0'
ok   fix apres v2.0.0 -> 'v2.0.1'
ok   feat! apres v2.0.0 -> 'v3.0.0'
ok   sujet de merge ignore -> 'v3.0.0'
[exit 0]
```

#### Version calculée sur le dépôt réel (HEAD non tagué : aucun changement livrable depuis v1.1.0)

```text
$ bash .github/scripts/next-version.sh; echo "(sortie vide = aucun tag)"; git tag -l 'v*' | sort -V
(sortie vide = aucun tag)
v1.0.0
v1.1.0
[exit 0]
```

#### CD, fusion de la PR #18 : le job version crée v1.1.0

```text
$ gh run view 46631658188 --log | grep -E 'Version \(tag semver\)' | grep -E 'new tag|Tag v1' | grep -v 'echo ' | cut -f3-
2026-12-01T10:57:12.4831018Z  * [new tag]         v1.0.0                 -> v1.0.0
2026-12-01T10:57:14.8603493Z  * [new tag]         v1.1.0 -> v1.1.0
2026-12-01T10:57:14.8635522Z Tag v1.1.0 créé.
[exit 0]
```

La ligne `* [new tag] v1.0.0` est le `checkout` qui récupère l'historique et les tags existants (`fetch-depth: 0`). La création est la ligne `v1.1.0 -> v1.1.0` suivie de `Tag v1.1.0 créé.`.

#### CD, fusion de la PR #19 (docs seulement) : aucun tag créé

```text
$ gh run view 46632753724 --log | grep -E 'Version \(tag semver\)' | grep 'Aucun changement' | grep -v 'echo ' | cut -f3-
2026-12-01T11:03:56.5747483Z Aucun changement livrable (feat, fix, perf) : pas de nouveau tag.
[exit 0]
```

#### Tags protégés : suppression de v1.0.0 refusée

```text
$ git push origin :refs/tags/v1.0.0
remote: error: GH013: Repository rule violations found for refs/tags/v1.0.0.        
remote: Review all repository rules at https://github.com/adam-benyekkou/VinciTasks/rules?ref=refs%2Ftags%2Fv1.0.0        
remote: 
remote: - Cannot delete this tag        
remote: 
To https://github.com/adam-benyekkou/VinciTasks.git
 ! [remote rejected] v1.0.0 (push declined due to repository rule violations)
error: failed to push some refs to 'https://github.com/adam-benyekkou/VinciTasks.git'
[exit 1]
```

#### Tags protégés : v1.0.0 toujours en place

```text
$ git ls-remote --tags origin 'refs/tags/v1.0.0*' | cut -c1-7,41-
15ee493	refs/tags/v1.0.0
175dad9	refs/tags/v1.0.0^{}
[exit 0]
```

#### Actions épinglées par SHA (aucune référence @vN restante)

```text
$ grep -h 'uses:' .github/workflows/*.yml | sed -E 's/^ *(- )?//; s/^uses: //' | sort -u | cut -c1-110; echo "restantes en @vN : $(grep -hE 'uses: .*@v[0-9]+ *$' .github/workflows/*.yml | wc -l)"
actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5
actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
docker/build-push-action@10e90e3645eae34f1e60eeb005ba3a3d33f178e8 # v6
docker/login-action@c94ce9fb468520275223c153574b00df6fe4bcc9 # v3
docker/metadata-action@c299e40c65443455700f0fdfc63efafe5b349051 # v5
docker/setup-buildx-action@8d2750c68a42422c14e847fe6c8ac0403b4cbd6f # v3
restantes en @vN : 0
[exit 0]
```

### E. Branches (convention type/tpN-nom)

#### Branches distantes

```text
$ git ls-remote --heads origin | awk '{print substr($1,1,7), $2}' | sed 's#refs/heads/##'
d0c103c chore/tp1-commits-signes-precommit
59adfd2 chore/tp1-regles-contribution
0779aa6 ci/tp1-industrialiser
075d2a9 ci/tp1-premier-pipeline
0bd13e1 ci/tp2-actions-sha
53bbebe ci/tp2-publication-image
f9706c4 ci/tp2-runner-version-fixe
8a7c599 ci/tp2-sans-latest
2f34707 ci/tp2-versionnement-auto
53f1c0a docs/tp1-rapport-1c
d4b5c47 docs/tp1-rapport-bonus
0293484 docs/tp1-rapport-jour1
d75125a docs/tp2-capture-attente
8970c40 docs/tp2-rapport-publication
4e9281b docs/tp2-versionnement-auto
4c17ba4 feat/tp1-priorite-taches
86275fd feat/tp2-compose
0cf5736 feat/tp2-conteneurisation
7768c55 fix/tp2-concurrency-pr-seulement
1653b61 fix/tp2-dockerfile-sans-syntax
be0dce3 main
[exit 0]
```

#### PR du dépôt

```text
$ gh pr list --state all --limit 30 --json number,state,title --jq '.[]|[.number,.state,.title]|@tsv' | sort -n
1	MERGED	chore: ajouter CODEOWNERS et modèle de pull request
2	MERGED	feat: ajouter le champ priorite aux taches
3	MERGED	docs: documenter le jour 1 dans le rapport
4	MERGED	ci: ajouter le premier pipeline d'integration continue
5	MERGED	ci: industrialiser le pipeline (lint, matrice, cache, concurrency)
6	CLOSED	test: PR volontairement cassee (ne pas fusionner)
7	MERGED	docs: documenter le TP 1C dans le rapport
8	MERGED	chore: hook pre-commit ruff et commits signes
9	CLOSED	test: commit non signe (ne pas fusionner)
10	MERGED	docs: documenter les bonus signature et pre-commit
11	MERGED	feat: conteneuriser l'application avec un Dockerfile multi-stage
12	MERGED	ci: publier l'image sur ghcr.io depuis le pipeline CD
13	MERGED	docs: documenter la publication de l'image et la version 1.0.0
14	MERGED	feat: ajouter un compose durci pour l'image publiee
15	MERGED	ci: epingler les actions par SHA
16	MERGED	fix: retirer la directive syntax du Dockerfile
17	MERGED	ci: fixer la version des runners sur ubuntu-24.04
18	MERGED	ci: creer automatiquement le tag semver depuis les Conventional Commits
19	MERGED	docs: documenter le versionnement automatique dans le README et le rapport
20	MERGED	docs: ajouter les journaux de preuve et la convention de branches au rapport
21	MERGED	ci: ne plus publier le tag latest
22	MERGED	fix: n'annuler que les runs de PR dans la concurrence de la CI
23	MERGED	ci: deployer en recette puis en production apres approbation
24	MERGED	docs: documenter les environnements et le deploiement continu
25	OPEN	docs: ajouter la capture de l'attente d'approbation
[exit 0]
```

### F. Jour 2 : environnements et déploiement continu

#### Environnements et branches autorisées

```text
$ for e in recette production; do gh api repos/adam-benyekkou/VinciTasks/environments/$e --jq '[.name, ([.protection_rules[].type]|join(",")), ([.protection_rules[].reviewers[]?.reviewer.login]|join(","))]|@tsv'; done
recette	branch_policy	
production	required_reviewers,branch_policy	adam-benyekkou
```

```text
$ for e in recette production; do echo "$e: $(gh api repos/adam-benyekkou/VinciTasks/environments/$e/deployment-branch-policies --jq '[.branch_policies[]|.type+":"+.name]|join(", ")')"; done
recette: branch:main, tag:v*
production: branch:main, tag:v*
```

#### Attente puis approbation de la production (statuts du déploiement 8197181680)

```text
$ gh api repos/adam-benyekkou/VinciTasks/deployments/8197181680/statuses --jq '.[]|[.state,.created_at]|@tsv' | tac
waiting	2026-12-01T13:38:33Z
waiting	2026-12-01T13:38:33Z
queued	2026-12-01T13:40:20Z
queued	2026-12-01T13:40:20Z
in_progress	2026-12-01T13:40:22Z
success	2026-12-01T13:40:36Z
```

#### Jobs du run CD

```text
$ gh run view 46658304863 --json jobs --jq '.jobs[]|[.name,.startedAt,.completedAt,.conclusion]|@tsv'
Version (tag semver)	2026-12-01T13:37:33Z	2026-12-01T13:37:42Z	success
Image (ghcr.io)	2026-12-01T13:37:44Z	2026-12-01T13:38:12Z	success
Déploiement recette	2026-12-01T13:38:18Z	2026-12-01T13:38:31Z	success
Déploiement production	2026-12-01T13:40:21Z	2026-12-01T13:40:35Z	success
```

#### Valeurs déployées (environnement du job production)

```text
$ gh run view 46658304863 --job 142681292400 --log | grep -E '   (VERSION|DIGEST|COMMIT|AUTHOR):' | head -4
  VERSION: sha-89495f0
  DIGEST: sha256:0169d2373fb1c7ab2160b46a31b45cc69484b68a826c0faef573a79d65f0e7a7
  COMMIT: 89495f080235c4202b93455641651adb66e6252d
  AUTHOR: adam-benyekkou
```

#### Run CD #14 (PR #24) : attente puis approbation

```text
$ gh api repos/adam-benyekkou/VinciTasks/deployments/8197666985/statuses --jq '.[]|[.state,.created_at]|@tsv' | tac
waiting	2026-12-01T13:57:53Z
waiting	2026-12-01T13:57:53Z
queued	2026-12-01T13:58:25Z
queued	2026-12-01T13:58:25Z
in_progress	2026-12-01T13:58:27Z
success	2026-12-01T13:58:43Z
```

#### Run CD #15 (PR #25) : attente puis approbation

```text
$ gh api repos/adam-benyekkou/VinciTasks/deployments/8197820395/statuses --jq '.[]|[.state,.created_at]|@tsv' | tac
waiting	2026-12-01T14:03:53Z
queued	2026-12-01T14:04:09Z
queued	2026-12-01T14:04:10Z
in_progress	2026-12-01T14:04:11Z
success	2026-12-01T14:04:23Z
```

### G. Jour 2 : release et retour arrière

#### Release v1.1.0

```text
$ gh release view v1.1.0 --json tagName,publishedAt,author,url --jq '{tagName,publishedAt,author:.author.login,url}'
{"tagName":"v1.1.0","publishedAt":"2026-12-01T14:59:26Z","author":"adam-benyekkou","url":"https://github.com/adam-benyekkou/VinciTasks/releases/tag/v1.1.0"}
```

#### Rollback 1.0.0 : statuts du déploiement 8199301497

```text
$ gh api repos/adam-benyekkou/VinciTasks/deployments/8199301497/statuses --jq '.[]|[.state,.created_at]|@tsv' | tac
waiting	2026-12-01T14:59:45Z
waiting	2026-12-01T14:59:45Z
queued	2026-12-01T15:00:01Z
queued	2026-12-01T15:00:01Z
in_progress	2026-12-01T15:00:04Z
success	2026-12-01T15:00:42Z
```

#### Rollback 1.0.0 : étapes du job

```text
$ gh api repos/adam-benyekkou/VinciTasks/actions/runs/46673789169/jobs --jq '.jobs[0].steps[]|select(.name|test("Vérifier|Déployer|fumée"))|[.name,.started_at,.completed_at]|@tsv'
Vérifier la présence de l'image	2026-12-01T15:00:08Z	2026-12-01T15:00:19Z
Déployer la version demandée	2026-12-01T15:00:19Z	2026-12-01T15:00:35Z
Test de fumée	2026-12-01T15:00:35Z	2026-12-01T15:00:37Z
```
