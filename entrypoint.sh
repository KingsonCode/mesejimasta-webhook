#!/usr/bin/env sh
set -eu

# If a file path is provided, read key from file
if [ -n "${LICENSE_PUBLIC_KEY_FILE:-}" ] && [ -f "$LICENSE_PUBLIC_KEY_FILE" ]; then
  export LICENSE_PUBLIC_KEY_B64="$(cat "$LICENSE_PUBLIC_KEY_FILE" | tr -d '\r\n' )"
fi

# Normalize: if looks urlsafe, convert to standard; then pad '=' to multiple of 4
if [ -n "${LICENSE_PUBLIC_KEY_B64:-}" ]; then
  KEY="$LICENSE_PUBLIC_KEY_B64"
  # convert urlsafe -> std
  KEY="$(printf "%s" "$KEY" | tr '_-' '/+' )"
  # pad '='
  rem=$(( ${#KEY} % 4 ))
  [ "$rem" -eq 0 ] || KEY="${KEY}$(printf '=%.0s' $(seq $((4-rem))))"
  export LICENSE_PUBLIC_KEY_B64="$KEY"
fi

# Fall back PORT
: "${PORT:=8001}"

# Start app
exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
