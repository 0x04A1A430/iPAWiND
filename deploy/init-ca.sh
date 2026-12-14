#!/usr/bin/env bash
# Generates CA-PEM/*.pem for tools/checker outside Docker (the Dockerfile runs
# the same step at build time). Run from anywhere: bash deploy/init-ca.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
CHECKER_DIR="${REPO_ROOT}/tools/checker"

command -v node >/dev/null 2>&1 || { echo "node is required" >&2; exit 1; }

if [ ! -d "${CHECKER_DIR}/node_modules" ]; then
  (cd "${CHECKER_DIR}" && npm ci --omit=dev)
fi

cd "${REPO_ROOT}"
node tools/checker/resources.js

count="$(find "${REPO_ROOT}/CA-PEM" -maxdepth 1 -name '*.pem' -size +0c | wc -l)"
if [ "${count}" -lt 6 ]; then
  echo "CA-PEM: expected >=6 non-empty PEM files, found ${count}" >&2
  exit 1
fi
echo "CA-PEM ready (${count} files) in ${REPO_ROOT}/CA-PEM"