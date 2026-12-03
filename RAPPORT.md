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

- **Actions épinglées par SHA** (`ci.yml`, `cd.yml`, `release-please.yml`) : les actions utilisées sont référencées par leur commit complet, avec la version en commentaire (`@11d5960a… # v4`). Risque couvert : un tag comme `@v4` est mobile ; si le dépôt de l'action est compromis, un `v4` repointé exécuterait du code malveillant dans notre pipeline, avec accès à `GITHUB_TOKEN`. Un SHA est immuable. Contrepartie : les mises à jour deviennent manuelles (Dependabot pourrait les proposer).
- **Ruleset `tags-release`** (cible `refs/tags/v*`) : règles `deletion`, `update` et `non_fast_forward`, sans acteur de contournement. Risque couvert : un tag de version qui serait supprimé ou repointé vers un autre commit, alors que l'image `1.0.0` et le digest du rapport en dépendent. La création de nouveaux tags reste libre. Preuve : `git push origin :refs/tags/v1.0.0` et `git push --force origin HEAD:refs/tags/v1.0.0` sont refusés (`push declined due to repository rule violations`, exit 1), et `v1.0.0` pointe toujours sur `175dad9`.

- **Runners à version fixe** : `runs-on: ubuntu-24.04` dans `ci.yml` et `cd.yml` au lieu de `ubuntu-latest`. Risque couvert : `latest` est un label mobile que GitHub repointe vers une nouvelle version d'Ubuntu sans changement dans le dépôt (il désignait déjà Ubuntu 26.04), ce qui peut casser un build qui passait. Contrepartie : la montée de version devient un changement explicite.

- **Versionnement automatique** : remplacé par release-please, qui ouvre une PR de release et crée le tag à sa fusion (voir la section suivante).

Limite : les images de base du `Dockerfile` (`python:3.12-slim`) restent référencées par tag, pas par digest (levé au TP 3C).

### Versionnement par release-please (bonus)

**Pourquoi le script maison a été retiré.** Le premier mécanisme (`.github/scripts/next-version.sh` + job `version`) taguait immédiatement à chaque fusion livrable. release-please, lui, ouvre une PR de release et ne tague qu'à sa fusion. Garder les deux aurait produit deux tags concurrents pour le même commit, ou un tag avant la PR. Le job `version`, les scripts `next-version.sh`/`test-next-version.sh` et le job `release` (qui créait la GitHub Release) ont donc été supprimés. L'historique de l'ancien mécanisme reste dans l'annexe D.

**Fonctionnement.** `.github/workflows/release-please.yml` s'exécute à chaque push sur `main` avec l'action `googleapis/release-please-action` (épinglée par SHA) et la configuration `release-please-config.json` / `.release-please-manifest.json` (version courante `1.1.1`). L'action :

1. lit les Conventional Commits depuis le dernier tag ;
2. ouvre ou met à jour une PR `chore(main): release X.Y.Z` qui ajoute `CHANGELOG.md` et `version.txt` ;
3. à la fusion de cette PR, crée le tag `vX.Y.Z` et la GitHub Release.

| Commits depuis le dernier tag | Résultat | Exemple |
|---|---|---|
| `type!:` ou `BREAKING CHANGE` dans le corps | version majeure | `1.4.2` → `2.0.0` |
| au moins un `feat:` | version mineure | `1.0.0` → `1.1.0` |
| au moins un `fix:` ou `perf:` | patch | `1.1.0` → `1.1.1` |
| uniquement `docs`, `ci`, `chore`, `test`, `refactor` | aucune PR de release | |

**Conséquence sur `cd.yml`.** Le job `version` a disparu. Le job `image` ne tague l'image `X.Y.Z` que lorsqu'il est déclenché par un tag (`type=semver,value=${{ github.ref_name }}`, activé par `startsWith(github.ref, 'refs/tags/v')`). Une fusion sur `main` publie `sha-<commit>` ; le tag publié par release-please déclenche un second run CD qui publie l'image `X.Y.Z` et la déploie. `APP_VERSION` reçoit `X.Y.Z` dans ce run.

**Token et checks.** GitHub ne déclenche pas de workflow pour un événement créé avec `GITHUB_TOKEN`. La PR de release ne lancerait donc pas la CI et resterait bloquée par les checks requis, et le tag ne déclencherait pas CD. Le workflow utilise `secrets.RELEASE_PLEASE_TOKEN` (PAT fine-grained, `Contents` + `Pull requests` en écriture) quand il existe, avec `GITHUB_TOKEN` en secours. Sans ce secret, il faut lancer la CI à la main sur la branche de release. C'est la limite à connaître avant de merger une PR de release.

**Vérification.** Au premier run après la migration (run `46683333034`, fusion `5f8839a`), l'action a analysé les commits et conclu `No user facing commits found since bf6767df… - skipping` : aucun `feat`/`fix` depuis `v1.1.1`, donc aucune PR de release. Le run est vert, la configuration est lue, et le manifeste correspond au dernier tag.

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

Ce run est antérieur à la migration release-please : le job `Version (tag semver)` n'existe plus dans `cd.yml`.

Le job production est resté en `waiting` de 13:38:33 à 13:40:20, puis a été approuvé manuellement dans l'interface (seul relecteur). Les deux tests de fumée sont verts. Image déployée : `ghcr.io/adam-benyekkou/vincitasks@sha256:0169d2373fb1c7ab2160b46a31b45cc69484b68a826c0faef573a79d65f0e7a7`, version `sha-89495f0`, commit `89495f080235c4202b93455641651adb66e6252d`, auteur `adam-benyekkou` — les quatre champs du résumé de production.

Le même chemin a été rejoué aux fusions des PR #24 et #25 (documentation). La capture `etape7-attente-approbation.png` provient du run #15 (PR #25) : le job production est resté en `waiting` de 14:03:53 à 14:04:09, avec l'écran « adam-benyekkou requested your review to deploy to production », puis a été approuvé et a terminé en 14 s.

Captures : les quatre jobs verts du run #13, le run #15 en attente d'approbation et l'événement d'approbation. Les statuts datés sont dans l'annexe F.

![Pipeline CD validé](docs/captures/etape7-pipeline-valide.png)

