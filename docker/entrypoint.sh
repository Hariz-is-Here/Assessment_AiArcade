#!/bin/sh
set -e
if [ -f /secrets/arcade.env ]; then
  set -a
  . /secrets/arcade.env
  set +a
  export NUXT_PROXY_SECRET="$PROXY_SECRET"
fi
exec "$@"
