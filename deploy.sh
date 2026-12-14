#!/usr/bin/env bash
# Wrapper: baut nichts, laedt php-site/ auf den Hetzner-Webspace.
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$DIR/tools/deploy_webspace.py" "$@"