![Production en attente d'approbation](docs/captures/etape7-attente-approbation.png)

![Approbation de la production](docs/captures/etape7-approbation-production.png)

**Limites.**
- La cible est un conteneur Docker sur le runner GitHub, détruit avec la machine : le mécanisme d'environnement et d'approbation est réel, pas la persistance de la production.
- En solo, l'auto-approbation est autorisée ; la séparation des rôles ne serait effective qu'en binôme avec `prevent_self_review`.
- `deploy-recette` et `deploy-production` utilisent chacun un runner vierge ; sur un runner auto-hébergé unique, les deux conteneurs se disputeraient le port 8000.

### Docker Compose durci

`docker-compose.yml` : image épinglée par version **et** digest (`:1.0.0@sha256:37fbe29f…`, jamais `latest`), `user: "10001:10001"`, `read_only: true` avec `tmpfs: /tmp` (la base SQLite y est écrite), `cap_drop: [ALL]`, `no-new-privileges`, healthcheck Python. Vérifié avec `docker compose up -d` : `healthy`, `/health` → version `1.0.0`, `id` → `uid=10001`, `docker inspect` → `readonly=true capdrop=[ALL]`, et `touch /app/x` → `Read-only file system`.

Remarques : le digest ci-dessus est celui de l'index OCI (build-push-action v6 y ajoute une attestation de provenance), pas celui du manifeste `linux/amd64`. Le package était lisible sans authentification : je n'ai donc pas eu à changer sa visibilité ; le jeton `gh` n'ayant pas le scope `read:packages`, je n'ai pas consulté la page Packages et j'ai vérifié via le registre.

### TP 2C : release versionnée et retour arrière

**Release automatique.** L'étape 8 avait d'abord un job `release` dans `cd.yml` (`gh release create … --generate-notes --verify-tag`). Ce job a été retiré lors du bonus release-please : c'est désormais release-please qui calcule la version, crée le tag et la GitHub Release à la fusion de sa PR (voir « Versionnement par release-please »). L'ancienne release `v1.1.0` reste l'exemple de l'étape 8.

**Pourquoi v1.1.0 est une version mineure.** Le seul changement livrable entre `v1.0.0` et `v1.1.0` est `feat: ajouter un compose durci` (PR #14) : un ajout rétrocompatible, sans rupture de contrat, donc une mineure. Le champ priorité (PR #2) est bien présent dans le code de `v1.1.0` ; il a été fusionné avant `v1.0.0`, donc il n'apparaît pas dans les notes générées entre `v1.0.0` et `v1.1.0`. Aucun `feat!` ni `BREAKING CHANGE` ne justifie une majeure.

**Release publiée.** `v1.1.0` : <https://github.com/adam-benyekkou/VinciTasks/releases/tag/v1.1.0>, publiée le 2026-12-01T14:59:26Z, notes générées depuis `v1.0.0` (6 PR, comparaison `v1.0.0...v1.1.0`).

![Release v1.1.0](docs/captures/etape8-release-v1.1.0.png)

**Limite historique du tag automatique.** Le job `version` poussait le tag avec `GITHUB_TOKEN` ; GitHub ne déclenche pas de nouveau workflow pour un événement créé par ce jeton. C'est l'une des raisons de la migration vers release-please. Celle-ci calcule et crée le tag, mais sa PR de release a besoin de `RELEASE_PLEASE_TOKEN` pour déclencher la CI (voir plus haut). Le tag `v1.1.0` étant antérieur au job `release` et le ruleset interdisant de le recréer, cette release a été créée à la main avec `gh release create v1.1.0 --generate-notes --verify-tag`.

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

Temps de restauration mesuré : **57 secondes** entre la décision et le test de fumée réussi (62 s jusqu'à la fin du job). Détail : 21 s d'attente d'approbation, 11 s de vérification de l'image, 16 s de tirage/déploiement, 2 s de test de fumée, le reste en préparation du runner.

![Rollback 1.0.0 approuvé](docs/captures/etape10-rollback.png)

**Deux idées pour réduire le temps.**
1. Supprimer l'attente d'approbation pour le rollback : environnement dédié sans relecteur, ou approbation automatique de secours (break-glass) avec alerte. Gain mesuré : ~21 s.
2. Garder les images chaudes : runner auto-hébergé avec les deux dernières versions pré-tirées, ou cache de registre. Gain : les ~16 s de tirage ; un `docker pull` direct, à la place de `docker manifest inspect`, supprime aussi les ~11 s de vérification séparée.

**Limites.**
- La PR de release a besoin de `RELEASE_PLEASE_TOKEN` pour déclencher la CI ; sans ce PAT, les checks ne partent pas et la PR reste bloquée.
- La release `v1.1.0` a été créée manuellement pour cette raison ; l'auteur est `adam-benyekkou`, pas `github-actions[bot]`.
- L'image `1.1.0` est absente de GHCR (voir plus haut) ; le rollback a été exercé vers `1.0.0`, qui existe.
- Le rollback déploie par tag : si le tag était repointé, il ne désignerait plus la même image. Les tags `v*` sont protégés par le ruleset, ce qui couvre ce risque.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

### TP 3A : inventaire des secrets (étape 1)

`gitleaks git` (8.30.1) sur l'historique, avant ajout du `.gitleaksignore` : 2 résultats, exit 1. Les valeurs ne sont pas recopiées ici (R1).

| Fichier et ligne | Règle gitleaks | Vrai secret ou faux positif ? | Justification |
|---|---|---|---|
| `app/config.py:10` (commit `9e5a3f8`) | `generic-api-key` | Vrai secret | `STORAGE_SECRET_ACCESS_KEY` écrite en dur, entropie 5,13. Valeur fictive du TP, traitée comme exposée : dépôt public. |
| `RAPPORT.md:290` (commit `596d1b6`) | `generic-api-key` | Faux positif | Empreinte `SHA256:` d'une clé **publique** de signature SSH, dans la sortie de `git log --show-signature`. Elle n'authentifie personne. |

Deux valeurs du même fichier échappent à gitleaks et ont été trouvées à la lecture :

| Fichier et ligne | Nature | Pourquoi gitleaks ne la voit pas |
|---|---|---|
| `app/config.py:8` `SECRET_KEY` | Vrai secret (clé de signature Flask) | La valeur contient un mot de la liste d'exclusion de `generic-api-key`. |
| `app/config.py:9` `STORAGE_ACCESS_KEY_ID` | Identifiant de clé, sensible avec la ligne 10 | La valeur sort du format attendu par `aws-access-token`. `generic-api-key` exclut les noms en `key_id`, et la valeur est sous son seuil d'entropie. |

**bandit** (1.9.4, `bandit -r app wsgi.py`) : B105 sur `app/config.py:8` et `app/config.py:10`, aucune alerte sur la ligne 9.

Les deux outils ne trouvent pas la même chose :

| Ligne | gitleaks | bandit B105 |
|---|---|---|
| 8 `SECRET_KEY` | non | oui |
| 9 `STORAGE_ACCESS_KEY_ID` | non | non |
| 10 `STORAGE_SECRET_ACCESS_KEY` | oui | oui |
| `RAPPORT.md:290` | oui (faux positif) | non (hors périmètre) |

bandit analyse l'arbre syntaxique Python et déclenche B105 sur le **nom** de la variable (`password`, `secret`, `token`…) à qui on affecte une chaîne : il ne juge pas la valeur, ne lit que le Python et seulement la version courante. gitleaks cherche des **motifs** et de l'entropie dans tout fichier et dans tout l'historique. Aucun des deux ne suffit seul. GitHub Secret Scanning n'a levé aucune alerte sur ce dépôt (0 alerte via l'API).

Autres alertes bandit, hors secrets et non corrigées dans la partie A : B104 (`wsgi.py:6`), B608 injection SQL (`app/routes.py:76`), B506 `yaml.load` (`app/routes.py:84`), toutes de sévérité moyenne, donc bloquantes au sens de R4.

### TP 3A : procédure de remédiation (étape 2)

Hypothèse : les secrets sont réels. Délai maximal de révocation : 24 h (R1) ; le dépôt étant public, on agit immédiatement.

| Ordre | Action | Responsable | Preuve attendue |
|---|---|---|---|
| 1 | **Révoquer** : désactiver la paire de clés de stockage chez le fournisseur, invalider `SECRET_KEY` (les sessions signées tombent). Avant tout nettoyage du code. | Propriétaire du service | Horodatage de désactivation ; un appel avec l'ancienne clé est refusé. |
| 2 | Créer les nouveaux secrets, avec les droits minimaux (R7), dans le gestionnaire de secrets (secret d'environnement `production`), puis redéployer. | Équipe DevOps | Déploiement vert, test de fumée. |
| 3 | **Prévenir** : RSSI dès la découverte ; responsable de l'application ; propriétaire du compte de stockage ; DPO si des données personnelles ont pu être lues (notification CNIL sous 72 h). | Découvreur, puis RSSI | Ticket d'incident horodaté. |
| 4 | **Rechercher un usage frauduleux** depuis la date du premier commit exposé (2026-11-30) : journaux d'accès du stockage filtrés sur l'identifiant de clé (adresses IP, horaires, volumes, écritures et suppressions), création de comptes ou de clés, facturation anormale, journaux applicatifs (sessions forgées), journal d'audit GitHub, forks et clones. | DevOps et RSSI | Export des journaux conservé 90 jours au moins (R10) et conclusion écrite. |
| 5 | Retirer les valeurs du code, passer par des variables d'environnement. | Développeur, revue par une autre personne (R2) | PR et CI vertes. |
| 6 | Prévenir la récidive : gitleaks en pre-commit et en CI, Push Protection. | DevOps | Refus d'un faux jeton. |
| 7 | Clore : chronologie, cause, actions ; dérogation éventuelle validée par le RSSI (R8). | RSSI | Compte rendu. |

**Réécrire l'historique ?** Pas comme mesure de remédiation : la révocation seule neutralise le secret.

| Avantages | Risques et coûts | Ce que cela ne résout pas |
|---|---|---|
| La valeur disparaît des branches et des tags ; les scans complets redeviennent propres sans exception ; réduit la découverte par un nouvel arrivant. | `force-push` interdit sur `main` par le ruleset, tags `v*` immuables : il faudrait lever des protections ; tous les SHA changent (signatures, tags, releases, images `sha-…`, preuves de ce rapport) ; les clones doivent être refaits et peuvent réintroduire l'ancien historique. | Les copies déjà faites (clones, forks, robots), les caches et références de PR sur GitHub (purge à demander au support), les journaux et artefacts, et surtout la validité du secret. |

Décision : on ne réécrit pas ; on révoque et on consigne l'empreinte dans `.gitleaksignore`. Écart à signaler : R1 interdit tout secret dans l'historique. Le maintien de la valeur révoquée demande une dérogation du RSSI limitée à 30 jours (R8), à renouveler, ou une purge planifiée. **Cette dérogation n'est pas obtenue à ce jour.** La révocation datée dans `.gitleaksignore` est simulée : les clés sont fictives.

### TP 3A : externalisation des secrets (étape 3)

- `app/config.py` : `SECRET_KEY`, `STORAGE_ACCESS_KEY_ID` et `STORAGE_SECRET_ACCESS_KEY` sont lus par `os.environ.get(…, "")`.
- `scripts/deploy.sh` : `docker run … -e SECRET_KEY` (la valeur ne figure pas sur la ligne de commande).
- `cd.yml` (job `deploy-production`) et `rollback.yml` : `env: SECRET_KEY: ${{ secrets.SECRET_KEY }}` sur la seule étape de déploiement. Le rollback est inclus, sinon une version restaurée démarrerait sans clé.
- `deploy.sh` refuse un déploiement en production si `SECRET_KEY` est vide, avant de supprimer le conteneur en place.
- La recette ne reçoit pas de clé. Les clés de stockage ne sont pas transmises au conteneur : le code ne les utilise pas.
- Limite : l'application elle-même accepte une valeur vide au démarrage ; aucune route ne signe de session aujourd'hui.

Vérification locale : 9 tests réussis ; image construite et lancée par `deploy.sh` avec une valeur de test, `Config.SECRET_KEY` la reçoit et `/health` répond.

### TP 3A : gitleaks en CI et en pre-commit (étape 4)

**Le job échoue-t-il après le retrait des secrets ?** En lecture complète de l'historique, oui : retirer une valeur crée un nouveau commit mais ne modifie pas les anciens, et `gitleaks git` lit tous les commits (exit 1 avant `.gitleaksignore`, 0 après). En revanche, `gitleaks-action` ne lit sur `push` et `pull_request` que les commits de l'événement (`--log-opts=… base^..head`) : ces runs peuvent être verts alors que l'historique contient encore le secret. `security.yml` ajoute donc `schedule` et `workflow_dispatch`, qui analysent tout l'historique.

Autres limites de l'action v2.3.9 : sur une PR, la liste des commits n'est pas paginée (au-delà de 30, les suivants ne sont pas lus) ; sur le push d'un commit de fusion, `--no-merges --first-parent` peut sauter les commits de la branche. Seul le scan complet les rattrape, après coup. À l'étape 4, le check `Secrets (gitleaks)` n'était pas requis par le ruleset `main` ; il l'est depuis le TP 3B.

`.gitleaksignore` contient deux empreintes commentées et datées : le secret fictif révoqué et le faux positif.

**Pre-commit.** Hook `gitleaks` v8.30.1 ajouté. Commit d'un faux jeton `ghp_` (36 caractères aléatoires), valeur masquée par gitleaks :

```text
$ git commit -m "test: faux jeton"
Detect hardcoded secrets.................................................Failed
- hook id: gitleaks
- exit code: 1
Finding:     GITHUB_TOKEN = "REDACTED
RuleID:      github-pat
File:        faux_jeton.py
Line:        1
WRN leaks found: 1
[exit 1, HEAD inchangé]
```

**GitHub.** Secret Scanning et Push Protection sont activés (`security_and_analysis` : `secret_scanning` et `secret_scanning_push_protection` à `enabled`).

### TP 3A : durcissement des workflows (étape 5)

| Mesure | Application |
|---|---|
| `permissions: {}` au niveau workflow | Les cinq workflows ; droits déclarés job par job. |
| `persist-credentials: false` | Tous les `actions/checkout` : aucun job ne pousse avec Git. |
| Actions épinglées par SHA | Toutes ; version exacte en commentaire pour `checkout` v4.4.0, `setup-python` v5.6.0, `gitleaks-action` v2.3.9. |
| `${{ github.event… }}` dans `run:` | Aucune occurrence ; les valeurs passent par `env:`. |

Contrôle : `actionlint` 1.7.7, exit 0.

### TP 3A : Dependabot (étape 6)

`.github/dependabot.yml` : `pip`, `github-actions` et `docker`, chaque semaine. Les préfixes de commit suivent les Conventional Commits pour release-please.

### TP 3A : risques résiduels et points ouverts

État après la fusion de la PR #33 et l'ouverture de la PR #45, avec les suites données au TP 3C.

| Risque ou point ouvert | Règle | Suite à donner |
|---|---|---|
| La clé de stockage retirée du code reste dans l'historique d'un dépôt public. La révocation est simulée. | R1, R8 | Dérogation RSSI (30 jours au plus), non obtenue, ou purge planifiée. |
| `SECRET_KEY` et l'identifiant de clé restent aussi dans l'historique, sans détection par gitleaks, donc sans empreinte dans `.gitleaksignore`. | R1, R8 | Les couvrir par la même révocation et la même dérogation. |
| `Secrets (gitleaks)` est requis sur `main` depuis le TP 3B (étape 8). | R4 | Clos. |
| Sur PR et push, l'action ne lit pas tout l'historique. Au TP 3C, une étape ajoutée au job relit tout l'historique à chaque exécution. | R1 | Corrigé sur `fix/securite`, validé en CI (PR #46), à fusionner. |
| `gitleaks dir` signale encore le faux positif de `RAPPORT.md` : l'empreinte ignorée ne vaut que pour le scan de l'historique. | | Accepté ; `gitleaks git` sort en 0. |
| Injection SQL et `yaml.load` non sûr dans `app/routes.py` : corrigés au TP 3C. | R4 | Corrigé sur `fix/securite`, validé en CI (PR #46), à fusionner. |
| `wsgi.py` : `debug=True` et écoute sur `0.0.0.0` : corrigés au TP 3C. | R4 | Corrigé sur `fix/securite`, validé en CI (PR #46), à fusionner. |
| Contrôle bandit automatisé ajouté au TP 3B ; le code corrigé au TP 3C le passe. | R4 | Corrigé sur `fix/securite`, validé en CI (PR #46), à fusionner. |
| La revue par une personne distincte n'est pas exigée (dépôt solo). | R2 | Exiger une approbation avec un binôme. |
| Déploiement avec le secret d'environnement réel vérifié : run CD `46868118012` (commit `e68b0e0`) réussi, `SECRET_KEY: ***` dans le journal de production, `/health` → version `sha-e68b0e0`. Approbation par le compte `adam-benyekkou`, seul relecteur. | R7 | Clos. La séparation auteur/relecteur (R2) reste absente. |
| Dependabot a ouvert les PR #34 à #44, non fusionnées. | | Montées de sécurité reprises à la main au TP 3C ; les autres restent à évaluer. |

### TP 3B : pipeline de sécurité (étape 7)

`security.yml` se déclenche sur push et PR vers `main`, chaque lundi à 06:00 UTC (`0 6 * * 1`) et à la demande. Les jobs sont parallèles.

| Job | Contrôle | Bloquant | PSSI |
|---|---|---|---|
| `Secrets (gitleaks)` | gitleaks 8.30.1 | oui | R1 |
| `sast` | Semgrep 1.187.0, `p/python` et `p/owasp-top-ten`, SARIF vers Code scanning | non | R4 |
| `bandit` | bandit 1.9.4, `--severity-level medium` | oui | R4 |
| `sca` | pip-audit 2.10.1 puis Trivy `fs` (HIGH, CRITICAL, corrigeables) | oui | R3 |
| `image` | `docker build`, Trivy sur l'image (mêmes seuils), SBOM CycloneDX | oui | R3, R5, R6, R10 |

Seul `sast` reçoit `security-events: write` ; les autres jobs ajoutés n'ont que `contents: read`. L'image Semgrep et les actions sont épinglées par digest ou SHA. `trivy-action` est épinglée sur v0.36.0 avec Trivy v0.76.2 : les versions de l'action antérieures à 0.35.0 et Trivy 0.69.4 sont concernées par une compromission de la chaîne d'approvisionnement (GHSA-69fq-xp46-6x23).

### TP 3B : contrôles obligatoires et problèmes détectés (étape 8)

Le ruleset `main` exige désormais `Lint (ruff)`, `Test (Python 3.11)`, `Test (Python 3.12)`, `Secrets (gitleaks)` (job `secrets`), `bandit`, `sca` et `image`.

Sur le code actuel (commit `c851a16`), le workflow échoue comme attendu : run de PR `46906161258` et run manuel `46906158802`. `bandit`, `sca` et `image` échouent ; `Secrets (gitleaks)` et `sast` réussissent. La PR #45 est `BLOCKED`.

**bandit** (bloquant) :

| Règle | Fichier | Sévérité | Problème |
|---|---|---|---|
| B608 | `app/routes.py:76` | moyenne | Requête SQL construite par concaténation |
| B506 | `app/routes.py:84` | moyenne | `yaml.load` avec un chargeur non sûr |
| B104 | `wsgi.py:6` | moyenne | Écoute sur toutes les interfaces |

**pip-audit** (bloquant), `requirements.txt` : 14 identifiants distincts, soit 13 CVE, dans 4 paquets (le journal annonce 25 entrées, doublons compris). pip-audit ne donne pas la sévérité ; elle vient d'un passage local de Trivy sans filtre. pip-audit liste en plus `PYSEC-2026-3417`, doublon de CVE-2024-49767.

| Paquet | CVE | Sévérité | Corrigé en |
|---|---|---|---|
| Flask 3.0.3 | CVE-2026-27205 | faible | 3.1.3 |
| Werkzeug 3.0.3 | CVE-2024-49766 | moyenne | 3.0.6 |
| Werkzeug 3.0.3 | CVE-2024-49767 | moyenne | 3.0.6 |
| Werkzeug 3.0.3 | CVE-2025-66221 | moyenne | 3.1.4 |
| Werkzeug 3.0.3 | CVE-2026-21860 | moyenne | 3.1.5 |
| Werkzeug 3.0.3 | CVE-2026-27199 | moyenne | 3.1.6 |
| Werkzeug 3.0.3 | CVE-2026-102598 | moyenne | 3.1.9 |
| Jinja2 3.1.4 | CVE-2024-56201 | moyenne | 3.1.5 |
| Jinja2 3.1.4 | CVE-2024-56326 | moyenne | 3.1.5 |
| Jinja2 3.1.4 | CVE-2025-27516 | moyenne | 3.1.6 |
| requests 2.31.0 | CVE-2024-35195 | moyenne | 2.32.0 |
| requests 2.31.0 | CVE-2024-47081 | moyenne | 2.32.4 |
| requests 2.31.0 | CVE-2026-25645 | moyenne | 2.33.0 |

**Trivy `fs`** : aucune vulnérabilité HIGH ou CRITICAL sur ces dépendances, en local comme dans la CI, où l'étape s'exécute même après l'échec de pip-audit. Le job `sca` échoue à cause de pip-audit, qui bloque quelle que soit la sévérité : c'est plus strict que R3.

**Trivy image** (bloquant) :

| CVE | Composant | Sévérité | Corrigé en |
|---|---|---|---|
| CVE-2026-124851 | `libzstd1` 1.5.7+dfsg-1, image de base Debian 13.8 (`Dockerfile`) | haute | 1.5.7+dfsg-1+deb13u1 |

**Semgrep / Security › Code scanning** (non bloquant), 6 alertes ouvertes sur la branche `ci/tp3-pipeline-securite` ; aucune sur `main` avant fusion :

| Règle Semgrep (nom court) | Fichier | Niveau |
|---|---|---|
| `tainted-sql-string` | `app/routes.py:76` | error |
| `avoid-pyyaml-load` | `app/routes.py:84` | error |
| `avoid_app_run_with_bad_host` | `wsgi.py:6` | warning |
| `dependabot-missing-cooldown` (3 alertes) | `.github/dependabot.yml:3`, `:10`, `:16` | warning |

Aucun de ces outils n'a signalé `debug=True` (`wsgi.py:6`), trouvé à la lecture.

**SBOM.** Artefact `sbom-<commit>` (CycloneDX 1.7, 104 composants), conservé jusqu'au 2027-03-02, soit 90 jours.

**Limites et conséquences.**
- Toute fusion vers `main` est bloquée jusqu'aux corrections, y compris les PR Dependabot ; celles ouvertes avant ce changement devront être mises à jour pour lancer les nouveaux jobs.
- `cd.yml` publie l'image indépendamment de `security.yml` : R5 (analyse avant publication) n'est pas garantie par le pipeline de livraison lui-même.
- Le SBOM est produit par commit analysé, pas rattaché à la Release : R6 est partiellement couverte.
- À la fusion de la PR #33, `Release Please` a échoué (`GitHub Actions is not permitted to create or approve pull requests`). Le déploiement en production de ce même commit a ensuite été approuvé et a réussi.

### TP 3A et 3B : journaux et captures

Les images sont des rendus des sorties réelles (journaux GitHub Actions, API GitHub, terminal local), et non des captures d'écran de l'interface. Les journaux complets des jobs en échec (run `46910511665`, commit `9921541`) sont dans `docs/preuves/` : [bandit](docs/preuves/tp3b-bandit.log), [sca](docs/preuves/tp3b-sca.log), [image](docs/preuves/tp3b-image.log).

**Commit d'un faux jeton refusé (étape 4)**

![Commit refusé par le hook gitleaks](docs/captures/tp3a-commit-refuse.png)

**Job `bandit`**

![Journal du job bandit](docs/captures/tp3b-bandit.png)

**Job `sca`**

![Journal du job sca](docs/captures/tp3b-sca.png)

**Job `image`**

![Journal du job image](docs/captures/tp3b-image.png)

**Code scanning**

![Alertes Semgrep de la branche](docs/captures/tp3b-code-scanning.png)

### TP 3C : correction du code et tests de non-régression (étape 9)

Branche `fix/securite`, partie de `ci/tp3-pipeline-securite`. Les tests de `tests/test_security.py` ont été écrits avant les corrections.

| Faille | Détectée par | Correction | Test |
|---|---|---|---|
| Injection SQL (`/tasks/search`) | bandit B608, Semgrep | Requête paramétrée | `test_search_rejects_sql_injection`, `test_search_accepts_a_quote` |
| Exécution de code à l'import YAML | bandit B506, Semgrep | `yaml.safe_load`, réponse 400 ; seule une liste de valeurs simples (ou un document vide) est acceptée ; alias et imbrication refusés ; corps limité à 1 Mio (413) | `test_yaml_import_refuses_python_objects`, `test_yaml_import_refuses_non_list`, `test_yaml_import_answers_400_to_hostile_documents`, `test_yaml_import_limits_the_body_size`, `test_yaml_import_stops_early_on_deep_nesting` ; `test_yaml_import_still_accepts_a_list` garde le cas légitime |
| Serveur de développement exposé, `debug=True` | bandit B104, Semgrep, lecture | `127.0.0.1`, sans debug (le conteneur utilise gunicorn) | `test_dev_server_is_local_and_without_debug` |
| Dependabot sans délai | Semgrep | `cooldown: default-days: 7` | `test_dependabot_waits_before_proposing_new_releases` |
| CVE des dépendances Python | pip-audit | Versions montées (étape 10) | job `sca` |
| CVE-2026-124851 dans `libzstd1` | Trivy image | Mise à jour du paquet dans le `Dockerfile` | job `image` |

**Échec sur l'ancien code** (6 échecs, 2 réussites : le cas YAML légitime et le contrôle de `.trivyignore`, copié avec les tests) :

![Tests de sécurité en échec sur l'ancien code](docs/captures/tp3c-tests-echec.png)

**Succès sur le code corrigé** (suite complète : 30 réussites) :

![Tests de sécurité réussis](docs/captures/tp3c-tests-succes.png)

**Après relecture du code**, la première correction YAML restait incomplète : des documents malformés renvoyaient 500, les alias et l'imbrication profonde coûtaient cher. Les tests ajoutés ont d'abord échoué (12 échecs, puis 1 échec de 52,9 s sur l'imbrication profonde), avant de réussir. Sur le conteneur, 1 Mo de `[` est refusé en 0,2 s et un corps de 2 Mo reçoit 413.

Journaux : [échec](docs/preuves/tp3c-tests-echec.log), [succès](docs/preuves/tp3c-tests-succes.log).

Vérification sur le conteneur construit : `?q=' OR '1'='1` renvoie `[]`, le document `!!python/object/apply:os.system` renvoie 400 sans créer de fichier, le processus tourne en UID 10001 et `libzstd1` est en `1.5.7+dfsg-1+deb13u1`.

### TP 3C : mise à jour des dépendances (étape 10)

| Paquet | Avant | Après |
|---|---|---|
| Flask | 3.0.3 | 3.1.3 |
| Werkzeug | 3.0.3 | 3.1.9 |
| Jinja2 | 3.1.4 | 3.1.6 |
| requests | 2.31.0 | 2.34.2 |

`pip-audit -r requirements.txt` : `No known vulnerabilities found`, exit 0. Tests réussis sous Python 3.11 et 3.12. `requirements-dev.txt` n'est pas couvert par ce contrôle. Les PR Dependabot n'ont pas été fusionnées.

L'image de base est épinglée par digest. Le dernier `python:3.12-slim` contenait encore le `libzstd1` vulnérable : le `Dockerfile` met ce seul paquet à jour. Cette ligne pourra être retirée quand l'image de base embarquera le correctif. Trivy sur l'image : aucune HIGH ou CRITICAL corrigeable, exit 0.

### TP 3C : exception documentée (étape 11)

Aucune vulnérabilité bloquante ne reste sans correctif : `.trivyignore` contient une **exception fictive** (`CVE-2099-00001`) qui montre le format : identifiant, justification, validé par, date de création, expiration `exp:2027-01-01` (30 jours, R8).

Expiration vérifiée avec Trivy 0.76.2 sur `python:3.12-slim`, en ignorant la CVE réelle dans un fichier temporaire : `exp:2027-01-01` → exit 0 ; `exp:2026-12-01` (passée) → exit 1. Un test refuse toute entrée sans date de création ou d'expiration, créée dans le futur, ou expirant plus de 30 jours après sa création. Il ne vérifie ni la justification ni la validation, et n'empêche pas de modifier la date de création : cela relève de la revue.

### TP 3C : matrice de conformité PSSI (étape 12)

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
|---|---|---|---|---|
| R1 Aucun secret, révocation sous 24 h | gitleaks (historique complet), hook pre-commit, Push Protection. Révocation : **non couverte** | `security.yml` job `Secrets (gitleaks)` ; poste de travail ; GitHub | Journal de l'étape « historique complet », SARIF de l'action (commits de l'événement sur PR et push), refus du commit | Des valeurs retirées restent dans l'historique ; gitleaks en manque deux ; révocation simulée. Proposition : procédure d'incident avec ticket horodaté, purge ou dérogation. |
| R2 Revue par un tiers et approbation tracée | Approbation tracée : environnement `production`. Revue par un tiers : **non couverte** | `cd.yml` job `deploy-production` ; ruleset `main` (PR obligatoire, 0 approbation) | Historique des approbations de déploiement | Dépôt solo, auto-approbation. Proposition : second relecteur, 1 approbation requise, `prevent_self_review`. |
| R3 Pas de HIGH/CRITICAL corrigeable livrée | pip-audit, Trivy `fs` et image | `security.yml` jobs `sca`, `image`, requis sur `main` | Journaux des jobs | Les images déjà publiées ne sont pas rescannées ; `docker-compose.yml` et le rollback peuvent redéployer l'image 1.0.0, antérieure aux corrections. Proposition : scan planifié des images déployées, mise à jour du compose à la prochaine version. |
| R4 SAST à chaque modification, moyenne ou plus bloquante | bandit (bloquant), Semgrep (rapport) | `security.yml` jobs `bandit`, `sast` | Journal, alertes Code scanning | Semgrep ne bloque pas, bandit ne lit que `app` et `wsgi.py`, déclenchement limité aux PR et push vers `main`. Proposition : rendre bloquants les constats Semgrep moyens et élevés. |
| R5 Image minimale, non root, analysée avant publication | Trivy sur l'image construite. Non root : **non couvert** par un contrôle | `security.yml` job `image` ; `Dockerfile` (`slim` par digest, `USER 10001`) | Journal Trivy ; `id` → 10001 | `cd.yml` reconstruit et publie sans attendre le scan. Proposition : scanner dans `cd.yml` l'image exacte avant le push, et vérifier l'utilisateur de l'image. |
| R6 SBOM par version livrée | SBOM CycloneDX | `security.yml` job `image` | Artefact `sbom-<commit>`, 90 jours | Non rattaché à la Release ni au digest publié. Proposition : produire le SBOM dans `cd.yml` et le joindre à la Release. |
| R7 Moindre privilège, secrets dans un gestionnaire | `permissions: {}` et droits par job, `persist-credentials: false`, secret d'environnement. Contrôle de non-régression des droits : **non couvert** | Les cinq workflows ; environnement `production` | Fichiers versionnés ; `SECRET_KEY: ***` au déploiement | `release-please` a des droits d'écriture et peut utiliser un PAT. Proposition : linter de workflows (zizmor) bloquant. |
| R8 Dérogations justifiées, validées, 30 jours | Expiration `exp:` et test de durée | `.trivyignore` ; `ci.yml` jobs `Test` | Fichier versionné, résultat du test | La validation RSSI n'est pas vérifiable ; `.gitleaksignore` n'expire pas et sa dérogation n'est pas obtenue. Proposition : CODEOWNERS RSSI sur les fichiers d'exception avec revue obligatoire. |
| R9 Tests dynamiques en recette avant production | **Non couverte** (le test de fumée n'est pas un test de sécurité) | | | Proposition : job OWASP ZAP baseline après `deploy-recette`, requis avant `deploy-production`. |
| R10 Journaux et preuves conservés 90 jours | Rétention GitHub à 90 jours ; `retention-days: 90` sur le SBOM | Réglage du dépôt ; `security.yml` | Réglage lu par l'API (`days: 90`) ; extraits dans `docs/preuves/` | 90 jours est le maximum du dépôt et un administrateur peut supprimer un run. Proposition : archivage externe non modifiable. |

Bonus (CodeQL, signature cosign, règle Semgrep personnalisée) : non réalisés.

### TP 3C : pipeline vert sur la PR #46

Run `Security` `46919575740`, commit `81c1216` : les 7 checks requis réussissent. L'étape gitleaks sur tout l'historique lit 84 commits sans fuite (hors empreintes ignorées), bandit ne remonte aucune anomalie moyenne ou supérieure, pip-audit aucune vulnérabilité connue, Semgrep aucun résultat. Le SBOM est archivé jusqu'au 2027-03-02.

![Checks de la PR #46](docs/captures/tp3c-pipeline-vert.png)

La PR #46 contient aussi les commits du TP 3B (PR #45). Elle n'est pas fusionnée : `main` et l'application déployée ne portent pas encore ces corrections.

## Jour 4 – DAST, non-régression, performance du pipeline

Branches `ci/tp4-dast-performance` (PR #47, fusionnée) et `docs/tp4-rapport` (PR #48). Ressources du TP (`scripts/dora.py`, `tests/test_iast.py`, `zap-rules.tsv`) copiées depuis `Ressources_TP4.zip` sans modification, sauf `zap-rules.tsv` complété ci-dessous. Les images de `docs/captures/tp4-*.png` sont des rendus des journaux réels de `docs/preuves/tp4-*`, pas des captures d'écran.

Mise à jour depuis le jour 3 : la PR #46 est fusionnée (`d782871`) et son déploiement en production (run CD `46920785950`) a été approuvé le 2026-12-03.

### TP 4 : DAST avec OWASP ZAP (étape 1)

`.github/workflows/dast.yml` :

- déclencheurs `workflow_run` (workflow `CD`, `types: [completed]`) et `workflow_dispatch` ; le job ne tourne que si `github.event.workflow_run.conclusion == 'success'` ou en lancement manuel ;
- recette simulée sur le runner, comme au jour 2 : construction de l'image du commit livré par le CD (`head_sha`), `scripts/deploy.sh recette`, test de fumée, puis création d'une tâche par `POST /tasks` ;
- scan `zap-baseline.py` avec la commande du sujet ; l'image ZAP est épinglée par digest (`ghcr.io/zaproxy/zaproxy:stable@sha256:d0fa70b1…`), comme les autres dépendances du pipeline ;
- `zap-rapport.html` et `zap-rapport.json` archivés avec `if: always()`, 90 jours (R10) ;
- `permissions: contents: read`, `persist-credentials: false`, `timeout-minutes: 15`.

`workflow_run` et `workflow_dispatch` ne fonctionnent qu'une fois le fichier présent sur `main` : avant la fusion, le scan a été rejoué en local avec la même commande, sur l'image construite depuis `main` (`d782871`).

Résultat avant correction : exit 1, une alerte bloquante.

![ZAP avant correction](docs/captures/tp4-zap-avant.png)

Décision pour chaque alerte (`zap-rules.tsv`, séparateurs vérifiés avec `cat -A` : `^I`) :

| Règle ZAP | Risque ZAP | Où | Décision | Justification |
|---|---|---|---|---|
| 10021 X-Content-Type-Options absent | Faible | `/tasks` | **FAIL** (inchangé) | Sans `nosniff`, un navigateur peut interpréter une réponse JSON contenant un titre de tâche comme du HTML ou du script. Correction triviale : aucune raison de tolérer. |
| 10038 CSP absente | Moyen | `/` (404) | **FAIL** (WARN dans le fichier fourni) | Risque moyen : R4 rend bloquantes les anomalies de sévérité moyenne ou supérieure, on applique le même seuil au DAST. `default-src 'none'` ne casse rien sur une API JSON. |
| 10063 Permissions-Policy absente | Faible | 404 | WARN | L'API n'utilise aucune fonction du navigateur (caméra, géolocalisation) : peu d'impact. Visible dans chaque rapport, sans bloquer. |
| 90004 Cross-Origin-Resource-Policy absent | Faible | `/tasks` | WARN | Protège contre la lecture inter-origines de la réponse (Spectre). Faible tant que l'API n'a ni authentification ni données personnelles ; à passer en FAIL si une authentification par cookie arrive. |
| 10055 CSP sans directive de repli | Faible | 404 | WARN | Apparue après la correction : `frame-ancestors` et `form-action` n'héritent pas de `default-src`. Piste : `frame-ancestors 'none'`. |
| 10049 Contenu stockable en cache | Info | toutes | IGNORE (inchangé) | Information. `Cache-Control: no-store` traite le fond (aucune réponse mise en cache). |

Limites :

- **R9 n'est que partiellement couverte.** Le CD se termine après le job `deploy-production` : un DAST déclenché sur `completed` arrive après la mise en production, alors que R9 l'exige avant. Proposition : déplacer le scan dans `cd.yml`, en job entre `deploy-recette` et `deploy-production` (`needs`), sur l'application de recette.
- Le scan baseline est passif : il observe les réponses sans attaquer. Une injection SQL ou un YAML malveillant ne serait pas trouvé. Le spider ne découvre que `/tasks` et les pages 404 : `/tasks/search` et `/tasks/import` ne sont pas visités. Proposition : `zap-api-scan.py` à partir d'une description OpenAPI de l'API, en recette.

### TP 4 : corriger et protéger (étape 2)

Test d'abord : `tests/test_en_tetes.py` vérifie les trois en-têtes sur sept routes (200 et 404) et sur une erreur de validation (400). Avant correction, les 8 cas échouent : seuls `Content-Type` et `Content-Length` sont présents.

![Test des en-têtes avant correction](docs/captures/tp4-en-tetes-echec.png)

Correction dans `app/__init__.py`, fonction `@app.after_request` qui ajoute `X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'none'` et `Cache-Control: no-store` à toute réponse, erreurs comprises. Puis les 8 cas passent, `curl -sI` sur le conteneur montre les en-têtes, et le scan ZAP rejoué sur l'image corrigée sort en exit 0 : 0 FAIL, 3 WARN, 64 PASS.

![Test des en-têtes après correction](docs/captures/tp4-en-tetes-succes.png)

![ZAP après correction](docs/captures/tp4-zap-apres.png)

Sur GitHub, après la fusion de la PR #47 (`cfdca57`) :

- run `47087192698` (`workflow_dispatch` sur `main`) : succès en 84 s, 0 FAIL, 3 WARN, 64 PASS, mêmes alertes qu'en local ;
- run `47087671423` (`workflow_run`) : déclenché automatiquement par la fin du CD `47087069105` après approbation de la production, succès en 95 s. La chaîne CD → DAST fonctionne sans intervention ;
- artefact `zap-rapport-cfdca57…` (HTML et JSON), conservé jusqu'au 2027-03-03.

![DAST sur GitHub](docs/captures/tp4-dast-github.png)

### TP 4 : IAST pédagogique (étape 3)

Fonctionnement de `tests/test_iast.py` :

1. Puits instrumenté : la fixture remplace `routes.get_db` par une `SondeConnexion` qui intercepte chaque `execute(sql, params)` avant de le transmettre à SQLite.
2. Marqueur : chaque entrée utilisateur envoyée contient la chaîne `ZZTAINTZZ`.
3. Flux : si le marqueur apparaît dans le texte SQL, la donnée est passée de la requête HTTP à la requête SQL sans paramétrage ; s'il n'apparaît que dans `params`, la requête est paramétrée.
4. Le test rejoue trois entrées (`POST /tasks`, `GET /tasks/search`, `POST /tasks/import`) et échoue dès qu'une alerte est enregistrée.

Échec sur le code de départ : worktree détaché sur le premier commit (`9e5a3f8`), `test_iast.py` copié, `pytest tests/test_iast.py`. La recherche est signalée : `SELECT * FROM tasks WHERE title LIKE '%ZZTAINTZZ%'`.

![IAST sur le premier commit](docs/captures/tp4-iast-echec.png)

Succès sur le code corrigé au jour 3 (`d782871`, requête `LIKE ?`) : 3 passés.

![IAST sur le code corrigé](docs/captures/tp4-iast-succes.png)

Ce que ce test ne peut pas détecter :

- **La désérialisation YAML** (`yaml.load(..., Loader=yaml.Loader)` du code de départ). Le test passe sur `/tasks/import` dans le journal d'échec ci-dessus : le titre arrive en paramètre lié, et le danger se trouve dans `yaml.load`, un puits que la sonde n'observe pas. Il en va de même pour `os.system`, `eval` et les fichiers.
- **La configuration** : `debug=True`, écoute sur `0.0.0.0`, secrets en dur, dépendances vulnérables, en-têtes absents. Rien de cela ne passe par `execute()`.
- **Ce qui n'est pas exercé** : l'IAST ne voit que les chemins parcourus par les tests. Une route sans test, ou une injection de second ordre (valeur stockée proprement, puis concaténée ailleurs), n'est pas vue.
- **Les transformations du marqueur** : s'il est encodé, tronqué ou mis en minuscules avant la requête, la recherche exacte de `ZZTAINTZZ` ne le trouve plus.
- **Les défauts de logique** : absence d'authentification, accès aux tâches d'autrui (IDOR), déni de service par un YAML imbriqué. Aucun ne laisse de trace dans le SQL.

### TP 4 : performance du pipeline (étape 4)

Mesure : temps effectif des jobs, du début du premier à la fin du dernier, relevé par `gh run view --json jobs`. Pour le CD, l'attente d'approbation de la production est exclue : le run `46868118012` affiche 14 042 s de bout en bout, mais 62 s d'exécution. Durées avant : 8 derniers runs de chaque workflow (`docs/preuves/tp4-durees-avant.txt`).

Optimisations appliquées :

1. **`timeout-minutes` sur les 13 jobs**, de 5 à 15 minutes selon le job (5 à 10 fois sa durée observée). Ce n'est pas un gain de durée : un job bloqué, par exemple un test de fumée qui attend un conteneur jamais prêt, est arrêté au lieu de consommer jusqu'à 6 h de runner.
2. **`concurrency` sur Security**, comme la CI : sur une PR, un nouveau push annule le scan devenu obsolète ; sur `main`, jamais (chaque fusion doit être scannée). Preuve sur la PR #48 : deux pushes à quelques secondes d'intervalle, les runs CI et Security du premier commit (`9f10712`) sont `cancelled`, seuls ceux de `3935d0b` vont au bout (`docs/preuves/tp4-concurrency.log`).
3. **Cache de couches Docker dans le CD** : dans le `Dockerfile`, `ARG APP_VERSION` était déclaré avant `apt-get`. La valeur d'un ARG entre dans la clé de cache des `RUN` suivants : chaque nouvelle version reconstruisait donc `apt-get` et `useradd`, malgré le cache `type=gha` du CD. Déplacé juste avant `COPY app`, il n'invalide plus que les dernières couches. Vérifié en local : `--build-arg APP_VERSION=9.9.10` après `9.9.9` affiche `CACHED` pour `useradd` et la suite.

Optimisation essayée puis retirée : **cache `type=gha` dans les jobs `image` (Security) et DAST** (PR #47). Le cache fonctionnait (toutes les couches `CACHED`), mais le job `image` est passé de 31-53 s à 47-68 s sur cinq runs. Par étape : la construction prend 8 à 13 s avec `docker build` et 9 à 11 s avec buildx et cache chaud ; `setup-buildx` ajoute 5 à 8 s, son nettoyage 4 à 7 s, et l'export vers le démon Docker environ 7 s. Pour une image qui installe six paquets pip et un paquet apt, il n'y a presque rien à mettre en cache : retour à `docker build` (PR #48), et le job `image` repasse à 41 s.

| Workflow | Durée avant (8 runs, médiane et plage) | Optimisation | Durée après |
|---|---|---|---|
| CI | 56 s (36 à 76) | `timeout-minutes` sur les 2 jobs ; `concurrency` déjà présente, annulation prouvée sur la PR #48 | 30 à 38 s (3 runs). Contenu des jobs inchangé : l'écart vient surtout des runners et de la file d'attente, pas d'un gain réel. |
| Security | 53 s (44 à 75) ; job `image` 31 à 53 s | `concurrency` sur PR, `timeout-minutes` sur les 5 jobs ; cache buildx essayé puis retiré | Avec buildx : 56 s (48 à 69, 5 runs), `image` 47 à 68 s. Sans buildx : 41 s, `image` 41 s (run `47088283286`). Le chemin critique est maintenant `image` et `sast` (~36-41 s). |
| CD | 64 s (55 à 80), approbation exclue | `ARG APP_VERSION` déplacé (cache `apt-get` conservé d'une version à l'autre), `timeout-minutes` sur les 3 jobs | 64 s (run `47087069105`). Un seul run : le gain sur `apt-get` (quelques secondes) ne se distingue pas du bruit. |
| DAST | n'existait pas | `timeout-minutes: 15`, `concurrency` | 84 et 95 s (avec buildx) ; le téléchargement de l'image ZAP (~1,5 Go) domine. |

Lecture honnête : aucun workflow ne dépassait 1 min 20 s. Les optimisations retenues portent surtout sur la robustesse (un job bloqué s'arrête au lieu de tourner 6 h) et sur le gaspillage (les runs obsolètes sont annulés), pas sur la durée ressentie. La principale leçon est de mesurer avant de garder : le cache, présenté comme une optimisation, ralentissait ici le pipeline. Piste pour le DAST : mettre l'image ZAP en cache, ou utiliser un runner où elle est déjà présente.

Optimisations écartées :

- **`paths-ignore` (docs, README) sur CI et Security** : leurs jobs sont des checks requis du ruleset `main`. Une PR qui ne toucherait que `RAPPORT.md` ne déclencherait aucun run ; les checks resteraient « Expected — Waiting for status » et la PR ne pourrait jamais être fusionnée. Il faudrait un job « toujours vert » de remplacement, ce qui affaiblirait le contrôle.
- **Scan complet de l'historique la nuit plutôt qu'à chaque PR** : l'étape gitleaks sur tout l'historique dure environ 5 s, dans un job (11 à 22 s) qui n'est pas sur le chemin critique (`image` et `sast`, 35 à 55 s). Gain nul sur la durée ressentie, contre un contrôle R1 affaibli sur les PR, là où l'action gitleaks ne lit que les 30 premiers commits.

### TP 4 : indicateurs DORA et SLO (étape 5)

```
$ python scripts/dora.py --jours 7
=== Indicateurs DORA sur 7 jours ===
Fréquence de déploiement : 23, soit 3.29 par jour
Délai de mise en production : médiane 1.4 min
Taux d'échec des changements : 4 % (1 rollback(s))
Temps de restauration (rollback) : médiane 1.0 min

=== Performance de la CI (92 exécutions) ===
Durée médiane : 0.7 min, p95 : 1.1 min
Taux de succès : 96 %
SLO 95 % des CI < 10 min : respecté
```

![Sortie de dora.py](docs/captures/tp4-dora.png)

Hypothèses du script, confrontées aux runs réels de la semaine :

| Indicateur | Hypothèse du script | Ce qu'elle donne ici | Réaliste ? |
|---|---|---|---|
| Fréquence de déploiement | Un déploiement = un run `cd.yml` réussi | 23, dont seulement **11 jusqu'à la production** : 11 runs du 1er décembre au matin ne faisaient que construire l'image (les environnements n'existaient pas encore), et le commit `175dad9` est compté deux fois (push sur `main` et tag `v1.0.0`). | Non : il compte des exécutions de pipeline, pas des mises en production. |
| Délai de mise en production | Date du commit → fin du run CD | La date de commit d'un merge est celle de la fusion : on mesure fusion → fin du CD, pas premier commit → production. L'attente d'approbation de 4 h du run `46868118012` est noyée dans la médiane. | Partiellement : il oublie le temps de revue, qui est souvent le plus long. |
| Taux d'échec des changements | (CD en échec + rollbacks) / CD | 0 CD en échec, 1 rollback : un exercice du TP 2C, pas un incident. Un CD qui échoue pour une raison d'infrastructure compterait comme un changement défaillant. | Non : un changement défaillant est un changement qui dégrade la production, pas un pipeline rouge. |
| Temps de restauration | Durée du run `rollback.yml` | 1 min, sans compter la détection ni la décision. | Non : on mesure l'outil, pas l'incident. |
| CI et SLO | `updatedAt - createdAt` de chaque run CI | Les 92 runs incluent ceux de Dependabot et l'attente en file du runner ; les runs annulés comptent comme des non-succès. | Acceptable pour un SLO de durée ; le taux de succès mélange échecs voulus, annulations et vrais échecs. |

Pour une vraie équipe :

- compter les déploiements via l'API GitHub Deployments, sur l'environnement `production` uniquement, un par SHA ;
- mesurer le délai depuis le premier commit de la PR ;
- définir l'échec par un incident tracé (rollback, hotfix, revert ou ticket d'incident lié au déploiement) ;
- mesurer la restauration de l'alerte de supervision au retour à la normale ;
- exclure les bots et les annulations ;
- calculer sur 30 à 90 jours : sept jours d'un projet de TP mélangent exercices et changements réels.

### TP 4 : analyse de cause d'un échec (étape 6)

**Symptôme.** Workflow `Release Please`, job `Release Please`, étape `googleapis/release-please-action`, en échec sur chaque push vers `main` depuis le 2026-12-02 (runs `46868118008` et `46920785485`) : `release-please failed: GitHub Actions is not permitted to create or approve pull requests.` L'outil a trouvé 32 commits à publier et créé la branche `release-please--branches--main--components--vincitasks`, mais GitHub refuse l'ouverture de la PR de release.

![Échec Release Please](docs/captures/tp4-release-please-echec.png)

**Composant défaillant** : configuration (réglage du dépôt et jeton), pas le code ni l'outil.

**Cinq pourquoi :**

1. Pourquoi le job échoue-t-il ? L'appel `POST /pulls` qui crée la PR de release est refusé.
2. Pourquoi est-il refusé ? Il est fait avec `GITHUB_TOKEN`, et le dépôt interdit aux Actions de créer des PR (`can_approve_pull_request_reviews: false`).
3. Pourquoi avec `GITHUB_TOKEN` ? Le workflow utilisait `secrets.RELEASE_PLEASE_TOKEN || secrets.GITHUB_TOKEN` et le secret `RELEASE_PLEASE_TOKEN` n'a jamais été créé : le repli s'est fait sans aucun message.
4. Pourquoi cela n'a-t-il pas été vu plus tôt ? Tant que `main` ne contenait que des commits `docs`, `ci` ou `chore`, Release Please n'avait rien à publier et ne tentait pas d'ouvrir de PR : les runs étaient verts sans avoir rien fait. Le premier commit `fix:` a révélé la panne.
5. Pourquoi ce vert vide a-t-il suffi ? L'intégration a été validée sur la couleur du run, pas sur son effet attendu (une PR de release ouverte), et elle dépend d'un réglage et d'un secret qui ne sont pas versionnés et que rien ne vérifie.

**Cause principale** : une dépendance à une configuration hors du dépôt (secret et réglage), masquée par un repli silencieux et validée sur un succès qui n'avait rien exercé.

**Correction et contrôle :**

- Contrôle ajouté dans `release-please.yml` : une étape préalable échoue avec un message explicite si `RELEASE_PLEASE_TOKEN` est absent, et le repli `|| secrets.GITHUB_TOKEN` est supprimé. La panne apparaît au premier push qui suit l'ajout du workflow, avec sa cause, au lieu de surgir des jours plus tard sur une erreur d'API. Constaté sur `main` après la fusion de la PR #47 (run `47087068682`) : `Secret RELEASE_PLEASE_TOKEN absent : GITHUB_TOKEN ne peut pas ouvrir la PR de release, et une PR ouverte par lui ne déclencherait pas les checks requis.`
- Correction de fond, à faire par le propriétaire du dépôt : créer un jeton à granularité fine limité à ce dépôt (`contents` et `pull-requests` en écriture, expiration courte) et l'enregistrer en secret `RELEASE_PLEASE_TOKEN`. Autoriser plutôt les Actions à créer des PR ne suffirait pas : une PR ouverte par `GITHUB_TOKEN` ne déclenche aucun workflow, donc les checks requis de `main` ne partiraient jamais et la PR de release resterait bloquée.
- Leçon générale : valider une intégration en déclenchant son cas réel. Ici, un commit `fix:` sur une branche de test aurait révélé la panne dès le TP 2.

### TP 4 : matrice PSSI, mise à jour

| Règle | Changement au jour 4 |
|---|---|
| R9 | Passe de « non couverte » à **partiellement couverte** : ZAP baseline sur l'application en recette simulée après chaque CD réussi, rapports archivés 90 jours. Limites : le scan arrive après la production, et il est passif. |
| R4 | Le seuil « moyenne ou plus = bloquant » est aussi appliqué au DAST (10038 en FAIL). `tests/test_iast.py` s'ajoute aux contrôles de non-régression à chaque PR. |
| R10 | Rapports ZAP conservés 90 jours (`retention-days: 90`). |
| R2 | Passe de « non couverte » à **couverte une fois le script appliqué** : une approbation par un tiers exigée sur `main`, deux relecteurs et auto-approbation interdite en production, vérifiés à chaque PR et chaque jour par le check requis `Gouvernance (R2)`. Voir la section suivante. |

### R2 : revue par un tiers rétablie

Pourquoi la limite existait : pendant l'exercice, le ruleset `main` exigeait une PR mais 0 approbation, et l'environnement `production` autorisait l'auto-approbation. GitHub interdit d'approuver sa propre PR : seul sur le dépôt, exiger une approbation aurait bloqué toute fusion. Ce choix servait uniquement à livrer vite pendant les TP. Il contredisait R2, et la matrice du jour 3 le notait comme « non couvert ».

Branche `feat/r2-revue-obligatoire`. Les réglages GitHub sont décrits dans des fichiers versionnés et appliqués par un script, au lieu d'être cliqués dans l'interface :

| Fichier | Rôle |
|---|---|
| `.github/protections/ruleset-main.json` | Définition complète du ruleset `main` : `deletion`, `non_fast_forward`, `required_signatures`, `pull_request` avec 1 approbation, `dismiss_stale_reviews_on_push` et `require_last_push_approval`, et 8 checks requis dont `Gouvernance (R2)`. Les paramètres déjà présents sur GitHub (`allowed_merge_methods`, `require_extra_approval_for_unattributed_changes`, `do_not_enforce_on_create`) sont repris : le PUT remplace le ruleset entier. |
| `.github/protections/environnement-production.json` | `prevent_self_review: true`, `wait_timer: 0`, politiques de branches personnalisées : sur l'environnement existant, `main` et `v*` sont conservées (le script refuse un environnement sans politique). Les relecteurs sont injectés par le script. |
| `scripts/appliquer-protections.sh` | Prend 2 à 6 logins (sinon usage et exit 2). **Avant toute écriture**, il vérifie que les identifiants sont distincts (`alice alice` ou `Alice alice` sont refusés), que chaque relecteur a l'accès en écriture, que `gouvernance.yml` est sur la branche par défaut (sans lui, le check requis ne serait jamais produit), que production a des politiques de branches, et qu'un seul ruleset porte le nom `main`. Il écrit ensuite l'environnement, puis le ruleset (PUT s'il existe, POST sinon) : si l'environnement échoue, le check n'est pas encore exigé. Il affiche enfin les règles actives. `REPO` peut être surchargé. Requiert `gh` et `jq`. |
| `.github/workflows/gouvernance.yml` | Job `Gouvernance (R2)` sur push, PR, chaque jour à 5 h 30 UTC et à la demande. Il échoue si `main` exige moins d'une approbation, si `require_last_push_approval` ou `dismiss_stale_reviews_on_push` ne valent pas `true`, si production a moins de deux relecteurs ou si `prevent_self_review` n'est pas activé. Lecture seule (`contents: read`, `actions: read`), sans checkout. Le passage quotidien détecte un réglage modifié dans l'interface, qui ne déclenche aucun push. |
| `tests/test_gouvernance.py` | Vérifie dans les JSON versionnés : au moins une approbation, approbation fraîche par un tiers, aucun contournement, `enforcement: active`, check `Gouvernance (R2)` requis, `prevent_self_review` en production. |

Vérifications :

- `pytest -q` : 46 passés ; `ruff check .` : OK ; `bash -n` : OK ; actionlint : OK.
- Sur la PR #49, le job lancé par GitHub avec le vrai `GITHUB_TOKEN` (run `47092395498`) lit les deux API sans erreur de droits et échoue pour les raisons attendues : 0 approbation, 1 relecteur, auto-approbation permise. Rejoué en local après l'ajout des deux booléens, il signale aussi `require_last_push_approval: false`.
- Le script a été testé avec un faux `gh` qui n'appelle pas GitHub, sur neuf cas. Nominal : PUT de l'environnement, puis PUT du ruleset. Ruleset absent : POST. Dans cinq cas, il s'arrête sans aucune écriture : relecteurs en double, y compris en changeant la casse ; relecteur en lecture seule ; workflow absent ; aucune politique de branche. Si le PUT de l'environnement échoue, le ruleset n'est pas touché. Avec un seul login, il sort en exit 2.
- Revue Paladin du premier commit : 8 constats, tous retenus. Doublons, ordre des écritures et workflow absent sont corrigés dans le script ; la dérive des deux booléens est corrigée dans le job ; les autres points sont décrits ci-dessous.

Ordre d'application :

1. Fusionner la PR. Le check `Gouvernance (R2)` y est rouge, ce qui est attendu : il n'est pas encore requis, et il constate l'écart.
2. Donner l'accès en écriture aux relecteurs, installer `jq`, puis lancer `scripts/appliquer-protections.sh <relecteur1> <relecteur2>`. Le script s'arrête avant toute modification si une précondition manque.
3. Relancer `Gouvernance` (`gh workflow run gouvernance.yml --ref main`) : le job repasse au vert. Il est désormais requis, et chaque PR vers `main` doit être approuvée par une autre personne que l'auteur du dernier push.
4. Mettre à jour les PR déjà ouvertes (Dependabot #35 à #40, #43, #44) avec `@dependabot rebase` ou « Update branch ». Sans nouveau run, le check requis `Gouvernance (R2)` y reste attendu.

Limites restantes :

- `require_code_owner_review` reste désactivé tant que `CODEOWNERS` ne liste qu'un compte : ce propriétaire unique ne pourrait pas approuver ses propres PR.
- L'environnement `production` a `can_admins_bypass: true` : un administrateur peut déployer sans approbation. L'API REST ne permet pas de modifier ce réglage (absent des paramètres du PUT) : il faut le désactiver dans l'interface (Settings › Environments › production).
- Avec seulement deux comptes en écriture, A et B, deux situations bloquent :
  - un déploiement ou un rollback lancé par A ne peut être approuvé que par B ;
  - sur une PR de A dont B a fait le dernier push, aucun des deux ne peut approuver avant un nouveau push de A.
  Il faut au moins trois comptes en écriture.
- Sur une PR, le job exécute la version de `gouvernance.yml` proposée par la PR : une PR qui le viderait garderait un check vert. Seule la revue humaine l'arrête ; `require_code_owner_review` sur `/.github/workflows/`, avec un second propriétaire, réduirait ce risque.
- `can_admins_bypass` n'est pas contrôlé par le job : il ne peut pas être corrigé par le script.

## Convention de nommage des branches

Les branches suivent `<type>/tp<N>-<sujet>` : le type (`feat`, `fix`, `ci`, `chore`, `docs`) reste en préfixe, comme pour les commits, et `tp1` ou `tp2` indique le TP concerné. Elles ont été renommées après coup, en local et à distance (chaque SHA vérifié avant de supprimer l'ancien nom distant). Les PR déjà fusionnées gardent l'ancien nom de branche dans leur historique GitHub.

| TP | Branches |
|---|---|
| TP 1 (Jour 1, dont les bonus) | `chore/tp1-regles-contribution`, `feat/tp1-priorite-taches`, `docs/tp1-rapport-jour1`, `ci/tp1-premier-pipeline`, `ci/tp1-industrialiser`, `docs/tp1-rapport-1c`, `chore/tp1-commits-signes-precommit`, `docs/tp1-rapport-bonus` |
| TP 2 (Jour 2) | `feat/tp2-conteneurisation`, `ci/tp2-publication-image`, `docs/tp2-rapport-publication`, `feat/tp2-compose`, `ci/tp2-actions-sha`, `fix/tp2-dockerfile-sans-syntax`, `ci/tp2-runner-version-fixe`, `ci/tp2-versionnement-auto`, `docs/tp2-versionnement-auto`, `ci/tp2-deploiement`, `docs/tp2-rapport-deploiement`, `docs/tp2-capture-attente`, `docs/tp2-capture-review`, `ci/tp2-release-rollback`, `docs/tp2-rapport-2c`, `ci/tp2-release-please`, `chore/tp2-bonus-compose` |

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

**Historique.** Les sorties de calcul de version datent de l'ancien script `next-version.sh`, supprimé lors de la migration release-please. Les preuves sur les tags protégés restent valables.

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

### H. Jour 2 : bonus release-please et Docker Compose

#### Release Please après la migration

```text
$ gh run view 46683333034 --json status,conclusion --jq '"\(.status) \(.conclusion)"'
completed success
```

Extrait du log de l'action :

```text
✔ No user facing commits found since bf6767df00b18407f2c5caac38864af61cbfce82 - skipping
```

Aucun `feat`/`fix` depuis `v1.1.1` : release-please n'ouvre pas de PR de release. La configuration et le manifeste sont lus, le run est vert.

#### Docker Compose en une commande

```text
$ docker compose -f docker-compose.yml up -d
 Network vincitasks_default Created
 Container vincitasks Created
 Container vincitasks Started
$ docker inspect -f '{{.State.Health.Status}}' vincitasks
healthy
$ curl -fsS http://localhost:8000/health
{"status":"ok","version":"1.0.0"}
$ docker exec vincitasks id
uid=10001(appuser) gid=10001(appuser) groups=10001(appuser)
$ docker compose -f docker-compose.yml down
 Container vincitasks Removed
 Network vincitasks_default Removed
[exit 0]
```
