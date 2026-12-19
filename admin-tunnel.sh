#!/usr/bin/env bash
# Opens an SSH tunnel to the live Keycloak admin console, which is deliberately not exposed to the internet.
# Leave this running while you use the console; Ctrl+C closes the tunnel.
#
#   ./admin-tunnel.sh            # then browse to the URL it prints
#
# The local port is fixed at 8081: Keycloak's admin address is pinned to http://localhost:8081 (KC_HOSTNAME_ADMIN and the
# master realm's Frontend URL, see README, "Admin console"), so any other port answers 404.
set -euo pipefail

host="${SSH_HOST:-carle7}"
port=8081

if (echo >"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
  echo "Port $port is already in use - is a tunnel already running? Stop it first (or just use it)." >&2
  exit 1
fi

echo "Keycloak admin console:  http://localhost:$port/admin/"
echo "Log in with the bootstrap admin (KC_BOOTSTRAP_ADMIN_* in ~/carle7-auth/.env on the server)."
echo "Tunnel to $host is open. Press Ctrl+C to close it."
exec ssh -N -L "127.0.0.1:$port:127.0.0.1:8081" -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 "$host"
