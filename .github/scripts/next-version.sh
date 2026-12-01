#!/usr/bin/env bash
# Affiche le tag semver à publier pour HEAD, déduit des Conventional Commits
# depuis le dernier tag vX.Y.Z, ou rien s'il n'y a aucun changement livrable.
#   feat            -> version mineure
#   fix, perf       -> patch
#   type!: ou BREAKING CHANGE -> version majeure
# Sans effet de bord : ne crée aucun tag.
set -euo pipefail

pattern='v[0-9]*.[0-9]*.[0-9]*'

# HEAD déjà tagué (tag poussé à la main, ou relance du workflow) : on le réutilise.
existing=$(git tag --points-at HEAD --list "$pattern" | sort -V | tail -n1)
if [ -n "$existing" ]; then
  echo "$existing"
  exit 0
fi

last=$(git describe --tags --abbrev=0 --match "$pattern" 2>/dev/null || true)
if [ -z "$last" ]; then
  last=v0.0.0
  range=HEAD
else
  range="$last..HEAD"
fi

subjects=$(git log --format=%s "$range")
bodies=$(git log --format=%b "$range")

bump=none
if grep -qE '^[a-z]+(\([^)]*\))?!:' <<<"$subjects" || grep -q '^BREAKING CHANGE' <<<"$bodies"; then
  bump=major
elif grep -qE '^feat(\([^)]*\))?:' <<<"$subjects"; then
  bump=minor
elif grep -qE '^(fix|perf)(\([^)]*\))?:' <<<"$subjects"; then
  bump=patch
fi

if [ "$bump" = none ]; then
  exit 0
fi

IFS=. read -r major minor patch <<<"${last#v}"
case "$bump" in
  major) major=$((major + 1)); minor=0; patch=0 ;;
  minor) minor=$((minor + 1)); patch=0 ;;
  patch) patch=$((patch + 1)) ;;
esac
echo "v${major}.${minor}.${patch}"
