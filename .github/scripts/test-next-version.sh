#!/usr/bin/env bash
# Teste next-version.sh sur un dépôt jetable. Usage : test-next-version.sh
set -uo pipefail

script="$(cd "$(dirname "$0")" && pwd)/next-version.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
git init -q
git config user.email test@example.com
git config user.name test
git config commit.gpgsign false
git config tag.gpgsign false

fail=0
commit() { git commit -q --allow-empty -m "$1" ${2:+-m "$2"}; }
check() { # description attendu
  got=$(bash "$script")
  if [ "$got" = "$2" ]; then echo "ok   $1 -> '${got}'"; else echo "FAIL $1 -> attendu '$2', obtenu '${got}'"; fail=1; fi
}

commit "chore: init"
git tag -a v1.0.0 -m release
check "HEAD tague v1.0.0"             "v1.0.0"
commit "docs: a"; commit "ci: b"; commit "chore: c"
check "docs/ci/chore seulement"       ""
commit "fix: d"
check "fix"                           "v1.0.1"
commit "perf(api): e"
check "fix + perf"                    "v1.0.1"
commit "feat(api): f"
check "feat + fix"                    "v1.1.0"
commit "refactor: g" "BREAKING CHANGE: contrat modifie"
check "BREAKING CHANGE dans le corps" "v2.0.0"
git tag -a v2.0.0 -m release
check "HEAD deja tague"               "v2.0.0"
commit "fix: h"
check "fix apres v2.0.0"              "v2.0.1"
commit "feat!: i"
check "feat! apres v2.0.0"            "v3.0.0"
commit "Merge pull request #1 from x/feat/y"
check "sujet de merge ignore"         "v3.0.0"

exit $fail
