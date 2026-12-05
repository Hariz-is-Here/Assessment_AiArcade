#!/bin/sh
set -e
umask 077
if [ ! -f /secrets/arcade.env ]; then
  make() { head -c 48 /dev/urandom | base64 | tr -d '\n/+=' | cut -c1-48; }
  DB="$(make)"; RD="$(make)"
  printf '%s' "$DB" > /secrets/db_password
  {
    echo "JWT_SECRET=$(make)"
    echo "INTERNAL_SECRET=$(make)"
    echo "PROXY_SECRET=$(make)"
    echo "REDIS_PASSWORD=$RD"
    echo "DATABASE_URL=postgresql+psycopg://arcade:$DB@postgres:5432/arcade"
    echo "MYSTERY_DB_URL=postgresql://arcade:$DB@postgres:5432/arcade"
    echo "REDIS_URL=redis://:$RD@redis:6379/0"
  } > /secrets/arcade.env
fi
chmod 0444 /secrets/arcade.env /secrets/db_password
echo "secrets ready"
