#!/usr/bin/env bash
# Pulls the latest config and (re)starts the stack.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$repo_root"

git pull
docker compose pull
docker compose up -d
