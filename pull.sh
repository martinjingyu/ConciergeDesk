#!/usr/bin/env bash
# Discard all local changes (tracked + untracked, including staff/) and
# fast-forward to the latest state of the current branch's remote.
set -euo pipefail

cd "$(dirname "$0")"

echo "Discarding local changes..."
git restore .
git clean -fd

echo "Pulling latest..."
git pull

echo "Done. Now on $(git branch --show-current) @ $(git rev-parse --short HEAD)"
