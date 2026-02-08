#!/usr/bin/env bash
# gen_nfc_tokens_csv.sh
# Usage: ./gen_nfc_tokens_csv.sh N [style] [out.csv]
#   N       = Anzahl Tokens (required, positive integer)
#   style   = "hex" (default) or "b64url"
#   out.csv = optional output filename (default: tokens.csv)
#
# Output: CSV with header: URL,Token,User
# URL example: https://soc-panic.de/login?nfc=<token>

set -euo pipefail

usage() {
  cat <<EOF
Usage: $0 N [style] [out.csv]
  N       = Anzahl Tokens (positive integer)
  style   = "hex" (default) or "b64url"
  out.csv = output CSV filename (default: tokens.csv)
EOF
  exit 1
}

# params
if [ $# -lt 1 ]; then usage; fi
N="$1"
STYLE="${2:-hex}"
OUTFILE="${3:-tokens.csv}"

# validate N is positive integer
if ! [[ "$N" =~ ^[0-9]+$ ]] || [ "$N" -le 0 ]; then
  echo "Fehler: N muss eine positive ganze Zahl sein." >&2
  exit 2
fi

# require openssl
if ! command -v openssl >/dev/null 2>&1; then
  echo "Fehler: 'openssl' wird benötigt." >&2
  exit 3
fi

# prepare outfile (overwrite)
printf '%s\n' 'URL,Token,User' > "$OUTFILE"

base_url="https://soc-panic.de/login?nfc="

for i in $(seq 1 "$N"); do
  if [ "$STYLE" = "b64url" ]; then
    # 32 bytes -> base64url, remove padding and newline
    token=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=' | tr -d '\n')
  else
    # default: 32 bytes -> 64 hex chars
    token=$(openssl rand -hex 32)
  fi

  url="${base_url}${token}"

  # write CSV line with quoting (User empty)
  # Quote values to be safe if characters appear
  printf '%s\n' "\"${url}\",\"${token}\",\"\"" >> "$OUTFILE"
done

echo "Erzeugt $N Tokens und geschrieben nach: $OUTFILE"
