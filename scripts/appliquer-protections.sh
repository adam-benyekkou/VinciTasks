#!/usr/bin/env bash
# Applique la règle R2 versionnée dans .github/protections/ :
# ruleset "main" (une approbation par un tiers) et relecteurs de l'environnement production.
# Usage : [REPO=proprietaire/depot] scripts/appliquer-protections.sh LOGIN1 LOGIN2 [LOGIN...]
set -euo pipefail

REPO="${REPO:-adam-benyekkou/VinciTasks}"
RACINE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RULESET="${RACINE}/.github/protections/ruleset-main.json"
ENVIRONNEMENT="${RACINE}/.github/protections/environnement-production.json"

if [[ $# -lt 2 || $# -gt 6 ]]; then
  echo "Usage : $0 LOGIN1 LOGIN2 [LOGIN...]" >&2
  echo "De 2 à 6 relecteurs (limite GitHub), avec l'accès en écriture à ${REPO}." >&2
  exit 2
fi

for outil in gh jq; do
  if ! command -v "$outil" >/dev/null 2>&1; then
    echo "KO : ${outil} introuvable" >&2
    exit 1
  fi
done

# Tout est vérifié avant la première écriture : un relecteur invalide ne laisse pas
# un ruleset qui exige une approbation que personne ne peut donner.
RELECTEURS='[]'
for login in "$@"; do
  id="$(gh api "users/${login}" --jq '.id')"
  droit="$(gh api "repos/${REPO}/collaborators/${login}/permission" --jq '.permission')"
  case "$droit" in
    admin | maintain | write) ;;
    *)
      echo "KO : ${login} a le droit « ${droit} » sur ${REPO}, l'écriture est requise" >&2
      exit 1
      ;;
  esac
  echo "Relecteur ${login} : id ${id}, droit ${droit}"
  RELECTEURS="$(jq -c --argjson id "$id" '. + [{type: "User", id: $id}]' <<<"$RELECTEURS")"
done

NOM="$(jq -r '.name' "$RULESET")"
ID="$(gh api --paginate "repos/${REPO}/rulesets" |
  jq -r --arg nom "$NOM" '.[] | select(.name == $nom and .target == "branch") | .id')"
if [[ "$(wc -w <<<"$ID")" -gt 1 ]]; then
  echo "KO : plusieurs rulesets nommés ${NOM} (${ID//$'\n'/ })" >&2
  exit 1
fi

if [[ -n "$ID" ]]; then
  gh api -X PUT "repos/${REPO}/rulesets/${ID}" --input "$RULESET" >/dev/null
  echo "Ruleset ${NOM} (${ID}) mis à jour"
else
  ID="$(gh api -X POST "repos/${REPO}/rulesets" --input "$RULESET" --jq '.id')"
  echo "Ruleset ${NOM} créé (${ID})"
fi

jq --argjson relecteurs "$RELECTEURS" '.reviewers = $relecteurs' "$ENVIRONNEMENT" |
  gh api -X PUT "repos/${REPO}/environments/production" --input - >/dev/null
echo "Environnement production mis à jour"

echo
echo "Règles actives sur main :"
gh api "repos/${REPO}/rules/branches/main" | jq -r '.[] |
  if .type == "pull_request" then
    "  pull_request : \(.parameters.required_approving_review_count) approbation(s), "
    + "dernier push approuvé par un tiers : \(.parameters.require_last_push_approval)"
  elif .type == "required_status_checks" then
    "  required_status_checks : "
    + ([.parameters.required_status_checks[].context] | join(", "))
  else "  \(.type)" end'

echo "Environnement production :"
gh api "repos/${REPO}/environments/production" | jq -r '
  .protection_rules[] | select(.type == "required_reviewers") |
  "  relecteurs : \([.reviewers[].reviewer.login] | join(", ")), "
  + "auto-approbation interdite : \(.prevent_self_review)"'
