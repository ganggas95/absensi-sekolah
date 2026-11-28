#!/bin/sh
set -eu

if [ -z "${JUPYTER_TOKEN:-}" ]; then
  echo "JUPYTER_TOKEN wajib diisi (jangan biarkan notebook tanpa autentikasi)." >&2
  exit 1
fi

exec jupyter lab \
  --ip=0.0.0.0 \
  --port=8888 \
  --no-browser \
  --allow-root \
  --ServerApp.root_dir=/app \
  --IdentityProvider.token="${JUPYTER_TOKEN}"
