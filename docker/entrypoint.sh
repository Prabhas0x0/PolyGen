#!/bin/sh
set -eu
if [ "${POLYGEN_FETCH_MODELS:-1}" = "1" ]; then
  python setup_models.py
fi
exec "$@"
