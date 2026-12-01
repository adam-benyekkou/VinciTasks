#!/usr/bin/env bash
set -euo pipefail
EXPECTED="$1"
echo "Test de fumée : version attendue ${EXPECTED}"
for i in $(seq 1 20); do
  if BODY=$(curl -fsS http://localhost:8000/health 2>/dev/null); then
     if echo "$BODY" | grep -q "\"version\":\"${EXPECTED}\""; then
       echo "OK : ${BODY}"
       exit 0
     fi
     echo "KO : version inattendue ${BODY} (attendu ${EXPECTED})"
     exit 1
  fi
  echo "Tentative ${i}/20 : application pas encore prête"
  sleep 2
done
echo "KO : l'application ne répond pas après 20 tentatives"
exit 1
