#!/usr/bin/env bash
set -euo pipefail
BASE=${1:-http://localhost:8788}

echo "Health:"
curl -s "$BASE/api/_health" | jq

echo
echo "Initiate trial:"
curl -s -X POST "$BASE/api/public/trial/initiate" \
  -H 'content-type: application/json' \
  -d '{"email":"nick+'$(date +%s)'@mesejimasta.com","full_name":"Nick","agree_terms":true,"platform":"windows"}' | jq
