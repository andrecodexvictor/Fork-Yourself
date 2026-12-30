#!/usr/bin/env bash
# Read-only comparison of the existing services. Never creates or replaces Sprites.
set -euo pipefail
: "${FLY_ORG:?Set the Fly organization slug}"
for name in fork-yourself fork-yourself-stay fork-yourself-leap; do
  printf '%s ' "$name"
  "${FLYCTL:-flyctl}" sprites exec -o "$FLY_ORG" -s "$name" --no-port-forward -- \
    sha256sum /home/sprite/fork-yourself/base_self.json
done
