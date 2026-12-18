#!/usr/bin/env bash
# Dumps the Keycloak database (all accounts, realm settings, passkeys later) to
# ~/docker-backup/carle7-auth and deletes dumps older than 14 days.
# Restore: gunzip -c <dump> | docker compose exec -T db psql -U keycloak keycloak
set -euo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
dest="$HOME/docker-backup/carle7-auth"
mkdir -p "$dest"
out="$dest/carle7-auth-$(date +%Y%m%d-%H%M%S).sql.gz"

docker compose exec -T db pg_dump -U keycloak --clean --if-exists keycloak | gzip > "$out"
# a failed pg_dump would still leave a tiny valid gzip, so check the size
[ "$(stat -c %s "$out")" -gt 2000 ] || { echo "backup looks empty: $out" >&2; rm -f "$out"; exit 1; }
find "$dest" -name 'carle7-auth-*.sql.gz' -mtime +14 -delete
echo "wrote $out"
