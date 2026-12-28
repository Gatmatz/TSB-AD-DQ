#!/usr/bin/env bash
# Backs up the experiments database (pg_dump, compressed) to <dest>/tsbad_quality_<date>.dump.
#   bash TSB_AD/quality/experiments/utils/backup.sh [dest]
# Run on the machine that hosts Postgres. `dest` defaults to `experiments/backups`. Safe while experiments run:
# the dump is a snapshot from its start and does not block the workers. Restore (stop the experiments first):
#   docker exec -i tsbad-quality-postgres-1 pg_restore -U tsbad -d tsbad_quality --clean --if-exists < <file>.dump
set -euo pipefail

EXPERIMENTS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${1:-$EXPERIMENTS/backups}"
mkdir -p "$DEST"
file="$DEST/tsbad_quality_$(date +%F_%H%M).dump"

# written to .partial first, so a failed dump never looks like a good backup
docker exec tsbad-quality-postgres-1 pg_dump -U tsbad -d tsbad_quality -Fc > "$file.partial"
mv "$file.partial" "$file"
echo "Saved $file ($(du -h "$file" | cut -f1))"
