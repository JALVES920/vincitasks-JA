#!/usr/bin/env bash
set -euo pipefail
EXPECTED="$1"
for i in $(seq 1 20); do
  if BODY=$(curl -fsS http://localhost:8000/health); then
    if echo "$BODY" | grep -q "\"version\":\"${EXPECTED}\""; then
      echo "Test de fumée OK (essai $i) : $BODY"
      exit 0
    fi
    echo "Version inattendue : $BODY"; exit 1
  fi
  echo "Essai $i : l'application n'est pas encore prête, nouvel essai dans 2 s"
  sleep 2
done
echo "L'application ne répond pas"; exit 1
