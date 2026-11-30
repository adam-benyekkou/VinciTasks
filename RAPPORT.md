# Rapport de TP – CI/CD M1

Nom(s) : Adam Benyekkou
Dépôt : https://github.com/adam-benyekkou/VinciTasks

## Jour 1 – Contrôle des changements et premier pipeline

### Règles de protection activées et justification

Le contrôle est porté par un **ruleset** nommé `main` (Settings → Rules → Rulesets),
ciblant la branche par défaut (`~DEFAULT_BRANCH`) et actif. Bypass : aucun.

| Règle | Paramètre | Risque couvert |
|---|---|---|
| `pull_request` (1 approbation exigée) | `required_approving_review_count: 1` | Empêche qu'un commit arrive sur `main` sans qu'un second regard l'ait validé : une erreur de logique ou une régression ne peut pas être intégrée en solo et en silence. |
| Revue CODEOWNERS obligatoire | `require_code_owner_review: true` + `.github/CODEOWNERS` | Garantit que le propriétaire du code concerné (et des workflows CI) est relu par la bonne personne, donc qu'aucune modification de pipeline ou de code ne passe sans son accord. |
| Rejet des revues obsolètes | `dismiss_stale_reviews_on_push: true` | Un push après approbation annule l'approbation : on ne peut pas faire approuver une version puis glisser des changements non relus sous la même PR. |
| Interdiction de suppression | `deletion` | Protège `main` d'une suppression accidentelle ou malveillante de la branche, qui emporterait l'historique et le point d'entrée des PR. |
| Interdiction de réécriture d'historique | `non_fast_forward` | Bloque `force-push` et `rebase` sur la branche protégée : l'historique publié reste auditable et les clones des autres membres ne divergent pas. |

Le ruleset a été créé avec une condition `ref_name` vide : aucune règle ne s'appliquait
réellement. Il a été corrigé (`include: ["~DEFAULT_BRANCH"]`) puis vérifié via
`GET /repos/{owner}/{repo}/rules/branches/main`, qui renvoie désormais les trois règles.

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

Non applicable : aucun workflow CI n'est encore en place à ce stade.

### Difficultés rencontrées

- Le ruleset a d'abord été créé sans condition de branche : il apparaissait « actif »
  dans l'interface alors qu'aucune règle ne s'appliquait. Symptôme : l'API
  `/rules/branches/main` renvoyait `[]`. Corrigé en ciblant la branche par défaut.
- Compte GitHub du binôme inconnu : `CODEOWNERS` ne liste qu'un propriétaire pour
  l'instant, et la revue croisée prévue à l'étape 5 ne peut pas être exercée à deux.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
