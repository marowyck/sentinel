#!/usr/bin/env sh
# Create .env with new random secrets. An existing file is never changed.
set -eu
cd "$(dirname "$0")/.."

if [ -e .env ]; then
  echo ".env already exists, nothing changed."
  exit 0
fi
secret() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }
umask 077
sed -e "s/^SENTINEL_SECRET_KEY=.*/SENTINEL_SECRET_KEY=$(secret)/" \
    -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(secret)/" .env.example > .env
echo "Created .env. Next: docker compose up --build"
