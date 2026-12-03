# Brief de soutenance VinciTasks (10 minutes, 3 personnes)

Fil conducteur : **une modification ne part en production que si le pipeline a prouvé qu'elle est sûre, et chaque preuve est conservée.** Chaque partie montre une étape de ce trajet, du commit à la production, et se termine sur une preuve (run, journal, capture du rapport).

| Créneau | Qui | Sujet | Message clé |
|---|---|---|---|
| 0:00 – 3:20 | Romain | Jours 1 et 2 : contrôler, construire, livrer | Rien n'entre sur `main` sans PR ni CI verte, et ce qui part en production est une image identifiée par son digest. |
| 3:20 – 6:40 | Thomas | Jour 3 : sécurité statique et PSSI | Les failles trouvées ont été corrigées, et un test empêche chacune de revenir. |
| 6:40 – 10:00 | Adam | Jour 4 : DAST, IAST, performance, indicateurs | On teste l'application en marche, on mesure le pipeline, et on explique un échec jusqu'à sa cause. |

Règle commune : une minute de démo ou de capture au maximum par personne. Si la démo en direct échoue, montrer la capture correspondante du `RAPPORT.md`.

---

## Romain : jours 1 et 2 (3 min 20)

1. **Contrôle des changements (45 s).** Ruleset `main` : PR obligatoire, pas de force-push ni de suppression, commits signés, checks requis. Preuve : le push direct sur `main` est refusé (annexe A du rapport).
2. **CI (45 s).** `ci.yml` : ruff puis pytest sur Python 3.11 et 3.12, cache pip. Le test cassé volontairement a bloqué la fusion (PR #4/#6).
3. **Image et CD (1 min 10).** Dockerfile multi-étapes, image de base épinglée par digest, utilisateur 10001, HEALTHCHECK. `cd.yml` : image publiée sur ghcr.io, déploiement en recette par digest, test de fumée, puis production derrière une approbation (environnement `production`).
4. **Release et retour arrière (40 s).** Tags `v*.*.*` protégés, `rollback.yml` redéploie une version donnée en une minute.

Transition vers Thomas : « Le pipeline livre vite. Encore faut-il que ce qu'il livre soit sûr. »

Questions probables : pourquoi 0 approbation requise (dépôt solo : PR obligatoire, mais pas de revue croisée, voir R2) ; pourquoi déployer par digest plutôt que par tag (un tag peut être déplacé, pas un digest).

## Thomas : jour 3 (3 min 20)

1. **Secrets (1 min).** Inventaire gitleaks et bandit, procédure de remédiation : révoquer d'abord, l'historique ensuite. Secrets externalisés (`os.environ`), `SECRET_KEY` en secret d'environnement, gitleaks en pre-commit et en CI sur tout l'historique, Push Protection activée.
2. **Pipeline de sécurité (1 min).** `security.yml`, cinq jobs en parallèle : gitleaks, Semgrep (SARIF vers Code scanning), bandit, pip-audit et Trivy (dépendances), Trivy et SBOM CycloneDX (image). Quatre de ces jobs sont des checks requis sur `main`. Workflows durcis : `permissions: {}`, actions épinglées par SHA, `persist-credentials: false`.
3. **Remédiation (50 s).** Injection SQL dans la recherche, désérialisation YAML, serveur de développement exposé, dépendances vulnérables : un test écrit d'abord, en échec, puis la correction (PR #46).
4. **Matrice PSSI (30 s).** R1 à R10 : contrôle, preuve et limite. Annoncer honnêtement ce qui manquait : R2 (revue par un tiers) et R9 (tests dynamiques).

Transition vers Adam : « R9 était non couverte. C'est le point de départ du jour 4. »

Questions probables : pourquoi Semgrep n'est pas bloquant (rapport seulement, bandit bloque) ; à quoi sert `.trivyignore` (exception datée de 30 jours maximum, règle R8).

## Adam : jour 4 (3 min 20)

1. **DAST (1 min).** `dast.yml` lance ZAP baseline après chaque CD réussi. Avant : `X-Content-Type-Options` absent, scan en échec. Après : trois en-têtes dans `@app.after_request`, scan à 0 FAIL, `tests/test_en_tetes.py` comme non-régression. Limite à dire soi-même : le scan arrive après la production, donc R9 n'est que partiellement couverte. La correction proposée est un job entre recette et production.
2. **IAST (40 s).** Sonde sur `execute()` et marqueur `ZZTAINTZZ` : en échec sur le premier commit (recherche concaténée), vert sur le code corrigé. Le test ne voit pas la désérialisation YAML, car le danger n'est pas dans le SQL.
3. **Performance (40 s).** Timeouts sur les 13 jobs, concurrency (annulation prouvée sur la PR #48), `ARG APP_VERSION` déplacé après `apt-get` pour que le cache du CD survive à un changement de version. Message principal : mesurer avant de garder. Le cache buildx dans Security ralentissait le job `image` (31-53 s avant, 47-68 s après) et a été retiré. `paths-ignore` a été écarté parce qu'il bloquerait les PR de documentation (checks requis jamais rapportés).
4. **DORA et cause d'échec (1 min).** `dora.py` annonce 23 déploiements ; 11 seulement sont allés en production. Cinq pourquoi sur Release Please : un vert qui n'avait rien exercé, plus un secret absent masqué par un repli silencieux. Contrôle ajouté : échec explicite dès le premier push.

Conclusion (10 s) : « Chaque règle de la PSSI a un contrôle, une preuve conservée 90 jours, ou une limite écrite. »

Questions probables : différence DAST, IAST et SAST (application en marche, instrumentation pendant les tests, lecture du code) ; pourquoi 10038 est passé en FAIL (risque moyen, même seuil que R4).

---

## Préparation

- Ouvrir à l'avance : PR #47 (checks verts), un run `DAST` avec l'artefact `zap-rapport-*`, l'onglet Security › Code scanning, `RAPPORT.md` aux sections Jour 3 et Jour 4.
- Répétition chronométrée : 3 min 20 chacun, avec un signal à 3 min.
