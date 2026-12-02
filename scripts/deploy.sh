#!/usr/bin/env bash
set -euo pipefail
ENV_NAME="$1"; IMAGE="$2"
# Avant tout `docker rm` : en production, une clé absente ne doit pas remplacer le conteneur en place.
if [[ "$ENV_NAME" == "production" && -z "${SECRET_KEY:-}" ]]; then
  echo "KO : SECRET_KEY absent ou vide pour la production" >&2
  exit 1
fi
echo "Déploiement de ${IMAGE} sur ${ENV_NAME}"
docker rm -f "vincitasks-${ENV_NAME}" >/dev/null 2>&1 || true
docker run -d --name "vincitasks-${ENV_NAME}" -p 8000:8000 -e SECRET_KEY "${IMAGE}"
