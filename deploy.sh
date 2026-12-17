#!/usr/bin/env bash
set -euo pipefail

RELEASE="webapp"
CHART="./helm/I0ORQ8HW"
NAMESPACE="i0orq8"

if ! command -v helm >/dev/null 2>&1; then
  echo "Hiba: a Helm nincs telepítve!" >&2
  exit 1
fi

echo "Helm telepítés / frissítés indítása (${RELEASE} -> namespace: ${NAMESPACE})..."
helm upgrade --install "${RELEASE}" "${CHART}" \
  --namespace "${NAMESPACE}" \
  --create-namespace

echo ""
echo "Helm release státusz:"
helm status "${RELEASE}" -n "${NAMESPACE}"
